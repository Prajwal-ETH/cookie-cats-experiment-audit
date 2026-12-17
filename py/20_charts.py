"""Render exactly three approved analysis figures from aggregate results."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Mapping

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm


def _wilson_interval(retained: int, sample_size: int) -> tuple[float, float]:
    """Wilson 95% interval used to show uncertainty around plotted rates."""
    z = float(norm.ppf(0.975))
    rate = retained / sample_size
    z2 = z * z
    denominator = 1 + z2 / sample_size
    center = (rate + z2 / (2 * sample_size)) / denominator
    half = z / denominator * np.sqrt(
        rate * (1 - rate) / sample_size + z2 / (4 * sample_size**2)
    )
    return max(0.0, float(center - half)), min(1.0, float(center + half))


def _rate_ci_points(workflow: Mapping[str, object]) -> list[tuple[str, float, float, float, bool]]:
    points: list[tuple[str, float, float, float, bool]] = []
    for metric, label in (("d7", "D7 primary"), ("d1", "D1 secondary")):
        result = workflow[metric]
        points.append((label, result.difference, *result.confidence_interval, True))
    subgroups = workflow["subgroups"]
    for subgroup_name, label in (("below_30", "Below 30 rounds"), ("30_plus", "30+ rounds")):
        subgroup = subgroups[subgroup_name]
        for metric in ("d7", "d1"):
            item = subgroup[metric]
            if item["difference"] is not None and item["confidence_interval"] is not None:
                points.append(
                    (f"{label} {metric.upper()} (descriptive)", item["difference"], *item["confidence_interval"], True)
                )
    for metric, label in (("d7", "D7 pooled-mix descriptive"), ("d1", "D1 pooled-mix descriptive")):
        mix = workflow[f"mix_{metric}"]
        if mix.difference is not None:
            points.append((label, mix.difference, mix.difference, mix.difference, False))
    return points


def _d1_noninferiority_annotation(assessment) -> str:
    """Explain the distinct D1 interval and margin beside the plotted 95% CI."""
    outcome = (
        "D1 non-inferiority established."
        if assessment.non_inferiority_established
        else "D1 non-inferiority not established; failure is not proof of harm."
    )
    return (
        "D1 95% CI shown; non-inferiority uses a two-sided 90% CI.\n"
        f"90% lower bound: {100 * assessment.lower_bound:.3f} pp; "
        f"margin: {-100 * assessment.margin:.3f} pp.\n{outcome}"
    )


def _attribute_view(value):
    """Adapt aggregate JSON dictionaries to the attribute interface used by charts."""
    if isinstance(value, Mapping):
        return SimpleNamespace(**{key: _attribute_view(item) for key, item in value.items()})
    if isinstance(value, list):
        return [_attribute_view(item) for item in value]
    return value


def _render_round_band_composition(workflow, target: Path) -> Path:
    """Render within-band proportions from an aggregate workflow result."""
    bands = workflow.round_bands.bands
    labels = [row.band for row in bands]
    x = np.arange(len(labels))
    width = 0.38
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for offset, group, color in ((-width / 2, "gate_30", "#3973ac"), (width / 2, "gate_40", "#df8f2d")):
        values = [
            np.nan if getattr(row, f"{group}_within_band_proportion") is None
            else 100 * getattr(row, f"{group}_within_band_proportion")
            for row in bands
        ]
        bars = ax.bar(x + offset, values, width, label=group, color=color)
        for bar, row in zip(bars, bands):
            if row.total:
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"n={getattr(row, f'{group}_count')}", ha="center", va="bottom", fontsize=8)
    for i, row in enumerate(bands):
        if row.total == 0:
            ax.text(i, 3, "empty", ha="center", va="bottom", fontsize=8, color="#555555")
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 108)
    ax.set_ylabel("Share of players in each band (%)")
    ax.set_title("Recorded group composition by game-round band\nPost-assignment diagnostic; rounds do not verify gate exposure")
    ax.legend(title="Recorded assignment")
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    path = target / "round_band_composition.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def _render_d7_mde_and_game_rounds(workflow, target: Path) -> Path:
    """Render retention rates, D7 difference/MDE context, and mean rounds."""
    fig, (ax_rates, ax_effect, ax_rounds) = plt.subplots(1, 3, figsize=(16, 5.5))
    d1, d7 = workflow.d1, workflow.d7
    positions = np.arange(2)
    bar_width = 0.36
    for group_index, group in enumerate(("gate_30", "gate_40")):
        comparisons = (d1, d7)
        rates = [
            comparison.control_rate if group_index == 0 else comparison.treatment_rate
            for comparison in comparisons
        ]
        counts = [
            (comparison.control_retained, comparison.control_n)
            if group_index == 0 else (comparison.treatment_retained, comparison.treatment_n)
            for comparison in comparisons
        ]
        intervals = [_wilson_interval(retained, n) for retained, n in counts]
        lower_errors = [100 * (rate - interval[0]) for rate, interval in zip(rates, intervals)]
        upper_errors = [100 * (interval[1] - rate) for rate, interval in zip(rates, intervals)]
        ax_rates.bar(
            positions + (group_index - 0.5) * bar_width,
            [100 * rate for rate in rates],
            bar_width,
            label=group,
            color="#3973ac" if group_index == 0 else "#df8f2d",
            yerr=[lower_errors, upper_errors],
            capsize=3,
        )
    ax_rates.set_xticks(positions, ["D1", "D7"])
    ax_rates.set_ylabel("Retention (%)")
    ax_rates.set_title("Retention rates by group\nWilson 95% intervals")
    ax_rates.legend(title="Recorded assignment", fontsize=8)
    ax_rates.grid(axis="y", alpha=0.2)

    mde = workflow.mde
    lower, upper = d7.confidence_interval
    ax_effect.errorbar(
        100 * d7.difference,
        1,
        xerr=[[100 * (d7.difference - lower)], [100 * (upper - d7.difference)]],
        fmt="o",
        capsize=4,
        label="Observed D7 difference (95% CI)",
    )
    ax_effect.axvline(0, color="#333333", linewidth=1)
    positive_mde = 100 * mde.positive_direction_mde
    negative_mde = 100 * mde.negative_direction_mde
    ax_effect.axvline(positive_mde, color="#df8f2d", linestyle="--", label="Positive-direction 80% MDE")
    ax_effect.axvline(negative_mde, color="#6b8e23", linestyle=":", label="Negative-direction 80% MDE")
    ax_effect.set_yticks([1], ["gate_40 − gate_30"])
    ax_effect.set_ylim(0.35, 2.0)
    ax_effect.set_xlabel("Percentage points")
    ax_effect.set_title("D7 observed difference and MDE")
    ax_effect.legend(fontsize=8, loc="upper left")
    ax_effect.grid(axis="x", alpha=0.2)

    # Put value labels on opposite sides of the estimate row. The lower-right
    # note carries the observed interval and smallest absolute threshold.
    ax_effect.annotate(
        f"+{positive_mde:.3f} pp",
        xy=(positive_mde, 1),
        xytext=(0, 28),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=8,
        color="#9a5d12",
        bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "alpha": 0.9, "edgecolor": "none"},
    )
    ax_effect.annotate(
        f"{negative_mde:.3f} pp",
        xy=(negative_mde, 1),
        xytext=(0, -28),
        textcoords="offset points",
        ha="center",
        va="top",
        fontsize=8,
        color="#506b1c",
        bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "alpha": 0.9, "edgecolor": "none"},
    )
    ax_effect.text(
        0.98,
        0.03,
        f"Observed: {100 * d7.difference:.3f} pp\n95% CI [{100 * lower:.3f}, {100 * upper:.3f}] pp\nSmallest |MDE|: {100 * mde.absolute_mde:.3f} pp",
        transform=ax_effect.transAxes,
        ha="right",
        va="bottom",
        fontsize=8,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "alpha": 0.92, "edgecolor": "#bbbbbb"},
    )

    rounds = workflow.game_rounds
    ax_rounds.bar(["gate_30", "gate_40"], [rounds.control_mean, rounds.treatment_mean], color=["#3973ac", "#df8f2d"])
    ax_rounds.set_ylabel("Mean game rounds")
    ax_rounds.set_title("Mean rounds by recorded group")
    ax_rounds.text(0.02, 0.98, f"Difference: {rounds.mean_difference:.3g}\n95% bootstrap CI: [{workflow.bootstrap.confidence_interval[0]:.3g}, {workflow.bootstrap.confidence_interval[1]:.3g}]", transform=ax_rounds.transAxes, va="top", fontsize=8)
    ax_rounds.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    path = target / "mde_and_game_rounds.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def render_affected_charts_from_json(json_path: str | Path, output_dir: str | Path) -> tuple[Path, Path]:
    """Render only the round-band and D7/MDE charts from aggregate JSON."""
    workflow = _attribute_view(json.loads(Path(json_path).read_text(encoding="utf-8")))
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    return (
        _render_round_band_composition(workflow, target),
        _render_d7_mde_and_game_rounds(workflow, target),
    )


def render_analysis_charts(workflow: Mapping[str, object], output_dir: str | Path) -> tuple[Path, Path, Path]:
    """Write three PNGs and leave unavailable statistics absent from the plots."""
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)

    # Keep the original mapping for _rate_ci_points(), which uses subscription,
    # and adapt only the attribute-based render helpers.
    chart_view = _attribute_view(workflow)
    band_path = _render_round_band_composition(chart_view, target)

    # Figure 2: treatment-minus-control differences with intervals when computed.
    points = _rate_ci_points(workflow)
    fig, ax = plt.subplots(figsize=(10, max(5, 0.42 * len(points) + 1.6)))
    y = np.arange(len(points))
    for i, (label, estimate, lower, upper, has_interval) in enumerate(points):
        if has_interval:
            ax.errorbar(100 * estimate, i, xerr=[[100 * (estimate - lower)], [100 * (upper - estimate)]], fmt="o", capsize=3, color="#3973ac" if i < 2 else "#777777")
        else:
            ax.plot(100 * estimate, i, marker="D", linestyle="none", color="#6b8e23", label="Pooled-mix point; no interval computed" if not any(not p[4] for p in points[:i]) else None)
    ax.axvline(0, color="#333333", linewidth=1)
    # The D1 margin applies only to the primary D1 estimate. Mark a short
    # segment on that row rather than drawing a threshold across D7/subgroups.
    d1_row = next((i for i, point in enumerate(points) if point[0] == "D1 secondary"), None)
    if d1_row is not None:
        ax.plot([-1, -1], [d1_row - 0.25, d1_row + 0.25], color="#bd3d3a", linestyle="--", linewidth=2)
        ax.annotate("D1-only margin −1 pp", (-1, d1_row), xytext=(5, 8), textcoords="offset points", color="#9b302d", fontsize=8)
    ax.text(
        0.99,
        0.99,
        _d1_noninferiority_annotation(workflow["d1_noninferiority"]),
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=7,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "alpha": 0.94, "edgecolor": "#bbbbbb"},
    )
    ax.set_yticks(y, [row[0] for row in points])
    ax.invert_yaxis()
    ax.set_xlabel("Treatment minus control (percentage points)")
    ax.set_title("Retention differences; nominal 95% intervals where computed\nRound-count subsets and pooled-mix estimates are descriptive")
    ax.grid(axis="x", alpha=0.2)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    retention_path = target / "retention_differences.png"
    fig.savefig(retention_path, dpi=160)
    plt.close(fig)

    effect_path = _render_d7_mde_and_game_rounds(chart_view, target)
    return band_path, retention_path, effect_path
