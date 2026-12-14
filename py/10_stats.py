"""Approved statistical functions for the Cookie Cats experiment audit.

The calculations accept supplied counts or validated observations. They do
not query DuckDB or read the project dataset; orchestration lives in
``py/30_analysis.py``.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import isfinite, sqrt
from numbers import Integral, Real
from statistics import fmean, median
from typing import Iterable, Literal, Mapping

import numpy as np
from scipy.optimize import brentq
from scipy.stats import chisquare, norm
from scipy.stats import mannwhitneyu
from statsmodels.stats.proportion import power_proportions_2indep


TEST_ALPHA = 0.05
D1_NON_INFERIORITY_MARGIN = 0.01


@dataclass(frozen=True)
class RetentionComparison:
    """Two-sided comparison of treatment retention against control."""

    control_n: int
    control_retained: int
    control_rate: float
    treatment_n: int
    treatment_retained: int
    treatment_rate: float
    difference: float
    confidence_interval: tuple[float, float]
    confidence_level: float
    z_statistic: float
    p_value: float
    alpha: float
    significant: bool


@dataclass(frozen=True)
class D1NonInferiorityAssessment:
    """D1 non-inferiority and planned deterioration classification."""

    margin: float
    lower_bound: float
    upper_bound_90: float
    non_inferiority_established: bool
    deterioration_beyond_margin: bool
    interpretation: str


def _validate_confidence_level(confidence_level: float) -> float:
    if isinstance(confidence_level, bool) or not isinstance(confidence_level, Real):
        raise ValueError("confidence_level must be a finite number between 0 and 1")
    level = float(confidence_level)
    if not isfinite(level) or not 0.0 < level < 1.0:
        raise ValueError("confidence_level must be a finite number between 0 and 1")
    return level


def _validate_count(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ValueError(f"{name} must be a nonnegative integer")
    count = int(value)
    if count < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return count


def _wilson_score_interval(
    retained: int, sample_size: int, confidence_level: float
) -> tuple[float, float]:
    """Return a two-sided Wilson score interval for one binomial proportion."""
    z_critical = float(norm.ppf(0.5 + confidence_level / 2.0))
    rate = retained / sample_size
    z_squared = z_critical * z_critical
    denominator = 1.0 + z_squared / sample_size
    center = (rate + z_squared / (2.0 * sample_size)) / denominator
    half_width = (
        z_critical
        / denominator
        * sqrt(rate * (1.0 - rate) / sample_size
               + z_squared / (4.0 * sample_size * sample_size))
    )
    # The Wilson construction is bounded, with clipping protecting against
    # floating-point roundoff at the parameter-space boundaries.
    return max(0.0, center - half_width), min(1.0, center + half_width)


def newcombe_wilson_interval(
    control_retained: int,
    control_n: int,
    treatment_retained: int,
    treatment_n: int,
    confidence_level: float = 0.95,
) -> tuple[float, float]:
    """Newcombe score interval for the absolute difference treatment-control.

    This is Newcombe's method 10: combine the two independent Wilson score
    intervals on the difference scale, without a continuity correction.
    """
    level = _validate_confidence_level(confidence_level)
    c_n = _validate_count(control_n, "control_n")
    t_n = _validate_count(treatment_n, "treatment_n")
    c_x = _validate_count(control_retained, "control_retained")
    t_x = _validate_count(treatment_retained, "treatment_retained")
    if c_n == 0 or t_n == 0:
        raise ValueError("control_n and treatment_n must both be greater than zero")
    if c_x > c_n or t_x > t_n:
        raise ValueError("retained counts cannot exceed their group sample sizes")

    c_rate = c_x / c_n
    t_rate = t_x / t_n
    c_low, c_high = _wilson_score_interval(c_x, c_n, level)
    t_low, t_high = _wilson_score_interval(t_x, t_n, level)
    difference = t_rate - c_rate

    # For p_treatment - p_control, Newcombe combines the relevant one-sided
    # Wilson deviations in quadrature at each endpoint.
    lower = difference - sqrt(
        (t_rate - t_low) ** 2 + (c_high - c_rate) ** 2
    )
    upper = difference + sqrt(
        (t_high - t_rate) ** 2 + (c_rate - c_low) ** 2
    )
    return lower, upper


def _summarize_binary_values(values: Iterable[object] | None, group_name: str) -> tuple[int, int]:
    """Validate a complete binary group and return (sample size, retained)."""
    if values is None:
        raise ValueError(f"{group_name} group is missing")
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{group_name} values must be an iterable of binary values")
    try:
        observations = tuple(values)
    except TypeError as exc:
        raise ValueError(f"{group_name} values must be an iterable of binary values") from exc
    if not observations:
        raise ValueError(f"{group_name} group has zero observations (zero denominator)")

    retained = 0
    for index, value in enumerate(observations):
        if value is None:
            raise ValueError(f"{group_name}[{index}] is missing")
        if isinstance(value, bool):
            numeric_value = int(value)
        elif isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in ("0", "false"):
                numeric_value = 0
            elif normalized in ("1", "true"):
                numeric_value = 1
            elif not normalized:
                raise ValueError(f"{group_name}[{index}] is blank")
            else:
                raise ValueError(
                    f"{group_name}[{index}] must be a binary value, got {value!r}"
                )
        elif isinstance(value, Real):
            numeric_value = float(value)
            if not isfinite(numeric_value):
                raise ValueError(f"{group_name}[{index}] is missing or non-finite")
        else:
            raise ValueError(f"{group_name}[{index}] is not a numeric binary value")
        if numeric_value not in (0, 1):
            raise ValueError(f"{group_name}[{index}] must be 0 or 1, got {value!r}")
        retained += int(numeric_value)
    return len(observations), retained


def compare_retention_counts(
    control_retained: int,
    control_n: int,
    treatment_retained: int,
    treatment_n: int,
    confidence_level: float = 0.95,
) -> RetentionComparison:
    """Compare two supplied binomial groups using the planned two-sided z-test.

    The test uses the pooled proportion under the null hypothesis of equal
    population rates. Its p-value is two-sided and significance is assessed at
    the plan's alpha of 0.05. The reported difference is treatment minus control.
    """
    level = _validate_confidence_level(confidence_level)
    c_n = _validate_count(control_n, "control_n")
    t_n = _validate_count(treatment_n, "treatment_n")
    c_x = _validate_count(control_retained, "control_retained")
    t_x = _validate_count(treatment_retained, "treatment_retained")
    if c_n == 0 or t_n == 0:
        raise ValueError("control_n and treatment_n must both be greater than zero")
    if c_x > c_n or t_x > t_n:
        raise ValueError("retained counts cannot exceed their group sample sizes")

    c_rate = c_x / c_n
    t_rate = t_x / t_n
    difference = t_rate - c_rate
    pooled_rate = (c_x + t_x) / (c_n + t_n)
    pooled_se = sqrt(
        pooled_rate * (1.0 - pooled_rate) * (1.0 / c_n + 1.0 / t_n)
    )

    # If both groups have the same all-zero or all-one outcome, the pooled
    # standard error is zero and the observed difference is also zero. Define
    # that degenerate equal-rate test as z=0, p=1 rather than returning NaN.
    if pooled_se == 0.0:
        z_statistic = 0.0
        p_value = 1.0
    else:
        z_statistic = difference / pooled_se
        p_value = float(2.0 * norm.sf(abs(z_statistic)))

    interval = newcombe_wilson_interval(
        c_x, c_n, t_x, t_n, confidence_level=level
    )
    return RetentionComparison(
        control_n=c_n,
        control_retained=c_x,
        control_rate=c_rate,
        treatment_n=t_n,
        treatment_retained=t_x,
        treatment_rate=t_rate,
        difference=difference,
        confidence_interval=interval,
        confidence_level=level,
        z_statistic=z_statistic,
        p_value=p_value,
        alpha=TEST_ALPHA,
        significant=p_value < TEST_ALPHA,
    )


def compare_retention(
    control_values: Iterable[object] | None,
    treatment_values: Iterable[object] | None,
    confidence_level: float = 0.95,
) -> RetentionComparison:
    """Validate raw binary outcomes, then compare control and treatment groups.

    No invalid or missing observation is silently dropped. Use
    ``compare_retention_counts`` when SQL has already supplied validated counts.
    """
    control_n, control_retained = _summarize_binary_values(
        control_values, "control"
    )
    treatment_n, treatment_retained = _summarize_binary_values(
        treatment_values, "treatment"
    )
    return compare_retention_counts(
        control_retained,
        control_n,
        treatment_retained,
        treatment_n,
        confidence_level=confidence_level,
    )


def is_non_inferior(lower_bound: float, margin: float = D1_NON_INFERIORITY_MARGIN) -> bool:
    """Apply the plan's strict lower-bound rule: lower bound must exceed -margin."""
    if isinstance(lower_bound, bool) or not isinstance(lower_bound, Real):
        raise ValueError("lower_bound must be a finite number")
    if isinstance(margin, bool) or not isinstance(margin, Real):
        raise ValueError("margin must be a finite positive number")
    lower = float(lower_bound)
    margin_value = float(margin)
    if not isfinite(lower):
        raise ValueError("lower_bound must be a finite number")
    if not isfinite(margin_value) or margin_value <= 0.0:
        raise ValueError("margin must be a finite positive number")
    return lower > -margin_value


