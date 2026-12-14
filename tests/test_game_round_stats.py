"""Synthetic-only unit tests for Stage 2B game-round methods."""

import importlib.util
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "py" / "10_stats.py"
SPEC = importlib.util.spec_from_file_location("cookie_cats_stage2b_stats", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"Could not load statistics module from {MODULE_PATH}")
stats = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = stats
SPEC.loader.exec_module(stats)


class GameRoundDescriptiveTests(unittest.TestCase):
    def test_counts_means_medians_and_differences(self):
        result = stats.summarize_game_rounds(
            control_rounds=[1, 2, 3],
            treatment_rounds=[2, 4, 6],
        )
        self.assertEqual(result.control_n, 3)
        self.assertEqual(result.treatment_n, 3)
        self.assertEqual(result.control_mean, 2.0)
        self.assertEqual(result.treatment_mean, 4.0)
        self.assertEqual(result.control_median, 2.0)
        self.assertEqual(result.treatment_median, 4.0)
        self.assertEqual(result.mean_difference, 2.0)
        self.assertEqual(result.median_difference, 2.0)

    def test_negative_difference_keeps_treatment_minus_control_order(self):
        result = stats.summarize_game_rounds([4, 5], [1, 2])
        self.assertEqual(result.mean_difference, -3.0)
        self.assertEqual(result.median_difference, -3.0)


class BootstrapTests(unittest.TestCase):
    def test_bootstrap_is_reproducible_and_uses_plan_constants(self):
        control = [1, 2, 3, 4]
        treatment = [2, 3, 4, 5]
        original_helper = stats._bootstrap_mean_difference_replicates
        with patch.object(
            stats,
            "_bootstrap_mean_difference_replicates",
            wraps=original_helper,
        ) as helper:
            first = stats.bootstrap_mean_round_difference(control, treatment)
            second = stats.bootstrap_mean_round_difference(control, treatment)

        self.assertEqual(first, second)
        self.assertEqual(first.seed, 20261211)
        self.assertEqual(first.replicates, 10_000)
        self.assertEqual(helper.call_count, 2)
        for call in helper.call_args_list:
            self.assertEqual(call.kwargs["replicates"], 10_000)
            self.assertEqual(call.kwargs["seed"], 20261211)

    def test_percentile_interval_contains_point_estimate_for_shifted_fixture(self):
        result = stats.bootstrap_mean_round_difference(
            control_rounds=[1, 2, 3, 4],
            treatment_rounds=[2, 3, 4, 5],
        )
        lower, upper = result.confidence_interval
        self.assertAlmostEqual(result.point_estimate, 1.0)
        self.assertLessEqual(lower, result.point_estimate)
        self.assertGreaterEqual(upper, result.point_estimate)
        self.assertFalse(hasattr(result, "p_value"))


class MannWhitneyTests(unittest.TestCase):
    def test_exact_u_and_two_sided_p_match_small_permutation_reference(self):
        # Synthetic control ranks are 1,2,3 and treatment ranks are 4,5,6.
        # Control U is 0. Of the 20 ways to assign 3 of 6 ranks to control,
        # exactly the two completely separated allocations are at least this
        # extreme, giving the independent exact two-sided reference p=2/20.
        result = stats.compare_game_round_distributions(
            [1, 2, 3], [4, 5, 6], method="exact"
        )
        self.assertEqual(result.statistic, 0.0)
        self.assertAlmostEqual(result.p_value, 0.1, delta=1e-12)
        self.assertEqual(result.method, "exact")

    def test_tie_corrected_asymptotic_result_matches_hand_calculation(self):
        # Synthetic tied samples: control=[1,1,2,3], treatment=[2,3,4,4].
        # Midranks give control rank sum 12 and U=12 - 4*5/2 = 2. Tie sizes
        # are four groups of 2. The independent asymptotic reference uses
        # Var(U)=n1*n2/12 * (N+1 - sum(t^3-t)/(N*(N-1))), continuity
        # correction 0.5, and the two-sided standard-normal tail via erfc.
        control = [1, 1, 2, 3]
        treatment = [2, 3, 4, 4]
        n1 = len(control)
        n2 = len(treatment)
        total_n = n1 + n2
        expected_u = 2.0
        tie_sizes = [2, 2, 2, 2]
        tie_term = sum(size**3 - size for size in tie_sizes)
        variance = (n1 * n2 / 12.0) * (
            total_n + 1 - tie_term / (total_n * (total_n - 1))
        )
        mean_u = n1 * n2 / 2.0
        z_value = (abs(expected_u - mean_u) - 0.5) / math.sqrt(variance)
        expected_p = math.erfc(z_value / math.sqrt(2.0))

        result = stats.compare_game_round_distributions(
            control, treatment, method="asymptotic"
        )
        self.assertAlmostEqual(result.statistic, expected_u, delta=1e-12)
        self.assertAlmostEqual(result.p_value, expected_p, delta=1e-12)

    def test_exact_method_rejects_ties_instead_of_switching(self):
        with self.assertRaisesRegex(ValueError, "not tie-corrected"):
            stats.compare_game_round_distributions([1, 1], [1, 2], method="exact")

    def test_all_tied_values_have_defined_degenerate_result(self):
        result = stats.compare_game_round_distributions(
            [3, 3], [3, 3, 3], method="asymptotic"
        )
        self.assertEqual(result.statistic, 3.0)
        self.assertEqual(result.p_value, 1.0)


