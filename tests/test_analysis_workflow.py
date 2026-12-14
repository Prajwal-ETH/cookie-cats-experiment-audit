"""Synthetic integration tests for SQL-result validation and report workflow."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "py" / "30_analysis.py"
SPEC = importlib.util.spec_from_file_location("cookie_cats_analysis_workflow", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"Could not load workflow module from {MODULE_PATH}")
workflow = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = workflow
SPEC.loader.exec_module(workflow)


def synthetic_sql_results():
    """Return SQL-shaped aggregate and player rows; no project data is read."""
    details = []
    summaries = []
    for group, first_id, d7_retained in (("gate_30", 1000, 30), ("gate_40", 2000, 36)):
        group_rows = []
        band_starts = (0, 1, 11, 30, 40, 100)
        for band_index, start in enumerate(band_starts):
            for within_band in range(10):
                row_number = band_index * 10 + within_band
                group_rows.append(
                    {
                        "userid": first_id + row_number,
                        "version": group,
                        "sum_gamerounds": start + (within_band if band_index else 0),
                        "retention_1": int(within_band < 6),
                        "retention_7": int(within_band < (5 if group == "gate_30" else 6)),
                    }
                )
        details.extend(group_rows)
        summaries.append(
            {
                "version": group,
                "player_n": len(group_rows),
                "retention_1_retained": sum(row["retention_1"] for row in group_rows),
                "retention_7_retained": sum(row["retention_7"] for row in group_rows),
            }
        )
    return summaries, details


def result_for_decision(d7, d1, gate_30_n=1000, gate_40_n=1000):
    srm = workflow.stats.calculate_overall_srm(gate_30_n, gate_40_n)
    ni = workflow.stats.assess_d1_noninferiority(d1)
    return workflow.evaluate_decision(
        d7, ni, srm, structural_checks_passed=True
    )


class SqlResultValidationTests(unittest.TestCase):
    def test_valid_synthetic_sql_result_mappings_reconcile(self):
        summary, details = synthetic_sql_results()
        inputs = workflow.build_analysis_inputs(
            summary, details, structural_checks_passed=True
        )
        self.assertEqual(inputs.group_summary["gate_30"]["player_n"], 60)
        self.assertEqual(inputs.group_summary["gate_40"]["retention_7_retained"], 36)
        self.assertEqual(len(inputs.player_rows), 120)

    def test_required_sql_columns_are_enforced(self):
        summary, details = synthetic_sql_results()
        summary[0].pop("retention_1_retained")
        with self.assertRaisesRegex(ValueError, "missing columns"):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)

    def test_group_count_and_retained_count_reconciliation_are_enforced(self):
        summary, details = synthetic_sql_results()
        summary[0]["player_n"] += 1
        with self.assertRaisesRegex(ValueError, "group count does not reconcile"):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)
        summary, details = synthetic_sql_results()
        summary[0]["retention_7_retained"] += 1
        with self.assertRaisesRegex(ValueError, "D7 counts do not reconcile"):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)
        summary, details = synthetic_sql_results()
        summary[0]["player_n"] = "60"
        with self.assertRaisesRegex(ValueError, "nonnegative integer"):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)

    def test_invalid_group_labels_retention_and_rounds_fail_explicitly(self):
        summary, details = synthetic_sql_results()
        details[0]["version"] = "other"
        with self.assertRaisesRegex(ValueError, "invalid version"):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)
        summary, details = synthetic_sql_results()
        details[0]["retention_7"] = 2
        with self.assertRaises(ValueError):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)

    def test_in_memory_duckdb_export_tables_feed_python_connector(self):
        try:
            import duckdb
        except (ImportError, OSError) as exc:
            self.skipTest(f"DuckDB is unavailable in this environment: {exc}")
        _, details = synthetic_sql_results()
        con = duckdb.connect(":memory:")
        try:
            con.execute(
                "CREATE TABLE cookie_cats (userid BIGINT, version VARCHAR, "
                "sum_gamerounds BIGINT, retention_1 INTEGER, retention_7 INTEGER)"
            )
            con.executemany(
                "INSERT INTO cookie_cats VALUES (?, ?, ?, ?, ?)",
                [
                    (row["userid"], row["version"], row["sum_gamerounds"], row["retention_1"], row["retention_7"])
                    for row in details
                ],
            )
            export_sql = (ROOT / "sql" / "07_export_for_stats.sql").read_text(encoding="utf-8")
            con.execute(export_sql)
            inputs = workflow.analysis_inputs_from_connection(
                con, structural_checks_passed=True
            )
            self.assertEqual(inputs.group_summary["gate_30"]["player_n"], 60)
            self.assertEqual(len(inputs.player_rows), 120)
        finally:
            con.close()
        summary, details = synthetic_sql_results()
        details[0]["sum_gamerounds"] = -1
        with self.assertRaises(ValueError):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)
        summary, details = synthetic_sql_results()
        details[0]["sum_gamerounds"] = 1.5
        with self.assertRaisesRegex(ValueError, "nonnegative integer"):
            workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)


class DecisionRuleTests(unittest.TestCase):
    def test_ship_when_all_explicit_ship_conditions_are_met(self):
        d7 = workflow.stats.compare_retention_counts(50_000, 100_000, 51_000, 100_000)
        d1 = workflow.stats.compare_retention_counts(60_000, 100_000, 60_000, 100_000)
        result = result_for_decision(d7, d1, 100_000, 100_000)
        self.assertEqual(result.classification, "ship")

    def test_hold_for_inconclusive_d7_with_d1_noninferiority(self):
        d7 = workflow.stats.compare_retention_counts(50, 100, 52, 100)
        d1 = workflow.stats.compare_retention_counts(60_000, 100_000, 60_000, 100_000)
        result = result_for_decision(d7, d1)
        self.assertEqual(result.classification, "hold")

    def test_hold_when_d7_improves_but_d1_noninferiority_is_not_established(self):
        d7 = workflow.stats.compare_retention_counts(70, 100, 85, 100)
        d1 = workflow.stats.compare_retention_counts(2, 20, 2, 20)
        self.assertEqual(result_for_decision(d7, d1).classification, "hold")

    def test_qualified_srm_with_d7_improvement_and_d1_noninferiority_holds(self):
        d7 = workflow.stats.compare_retention_counts(250, 547, 330, 453)
        d1 = workflow.stats.compare_retention_counts(60_000, 100_000, 60_000, 100_000)
        result = result_for_decision(d7, d1, 547, 453)
        self.assertEqual(result.classification, "hold")
        self.assertEqual(
            result.matched_rules,
            ("qualified SRM with significant D7 improvement and D1 non-inferiority",),
        )

    def test_qualified_srm_with_significant_d7_deterioration_requires_investigation(self):
        # Synthetic groups preserve a qualified 547:453 allocation while
        # producing a clear, significant D7 deterioration.
        control_n, treatment_n = 547, 453
        d7 = workflow.stats.compare_retention_counts(328, control_n, 227, treatment_n)
        d1 = workflow.stats.compare_retention_counts(328, control_n, 272, treatment_n)
        srm = workflow.stats.calculate_overall_srm(control_n, treatment_n)
        self.assertEqual(srm.classification, "qualified alert")
        result = workflow.evaluate_decision(
            d7,
            workflow.stats.assess_d1_noninferiority(d1),
            srm,
            structural_checks_passed=True,
        )
        self.assertEqual(result.classification, "investigate")
        self.assertIn("qualified SRM remains unresolved", result.explanation)
        self.assertIn("must be investigated before relying on the comparison", result.explanation)
        self.assertEqual(
            result.matched_rules,
            ("unresolved SRM with significant D7 deterioration or other result",),
        )

    def test_no_ship_for_significant_d7_deterioration_or_d1_harm(self):
        d7_harm = workflow.stats.compare_retention_counts(600, 1000, 500, 1000)
        d1_ni = workflow.stats.compare_retention_counts(60_000, 100_000, 60_000, 100_000)
        self.assertEqual(result_for_decision(d7_harm, d1_ni).classification, "no_ship")

        d7_uncertain = workflow.stats.compare_retention_counts(500, 1000, 500, 1000)
        d1_harm = workflow.stats.compare_retention_counts(3000, 5000, 2000, 5000)
        self.assertEqual(result_for_decision(d7_uncertain, d1_harm, 5000, 5000).classification, "no_ship")

    def test_unresolved_issue_or_severe_srm_requires_investigation(self):
        d7 = workflow.stats.compare_retention_counts(500, 1000, 510, 1000)
        d1 = workflow.stats.compare_retention_counts(60_000, 100_000, 60_000, 100_000)
        ni = workflow.stats.assess_d1_noninferiority(d1)
        severe = workflow.stats.calculate_overall_srm(560, 440)
        self.assertEqual(
            workflow.evaluate_decision(d7, ni, severe, structural_checks_passed=True).classification,
            "investigate",
        )
        clean_srm = workflow.stats.calculate_overall_srm(1000, 1000)
        self.assertEqual(
            workflow.evaluate_decision(d7, ni, clean_srm, structural_checks_passed=False).classification,
            "investigate",
        )

    def test_overlapping_rows_are_flagged_ambiguous_without_invented_priority(self):
        d7_improve = workflow.stats.compare_retention_counts(400, 1000, 500, 1000)
        d1_harm = workflow.stats.compare_retention_counts(3000, 5000, 2000, 5000)
        result = result_for_decision(d7_improve, d1_harm, 1000, 1000)
        self.assertEqual(result.classification, "ambiguous")
        self.assertGreaterEqual(len(result.matched_rules), 2)

    def test_other_unresolved_qualified_srm_combinations_require_investigation(self):
        d7 = workflow.stats.compare_retention_counts(300, 547, 250, 453)
        d1 = workflow.stats.compare_retention_counts(2, 20, 2, 20)
        result = result_for_decision(d7, d1, 547, 453)
        self.assertEqual(result.classification, "investigate")
        self.assertIn("qualified SRM remains unresolved", result.explanation)


class CompleteWorkflowTests(unittest.TestCase):
    def test_synthetic_workflow_writes_aggregate_outputs_and_three_charts(self):
        summary, details = synthetic_sql_results()
        inputs = workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)
        with tempfile.TemporaryDirectory() as temp_dir:
            result = workflow.run_analysis(
                inputs, mann_whitney_method="asymptotic", output_dir=temp_dir
            )
            self.assertEqual((result["d7"].control_n, result["d7"].treatment_n), (60, 60))
            self.assertEqual(result["d7"].confidence_level, 0.95)
            self.assertEqual(set(result["holm"]), {"d1_retention", "mann_whitney_u"})
            self.assertEqual(len(result["round_bands"].bands), 6)
            self.assertEqual(result["mix_d7"].status, "available")
            self.assertEqual(result["mde"].target_power, 0.80)
            self.assertLess(result["mde"].negative_direction_mde, 0)
            self.assertGreater(result["mde"].positive_direction_mde, 0)
            self.assertAlmostEqual(
                result["mde"].absolute_mde,
                min(result["mde"].positive_direction_mde, abs(result["mde"].negative_direction_mde)),
            )
            self.assertEqual(result["sensitivity_recorded_group"], "gate_30")
            target = Path(temp_dir)
            self.assertTrue((target / "analysis_results.json").is_file())
            self.assertTrue((target / "analysis_report.md").is_file())
            chart_paths = sorted((target / "figures").glob("*.png"))
            self.assertEqual(len(chart_paths), 3)
            report = (target / "analysis_report.md").read_text(encoding="utf-8")
            self.assertIn("positive-direction MDE", report)
            self.assertIn("negative-direction MDE", report)
            for section in (
                "Executive summary", "Business question", "Data-quality validation status",
                "Overall SRM assessment", "Primary D7 result", "D1 result",
                "Game-round results", "Holm correction", "Round-band diagnostics",
                "Mix-standardisation", "MDE and power", "Extreme-observation sensitivity",
                "Decision under the approved rules", "Limitations",
            ):
                self.assertIn(section, report)
            machine = json.loads((target / "analysis_results.json").read_text(encoding="utf-8"))
            self.assertNotIn("player_rows", machine)
            self.assertNotIn("details", machine)
            self.assertNotIn("excluded_index", (target / "analysis_results.json").read_text(encoding="utf-8"))
            self.assertEqual(machine["sensitivity"]["tied_candidate_count"], 2)
            self.assertEqual(machine["sensitivity"]["excluded_player_id"], result["sensitivity"].excluded_player_id)
            self.assertEqual(machine["sensitivity"]["excluded_group"], result["sensitivity"].excluded_group)
            self.assertEqual(machine["sensitivity"]["excluded_rounds"], result["sensitivity"].excluded_rounds)
            self.assertGreater(machine["mde"]["positive_direction_mde"], 0)
            self.assertLess(machine["mde"]["negative_direction_mde"], 0)
            self.assertAlmostEqual(
                machine["mde"]["absolute_mde"],
                min(
                    machine["mde"]["positive_direction_mde"],
                    abs(machine["mde"]["negative_direction_mde"]),
                ),
            )
            self.assertEqual(result["holm"]["d1_retention"].test_name, "d1_retention")

    def test_invalid_mann_whitney_mode_is_not_silently_defaulted(self):
        summary, details = synthetic_sql_results()
        inputs = workflow.build_analysis_inputs(summary, details, structural_checks_passed=True)
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(ValueError, "explicitly"):
                workflow.run_analysis(inputs, mann_whitney_method="", output_dir=temp_dir)


if __name__ == "__main__":
    unittest.main()