def assess_d1_noninferiority(
    d1_comparison: RetentionComparison,
) -> D1NonInferiorityAssessment:
    """Apply the approved D1 NI rule separately from the two-sided D1 test.

    The one-sided 95% lower bound is the lower endpoint of a two-sided 90%
    Newcombe-Wilson interval. A separate planned harm classification is true
    only when the entire ordinary two-sided 95% interval is below -1 pp.
    Failure to establish NI alone is not evidence of harm.
    """
    if not isinstance(d1_comparison, RetentionComparison):
        raise ValueError("d1_comparison must be a RetentionComparison result")
    lower_90, upper_90 = newcombe_wilson_interval(
        d1_comparison.control_retained,
        d1_comparison.control_n,
        d1_comparison.treatment_retained,
        d1_comparison.treatment_n,
        confidence_level=0.90,
    )
    margin = D1_NON_INFERIORITY_MARGIN
    established = is_non_inferior(lower_90, margin)
    harm = d1_comparison.confidence_interval[1] < -margin
    if established:
        interpretation = "D1 non-inferiority established at the 1 percentage-point margin."
    elif harm:
        interpretation = (
            "D1 non-inferiority not established; the two-sided 95% interval also "
            "indicates deterioration beyond the 1 percentage-point margin."
        )
    else:
        interpretation = (
            "D1 non-inferiority not established. This is insufficient evidence "
            "to rule out the margin-sized decline, not evidence of harm by itself."
        )
    return D1NonInferiorityAssessment(
        margin=margin,
        lower_bound=lower_90,
        upper_bound_90=upper_90,
        non_inferiority_established=established,
        deterioration_beyond_margin=harm,
        interpretation=interpretation,
    )


