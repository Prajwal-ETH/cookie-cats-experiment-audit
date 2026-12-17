"""Orchestrate approved analysis methods from SQL result tables.

This module never reads the source CSV. The SQL export supplies two explicit
structures: aggregate counts for retention denominators and player-level
observations needed for rounds-based methods. Player rows remain in memory and
are never written to report artifacts.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, is_dataclass
import importlib.util
import json
from math import isfinite
from numbers import Real
from pathlib import Path
from typing import Iterable, Mapping, Sequence


ROOT = Path(__file__).resolve().parents[1]
GROUP_COLUMNS = {"version", "player_n", "retention_1_retained", "retention_7_retained"}
PLAYER_COLUMNS = {"userid", "version", "sum_gamerounds", "retention_1", "retention_7"}
EXPECTED_GROUPS = ("gate_30", "gate_40")
EXPECTED_ROUND_BANDS = ("0", "1-10", "11-29", "30-39", "40-99", "100+")
DESCRIPTIVE_GROUP_COLUMNS = {
    "version",
    "player_n",
    "retention_1_retained",
    "retention_1_rate",
    "retention_7_retained",
    "retention_7_rate",
    "mean_gamerounds",
    "median_gamerounds",
}
ROUND_BAND_COLUMNS = {
    "version",
    "round_band",
    "player_n",
    "group_population_n",
    "share_of_group_population",
    "band_population_n",
    "share_of_total_band_population",
}
RECONCILIATION_ABS_TOLERANCE = 1e-12
SENSITIVITY_SELECTION_RULE = (
    "For a tie at the global maximum, exclude exactly one candidate with the "
    "numerically smallest userid (Amendment 1); the selected identifier is "
    "intentionally omitted from public outputs."
)


def _load_local_module(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load project module {file_path}")
    module = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


stats = _load_local_module("cookie_cats_stats_for_workflow", ROOT / "py" / "10_stats.py")
charts = _load_local_module("cookie_cats_charts_for_workflow", ROOT / "py" / "20_charts.py")


@dataclass(frozen=True)
class AnalysisInputs:
    """Validated SQL aggregates and aligned player observations."""

    group_summary: Mapping[str, Mapping[str, int]]
    player_rows: tuple[Mapping[str, object], ...]
    structural_checks_passed: bool
    unresolved_issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class AnalysisDecision:
    """Decision under rows that match the approved plan without conflict."""

    classification: str
    matched_rules: tuple[str, ...]
    explanation: str


def _require_mapping_rows(
    rows: Iterable[Mapping[str, object]], required_columns: set[str], label: str
) -> tuple[Mapping[str, object], ...]:
    if rows is None:
        raise ValueError(f"{label} SQL results are missing")
    try:
        materialized = tuple(rows)
    except TypeError as exc:
        raise ValueError(f"{label} SQL results must be iterable mappings") from exc
    if not materialized:
        raise ValueError(f"{label} SQL results contain no rows")
    for index, row in enumerate(materialized):
        if not isinstance(row, Mapping):
            raise ValueError(f"{label} row {index} must be a column-name mapping")
        missing = required_columns - set(row)
        if missing:
            raise ValueError(f"{label} row {index} is missing columns: {sorted(missing)}")
    return materialized


def _check_reconciled_count(metric: str, label: str, sql_value: object, python_value: int) -> None:
    try:
        parsed = stats._validate_count(sql_value, f"SQL {metric} {label}")
    except ValueError as exc:
        raise ValueError(
            f"SQL/Python reconciliation failed for {metric} {label}: "
            f"SQL={sql_value!r}, Python={python_value!r}"
        ) from exc
    if parsed != python_value:
        raise ValueError(
            f"SQL/Python reconciliation failed for {metric} {label}: "
            f"SQL={sql_value!r}, Python={python_value!r}"
        )


def _check_reconciled_float(
    metric: str, label: str, sql_value: object, python_value: float | None
) -> None:
    if sql_value is None or python_value is None:
        if sql_value is not None or python_value is not None:
            raise ValueError(
                f"SQL/Python reconciliation failed for {metric} {label}: "
                f"SQL={sql_value!r}, Python={python_value!r}"
            )
        return
    if (
        isinstance(sql_value, bool)
        or not isinstance(sql_value, Real)
        or not isfinite(float(sql_value))
        or not isfinite(float(python_value))
        or abs(float(sql_value) - float(python_value)) > RECONCILIATION_ABS_TOLERANCE
    ):
        raise ValueError(
            f"SQL/Python reconciliation failed for {metric} {label}: "
            f"SQL={sql_value!r}, Python={python_value!r}, "
            f"absolute tolerance={RECONCILIATION_ABS_TOLERANCE:g}"
        )


def _reconcile_descriptive_aggregates(
    inputs: AnalysisInputs,
    group_aggregate_rows: Iterable[Mapping[str, object]],
    round_band_rows: Iterable[Mapping[str, object]],
) -> None:
    """Compare SQL descriptive aggregates with validated player-row summaries."""
    group_rows = _require_mapping_rows(
        group_aggregate_rows, DESCRIPTIVE_GROUP_COLUMNS, "descriptive group aggregate"
    )
    band_rows = _require_mapping_rows(
        round_band_rows, ROUND_BAND_COLUMNS, "round-band aggregate"
    )

    sql_groups: dict[str, Mapping[str, object]] = {}
    for row in group_rows:
        group = row["version"]
        if group not in EXPECTED_GROUPS or group in sql_groups:
            raise ValueError(f"descriptive group aggregate has invalid or duplicate version {group!r}")
        sql_groups[str(group)] = row
    if set(sql_groups) != set(EXPECTED_GROUPS):
        raise ValueError("descriptive group aggregate must contain exactly gate_30 and gate_40")

    detail_groups = {
        group: tuple(row for row in inputs.player_rows if row["version"] == group)
        for group in EXPECTED_GROUPS
    }
    game_round_summary = stats.summarize_game_rounds(
        [row["sum_gamerounds"] for row in detail_groups["gate_30"]],
        [row["sum_gamerounds"] for row in detail_groups["gate_40"]],
    )
    group_expectations = {
        "gate_30": {
            "player_n": game_round_summary.control_n,
            "mean_gamerounds": game_round_summary.control_mean,
            "median_gamerounds": game_round_summary.control_median,
        },
        "gate_40": {
            "player_n": game_round_summary.treatment_n,
            "mean_gamerounds": game_round_summary.treatment_mean,
            "median_gamerounds": game_round_summary.treatment_median,
        },
    }
    for group in EXPECTED_GROUPS:
        rows = detail_groups[group]
        _, d1_retained = stats._summarize_binary_values(
            (row["retention_1"] for row in rows), f"{group}.retention_1"
        )
        _, d7_retained = stats._summarize_binary_values(
            (row["retention_7"] for row in rows), f"{group}.retention_7"
        )
        n = len(rows)
        expectation = group_expectations[group]
        expectation.update(
            {
                "retention_1_retained": d1_retained,
                "retention_1_rate": d1_retained / n,
                "retention_7_retained": d7_retained,
                "retention_7_rate": d7_retained / n,
            }
        )
        sql_row = sql_groups[group]
        for metric in ("player_n", "retention_1_retained", "retention_7_retained"):
            _check_reconciled_count(metric, group, sql_row[metric], int(expectation[metric]))
        for metric in (
            "retention_1_rate",
            "retention_7_rate",
            "mean_gamerounds",
            "median_gamerounds",
        ):
            _check_reconciled_float(metric, group, sql_row[metric], float(expectation[metric]))

    python_bands = stats.summarize_round_bands(
        [row["sum_gamerounds"] for row in detail_groups["gate_30"]],
        [row["sum_gamerounds"] for row in detail_groups["gate_40"]],
    )
    expected_band_rows: dict[tuple[str, str], dict[str, int | float | None]] = {}
    for band in python_bands.bands:
        counts = {"gate_30": band.gate_30_count, "gate_40": band.gate_40_count}
        group_sizes = {"gate_30": python_bands.gate_30_n, "gate_40": python_bands.gate_40_n}
        for group in EXPECTED_GROUPS:
            count = counts[group]
            expected_band_rows[(group, band.band)] = {
                "player_n": count,
                "group_population_n": group_sizes[group],
                "share_of_group_population": count / group_sizes[group],
                "band_population_n": band.total,
                "share_of_total_band_population": (
                    count / band.total if band.total else None
                ),
            }

    sql_bands: dict[tuple[str, str], Mapping[str, object]] = {}
    for row in band_rows:
        key = (row["version"], row["round_band"])
        if key not in expected_band_rows:
            raise ValueError(f"round-band aggregate has invalid group/band {key!r}")
        if key in sql_bands:
            raise ValueError(f"round-band aggregate contains duplicate group/band {key!r}")
        sql_bands[key] = row
    if set(sql_bands) != set(expected_band_rows):
        missing = sorted(set(expected_band_rows) - set(sql_bands))
        raise ValueError(f"round-band aggregate is missing group/band rows: {missing!r}")

    for key, expectation in expected_band_rows.items():
        label = f"group={key[0]}, band={key[1]}"
        sql_row = sql_bands[key]
        for metric in ("player_n", "group_population_n", "band_population_n"):
            _check_reconciled_count(metric, label, sql_row[metric], int(expectation[metric]))
        for metric in ("share_of_group_population", "share_of_total_band_population"):
            expected_value = expectation[metric]
            _check_reconciled_float(
                metric,
                label,
                sql_row[metric],
                None if expected_value is None else float(expected_value),
            )


def build_analysis_inputs(
    group_summary_rows: Iterable[Mapping[str, object]],
    player_rows: Iterable[Mapping[str, object]],
    *,
    structural_checks_passed: bool,
    unresolved_issues: Iterable[str] = (),
) -> AnalysisInputs:
    """Validate named SQL outputs and reconcile them against player records.

    Aggregate counts remain the denominator source for primary retention tests.
    Detailed SQL rows are used only for methods that need player observations.
    """
    if not isinstance(structural_checks_passed, bool):
        raise ValueError("structural_checks_passed must be a boolean")
    summaries = _require_mapping_rows(group_summary_rows, GROUP_COLUMNS, "group summary")
    details = _require_mapping_rows(player_rows, PLAYER_COLUMNS, "player detail")
    summary_by_group: dict[str, dict[str, int]] = {}
    for index, row in enumerate(summaries):
        version = row["version"]
        if version not in EXPECTED_GROUPS:
            raise ValueError(f"group summary row {index} has invalid version {version!r}")
        if version in summary_by_group:
            raise ValueError(f"group summary contains duplicate version {version!r}")
        parsed: dict[str, int] = {}
        for column in ("player_n", "retention_1_retained", "retention_7_retained"):
            parsed[column] = stats._validate_count(row[column], f"{version}.{column}")
        if parsed["player_n"] == 0:
            raise ValueError(f"group summary has zero denominator for {version}")
        for metric in ("retention_1_retained", "retention_7_retained"):
            if parsed[metric] > parsed["player_n"]:
                raise ValueError(f"{version}.{metric} exceeds player_n")
        summary_by_group[str(version)] = parsed
    if set(summary_by_group) != set(EXPECTED_GROUPS):
        raise ValueError("group summary must contain exactly gate_30 and gate_40")

    details_by_group: dict[str, list[Mapping[str, object]]] = {group: [] for group in EXPECTED_GROUPS}
    seen_ids: set[object] = set()
    for index, row in enumerate(details):
        player_id = row["userid"]
        if player_id is None or (isinstance(player_id, str) and not player_id.strip()):
            raise ValueError(f"player detail row {index} has a missing userid")
        try:
            if player_id in seen_ids:
                raise ValueError(f"player detail contains duplicate userid {player_id!r}")
            seen_ids.add(player_id)
        except TypeError as exc:
            raise ValueError(f"player detail row {index} has an unhashable userid") from exc
        version = row["version"]
        if version not in EXPECTED_GROUPS:
            raise ValueError(f"player detail row {index} has invalid version {version!r}")
        details_by_group[str(version)].append(row)

    for group in EXPECTED_GROUPS:
        rows = details_by_group[group]
        summary = summary_by_group[group]
        if len(rows) != summary["player_n"]:
            raise ValueError(f"{group} group count does not reconcile with player detail")
        rounds = [row["sum_gamerounds"] for row in rows]
        retention_1 = [row["retention_1"] for row in rows]
        retention_7 = [row["retention_7"] for row in rows]
        stats._validated_rounds(rounds, group)
        n1, r1 = stats._summarize_binary_values(retention_1, f"{group}.retention_1")
        n7, r7 = stats._summarize_binary_values(retention_7, f"{group}.retention_7")
        if n1 != summary["player_n"] or r1 != summary["retention_1_retained"]:
            raise ValueError(f"{group} D1 counts do not reconcile with player detail")
        if n7 != summary["player_n"] or r7 != summary["retention_7_retained"]:
            raise ValueError(f"{group} D7 counts do not reconcile with player detail")

    try:
        if isinstance(unresolved_issues, (str, bytes)):
            raise TypeError("unresolved_issues cannot be a string")
        issues = tuple(str(issue).strip() for issue in unresolved_issues)
    except TypeError as exc:
        raise ValueError("unresolved_issues must be an iterable of issue descriptions") from exc
    if any(not issue for issue in issues):
        raise ValueError("unresolved issue descriptions cannot be blank")
    return AnalysisInputs(summary_by_group, details, structural_checks_passed, issues)


def analysis_inputs_from_connection(
    connection,
    *,
    structural_checks_passed: bool,
    unresolved_issues: Iterable[str] = (),
) -> AnalysisInputs:
    """Read SQL exports and reconcile their descriptive aggregates to details."""
    def fetch_mappings(query: str) -> list[dict[str, object]]:
        cursor = connection.execute(query)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]

    group_rows = fetch_mappings(
        "SELECT version, player_n, retention_1_retained, retention_1_rate, "
        "retention_7_retained, retention_7_rate, mean_gamerounds, median_gamerounds "
        "FROM analysis_group_summary ORDER BY CASE version WHEN 'gate_30' THEN 0 ELSE 1 END"
    )
    round_band_rows = fetch_mappings(
        "SELECT version, round_band, player_n, group_population_n, "
        "share_of_group_population, band_population_n, share_of_total_band_population "
        "FROM analysis_round_band_summary "
        "ORDER BY CASE version WHEN 'gate_30' THEN 0 ELSE 1 END, "
        "CASE round_band WHEN '0' THEN 1 WHEN '1-10' THEN 2 WHEN '11-29' THEN 3 "
        "WHEN '30-39' THEN 4 WHEN '40-99' THEN 5 WHEN '100+' THEN 6 ELSE 7 END"
    )
    player_rows = fetch_mappings(
        "SELECT userid, version, sum_gamerounds, retention_1, retention_7 "
        "FROM analysis_player_detail ORDER BY version, userid"
    )
    inputs = build_analysis_inputs(
        group_rows,
        player_rows,
        structural_checks_passed=structural_checks_passed,
        unresolved_issues=unresolved_issues,
    )
    _reconcile_descriptive_aggregates(inputs, group_rows, round_band_rows)
    return inputs


def _retention_subgroup(
    group_rows: Mapping[str, Sequence[Mapping[str, object]]],
    stats_module,
) -> dict[str, object]:
    grouped: dict[str, dict[str, object]] = {}
    for group in EXPECTED_GROUPS:
        rows = group_rows[group]
        group_result: dict[str, object] = {"n": len(rows)}
        for metric in ("retention_1", "retention_7"):
            values = (
                [int(value) for value in stats_module._validated_binary_sequence(
                    (row[metric] for row in rows), f"{group}.{metric}"
                )]
                if rows
                else []
            )
            group_result[f"{metric}_retained"] = sum(values)
            group_result[f"{metric}_rate"] = sum(values) / len(values) if values else None
        rounds = [row["sum_gamerounds"] for row in rows]
        group_result["mean_rounds"] = (sum(rounds) / len(rounds)) if rounds else None
        if rounds:
            from statistics import median

            group_result["median_rounds"] = float(median(rounds))
        else:
            group_result["median_rounds"] = None
        grouped[group] = group_result

    comparisons: dict[str, object] = {}
    for metric in ("retention_1", "retention_7"):
        c = grouped["gate_30"]
        t = grouped["gate_40"]
        c_n, t_n = int(c["n"]), int(t["n"])
        item: dict[str, object] = {"difference": None, "confidence_interval": None}
        if c_n and t_n:
            c_x = int(c[f"{metric}_retained"])
            t_x = int(t[f"{metric}_retained"])
            item["difference"] = t_x / t_n - c_x / c_n
            item["confidence_interval"] = stats_module.newcombe_wilson_interval(c_x, c_n, t_x, t_n, 0.95)
        comparisons["d1" if metric == "retention_1" else "d7"] = item
    return {"groups": grouped, **comparisons}


def _decision_d7_classification(comparison) -> str:
    if comparison.difference > 0 and comparison.p_value < 0.05:
        return "significant_improvement"
    if comparison.difference < 0 and comparison.p_value < 0.05:
        return "significant_deterioration"
    return "inconclusive"


def evaluate_decision(
    d7_comparison,
    d1_assessment,
    srm_result,
    *,
    structural_checks_passed: bool,
    unresolved_issues: Sequence[str] = (),
) -> AnalysisDecision:
    """Apply only explicit Section 12 table rows; conflicting matches are ambiguous."""
    if not structural_checks_passed or unresolved_issues or srm_result.classification == "severe alert":
        reason = "Structural/data issue or severe SRM requires investigation before relying on comparisons."
        return AnalysisDecision("investigate", ("severe SRM or unresolved material data issue",), reason)

    d7_state = _decision_d7_classification(d7_comparison)
    ni = d1_assessment.non_inferiority_established
    d1_harm = d1_assessment.deterioration_beyond_margin
    matched: list[tuple[str, str]] = []
    if srm_result.classification == "no alert":
        if d7_state == "significant_improvement" and ni:
            matched.append(("no SRM alert, significant D7 improvement, D1 non-inferiority", "ship"))
        if d7_state == "inconclusive" and ni:
            matched.append(("no SRM alert, inconclusive D7, D1 non-inferiority", "hold"))
        if d7_state == "significant_improvement" and not ni:
            matched.append(("no SRM alert, significant D7 improvement, D1 non-inferiority not established", "hold"))
        if d1_harm:
            matched.append(("no SRM alert, D1 95% interval wholly below the margin", "no_ship"))
        if d7_state == "significant_deterioration":
            matched.append(("no SRM alert, significant D7 deterioration", "no_ship"))
    elif srm_result.classification == "qualified alert":
        if d7_state == "significant_improvement" and ni:
            matched.append(("qualified SRM with significant D7 improvement and D1 non-inferiority", "hold"))
        else:
            matched.append(("unresolved SRM with significant D7 deterioration or other result", "investigate"))
    else:
        raise ValueError(f"unrecognized SRM classification {srm_result.classification!r}")

    if not matched:
        return AnalysisDecision(
            "ambiguous",
            (),
            "No single approved decision-table row covers this combination; no automated recommendation was assigned.",
        )
    outcomes = {outcome for _, outcome in matched}
    if len(outcomes) > 1:
        return AnalysisDecision(
            "ambiguous",
            tuple(rule for rule, _ in matched),
            "Multiple approved decision-table rows imply different outcomes; no automated recommendation was assigned.",
        )
    outcome = outcomes.pop()
    explanation = {
        "ship": "The no-alert row's D7 improvement and D1 non-inferiority conditions are met; practical value remains unestablished.",
        "hold": "The matching approved decision-table row requires a hold.",
        "no_ship": "An approved no-ship condition is met.",
        "investigate": "The qualified SRM remains unresolved and must be investigated before relying on the comparison or treating it as a definitive product decision.",
    }[outcome]
    return AnalysisDecision(outcome, tuple(rule for rule, _ in matched), explanation)


def run_analysis(
    inputs: AnalysisInputs,
    *,
    mann_whitney_method: str,
    output_dir: str | Path,
) -> dict[str, object]:
    """Run the approved statistics and write aggregate JSON, Markdown, and charts."""
    if mann_whitney_method not in ("exact", "asymptotic"):
        raise ValueError("mann_whitney_method must be explicitly 'exact' or 'asymptotic'")
    rows_by_group = {
        group: tuple(row for row in inputs.player_rows if row["version"] == group)
        for group in EXPECTED_GROUPS
    }
    summary = inputs.group_summary
    c, t = summary["gate_30"], summary["gate_40"]
    d7 = stats.compare_retention_counts(c["retention_7_retained"], c["player_n"], t["retention_7_retained"], t["player_n"])
    d1 = stats.compare_retention_counts(c["retention_1_retained"], c["player_n"], t["retention_1_retained"], t["player_n"])
    d1_ni = stats.assess_d1_noninferiority(d1)
    srm = stats.calculate_overall_srm(c["player_n"], t["player_n"])
    c_rounds = [row["sum_gamerounds"] for row in rows_by_group["gate_30"]]
    t_rounds = [row["sum_gamerounds"] for row in rows_by_group["gate_40"]]
    game_rounds = stats.summarize_game_rounds(c_rounds, t_rounds)
    bootstrap = stats.bootstrap_mean_round_difference(c_rounds, t_rounds)
    mann_whitney = stats.compare_game_round_distributions(c_rounds, t_rounds, method=mann_whitney_method)
    holm = stats.holm_adjust_secondary_p_values({"d1_retention": d1.p_value, "mann_whitney_u": mann_whitney.p_value})
    sensitivity = stats.extreme_observation_mean_sensitivity(
        c_rounds,
        t_rounds,
        control_player_ids=[row["userid"] for row in rows_by_group["gate_30"]],
        treatment_player_ids=[row["userid"] for row in rows_by_group["gate_40"]],
    )
    round_bands = stats.summarize_round_bands(c_rounds, t_rounds)
    mix_d1 = stats.mix_standardize_retention(
        c_rounds, [row["retention_1"] for row in rows_by_group["gate_30"]],
        t_rounds, [row["retention_1"] for row in rows_by_group["gate_40"]],
    )
    mix_d7 = stats.mix_standardize_retention(
        c_rounds, [row["retention_7"] for row in rows_by_group["gate_30"]],
        t_rounds, [row["retention_7"] for row in rows_by_group["gate_40"]],
    )
    mde = stats.calculate_d7_mde(
        c["player_n"], t["player_n"],
        control_retained=c["retention_7_retained"],
        treatment_retained=t["retention_7_retained"],
    )
    subgroups = {
        "below_30": _retention_subgroup(
            {group: tuple(row for row in rows_by_group[group] if row["sum_gamerounds"] < 30) for group in EXPECTED_GROUPS}, stats
        ),
        "30_plus": _retention_subgroup(
            {group: tuple(row for row in rows_by_group[group] if row["sum_gamerounds"] >= 30) for group in EXPECTED_GROUPS}, stats
        ),
    }
    decision = evaluate_decision(
        d7, d1_ni, srm,
        structural_checks_passed=inputs.structural_checks_passed,
        unresolved_issues=inputs.unresolved_issues,
    )
    result: dict[str, object] = {
        "structural_checks_passed": inputs.structural_checks_passed,
        "unresolved_issues": inputs.unresolved_issues,
        "group_summary": summary,
        "d7": d7,
        "d1": d1,
        "d1_noninferiority": d1_ni,
        "srm": srm,
        "game_rounds": game_rounds,
        "bootstrap": bootstrap,
        "mann_whitney": mann_whitney,
        "holm": holm,
        "sensitivity": sensitivity,
        "sensitivity_recorded_group": "gate_30" if sensitivity.excluded_group == "control" else "gate_40",
        "round_bands": round_bands,
        "mix_d1": mix_d1,
        "mix_d7": mix_d7,
        "mde": mde,
        "subgroups": subgroups,
        "decision": decision,
    }
    _write_outputs(result, output_dir, mann_whitney_method)
    return result


def _jsonable(value):
    if is_dataclass(value):
        data = asdict(value)
        # The index is needed internally to remove exactly one observation,
        # but it is an input-row locator and is not part of public reporting.
        if isinstance(value, stats.MeanDifferenceSensitivity):
            # Both fields are internal row/person locators. Keep aggregate
            # sensitivity results public, but never publish the selected ID.
            data.pop("excluded_index", None)
            data.pop("excluded_player_id", None)
            data["selection_rule"] = SENSITIVITY_SELECTION_RULE
        return _jsonable(data)
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "item"):
        return _jsonable(value.item())
    raise TypeError(f"cannot serialize result value of type {type(value).__name__}")


def _fmt_rate(value: float | None) -> str:
    return "unavailable" if value is None else f"{100 * value:.2f}%"


def _fmt_pp(value: float | None) -> str:
    return "unavailable" if value is None else f"{100 * value:.3f} pp"


def _subgroup_report_line(name: str, subgroup: Mapping[str, object]) -> str:
    c = subgroup["groups"]["gate_30"]
    t = subgroup["groups"]["gate_40"]
    return (
        f"{name}: `gate_30` n={c['n']}, D1={_fmt_rate(c['retention_1_rate'])}, "
        f"D7={_fmt_rate(c['retention_7_rate'])}, mean/median rounds={c['mean_rounds']}/{c['median_rounds']}; "
        f"`gate_40` n={t['n']}, D1={_fmt_rate(t['retention_1_rate'])}, "
        f"D7={_fmt_rate(t['retention_7_rate'])}, mean/median rounds={t['mean_rounds']}/{t['median_rounds']}. "
        f"D1 difference={_fmt_pp(subgroup['d1']['difference'])} "
        f"(nominal 95% CI {_fmt_ci(subgroup['d1']['confidence_interval'])}); "
        f"D7 difference={_fmt_pp(subgroup['d7']['difference'])} "
        f"(nominal 95% CI {_fmt_ci(subgroup['d7']['confidence_interval'])})."
    )


def _fmt_ci(interval: Sequence[float] | None, *, percentage_points: bool = True) -> str:
    if interval is None:
        return "unavailable"
    scale, suffix = (100, " pp") if percentage_points else (1, "")
    return f"[{scale * interval[0]:.3f}, {scale * interval[1]:.3f}]{suffix}"


def _human_report(result: Mapping[str, object], method: str) -> str:
    c = result["group_summary"]["gate_30"]
    t = result["group_summary"]["gate_40"]
    d7, d1, ni = result["d7"], result["d1"], result["d1_noninferiority"]
    srm, rounds, bootstrap = result["srm"], result["game_rounds"], result["bootstrap"]
    sensitivity, mde, decision = result["sensitivity"], result["mde"], result["decision"]
    lines = [
        "# Cookie Cats, Audited — Analysis Report",
        "",
        "## 1. Executive summary",
        f"Decision classification: **{decision.classification.replace('_', ' ')}**. {decision.explanation}",
        "This report contains measured retention and game-round outcomes; it does not establish commercial value or revenue impact.",
        "",
        "## 2. Business question",
        "Should the progression gate move from level 30 to level 40, considering recorded player retention and gameplay engagement?",
        "",
        "## 3. Experiment groups and data limitations",
        "Control is `gate_30`; treatment is `gate_40`. Group membership comes from the recorded `version` field. Assignment mechanics are not independently documented. Game rounds are not levels and do not verify gate exposure.",
        "",
        "## 4. Data-quality validation status",
        f"Structural checks passed: **{result['structural_checks_passed']}**. Expected five-column schema; no missing required values; unique IDs; valid labels; nonnegative rounds; binary retention; and source-to-loaded row-count reconciliation. Group counts: `gate_30` n={c['player_n']}, `gate_40` n={t['player_n']}. Structural/data validation issues: {', '.join(result['unresolved_issues']) if result['unresolved_issues'] else 'none reported'}. The SRM assessment is reported separately below.",
        "",
        "## 5. Overall SRM assessment",
        f"Assumed 50:50 assignment: observed `gate_30`={srm.gate_30_count}, `gate_40`={srm.gate_40_count}; expected {srm.gate_30_expected:.1f} each. χ²={srm.statistic:.4f}, p={srm.p_value:.6g}; **{srm.classification}**. This 50:50 split is an analytical assumption.",
        "",
        "## 6. Primary D7 result",
        f"`gate_30`: {d7.control_retained}/{d7.control_n} ({_fmt_rate(d7.control_rate)}); `gate_40`: {d7.treatment_retained}/{d7.treatment_n} ({_fmt_rate(d7.treatment_rate)}). Treatment minus control: {100*d7.difference:.3f} pp; nominal 95% CI {_fmt_ci(d7.confidence_interval)}; z={d7.z_statistic:.4f}, two-sided p={d7.p_value:.6g}.",
        "",
        "## 7. D1 result and non-inferiority assessment",
        f"`gate_30`: {d1.control_retained}/{d1.control_n} ({_fmt_rate(d1.control_rate)}); `gate_40`: {d1.treatment_retained}/{d1.treatment_n} ({_fmt_rate(d1.treatment_rate)}). Difference: {100*d1.difference:.3f} pp; nominal 95% CI {_fmt_ci(d1.confidence_interval)}; two-sided p={d1.p_value:.6g}.",
        f"The D1 non-inferiority decision uses the lower endpoint of the two-sided 90% Newcombe-Wilson interval, not the 95% interval shown above: {100*ni.lower_bound:.3f} pp. The margin is {-100*ni.margin:.3f} pp; non-inferiority was **{'established' if ni.non_inferiority_established else 'not established'}**. {ni.interpretation}",
        "",
        "## 8. Game-round results",
        f"Mean rounds: `gate_30` {rounds.control_mean:.3f} (n={rounds.control_n}), `gate_40` {rounds.treatment_mean:.3f} (n={rounds.treatment_n}); difference {rounds.mean_difference:.3f}. Median rounds: {rounds.control_median:.3f} and {rounds.treatment_median:.3f}. The percentile bootstrap uses {bootstrap.replicates:,} independent within-group resamples, seed {bootstrap.seed}; 95% CI for the difference [{bootstrap.confidence_interval[0]:.3f}, {bootstrap.confidence_interval[1]:.3f}].",
        "",
        "## 9. Secondary inferential results and Holm correction",
        f"Mann–Whitney U (two-sided, {method}) statistic={result['mann_whitney'].statistic:.4f}, raw p={result['mann_whitney'].p_value:.6g}. This compares rank distributions, not medians. Holm adjustment covers exactly D1 retention and Mann–Whitney U: D1 adjusted p={result['holm']['d1_retention'].adjusted_p_value:.6g}; Mann–Whitney adjusted p={result['holm']['mann_whitney_u'].adjusted_p_value:.6g}.",
        "",
        "## 10. Round-band diagnostics",
        "These are post-assignment composition summaries, not formal assignment SRM. Round bands do not establish level reached or gate exposure.",
        _subgroup_report_line("Below 30 rounds negative-control-style diagnostic", result["subgroups"]["below_30"]),
        _subgroup_report_line("30+ rounds descriptive subgroup", result["subgroups"]["30_plus"]),
        "The round-count subgroups are post-assignment and are not causal estimates or verified exposed/unexposed populations.",
        "| Band | gate_30 n | gate_40 n | Total | gate_30 within band | gate_40 within band |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for band in result["round_bands"].bands:
        p30 = "unavailable" if band.gate_30_within_band_proportion is None else f"{100*band.gate_30_within_band_proportion:.2f}%"
        p40 = "unavailable" if band.gate_40_within_band_proportion is None else f"{100*band.gate_40_within_band_proportion:.2f}%"
        lines.append(f"| {band.band} | {band.gate_30_count} | {band.gate_40_count} | {band.total} | {p30} | {p40} |")
    lines.extend([
        "",
        "## 11. Mix-standardisation sensitivity",
        "The reference weights pool all players across the six round bands. These descriptive post-assignment estimates are not corrected causal effects.",
        f"D7 status: {result['mix_d7'].status}; standardized `gate_30`={_fmt_rate(result['mix_d7'].gate_30_standardized_rate)}, `gate_40`={_fmt_rate(result['mix_d7'].gate_40_standardized_rate)}, difference={_fmt_pp(result['mix_d7'].difference)}.",
        f"D1 status: {result['mix_d1'].status}; standardized `gate_30`={_fmt_rate(result['mix_d1'].gate_30_standardized_rate)}, `gate_40`={_fmt_rate(result['mix_d1'].gate_40_standardized_rate)}, difference={_fmt_pp(result['mix_d1'].difference)}.",
        "",
        "## 12. D7 MDE and power context",
        f"The positive-direction MDE is {mde.positive_direction_percentage_points:.3f} pp; the negative-direction MDE is {mde.negative_direction_percentage_points:.3f} pp. The plan's smallest absolute detectable difference is {mde.percentage_point_mde:.3f} pp. These use two-sided alpha={mde.alpha:.2f}, target power={mde.target_power:.0%}, actual n=({mde.control_n}, {mde.treatment_n}), and pooled D7 baseline {_fmt_rate(mde.baseline_rate)}. Method: {mde.method}. Assumptions: {' '.join(mde.assumptions)} This is a design-sensitivity calculation, not evidence that an effect exists.",
        "",
        "## 13. Extreme-observation sensitivity",
        f"Primary mean difference (all observations): {sensitivity.primary_difference:.3f} rounds. Maximum: {sensitivity.excluded_rounds:g}; tied candidates: {sensitivity.tied_candidate_count}. Sensitivity excludes exactly one observation from recorded group `{result['sensitivity_recorded_group']}`: difference={sensitivity.sensitivity_difference:.3f}; change={sensitivity.change_in_difference:.3f}. If the maximum is tied, the numerically smallest `userid` is selected under Amendment 1; the selected identifier is intentionally omitted from this public report. The selected observation remains in the primary estimate.",
        "",
        "## 14. Decision under the approved rules",
        f"**{decision.classification.replace('_', ' ')}.** {decision.explanation}",
        f"Matched rule(s): {', '.join(decision.matched_rules) if decision.matched_rules else 'none; combination is not resolved by one decision-table row'}.",
        "",
        "## 15. Limitations and interpretation cautions",
        "This secondary analysis follows preliminary reconnaissance disclosed in the approved plan. Random assignment was not independently verified, supplied retention event definitions cannot be independently checked, and no revenue, timestamps, platform, demographic, or session data are available. Round-based subgroups are post-assignment and may be selected; they are descriptive only. Statistical results do not establish causal effects or commercial value.",
        "",
        "### Reproducibility and AI assistance",
        f"Analysis methods are implemented in the project Python and SQL workflow. The Mann–Whitney calculation used the explicitly supplied `{method}` mode because the approved plan did not specify exact versus asymptotic computation. AI assistance drafted integration code and tests; a human should review the method selection and output before any product decision.",
    ])
    return "\n".join(lines) + "\n"


def _write_outputs(result: Mapping[str, object], output_dir: str | Path, method: str) -> None:
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    # The result deliberately contains aggregates, not the player detail input.
    (target / "analysis_results.json").write_text(
        json.dumps(_jsonable(result), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (target / "analysis_report.md").write_text(_human_report(result, method), encoding="utf-8")
    charts.render_analysis_charts(result, target / "figures")


def run_from_database(
    database_path: str | Path,
    output_dir: str | Path,
    *,
    mann_whitney_method: str,
    structural_checks_passed: bool,
    unresolved_issues: Iterable[str] = (),
) -> dict[str, object]:
    """Run using SQL export tables from an already-built DuckDB database."""
    import duckdb

    con = duckdb.connect(str(database_path), read_only=True)
    try:
        inputs = analysis_inputs_from_connection(
            con,
            structural_checks_passed=structural_checks_passed,
            unresolved_issues=unresolved_issues,
        )
        return run_analysis(inputs, mann_whitney_method=mann_whitney_method, output_dir=output_dir)
    finally:
        con.close()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=str(ROOT / "cookie_cats.duckdb"))
    parser.add_argument("--output-dir", default=str(ROOT / "reports" / "generated"))
    parser.add_argument("--mann-whitney-method", required=True, choices=("exact", "asymptotic"))
    parser.add_argument("--structural-checks-passed", action="store_true", required=True)
    parser.add_argument("--unresolved-issue", action="append", default=[])
    args = parser.parse_args(argv)
    run_from_database(
        args.database,
        args.output_dir,
        mann_whitney_method=args.mann_whitney_method,
        structural_checks_passed=args.structural_checks_passed,
        unresolved_issues=args.unresolved_issue,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