class HolmAdjustmentTests(unittest.TestCase):
    def test_adjusted_values_match_two_test_holm_reference_and_preserve_names(self):
        # Independent step-down calculation: sorted p-values are 0.01, 0.04.
        # Adjusted values are max(0.02)=0.02 and max(0.02, 0.04)=0.04.
        raw = {"mann_whitney_u": 0.04, "d1_retention": 0.01}
        adjusted = stats.holm_adjust_secondary_p_values(raw)
        self.assertEqual(adjusted["d1_retention"].raw_p_value, 0.01)
        self.assertEqual(adjusted["d1_retention"].adjusted_p_value, 0.02)
        self.assertEqual(adjusted["mann_whitney_u"].raw_p_value, 0.04)
        self.assertEqual(adjusted["mann_whitney_u"].adjusted_p_value, 0.04)

        # Reversing insertion order must not change either named result.
        reversed_order = stats.holm_adjust_secondary_p_values(
            {"d1_retention": 0.01, "mann_whitney_u": 0.04}
        )
        self.assertEqual(adjusted, reversed_order)

    def test_holm_ties_and_boundary_p_values(self):
        tied = stats.holm_adjust_secondary_p_values(
            {"d1_retention": 0.02, "mann_whitney_u": 0.02}
        )
        self.assertEqual(tied["d1_retention"].adjusted_p_value, 0.04)
        self.assertEqual(tied["mann_whitney_u"].adjusted_p_value, 0.04)

        boundaries = stats.holm_adjust_secondary_p_values(
            {"d1_retention": 0.0, "mann_whitney_u": 1.0}
        )
        self.assertEqual(boundaries["d1_retention"].adjusted_p_value, 0.0)
        self.assertEqual(boundaries["mann_whitney_u"].adjusted_p_value, 1.0)

    def test_holm_rejects_missing_extra_and_invalid_p_values(self):
        with self.assertRaisesRegex(ValueError, "exactly"):
            stats.holm_adjust_secondary_p_values({"d1_retention": 0.1})
        with self.assertRaisesRegex(ValueError, "exactly"):
            stats.holm_adjust_secondary_p_values(
                {"d1_retention": 0.1, "mann_whitney_u": 0.2, "d7": 0.3}
            )
        for bad_value in (-0.01, 1.01, math.nan, math.inf):
            with self.subTest(bad_value=bad_value):
                with self.assertRaises(ValueError):
                    stats.holm_adjust_secondary_p_values(
                        {"d1_retention": bad_value, "mann_whitney_u": 0.2}
                    )