@dataclass(frozen=True)
class GameRoundDescriptives:
    """Group-wise descriptive game-round summaries and treatment-control gaps."""

    control_n: int
    control_mean: float
    control_median: float
    treatment_n: int
    treatment_mean: float
    treatment_median: float
    mean_difference: float
    median_difference: float


@dataclass(frozen=True)
class BootstrapMeanDifference:
    """Percentile bootstrap interval for treatment-minus-control mean rounds."""

    point_estimate: float
    confidence_interval: tuple[float, float]
    replicates: int
    seed: int


@dataclass(frozen=True)
class MannWhitneyResult:
    """Two-sided rank-distribution comparison, not a test of medians."""

    statistic: float
    p_value: float
    method: str


@dataclass(frozen=True)
class HolmAdjustedPValue:
    """Raw and Holm-adjusted p-value associated with one planned test name."""

    test_name: str
    raw_p_value: float
    adjusted_p_value: float


@dataclass(frozen=True)
class MeanDifferenceSensitivity:
    """Primary and single-maximum-removed mean-difference estimates."""

    primary_difference: float
    sensitivity_difference: float
    change_in_difference: float
    excluded_group: str
    excluded_index: int
    excluded_rounds: int
    excluded_player_id: object | None
    tied_candidate_count: int


class ExtremeObservationTieError(ValueError):
    """Raised when duplicate smallest numeric userids prevent a unique selection."""

    def __init__(self, candidates: tuple[tuple[str, int, object], ...]):
        self.candidates = candidates
        super().__init__(
            "The smallest numeric userid is shared by multiple tied-maximum "
            f"observations, so one record cannot be selected: {candidates!r}."
        )


class NonNumericTieBreakUserIDError(ValueError):
    """Raised when a tied maximum has a userid that cannot be compared numerically."""

    def __init__(self, candidates: tuple[tuple[str, int, object], ...]):
        self.candidates = candidates
        super().__init__(
            "Cannot apply the approved numeric userid tie-break because one or "
            f"more tied-maximum userids are missing or non-numeric: {candidates!r}."
        )


class DuplicateNumericTieBreakUserIDError(ValueError):
    """Raised when tied maximum observations share the smallest numeric userid."""

    def __init__(self, candidates: tuple[tuple[str, int, object], ...]):
        self.candidates = candidates
        super().__init__(
            "Cannot select exactly one tied-maximum observation because the "
            f"smallest numeric userid is duplicated: {candidates!r}."
        )


BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20261211
SECONDARY_TEST_NAMES = frozenset({"d1_retention", "mann_whitney_u"})
ROUND_BANDS = ("0", "1-10", "11-29", "30-39", "40-99", "100+")
SRM_QUALIFIED_THRESHOLD = 0.01
SRM_SEVERE_THRESHOLD = 0.001
D7_MDE_ALPHA = 0.05
D7_MDE_POWER = 0.80


@dataclass(frozen=True)
class OverallSRMResult:
    """Overall 50:50 chi-square goodness-of-fit result."""

    gate_30_count: int
    gate_40_count: int
    gate_30_expected: float
    gate_40_expected: float
    statistic: float
    p_value: float
    classification: str
    method: str


@dataclass(frozen=True)
class RoundBandSummary:
    """Counts and descriptive proportions for one post-assignment band."""

    band: str
    gate_30_count: int
    gate_40_count: int
    total: int
    gate_30_group_proportion: float
    gate_40_group_proportion: float
    gate_30_within_band_proportion: float | None
    gate_40_within_band_proportion: float | None


@dataclass(frozen=True)
class RoundBandDiagnostic:
    """Descriptive post-assignment round-band composition summary."""

    gate_30_n: int
    gate_40_n: int
    bands: tuple[RoundBandSummary, ...]
    interpretation: str


