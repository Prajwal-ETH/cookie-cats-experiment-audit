"""Synthetic-only tests for Stage 2C diagnostics and power functions."""

import importlib.util
import math
from pathlib import Path
import sys
import unittest
from statistics import NormalDist

from scipy.stats import chi2


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "py" / "10_stats.py"
SPEC = importlib.util.spec_from_file_location("cookie_cats_stage2c_stats", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"Could not load statistics module from {MODULE_PATH}")
stats = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = stats
SPEC.loader.exec_module(stats)


class OverallSRMTests(unittest.TestCase):
    def test_exact_allocation_has_no_alert(self):
        result = stats.calculate_overall_srm(500, 500)
        self.assertEqual(result.statistic, 0.0)
        self.assertEqual(result.p_value, 1.0)
        self.assertEqual(result.classification, "no alert")
        self.assertEqual((result.gate_30_expected, result.gate_40_expected), (500, 500))

    def test_chi_square_and_p_value_match_independent_scipy_reference(self):
        # Synthetic observed counts are 547 and 453 (N=1000, expected=500 each).
        # Compute Pearson's statistic directly, then use SciPy's chi-square tail
        # rather than the implementation's goodness-of-fit helper.
        expected = 500.0
        reference_statistic = (547 - expected) ** 2 / expected + (453 - expected) ** 2 / expected
        reference_p = float(chi2.sf(reference_statistic, df=1))
        result = stats.calculate_overall_srm(547, 453)
        self.assertEqual(result.gate_30_expected, expected)
        self.assertEqual(result.gate_40_expected, expected)
        self.assertAlmostEqual(result.statistic, reference_statistic, delta=1e-12)
        self.assertAlmostEqual(result.p_value, reference_p, delta=1e-12)
        self.assertEqual(result.classification, "qualified alert")

    def test_severe_alert_and_threshold_boundaries(self):
        severe = stats.calculate_overall_srm(560, 440)
        self.assertLess(severe.p_value, 0.001)
        self.assertEqual(severe.classification, "severe alert")
        self.assertEqual(stats.SRM_SEVERE_THRESHOLD, 0.001)
        self.assertEqual(stats.SRM_QUALIFIED_THRESHOLD, 0.01)

    def test_zero_and_invalid_counts_are_rejected(self):
        for args in ((0, 0), (-1, 2), (1.5, 2), (True, 2)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    stats.calculate_overall_srm(*args)


class RoundBandTests(unittest.TestCase):
    def test_all_band_boundaries_are_assigned_once(self):
        # Integer values exercise both sides of each cut: 0/1, 10/11,
        # 29/30, 39/40, and 99/100.
        values = [0, 1, 10, 11, 29, 30, 39, 40, 99, 100]
        result = stats.summarize_round_bands(values, values)
        self.assertEqual([row.band for row in result.bands], list(stats.ROUND_BANDS))
        self.assertEqual([row.gate_30_count for row in result.bands], [1, 2, 2, 2, 2, 1])
        self.assertEqual([row.gate_40_count for row in result.bands], [1, 2, 2, 2, 2, 1])
        self.assertEqual(sum(row.gate_30_count for row in result.bands), len(values))
        self.assertEqual(sum(row.gate_40_count for row in result.bands), len(values))
        for row in result.bands:
            self.assertAlmostEqual(row.gate_30_within_band_proportion, 0.5)
            self.assertAlmostEqual(row.gate_40_within_band_proportion, 0.5)
        self.assertIn("not formal SRM", result.interpretation)
        self.assertIn("not evidence", result.interpretation)

    def test_group_proportions_and_empty_bands_are_explicit(self):
        result = stats.summarize_round_bands([0, 1], [1, 0, 0])
        self.assertEqual(result.bands[0].gate_30_group_proportion, 0.5)
        self.assertAlmostEqual(result.bands[0].gate_40_group_proportion, 2 / 3)
        self.assertEqual(result.bands[2].total, 0)
        self.assertIsNone(result.bands[2].gate_30_within_band_proportion)
        self.assertIsNone(result.bands[2].gate_40_within_band_proportion)
        self.assertEqual(result.bands[2].gate_30_group_proportion, 0.0)


class MixStandardizationTests(unittest.TestCase):
    def test_pooled_weights_and_standardized_estimates_match_hand_calculation(self):
        result = stats.mix_standardize_retention(
            gate_30_rounds=[0, 0, 1, 11, 30, 40, 100],
            gate_30_retention=[0, 1, 0, 1, 1, 0, 1],
            gate_40_rounds=[0, 1, 11, 30, 40, 100, 100],
            gate_40_retention=[1, 1, 0, 0, 0, 0, 1],
        )
        expected_weights = [3 / 14, 2 / 14, 2 / 14, 2 / 14, 2 / 14, 3 / 14]
        self.assertEqual([row.pooled_weight for row in result.bands], expected_weights)
        # Gate 30 weighted numerator = 0.5*3 + 0*2 + 1*2 + 1*2 + 0*2 + 1*3 = 8.5.
        # Gate 40 weighted numerator = 1*3 + 1*2 + 0*2 + 0*2 + 0*2 + 0.5*3 = 6.5.
        self.assertAlmostEqual(result.gate_30_standardized_rate, 8.5 / 14)
        self.assertAlmostEqual(result.gate_40_standardized_rate, 6.5 / 14)
        self.assertAlmostEqual(result.difference, -2 / 14)
        self.assertEqual(result.status, "available")
        self.assertIn("descriptive sensitivity", result.interpretation.lower())

    def test_positive_weight_empty_group_band_makes_result_unavailable(self):
        result = stats.mix_standardize_retention(
            gate_30_rounds=[0],
            gate_30_retention=[1],
            gate_40_rounds=[0, 1],
            gate_40_retention=[1, 0],
        )
        self.assertIn(("gate_30", "1-10"), result.missing_combinations)
        self.assertGreater(result.bands[1].pooled_weight, 0)
        self.assertIsNone(result.gate_30_standardized_rate)
        self.assertIsNone(result.gate_40_standardized_rate)
        self.assertIsNone(result.difference)
        self.assertTrue(result.status.startswith("unavailable"))

    def test_invalid_or_unaligned_retention_is_not_dropped(self):
        with self.assertRaisesRegex(ValueError, "align one-to-one"):
            stats.mix_standardize_retention([0, 1], [1], [0, 1], [0, 1])
        with self.assertRaises(ValueError):
            stats.mix_standardize_retention([0, 1], [1, 2], [0, 1], [0, 1])


def _independent_mde_reference(control_n, treatment_n, baseline, alpha=0.05, target=0.80):
    """Return signed bisection references from two-proportion power equations."""
    normal = NormalDist()
    critical = normal.inv_cdf(1 - alpha / 2)

    def solve(sign):
        def power_at(magnitude):
            delta = sign * magnitude
            treatment_rate = baseline + delta
            pooled_under_null = (
                control_n * baseline + treatment_n * treatment_rate
            ) / (control_n + treatment_n)
            null_se = math.sqrt(
                pooled_under_null * (1 - pooled_under_null)
                * (1 / control_n + 1 / treatment_n)
            )
            alternative_se = math.sqrt(
                baseline * (1 - baseline) / control_n
                + treatment_rate * (1 - treatment_rate) / treatment_n
            )
            mean_z = delta / alternative_se
            cutoff = critical * null_se / alternative_se
            return normal.cdf(-cutoff - mean_z) + normal.cdf(mean_z - cutoff)

        upper_limit = 1.0 - baseline if sign > 0 else baseline
        lower, upper = 0.0, upper_limit
        for _ in range(100):
            middle = (lower + upper) / 2
            if power_at(middle) >= target:
                upper = middle
            else:
                lower = middle
        return sign * upper

    return solve(1), solve(-1)


class D7MDETests(unittest.TestCase):
    def test_unequal_sample_size_mde_matches_independent_normal_reference(self):
        result = stats.calculate_d7_mde(130, 170, baseline_rate=0.4)
        expected_positive, expected_negative = _independent_mde_reference(130, 170, 0.4)
        self.assertEqual((result.control_n, result.treatment_n), (130, 170))
        self.assertEqual(result.alpha, 0.05)
        self.assertEqual(result.target_power, 0.80)
        self.assertAlmostEqual(result.positive_direction_mde, expected_positive, delta=1e-9)
        self.assertAlmostEqual(result.negative_direction_mde, expected_negative, delta=1e-9)
        expected_absolute = min(abs(expected_positive), abs(expected_negative))
        self.assertAlmostEqual(result.absolute_mde, expected_absolute, delta=1e-9)
        self.assertAlmostEqual(result.percentage_point_mde, expected_absolute * 100, delta=1e-7)
        self.assertAlmostEqual(result.positive_direction_percentage_points, expected_positive * 100, delta=1e-7)
        self.assertAlmostEqual(result.negative_direction_percentage_points, expected_negative * 100, delta=1e-7)
        self.assertIn("pooled null variance", result.method)
        self.assertIn("both alternatives", " ".join(result.assumptions))
        self.assertIn("actual", " ".join(result.assumptions).lower())

    def test_baseline_can_be_calculated_from_supplied_pooled_counts(self):
        result = stats.calculate_d7_mde(
            100, 200, control_retained=40, treatment_retained=100
        )
        self.assertAlmostEqual(result.baseline_rate, 140 / 300)

    def test_invalid_sample_sizes_and_baselines_are_rejected(self):
        for args in ((0, 10), (-1, 10), (1.5, 10)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    stats.calculate_d7_mde(*args, baseline_rate=0.4)
        for baseline in (-0.1, 0, 1, 1.1, math.nan, math.inf, True):
            with self.subTest(baseline=baseline):
                with self.assertRaises(ValueError):
                    stats.calculate_d7_mde(100, 100, baseline_rate=baseline)


class SensitivityIntegrationTests(unittest.TestCase):
    def test_numeric_tie_break_and_primary_population_are_preserved(self):
        result = stats.extreme_observation_mean_sensitivity(
            [1, 10, 2],
            [3, 10, 4],
            control_player_ids=[1, 10, 3],
            treatment_player_ids=[4, 2, 5],
        )
        self.assertEqual(result.excluded_player_id, 2)
        self.assertEqual(result.excluded_group, "treatment")
        self.assertEqual(result.excluded_rounds, 10)
        self.assertEqual(result.tied_candidate_count, 2)
        self.assertAlmostEqual(result.primary_difference, 4 / 3)
        self.assertAlmostEqual(result.sensitivity_difference, -5 / 6)


if __name__ == "__main__":
    unittest.main()
