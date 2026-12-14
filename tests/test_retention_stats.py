"""Synthetic unit tests for Stage 2A retention methods; no project CSV is read."""

import importlib.util
import math
from pathlib import Path
import sys
import unittest

from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportions_ztest,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "py" / "10_stats.py"
SPEC = importlib.util.spec_from_file_location("cookie_cats_stage2a_stats", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"Could not load statistics module from {MODULE_PATH}")
stats = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = stats
SPEC.loader.exec_module(stats)


class RetentionComparisonTests(unittest.TestCase):
    def test_rates_denominators_and_treatment_minus_control_sign(self):
        result = stats.compare_retention(
            control_values=[1, 0, 1, 0],
            treatment_values=[1, 1, 1, 0],
        )
        self.assertEqual((result.control_n, result.control_retained), (4, 2))
        self.assertEqual((result.treatment_n, result.treatment_retained), (4, 3))
        self.assertAlmostEqual(result.control_rate, 0.5)
        self.assertAlmostEqual(result.treatment_rate, 0.75)
        self.assertAlmostEqual(result.difference, 0.25)

        reversed_result = stats.compare_retention(
            control_values=[1, 1, 1, 0],
            treatment_values=[1, 0, 1, 0],
        )
        self.assertAlmostEqual(reversed_result.difference, -0.25)

    def test_binary_text_values_are_explicitly_normalized(self):
        result = stats.compare_retention(
            control_values=["true", " 0 "],
            treatment_values=["1", "false"],
        )
        self.assertEqual(result.control_retained, 1)
        self.assertEqual(result.treatment_retained, 1)

    def test_newcombe_wilson_interval_is_ordered_and_contains_estimate(self):
        result = stats.compare_retention_counts(
            control_retained=4,
            control_n=10,
            treatment_retained=6,
            treatment_n=10,
        )
        lower, upper = result.confidence_interval
        self.assertLess(lower, result.difference)
        self.assertGreater(upper, result.difference)
        self.assertLess(lower, upper)

        interval_90 = stats.newcombe_wilson_interval(4, 10, 6, 10, 0.90)
        self.assertGreaterEqual(interval_90[0], lower)
        self.assertLessEqual(interval_90[1], upper)

    def test_z_statistic_and_two_sided_p_value_match_independent_reference(self):
        # Synthetic counts: control 4/10 and treatment 6/10. Statsmodels' z-test
        # independently applies the pooled-null two-proportion z statistic and
        # two-sided normal tail. Treatment is supplied first to reference pT-pC.
        result = stats.compare_retention_counts(4, 10, 6, 10)
        reference_z, reference_p = proportions_ztest(
            count=[6, 4], nobs=[10, 10], alternative="two-sided"
        )
        self.assertAlmostEqual(result.z_statistic, reference_z, delta=1e-12)
        self.assertAlmostEqual(result.p_value, reference_p, delta=1e-12)

    def test_95_percent_newcombe_interval_matches_independent_reference(self):
        # Synthetic counts: control 4/10 and treatment 6/10. Reference bounds
        # come from Statsmodels' separate confint_proportions_2indep Newcombe
        # implementation (method='newcomb', treatment minus control).
        result = stats.compare_retention_counts(4, 10, 6, 10)
        reference_interval = confint_proportions_2indep(
            count1=6,
            nobs1=10,
            count2=4,
            nobs2=10,
            compare="diff",
            method="newcomb",
            alpha=0.05,
        )
        for actual, expected in zip(result.confidence_interval, reference_interval):
            self.assertAlmostEqual(actual, expected, delta=1e-10)

    def test_two_sided_z_test_reports_valid_p_value_and_alpha(self):
        result = stats.compare_retention([0] * 100, [1] * 100)
        self.assertEqual(result.alpha, 0.05)
        self.assertGreaterEqual(result.p_value, 0.0)
        self.assertLessEqual(result.p_value, 1.0)
        self.assertTrue(result.significant)

    def test_degenerate_equal_groups_have_defined_two_sided_test(self):
        result = stats.compare_retention([0, 0], [0, 0])
        self.assertEqual(result.z_statistic, 0.0)
        self.assertEqual(result.p_value, 1.0)
        self.assertFalse(result.significant)