@dataclass(frozen=True)
class BandRetentionSummary:
    """Pooled weight, group counts, and retention rates for one band."""

    band: str
    pooled_weight: float
    gate_30_n: int
    gate_30_retained: int
    gate_30_rate: float | None
    gate_40_n: int
    gate_40_retained: int
    gate_40_rate: float | None


@dataclass(frozen=True)
class MixStandardizationResult:
    """Descriptive pooled-mix standardisation with explicit support status."""

    bands: tuple[BandRetentionSummary, ...]
    gate_30_standardized_rate: float | None
    gate_40_standardized_rate: float | None
    difference: float | None
    missing_combinations: tuple[tuple[str, str], ...]
    status: str
    interpretation: str


@dataclass(frozen=True)
class D7MDEEstimate:
    """Normal-approximation D7 MDE under the planned two-proportion test."""

    control_n: int
    treatment_n: int
    baseline_rate: float
    alpha: float
    target_power: float
    positive_direction_mde: float
    negative_direction_mde: float
    positive_direction_percentage_points: float
    negative_direction_percentage_points: float
    absolute_mde: float
    percentage_point_mde: float
    method: str
    assumptions: tuple[str, ...]


def _validated_rounds(
    values: Iterable[object] | None, group_name: str
) -> tuple[int, ...]:
    """Validate a complete game-round group without dropping observations."""
    if values is None:
        raise ValueError(f"{group_name} group is missing")
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{group_name} rounds must be an iterable of numeric values")
    try:
        observations = tuple(values)
    except TypeError as exc:
        raise ValueError(
            f"{group_name} rounds must be an iterable of numeric values"
        ) from exc
    if not observations:
        raise ValueError(f"{group_name} group is empty")

    clean: list[int] = []
    for index, value in enumerate(observations):
        if value is None or isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"{group_name}[{index}] must be a finite nonnegative integer")
        try:
            numeric_value = float(value)
        except (OverflowError, TypeError, ValueError) as exc:
            raise ValueError(
                f"{group_name}[{index}] must be a finite nonnegative integer"
            ) from exc
        if (
            not isfinite(numeric_value)
            or numeric_value < 0.0
            or not numeric_value.is_integer()
        ):
            raise ValueError(f"{group_name}[{index}] must be a finite nonnegative integer")
        clean.append(int(value) if isinstance(value, Integral) else int(numeric_value))
    return tuple(clean)


def _validated_player_ids(
    player_ids: Iterable[object] | None, expected_length: int, group_name: str
) -> tuple[object | None, ...]:
    if player_ids is None:
        return (None,) * expected_length
    if isinstance(player_ids, (str, bytes)):
        raise ValueError(f"{group_name} player IDs must be an iterable aligned with rounds")
    try:
        ids = tuple(player_ids)
    except TypeError as exc:
        raise ValueError(
            f"{group_name} player IDs must be an iterable aligned with rounds"
        ) from exc
    if len(ids) != expected_length:
        raise ValueError(f"{group_name} player IDs must align one-to-one with rounds")
    return ids


def _numeric_userid_key(value: object) -> Decimal:
    """Parse a userid solely for numeric ascending tie-break comparison."""
    if value is None or isinstance(value, bool):
        raise InvalidOperation
    try:
        numeric_id = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise InvalidOperation from exc
    if not numeric_id.is_finite():
        raise InvalidOperation
    return numeric_id


def summarize_game_rounds(
    control_rounds: Iterable[object] | None,
    treatment_rounds: Iterable[object] | None,
) -> GameRoundDescriptives:
    """Calculate group counts, means, medians, and treatment-minus-control gaps.

    These summaries describe rounds played. They do not indicate levels reached
    or verify actual exposure to either progression gate.
    """
    control = _validated_rounds(control_rounds, "control")
    treatment = _validated_rounds(treatment_rounds, "treatment")
    control_mean = fmean(control)
    treatment_mean = fmean(treatment)
    control_median = float(median(control))
    treatment_median = float(median(treatment))
    return GameRoundDescriptives(
        control_n=len(control),
        control_mean=control_mean,
        control_median=control_median,
        treatment_n=len(treatment),
        treatment_mean=treatment_mean,
        treatment_median=treatment_median,
        mean_difference=treatment_mean - control_mean,
        median_difference=treatment_median - control_median,
    )


def _bootstrap_mean_difference_replicates(
    control: tuple[int, ...],
    treatment: tuple[int, ...],
    *,
    replicates: int,
    seed: int,
) -> np.ndarray:
    """Generate independent within-group bootstrap mean differences."""
    rng = np.random.Generator(np.random.PCG64(seed))
    differences = np.empty(replicates, dtype=float)
    control_array = np.asarray(control, dtype=float)
    treatment_array = np.asarray(treatment, dtype=float)
    for replicate in range(replicates):
        control_sample = rng.choice(control_array, size=len(control), replace=True)
        treatment_sample = rng.choice(
            treatment_array, size=len(treatment), replace=True
        )
        differences[replicate] = float(
            np.mean(treatment_sample) - np.mean(control_sample)
        )
    return differences