class ExtremeObservationSensitivityTests(unittest.TestCase):
    def test_unique_global_maximum_is_removed_once_and_primary_keeps_it(self):
        control = [1, 2, 3]
        treatment = [4, 5, 100]
        result = stats.extreme_observation_mean_sensitivity(
            control,
            treatment,
            control_player_ids=["c1", "c2", "c3"],
            treatment_player_ids=["t1", "t2", "t3"],
        )
        self.assertEqual(result.excluded_group, "treatment")
        self.assertEqual(result.excluded_index, 2)
        self.assertEqual(result.excluded_rounds, 100.0)
        self.assertEqual(result.excluded_player_id, "t3")
        self.assertEqual(result.tied_candidate_count, 1)
        self.assertAlmostEqual(result.primary_difference, 103.0 / 3.0)
        self.assertAlmostEqual(result.sensitivity_difference, 2.5)
        self.assertAlmostEqual(
            result.change_in_difference,
            result.sensitivity_difference - result.primary_difference,
        )
        self.assertEqual(control, [1, 2, 3])
        self.assertEqual(treatment, [4, 5, 100])

    def test_tied_maximum_uses_smallest_numeric_userid_across_groups(self):
        control = [1, 10, 2]
        treatment = [3, 10, 4]
        result = stats.extreme_observation_mean_sensitivity(
            control,
            treatment,
            control_player_ids=["1", "10", "3"],
            treatment_player_ids=["4", "2", "5"],
        )
        self.assertEqual(result.excluded_group, "treatment")
        self.assertEqual(result.excluded_index, 1)
        self.assertEqual(result.excluded_player_id, "2")
        self.assertEqual(result.excluded_rounds, 10.0)
        self.assertEqual(result.tied_candidate_count, 2)
        self.assertAlmostEqual(result.primary_difference, 4.0 / 3.0)
        self.assertAlmostEqual(result.sensitivity_difference, -5.0 / 6.0)
        self.assertAlmostEqual(
            result.change_in_difference,
            result.sensitivity_difference - result.primary_difference,
        )
        # Inputs remain intact, so the maximum is retained in the primary estimate.
        self.assertEqual(control, [1, 10, 2])
        self.assertEqual(treatment, [3, 10, 4])

    def test_numeric_userid_order_is_not_lexical(self):
        result = stats.extreme_observation_mean_sensitivity(
            [1, 10, 2],
            [3, 10, 4],
            control_player_ids=[10, 10, 20],
            treatment_player_ids=[30, 2, 40],
        )
        # Numeric 2 is smaller than 10 even though lexical ordering would differ.
        self.assertEqual(result.excluded_player_id, 2)
        self.assertEqual(result.excluded_group, "treatment")

    def test_duplicate_smallest_numeric_userid_among_tied_maxima_raises(self):
        with self.assertRaises(stats.ExtremeObservationTieError):
            stats.extreme_observation_mean_sensitivity(
                [1, 10, 2],
                [3, 10, 4],
                control_player_ids=[1, 2, 3],
                treatment_player_ids=[4, "2.0", 5],
            )

    def test_tied_selection_is_invariant_to_input_order(self):
        first = stats.extreme_observation_mean_sensitivity(
            [1, 10, 2],
            [3, 10, 4],
            control_player_ids=[1, 10, 3],
            treatment_player_ids=[4, 2, 5],
        )
        reordered = stats.extreme_observation_mean_sensitivity(
            [2, 10, 1],
            [4, 3, 10],
            control_player_ids=[3, 10, 1],
            treatment_player_ids=[5, 4, 2],
        )
        self.assertEqual(first.excluded_player_id, reordered.excluded_player_id)
        self.assertEqual(first.excluded_group, reordered.excluded_group)
        self.assertEqual(first.excluded_rounds, reordered.excluded_rounds)
        self.assertEqual(first.tied_candidate_count, reordered.tied_candidate_count)

    def test_nonnumeric_tied_candidate_id_raises_specific_error(self):
        with self.assertRaises(stats.NonNumericTieBreakUserIDError) as context:
            stats.extreme_observation_mean_sensitivity(
                [1, 10, 2],
                [3, 10, 4],
                control_player_ids=[1, "ten", 3],
                treatment_player_ids=[4, 2, 5],
            )
        self.assertIn("numeric userid tie-break", str(context.exception))
        self.assertEqual(context.exception.candidates, (("control", 1, "ten"),))

    def test_missing_tied_candidate_id_raises_specific_error(self):
        with self.assertRaises(stats.NonNumericTieBreakUserIDError):
            stats.extreme_observation_mean_sensitivity(
                [1, 10, 2],
                [3, 10, 4],
                control_player_ids=[1, None, 3],
                treatment_player_ids=[4, 2, 5],
            )


class InvalidGameRoundInputTests(unittest.TestCase):
    def test_missing_empty_negative_and_nonfinite_rounds_are_rejected(self):
        for invalid in (
            None, [], [1, None], [1, -1], [1, 1.5], [1, True],
            [1, math.nan], [1, math.inf],
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    stats.summarize_game_rounds(invalid, [1, 2])
                with self.assertRaises(ValueError):
                    stats.bootstrap_mean_round_difference([1, 2], invalid)
                with self.assertRaises(ValueError):
                    stats.compare_game_round_distributions(
                        [1, 2], invalid, method="asymptotic"
                    )

    def test_nonnegative_integer_rounds_are_valid(self):
        result = stats.summarize_game_rounds([0, 1, 2.0], [3, 4, 5])
        self.assertEqual(result.control_n, 3)
        self.assertEqual(result.control_mean, 1.0)

    def test_sensitivity_rejects_group_that_would_become_empty(self):
        with self.assertRaisesRegex(ValueError, "retain at least one"):
            stats.extreme_observation_mean_sensitivity(
                [1], [2, 3], control_player_ids=[1], treatment_player_ids=[2, 3]
            )

    def test_player_ids_must_align_with_rounds(self):
        with self.assertRaisesRegex(ValueError, "align one-to-one"):
            stats.extreme_observation_mean_sensitivity(
                [1, 2],
                [3, 4],
                control_player_ids=["only-one"],
                treatment_player_ids=["t1", "t2"],
            )


if __name__ == "__main__":
    unittest.main()