class D1NonInferiorityTests(unittest.TestCase):
    def test_90_percent_newcombe_interval_matches_independent_reference(self):
        # Synthetic counts: D1 control 4/10 and treatment 6/10. The approved
        # one-sided 95% lower bound is the lower endpoint of the two-sided 90%
        # Newcombe interval; Statsmodels supplies the independent reference.
        comparison = stats.compare_retention_counts(4, 10, 6, 10)
        assessment = stats.assess_d1_noninferiority(comparison)
        reference_interval_90 = confint_proportions_2indep(
            count1=6,
            nobs1=10,
            count2=4,
            nobs2=10,
            compare="diff",
            method="newcomb",
            alpha=0.10,
        )
        self.assertAlmostEqual(assessment.lower_bound, reference_interval_90[0], delta=1e-10)
        self.assertAlmostEqual(assessment.upper_bound_90, reference_interval_90[1], delta=1e-10)

    def test_strict_margin_boundary(self):
        self.assertFalse(stats.is_non_inferior(-0.01))
        self.assertFalse(stats.is_non_inferior(-0.010001))
        self.assertTrue(stats.is_non_inferior(-0.009999))

    def test_90_percent_newcombe_lower_bound_can_establish_noninferiority(self):
        # Synthetic equal-rate groups are large enough for the specified lower
        # bound to clear the fixed 1 percentage-point margin.
        comparison = stats.compare_retention_counts(10_000, 20_000, 10_000, 20_000)
        assessment = stats.assess_d1_noninferiority(comparison)
        self.assertGreater(assessment.lower_bound, -0.01)
        self.assertTrue(assessment.non_inferiority_established)
        self.assertFalse(assessment.deterioration_beyond_margin)

    def test_failure_to_establish_is_not_automatically_harm(self):
        comparison = stats.compare_retention_counts(2, 20, 2, 20)
        assessment = stats.assess_d1_noninferiority(comparison)
        self.assertFalse(assessment.non_inferiority_established)
        self.assertFalse(assessment.deterioration_beyond_margin)
        self.assertIn("not evidence of harm", assessment.interpretation)

    def test_harm_classification_requires_95_percent_interval_below_margin(self):
        comparison = stats.compare_retention_counts(1_000, 10_000, 200, 10_000)
        assessment = stats.assess_d1_noninferiority(comparison)
        self.assertFalse(assessment.non_inferiority_established)
        self.assertTrue(assessment.deterioration_beyond_margin)
        self.assertIn("indicates deterioration", assessment.interpretation)


class InvalidInputTests(unittest.TestCase):
    def test_missing_groups_and_zero_denominators_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "control group is missing"):
            stats.compare_retention(None, [0, 1])
        with self.assertRaisesRegex(ValueError, "zero observations"):
            stats.compare_retention([], [0, 1])
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            stats.compare_retention_counts(0, 0, 1, 2)

    def test_invalid_retention_values_are_not_dropped(self):
        for invalid in (2, -1, None, float("nan"), "", "  ", "yes"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    stats.compare_retention([1, invalid], [0, 1])

    def test_invalid_counts_and_confidence_levels_are_rejected(self):
        invalid_count_cases = (
            (3, 2, 1, 2),
            (-1, 2, 1, 2),
            (1.5, 2, 1, 2),
        )
        for args in invalid_count_cases:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    stats.compare_retention_counts(*args)
        with self.assertRaisesRegex(ValueError, "confidence_level"):
            stats.compare_retention([0, 1], [0, 1], confidence_level=1.0)

    def test_noninferiority_rejects_nonfinite_bounds(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            stats.is_non_inferior(math.nan)


if __name__ == "__main__":
    unittest.main()