def bootstrap_mean_round_difference(
    control_rounds: Iterable[object] | None,
    treatment_rounds: Iterable[object] | None,
) -> BootstrapMeanDifference:
    """Return the approved 10,000-replicate percentile bootstrap interval.

    Each group is sampled independently with replacement at its original size.
    The point estimate and every replicate use treatment-minus-control order.
    Percentiles use NumPy's default linear interpolation. No p-value is produced.
    """
    control = _validated_rounds(control_rounds, "control")
    treatment = _validated_rounds(treatment_rounds, "treatment")
    point_estimate = fmean(treatment) - fmean(control)
    bootstrap_differences = _bootstrap_mean_difference_replicates(
        control,
        treatment,
        replicates=BOOTSTRAP_REPLICATES,
        seed=BOOTSTRAP_SEED,
    )
    lower, upper = np.percentile(bootstrap_differences, [2.5, 97.5])
    return BootstrapMeanDifference(
        point_estimate=point_estimate,
        confidence_interval=(float(lower), float(upper)),
        replicates=BOOTSTRAP_REPLICATES,
        seed=BOOTSTRAP_SEED,
    )


def compare_game_round_distributions(
    control_rounds: Iterable[object] | None,
    treatment_rounds: Iterable[object] | None,
    *,
    method: Literal["exact", "asymptotic"],
) -> MannWhitneyResult:
    """Run a two-sided Mann–Whitney U distribution test using control first.

    The approved plan specifies a two-sided Mann–Whitney test but does not pick
    exact versus asymptotic p-value calculation. Callers must state the method
    explicitly. The asymptotic method applies tie correction. Exact calculation
    with ties is rejected instead of silently switching methods. U is returned
    for the first (control) sample; this is not a test of medians.
    """
    control = _validated_rounds(control_rounds, "control")
    treatment = _validated_rounds(treatment_rounds, "treatment")
    if method not in ("exact", "asymptotic"):
        raise ValueError("method must be explicitly 'exact' or 'asymptotic'")
    has_ties = len(set(control + treatment)) != len(control) + len(treatment)
    if method == "exact" and has_ties:
        raise ValueError(
            "exact Mann–Whitney p-values are not tie-corrected; choose "
            "method='asymptotic' explicitly for tied observations"
        )
    # If every pooled value is identical, the rank statistic has zero variance.
    # Its two-sided no-difference result is exactly p=1; no approximation method
    # is substituted for this degenerate, fully tied case.
    if len(set(control + treatment)) == 1:
        return MannWhitneyResult(
            statistic=len(control) * len(treatment) / 2.0,
            p_value=1.0,
            method=method,
        )
    result = mannwhitneyu(
        control,
        treatment,
        alternative="two-sided",
        method=method,
        use_continuity=(method == "asymptotic"),
    )
    return MannWhitneyResult(
        statistic=float(result.statistic),
        p_value=float(result.pvalue),
        method=method,
    )


def holm_adjust_secondary_p_values(
    p_values: Mapping[str, float],
) -> dict[str, HolmAdjustedPValue]:
    """Apply Holm adjustment to exactly D1 and Mann–Whitney secondary tests.

    The return mapping is keyed by the original test name, so sorting cannot
    detach an adjusted value from its raw p-value or test.
    """
    if not isinstance(p_values, Mapping):
        raise ValueError("p_values must map the two planned test names to p-values")
    if set(p_values) != SECONDARY_TEST_NAMES:
        raise ValueError(
            "p_values must contain exactly 'd1_retention' and 'mann_whitney_u'"
        )
    checked: dict[str, float] = {}
    for test_name, value in p_values.items():
        if isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"{test_name} p-value must be a finite number in [0, 1]")
        p_value = float(value)
        if not isfinite(p_value) or not 0.0 <= p_value <= 1.0:
            raise ValueError(f"{test_name} p-value must be a finite number in [0, 1]")
        checked[test_name] = p_value

    # Holm step-down: multiply sorted p-values by remaining family size,
    # take cumulative maxima, and cap at 1. Equal values remain equal.
    ordered = sorted(checked.items(), key=lambda item: item[1])
    adjusted: dict[str, float] = {}
    running_max = 0.0
    family_size = len(ordered)
    for rank, (test_name, p_value) in enumerate(ordered):
        candidate = min(1.0, (family_size - rank) * p_value)
        running_max = max(running_max, candidate)
        adjusted[test_name] = running_max
    return {
        test_name: HolmAdjustedPValue(
            test_name=test_name,
            raw_p_value=checked[test_name],
            adjusted_p_value=adjusted[test_name],
        )
        for test_name in p_values
    }


def extreme_observation_mean_sensitivity(
    control_rounds: Iterable[object] | None,
    treatment_rounds: Iterable[object] | None,
    *,
    control_player_ids: Iterable[object] | None,
    treatment_player_ids: Iterable[object] | None,
) -> MeanDifferenceSensitivity:
    """Compare the primary mean gap after excluding one global maximum.

    The primary estimate retains every observation. If the global maximum is
    tied, select the candidate with the smallest numeric userid. IDs are parsed
    numerically, never compared lexically or by row order. Tied IDs that cannot
    be compared numerically stop the sensitivity calculation.
    """
    control = _validated_rounds(control_rounds, "control")
    treatment = _validated_rounds(treatment_rounds, "treatment")
    if len(control) < 2 or len(treatment) < 2:
        raise ValueError(
            "each group must retain at least one observation after sensitivity removal"
        )
    if control_player_ids is None or treatment_player_ids is None:
        raise ValueError("control and treatment player IDs are required for sensitivity reporting")
    control_ids = _validated_player_ids(
        control_player_ids, len(control), "control"
    )
    treatment_ids = _validated_player_ids(
        treatment_player_ids, len(treatment), "treatment"
    )

    maximum = max(max(control), max(treatment))
    candidates = tuple(
        [("control", i, value, control_ids[i])
         for i, value in enumerate(control) if value == maximum]
        + [("treatment", i, value, treatment_ids[i])
           for i, value in enumerate(treatment) if value == maximum]
    )
    tied_candidate_count = len(candidates)
    if tied_candidate_count > 1:
        numeric_candidates: list[tuple[Decimal, tuple[str, int, int, object | None]]] = []
        invalid_candidates: list[tuple[str, int, object | None]] = []
        for candidate in candidates:
            group, index, _, player_id = candidate
            try:
                numeric_id = _numeric_userid_key(player_id)
            except InvalidOperation:
                invalid_candidates.append((group, index, player_id))
            else:
                numeric_candidates.append((numeric_id, candidate))
        if invalid_candidates:
            raise NonNumericTieBreakUserIDError(tuple(invalid_candidates))
        smallest_numeric_id = min(key for key, _ in numeric_candidates)
        selected_candidates = [
            candidate
            for key, candidate in numeric_candidates
            if key == smallest_numeric_id
        ]
        if len(selected_candidates) != 1:
            ambiguous = tuple(
                (group, index, player_id)
                for numeric_id, (group, index, _, player_id) in numeric_candidates
                if numeric_id == smallest_numeric_id
            )
            raise ExtremeObservationTieError(ambiguous)
        selected = selected_candidates[0]
    else:
        selected = candidates[0]

    excluded_group, excluded_index, excluded_rounds, excluded_player_id = selected
    if excluded_player_id is None:
        raise ValueError("the excluded observation must have a userid for reporting")
    primary_difference = fmean(treatment) - fmean(control)
    if excluded_group == "control":
        sensitivity_difference = fmean(treatment) - fmean(
            control[:excluded_index] + control[excluded_index + 1 :]
        )
    else:
        sensitivity_difference = fmean(
            treatment[:excluded_index] + treatment[excluded_index + 1 :]
        ) - fmean(control)
    return MeanDifferenceSensitivity(
        primary_difference=primary_difference,
        sensitivity_difference=sensitivity_difference,
        change_in_difference=sensitivity_difference - primary_difference,
        excluded_group=excluded_group,
        excluded_index=excluded_index,
        excluded_rounds=excluded_rounds,
        excluded_player_id=excluded_player_id,
        tied_candidate_count=tied_candidate_count,
    )


def calculate_overall_srm(gate_30_count: int, gate_40_count: int) -> OverallSRMResult:
    """Test overall counts against the plan's assumed 50:50 assignment ratio."""
    gate_30_n = _validate_count(gate_30_count, "gate_30_count")
    gate_40_n = _validate_count(gate_40_count, "gate_40_count")
    total = gate_30_n + gate_40_n
    if total == 0:
        raise ValueError("overall SRM requires a positive total count")
    expected = total / 2.0
    statistic, p_value = chisquare(
        f_obs=[gate_30_n, gate_40_n], f_exp=[expected, expected]
    )
    if p_value < SRM_SEVERE_THRESHOLD:
        classification = "severe alert"
    elif p_value < SRM_QUALIFIED_THRESHOLD:
        classification = "qualified alert"
    else:
        classification = "no alert"
    return OverallSRMResult(
        gate_30_count=gate_30_n,
        gate_40_count=gate_40_n,
        gate_30_expected=expected,
        gate_40_expected=expected,
        statistic=float(statistic),
        p_value=float(p_value),
        classification=classification,
        method="Pearson chi-square goodness-of-fit against assumed 50:50 allocation",
    )


def _round_band_index(value: int) -> int:
    """Map an already validated nonnegative round count to its fixed band."""
    if value == 0:
        return 0
    if value <= 10:
        return 1
    if value <= 29:
        return 2
    if value <= 39:
        return 3
    if value <= 99:
        return 4
    return 5


def _count_round_bands(rounds: tuple[int, ...]) -> list[int]:
    counts = [0] * len(ROUND_BANDS)
    for value in rounds:
        counts[_round_band_index(value)] += 1
    return counts


def summarize_round_bands(
    gate_30_rounds: Iterable[object] | None,
    gate_40_rounds: Iterable[object] | None,
) -> RoundBandDiagnostic:
    """Return six-band post-assignment counts and descriptive proportions.

    Group proportions use each recorded group's full denominator. Within-band
    proportions use that band's total. These are descriptive diagnostics only;
    round counts do not verify level reached or actual gate exposure.
    """
    gate_30 = _validated_rounds(gate_30_rounds, "gate_30")
    gate_40 = _validated_rounds(gate_40_rounds, "gate_40")
    counts_30 = _count_round_bands(gate_30)
    counts_40 = _count_round_bands(gate_40)
    summaries: list[RoundBandSummary] = []
    for index, band in enumerate(ROUND_BANDS):
        n_30 = counts_30[index]
        n_40 = counts_40[index]
        total = n_30 + n_40
        summaries.append(
            RoundBandSummary(
                band=band,
                gate_30_count=n_30,
                gate_40_count=n_40,
                total=total,
                gate_30_group_proportion=n_30 / len(gate_30),
                gate_40_group_proportion=n_40 / len(gate_40),
                gate_30_within_band_proportion=(n_30 / total if total else None),
                gate_40_within_band_proportion=(n_40 / total if total else None),
            )
        )
    return RoundBandDiagnostic(
        gate_30_n=len(gate_30),
        gate_40_n=len(gate_40),
        bands=tuple(summaries),
        interpretation=(
            "Descriptive post-assignment round-band diagnostic; not formal SRM "
            "and not evidence of level reached or gate exposure."
        ),
    )


def _validated_binary_sequence(
    values: Iterable[object] | None, group_name: str
) -> tuple[int, ...]:
    """Return complete normalized binary outcomes using Stage 2A validation."""
    if values is None or isinstance(values, (str, bytes)):
        raise ValueError(f"{group_name} retention values must be an iterable")
    try:
        observations = tuple(values)
    except TypeError as exc:
        raise ValueError(f"{group_name} retention values must be an iterable") from exc
    _summarize_binary_values(observations, group_name)
    normalized: list[int] = []
    for value in observations:
        if isinstance(value, bool):
            normalized.append(int(value))
        elif isinstance(value, str):
            normalized.append(int(value.strip().lower() in ("1", "true")))
        else:
            normalized.append(int(value))
    return tuple(normalized)


def mix_standardize_retention(
    gate_30_rounds: Iterable[object] | None,
    gate_30_retention: Iterable[object] | None,
    gate_40_rounds: Iterable[object] | None,
    gate_40_retention: Iterable[object] | None,
) -> MixStandardizationResult:
    """Standardize descriptive retention rates to the pooled six-band mix.

    Pooled band weights use all players. A group-band rate is required only
    when that pooled band has positive weight. Missing rates for positive-weight
    bands make both standardized estimates unavailable; weights are never
    renormalized, and missing rates are never imputed or extrapolated.
    """
    rounds_30 = _validated_rounds(gate_30_rounds, "gate_30")
    rounds_40 = _validated_rounds(gate_40_rounds, "gate_40")
    outcomes_30 = _validated_binary_sequence(gate_30_retention, "gate_30")
    outcomes_40 = _validated_binary_sequence(gate_40_retention, "gate_40")
    if len(rounds_30) != len(outcomes_30):
        raise ValueError("gate_30 rounds and retention values must align one-to-one")
    if len(rounds_40) != len(outcomes_40):
        raise ValueError("gate_40 rounds and retention values must align one-to-one")

    band_indexes_30 = [_round_band_index(value) for value in rounds_30]
    band_indexes_40 = [_round_band_index(value) for value in rounds_40]
    total_n = len(rounds_30) + len(rounds_40)
    summaries: list[BandRetentionSummary] = []
    missing: list[tuple[str, str]] = []
    for index, band in enumerate(ROUND_BANDS):
        rows_30 = [i for i, value in enumerate(band_indexes_30) if value == index]
        rows_40 = [i for i, value in enumerate(band_indexes_40) if value == index]
        n_30, n_40 = len(rows_30), len(rows_40)
        retained_30 = sum(outcomes_30[i] for i in rows_30)
        retained_40 = sum(outcomes_40[i] for i in rows_40)
        rate_30 = retained_30 / n_30 if n_30 else None
        rate_40 = retained_40 / n_40 if n_40 else None
        if n_30 == 0:
            missing.append(("gate_30", band))
        if n_40 == 0:
            missing.append(("gate_40", band))
        summaries.append(
            BandRetentionSummary(
                band=band,
                pooled_weight=(n_30 + n_40) / total_n,
                gate_30_n=n_30,
                gate_30_retained=retained_30,
                gate_30_rate=rate_30,
                gate_40_n=n_40,
                gate_40_retained=retained_40,
                gate_40_rate=rate_40,
            )
        )

    unavailable = any(
        summary.pooled_weight > 0
        and (summary.gate_30_rate is None or summary.gate_40_rate is None)
        for summary in summaries
    )
    if unavailable:
        estimate_30 = estimate_40 = difference = None
        status = "unavailable: required group-band retention rate is missing"
    else:
        estimate_30 = sum(
            row.pooled_weight * row.gate_30_rate
            for row in summaries
            if row.pooled_weight > 0 and row.gate_30_rate is not None
        )
        estimate_40 = sum(
            row.pooled_weight * row.gate_40_rate
            for row in summaries
            if row.pooled_weight > 0 and row.gate_40_rate is not None
        )
        difference = estimate_40 - estimate_30
        status = "available" if not missing else "available; empty zero-weight bands reported"
    return MixStandardizationResult(
        bands=tuple(summaries),
        gate_30_standardized_rate=estimate_30,
        gate_40_standardized_rate=estimate_40,
        difference=difference,
        missing_combinations=tuple(missing),
        status=status,
        interpretation=(
            "Descriptive sensitivity analysis using pooled all-player band weights; "
            "post-assignment bands do not provide a corrected causal effect."
        ),
    )


def calculate_d7_mde(
    control_n: int,
    treatment_n: int,
    *,
    baseline_rate: float | None = None,
    control_retained: int | None = None,
    treatment_retained: int | None = None,
) -> D7MDEEstimate:
    """Solve positive and negative D7 MDEs at 80% two-sided power.

    Statsmodels' two-independent-proportions power calculation uses the pooled
    null variance and the non-pooled alternative variance, matching the planned
    two-proportion z-test. In both directions, the pooled baseline is the
    reference control rate under the alternative. The reported absolute MDE is
    the smaller magnitude of the two directional thresholds, as prespecified.
    """
    c_n = _validate_count(control_n, "control_n")
    t_n = _validate_count(treatment_n, "treatment_n")
    if c_n == 0 or t_n == 0:
        raise ValueError("control_n and treatment_n must both be greater than zero")
    counts_supplied = control_retained is not None or treatment_retained is not None
    if baseline_rate is not None and counts_supplied:
        raise ValueError("supply baseline_rate or pooled retained counts, not both")
    if baseline_rate is None:
        if control_retained is None or treatment_retained is None:
            raise ValueError(
                "provide baseline_rate or both control_retained and treatment_retained"
            )
        c_retained = _validate_count(control_retained, "control_retained")
        t_retained = _validate_count(treatment_retained, "treatment_retained")
        if c_retained > c_n or t_retained > t_n:
            raise ValueError("retained counts cannot exceed their group sample sizes")
        baseline = (c_retained + t_retained) / (c_n + t_n)
    else:
        if isinstance(baseline_rate, bool) or not isinstance(baseline_rate, Real):
            raise ValueError("baseline_rate must be a finite proportion strictly between 0 and 1")
        baseline = float(baseline_rate)
    if not isfinite(baseline) or not 0.0 < baseline < 1.0:
        raise ValueError("baseline_rate must be a finite proportion strictly between 0 and 1")

    def power_at(difference: float) -> float:
        return float(
            power_proportions_2indep(
                diff=difference,
                prop2=baseline,
                nobs1=t_n,
                ratio=c_n / t_n,
                alpha=D7_MDE_ALPHA,
                alternative="two-sided",
                return_results=False,
            )
        )

    def solve_direction(sign: int) -> float:
        maximum_magnitude = 1.0 - baseline if sign > 0 else baseline
        boundary_difference = sign * maximum_magnitude
        direction = "positive" if sign > 0 else "negative"
        if power_at(boundary_difference) < D7_MDE_POWER:
            raise ValueError(
                f"80% power is unattainable for the {direction} treatment-minus-control "
                "direction within the feasible retention-rate range"
            )
        root_magnitude = brentq(
            lambda magnitude: power_at(sign * magnitude) - D7_MDE_POWER,
            0.0,
            maximum_magnitude,
            xtol=1e-12,
            rtol=1e-12,
        )
        return float(sign * root_magnitude)

    positive_mde = solve_direction(1)
    negative_mde = solve_direction(-1)
    absolute_mde = min(abs(positive_mde), abs(negative_mde))
    return D7MDEEstimate(
        control_n=c_n,
        treatment_n=t_n,
        baseline_rate=baseline,
        alpha=D7_MDE_ALPHA,
        target_power=D7_MDE_POWER,
        positive_direction_mde=positive_mde,
        negative_direction_mde=negative_mde,
        positive_direction_percentage_points=100.0 * positive_mde,
        negative_direction_percentage_points=100.0 * negative_mde,
        absolute_mde=absolute_mde,
        percentage_point_mde=100.0 * absolute_mde,
        method=(
            "Two-sided two-proportion normal-approximation power calculation; "
            "pooled null variance and non-pooled alternative variance"
        ),
        assumptions=(
            "The pooled D7 baseline is the reference control rate under both alternatives.",
            "The positive direction varies the treatment rate above baseline; the negative direction varies it below baseline.",
            "The reported absolute MDE is the smaller magnitude of the positive and negative directional thresholds.",
            "Actual control and treatment sample sizes are used.",
            "No continuity correction is applied.",
        ),
    )
