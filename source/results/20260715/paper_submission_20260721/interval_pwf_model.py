from __future__ import annotations

"""Interval-censored CRRA plus Prelec model for the pooled PWF sample.

The unit of observation is one 20-row MPL task.  A participant's latent log
certainty equivalent is Normal around the CRRA plus Prelec prediction.  The
observed switch interval contributes an interval probability; choices outside
the MPL range contribute the appropriate one-sided probability.

This analysis intentionally reconstructs the earlier collection wave with its
original task numbering.  In that wave, sheets 9--13 correspond to current
sheets 8--12.  Keeping that crosswalk here prevents the silent task-definition
error in the superseded pooled analysis.
"""

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import optimize, special, stats


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULTS = ROOT / "results"
if str(RESULTS) not in sys.path:
    sys.path.insert(0, str(RESULTS))

import analyze_pwf_ci_20260715 as prereg  # noqa: E402


EARLIER_DIR = RESULTS / "legacy_bruhin_complete_pwf_ci_20260720"
EARLIER_PWF = EARLIER_DIR / "legacy_bruhin_complete_pwf_results.csv"

CONDITIONS = ("normal", "time_pressure", "number_memory")
CONDITION_LABELS = ("No cognitive pressure", "Time pressure", "Memory pressure")
CONDITION_INDEX = {name: index for index, name in enumerate(CONDITIONS)}

TASK_SPECS = {
    "bruhin-sheet-1": (0.75, 2000.0, 0.0),
    "bruhin-sheet-2": (0.25, 4000.0, 0.0),
    "bruhin-sheet-3": (0.50, 3000.0, 0.0),
    "bruhin-sheet-4": (0.10, 10000.0, 0.0),
    "bruhin-sheet-5": (0.90, 1500.0, 0.0),
    "bruhin-sheet-6": (0.50, 5000.0, 1000.0),
    "bruhin-sheet-7": (0.20, 8000.0, 500.0),
    "bruhin-sheet-8": (0.33, 6000.0, 0.0),
    "bruhin-sheet-9": (0.67, 2500.0, 0.0),
    "bruhin-sheet-10": (0.40, 5000.0, 0.0),
    "bruhin-sheet-11": (0.60, 2500.0, 500.0),
    "bruhin-sheet-12": (0.15, 12000.0, 0.0),
}

EARLIER_TASK_CROSSWALK = {
    "bruhin-sheet-1": "bruhin-sheet-1",
    "bruhin-sheet-2": "bruhin-sheet-2",
    "bruhin-sheet-3": "bruhin-sheet-3",
    "bruhin-sheet-4": "bruhin-sheet-4",
    "bruhin-sheet-5": "bruhin-sheet-5",
    "bruhin-sheet-6": "bruhin-sheet-6",
    "bruhin-sheet-7": "bruhin-sheet-7",
    "bruhin-sheet-9": "bruhin-sheet-8",
    "bruhin-sheet-10": "bruhin-sheet-9",
    "bruhin-sheet-11": "bruhin-sheet-10",
    "bruhin-sheet-12": "bruhin-sheet-11",
    "bruhin-sheet-13": "bruhin-sheet-12",
}

# Natural-parameter bounds.  Optimization is on their logarithms.
LOWER_NATURAL = np.array([0.10] + [0.05] * 3 + [0.05] * 3 + [0.01] * 3)
UPPER_NATURAL = np.array([3.00] + [5.00] * 3 + [5.00] * 3 + [2.00] * 3)
BOUNDS = list(zip(np.log(LOWER_NATURAL), np.log(UPPER_NATURAL)))
PARAMETER_NAMES = (
    "rho",
    "gamma_no_cp",
    "gamma_time_pressure",
    "gamma_memory_pressure",
    "delta_no_cp",
    "delta_time_pressure",
    "delta_memory_pressure",
    "sigma_no_cp",
    "sigma_time_pressure",
    "sigma_memory_pressure",
)

# A below-range response at a zero-yen endpoint is incompatible with a strictly
# positive log CE.  Half a yen is the continuity threshold implied by outcomes
# recorded to the nearest whole yen.  This affects one of 996 pooled tasks.
ZERO_ENDPOINT_CONTINUITY_YEN = 0.5


@dataclass(frozen=True)
class ModelData:
    probability: np.ndarray
    high: np.ndarray
    low: np.ndarray
    condition: np.ndarray
    status: np.ndarray
    log_lower: np.ndarray
    log_upper: np.ndarray

    @property
    def n(self) -> int:
        return len(self.probability)


def _as_numeric(frame: pd.DataFrame, columns: Iterable[str]) -> None:
    for column in columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")


def load_task_data() -> pd.DataFrame:
    """Load the 75-person wave and correctly crosswalk the 8-person wave."""
    _sessions, current, _ci, _comp, _terminal = prereg.load_clean_data()
    earlier = pd.read_csv(EARLIER_PWF, dtype=str)

    current = current.copy().assign(collection_wave="current_75")
    current["source_task_id"] = current["task_id"]
    current["canonical_task_id"] = current["task_id"]

    earlier = earlier.copy().assign(collection_wave="additional_8")
    earlier["source_task_id"] = earlier["task_id"]
    earlier["canonical_task_id"] = earlier["task_id"].map(EARLIER_TASK_CROSSWALK)
    if earlier["canonical_task_id"].isna().any():
        missing = sorted(earlier.loc[earlier.canonical_task_id.isna(), "task_id"].unique())
        raise ValueError(f"Unmapped task IDs in the 8-person wave: {missing}")

    keep = [
        "student_id", "session_id", "collection_wave", "source_task_id",
        "canonical_task_id", "task_mode", "switch_status", "switch_lower",
        "switch_upper", "estimate", "timed_out",
    ]
    tasks = pd.concat([current[keep], earlier[keep]], ignore_index=True)
    tasks["student_id"] = tasks["student_id"].astype(str)
    tasks["analysis_id"] = tasks["collection_wave"] + ":" + tasks["student_id"]
    _as_numeric(tasks, ("switch_lower", "switch_upper", "estimate"))

    specs = pd.DataFrame(
        [
            {"canonical_task_id": task, "probability": p, "high": high, "low": low}
            for task, (p, high, low) in TASK_SPECS.items()
        ]
    )
    tasks = tasks.merge(specs, on="canonical_task_id", how="left", validate="many_to_one")
    tasks["condition_index"] = tasks["task_mode"].map(CONDITION_INDEX)

    expected = {
        "pooled_participants": (tasks.analysis_id.nunique(), 83),
        "current_participants": (tasks.loc[tasks.collection_wave.eq("current_75"), "analysis_id"].nunique(), 75),
        "additional_participants": (tasks.loc[tasks.collection_wave.eq("additional_8"), "analysis_id"].nunique(), 8),
        "pooled_tasks": (len(tasks), 996),
        "current_tasks": (int(tasks.collection_wave.eq("current_75").sum()), 900),
        "additional_tasks": (int(tasks.collection_wave.eq("additional_8").sum()), 96),
    }
    failures = {key: value for key, value in expected.items() if value[0] != value[1]}
    if failures:
        raise ValueError(f"Sample validation failed: {failures}")
    if tasks[["probability", "high", "low", "condition_index"]].isna().any().any():
        raise ValueError("Missing task specifications or condition codes.")
    if not tasks.groupby("analysis_id").size().eq(12).all():
        raise ValueError("Each participant must contribute exactly 12 PWF tasks.")
    if not set(tasks.switch_status.unique()).issubset({"bracketed", "above_range", "below_range"}):
        raise ValueError(f"Unexpected switch status: {sorted(tasks.switch_status.unique())}")

    bracketed = tasks.switch_status.eq("bracketed")
    above = tasks.switch_status.eq("above_range")
    below = tasks.switch_status.eq("below_range")
    if tasks.loc[bracketed, ["switch_lower", "switch_upper"]].isna().any().any():
        raise ValueError("Bracketed observations must have two finite endpoints.")
    if not (tasks.loc[bracketed, "switch_lower"] >= 0).all():
        raise ValueError("Bracketed lower endpoints cannot be negative.")
    if not (tasks.loc[bracketed, "switch_upper"] > tasks.loc[bracketed, "switch_lower"]).all():
        raise ValueError("Invalid bracketed switch intervals.")
    if tasks.loc[above, "switch_lower"].isna().any():
        raise ValueError("Above-range observations require a lower censoring point.")
    if tasks.loc[below, "switch_upper"].isna().any():
        raise ValueError("Below-range observations require an upper censoring point.")

    # Bounds must agree with the canonical lottery support after remapping.
    finite_lower = tasks.switch_lower.notna()
    finite_upper = tasks.switch_upper.notna()
    if not (tasks.loc[finite_lower, "switch_lower"] >= tasks.loc[finite_lower, "low"]).all():
        raise ValueError("A switch lower endpoint lies below its canonical lottery minimum.")
    if not (tasks.loc[finite_upper, "switch_upper"] <= tasks.loc[finite_upper, "high"]).all():
        raise ValueError("A switch upper endpoint lies above its canonical lottery maximum.")
    return tasks


def to_model_data(tasks: pd.DataFrame) -> ModelData:
    status_map = {"bracketed": 0, "above_range": 1, "below_range": 2}
    lower = tasks["switch_lower"].to_numpy(float)
    upper = tasks["switch_upper"].to_numpy(float)
    log_lower = np.full(len(tasks), -np.inf)
    log_upper = np.full(len(tasks), np.inf)
    # A bracket beginning at zero has no finite lower bound on log CE.
    lower_finite = np.isfinite(lower) & (lower > 0)
    upper_finite = np.isfinite(upper)
    log_lower[lower_finite] = np.log(np.maximum(lower[lower_finite], ZERO_ENDPOINT_CONTINUITY_YEN))
    log_upper[upper_finite] = np.log(np.maximum(upper[upper_finite], ZERO_ENDPOINT_CONTINUITY_YEN))
    return ModelData(
        probability=tasks["probability"].to_numpy(float),
        high=tasks["high"].to_numpy(float),
        low=tasks["low"].to_numpy(float),
        condition=tasks["condition_index"].to_numpy(int),
        status=tasks["switch_status"].map(status_map).to_numpy(int),
        log_lower=log_lower,
        log_upper=log_upper,
    )


def subset_model_data(data: ModelData, indices: np.ndarray) -> ModelData:
    return ModelData(**{name: getattr(data, name)[indices] for name in data.__dataclass_fields__})


def log_subtract_exp(log_x: np.ndarray, log_y: np.ndarray) -> np.ndarray:
    """Compute log(exp(log_x) - exp(log_y)) for log_x >= log_y."""
    gap = np.minimum(log_y - log_x, -np.finfo(float).eps)
    return log_x + np.log1p(-np.exp(gap))


def log_interval_probability(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Stable log probability that a < Z <= b for standard Normal Z."""
    result = np.empty_like(a)
    left = b <= 0
    right = a >= 0
    middle = ~(left | right)
    if np.any(left):
        result[left] = log_subtract_exp(special.log_ndtr(b[left]), special.log_ndtr(a[left]))
    if np.any(right):
        result[right] = log_subtract_exp(special.log_ndtr(-a[right]), special.log_ndtr(-b[right]))
    if np.any(middle):
        difference = special.ndtr(b[middle]) - special.ndtr(a[middle])
        result[middle] = np.log(np.maximum(difference, np.finfo(float).tiny))
    return result


def unpack(log_parameters: np.ndarray) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    natural = np.exp(log_parameters)
    return natural[0], natural[1:4], natural[4:7], natural[7:10]


def predicted_log_ce(log_parameters: np.ndarray, data: ModelData) -> np.ndarray:
    rho, gamma, delta, _sigma = unpack(log_parameters)
    condition = data.condition
    minus_log_p = -np.log(data.probability)
    weights = np.exp(-delta[condition] * np.power(minus_log_p, gamma[condition]))
    high_utility = np.power(data.high, rho)
    low_utility = np.where(data.low > 0, np.power(data.low, rho), 0.0)
    expected_utility = weights * high_utility + (1.0 - weights) * low_utility
    return np.log(expected_utility) / rho


def negative_log_likelihood(log_parameters: np.ndarray, data: ModelData) -> float:
    mean = predicted_log_ce(log_parameters, data)
    _rho, _gamma, _delta, sigma = unpack(log_parameters)
    scale = sigma[data.condition]
    contributions = np.empty(data.n)

    bracketed = data.status == 0
    above = data.status == 1
    below = data.status == 2
    if np.any(bracketed):
        a = (data.log_lower[bracketed] - mean[bracketed]) / scale[bracketed]
        b = (data.log_upper[bracketed] - mean[bracketed]) / scale[bracketed]
        contributions[bracketed] = log_interval_probability(a, b)
    if np.any(above):
        z = (data.log_lower[above] - mean[above]) / scale[above]
        contributions[above] = special.log_ndtr(-z)
    if np.any(below):
        z = (data.log_upper[below] - mean[below]) / scale[below]
        contributions[below] = special.log_ndtr(z)
    if not np.isfinite(contributions).all():
        return 1e100
    return -float(contributions.sum())


def deterministic_starts(seed: int, count: int = 10) -> list[np.ndarray]:
    natural_starts = [
        [0.80, 0.70, 0.50, 0.60, 1.10, 1.00, 1.05, 0.35, 0.40, 0.45],
        [1.00, 0.65, 0.47, 0.55, 1.22, 1.14, 1.20, 0.25, 0.30, 0.35],
        [0.60, 1.00, 0.80, 0.90, 1.00, 1.00, 1.00, 0.50, 0.50, 0.50],
        [1.20, 0.50, 0.50, 0.50, 1.40, 1.20, 1.20, 0.18, 0.22, 0.25],
    ]
    starts = [np.log(np.asarray(values, dtype=float)) for values in natural_starts]
    rng = np.random.default_rng(seed)
    while len(starts) < count:
        random_start = rng.uniform(np.log(LOWER_NATURAL), np.log(UPPER_NATURAL))
        # Avoid starting the noise scales near their least useful extremes.
        random_start[7:10] = rng.uniform(np.log(0.10), np.log(0.80), size=3)
        starts.append(random_start)
    return starts


def minimize_from_start(data: ModelData, start: np.ndarray) -> optimize.OptimizeResult:
    return optimize.minimize(
        negative_log_likelihood,
        np.clip(start, np.log(LOWER_NATURAL), np.log(UPPER_NATURAL)),
        args=(data,),
        method="L-BFGS-B",
        bounds=BOUNDS,
        options={"maxiter": 500, "ftol": 1e-11, "gtol": 1e-6, "maxls": 40},
    )


def fit_multistart(data: ModelData, seed: int, count: int = 10) -> optimize.OptimizeResult:
    fits = [minimize_from_start(data, start) for start in deterministic_starts(seed, count)]
    finite = [fit for fit in fits if np.isfinite(fit.fun)]
    if not finite:
        raise RuntimeError("Every optimization start returned a non-finite objective.")
    return min(finite, key=lambda fit: fit.fun)


def fit_bootstrap(data: ModelData, point_log_parameters: np.ndarray, rng: np.random.Generator) -> optimize.OptimizeResult:
    fit = minimize_from_start(data, point_log_parameters)
    if fit.success and np.isfinite(fit.fun):
        return fit
    jitter = point_log_parameters + rng.normal(0.0, 0.08, len(point_log_parameters))
    alternative = minimize_from_start(data, jitter)
    return min((fit, alternative), key=lambda candidate: candidate.fun if np.isfinite(candidate.fun) else np.inf)


def parameter_record(fit: optimize.OptimizeResult) -> dict[str, float]:
    natural = np.exp(fit.x)
    record = dict(zip(PARAMETER_NAMES, natural))
    record["gamma_time_pressure_minus_no_cp"] = natural[2] - natural[1]
    record["delta_time_pressure_minus_no_cp"] = natural[5] - natural[4]
    record["gamma_memory_pressure_minus_no_cp"] = natural[3] - natural[1]
    record["delta_memory_pressure_minus_no_cp"] = natural[6] - natural[4]
    return record


def point_fit_table(
    fits: dict[str, optimize.OptimizeResult],
    sizes: dict[str, tuple[int, int]],
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for sample, fit in fits.items():
        values = parameter_record(fit)
        natural = np.exp(fit.x)
        at_bound = np.isclose(natural, LOWER_NATURAL, rtol=0, atol=1e-5) | np.isclose(
            natural, UPPER_NATURAL, rtol=0, atol=1e-5
        )
        row: dict[str, object] = {
            "sample": sample,
            "participants": sizes[sample][0],
            "tasks": sizes[sample][1],
            "negative_log_likelihood": float(fit.fun),
            "aic": float(2 * len(fit.x) + 2 * fit.fun),
            "optimizer_success": bool(fit.success),
            "optimizer_message": str(fit.message),
            "parameters_at_bounds": int(at_bound.sum()),
        }
        row.update(values)
        rows.append(row)
    return pd.DataFrame(rows)


def participant_indices(tasks: pd.DataFrame) -> dict[str, np.ndarray]:
    return {
        person: group.index.to_numpy(int)
        for person, group in tasks.reset_index(drop=True).groupby("analysis_id", sort=False)
    }


def sampled_indices(
    people: np.ndarray,
    groups: dict[str, np.ndarray],
    rng: np.random.Generator,
) -> np.ndarray:
    selected = rng.choice(people, size=len(people), replace=True)
    return np.concatenate([groups[person] for person in selected])


def run_bootstrap(
    tasks: pd.DataFrame,
    full_data: ModelData,
    point_fits: dict[str, optimize.OptimizeResult],
    repetitions: int,
    seed: int,
) -> pd.DataFrame:
    groups = participant_indices(tasks)
    current_people = tasks.loc[tasks.collection_wave.eq("current_75"), "analysis_id"].drop_duplicates().to_numpy()
    additional_people = tasks.loc[tasks.collection_wave.eq("additional_8"), "analysis_id"].drop_duplicates().to_numpy()
    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = []
    for replicate in range(1, repetitions + 1):
        current_idx = sampled_indices(current_people, groups, rng)
        additional_idx = sampled_indices(additional_people, groups, rng)
        pooled_idx = np.concatenate([current_idx, additional_idx])
        indices = {
            "pooled_83": pooled_idx,
            "current_75": current_idx,
            "additional_8": additional_idx,
        }
        result: dict[str, object] = {"replicate": replicate}
        for sample, sample_idx in indices.items():
            boot_data = subset_model_data(full_data, sample_idx)
            fit = fit_bootstrap(boot_data, point_fits[sample].x, rng)
            values = parameter_record(fit)
            result[f"{sample}_optimizer_success"] = bool(fit.success)
            result[f"{sample}_negative_log_likelihood"] = float(fit.fun)
            for parameter, value in values.items():
                result[f"{sample}_{parameter}"] = value
        result["interaction_additional_minus_current"] = (
            result["additional_8_gamma_time_pressure_minus_no_cp"]
            - result["current_75_gamma_time_pressure_minus_no_cp"]
        )
        rows.append(result)
        if replicate % 50 == 0 or replicate == repetitions:
            print(f"bootstrap {replicate}/{repetitions}", flush=True)
    return pd.DataFrame(rows)


def centered_bootstrap_p(draws: np.ndarray, estimate: float, alternative: str) -> float:
    finite = draws[np.isfinite(draws)]
    centered = finite - finite.mean()
    if alternative == "less":
        extreme = np.sum(centered <= estimate)
    elif alternative == "greater":
        extreme = np.sum(centered >= estimate)
    elif alternative == "two-sided":
        lower = (1 + np.sum(centered <= estimate)) / (len(centered) + 1)
        upper = (1 + np.sum(centered >= estimate)) / (len(centered) + 1)
        return float(min(1.0, 2.0 * min(lower, upper)))
    else:
        raise ValueError(alternative)
    return float((1 + extreme) / (len(centered) + 1))


def inference_table(points: pd.DataFrame, draws: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    contrast = "gamma_time_pressure_minus_no_cp"
    for sample in ("pooled_83", "current_75", "additional_8"):
        estimate = float(points.loc[points["sample"].eq(sample), contrast].iloc[0])
        values = draws[f"{sample}_{contrast}"].to_numpy(float)
        finite = values[np.isfinite(values)]
        se = float(finite.std(ddof=1))
        z = estimate / se
        rows.append(
            {
                "estimand": "gamma under time pressure minus gamma without cognitive pressure",
                "sample": sample,
                "participants": int(points.loc[points["sample"].eq(sample), "participants"].iloc[0]),
                "tasks": int(points.loc[points["sample"].eq(sample), "tasks"].iloc[0]),
                "estimate": estimate,
                "bootstrap_standard_error": se,
                "percentile_ci95_low": float(np.quantile(finite, 0.025)),
                "percentile_ci95_high": float(np.quantile(finite, 0.975)),
                "bootstrap_p_one_sided_less": centered_bootstrap_p(finite, estimate, "less"),
                "bootstrap_p_two_sided": centered_bootstrap_p(finite, estimate, "two-sided"),
                "normal_p_one_sided_less": float(stats.norm.cdf(z)),
                "normal_p_two_sided": float(2 * stats.norm.cdf(-abs(z))),
                "bootstrap_repetitions": len(finite),
            }
        )

    current = float(points.loc[points["sample"].eq("current_75"), contrast].iloc[0])
    additional = float(points.loc[points["sample"].eq("additional_8"), contrast].iloc[0])
    estimate = additional - current
    values = draws["interaction_additional_minus_current"].to_numpy(float)
    finite = values[np.isfinite(values)]
    se = float(finite.std(ddof=1))
    z = estimate / se
    rows.append(
        {
            "estimand": "difference in time-pressure gamma effect, additional wave minus current wave",
            "sample": "wave_interaction",
            "participants": 83,
            "tasks": 996,
            "estimate": estimate,
            "bootstrap_standard_error": se,
            "percentile_ci95_low": float(np.quantile(finite, 0.025)),
            "percentile_ci95_high": float(np.quantile(finite, 0.975)),
            "bootstrap_p_one_sided_less": math.nan,
            "bootstrap_p_two_sided": centered_bootstrap_p(finite, estimate, "two-sided"),
            "normal_p_one_sided_less": math.nan,
            "normal_p_two_sided": float(2 * stats.norm.cdf(-abs(z))),
            "bootstrap_repetitions": len(finite),
        }
    )
    return pd.DataFrame(rows)


def task_audit(tasks: pd.DataFrame) -> pd.DataFrame:
    return (
        tasks.groupby(
            ["collection_wave", "source_task_id", "canonical_task_id", "task_mode", "switch_status"],
            dropna=False,
            as_index=False,
        )
        .agg(tasks=("analysis_id", "size"), participants=("analysis_id", "nunique"))
        .sort_values(["collection_wave", "canonical_task_id", "task_mode", "switch_status"])
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=2026072101)
    parser.add_argument("--point-starts", type=int, default=10)
    args = parser.parse_args()
    if args.bootstrap < 1:
        raise ValueError("--bootstrap must be positive")

    started = time.time()
    HERE.mkdir(parents=True, exist_ok=True)
    tasks = load_task_data().reset_index(drop=True)
    full_data = to_model_data(tasks)
    sample_masks = {
        "pooled_83": np.ones(len(tasks), dtype=bool),
        "current_75": tasks.collection_wave.eq("current_75").to_numpy(),
        "additional_8": tasks.collection_wave.eq("additional_8").to_numpy(),
    }
    sizes = {
        sample: (int(tasks.loc[mask, "analysis_id"].nunique()), int(mask.sum()))
        for sample, mask in sample_masks.items()
    }

    point_fits: dict[str, optimize.OptimizeResult] = {}
    for offset, (sample, mask) in enumerate(sample_masks.items()):
        print(f"point fit: {sample}", flush=True)
        sample_data = subset_model_data(full_data, np.flatnonzero(mask))
        point_fits[sample] = fit_multistart(sample_data, args.seed + offset, args.point_starts)
        print(
            f"  nll={point_fits[sample].fun:.6f}, success={point_fits[sample].success}, "
            f"effect={parameter_record(point_fits[sample])['gamma_time_pressure_minus_no_cp']:.6f}",
            flush=True,
        )

    points = point_fit_table(point_fits, sizes)
    draws = run_bootstrap(tasks, full_data, point_fits, args.bootstrap, args.seed + 100)
    inference = inference_table(points, draws)

    export_tasks = tasks.copy()
    private_ids = sorted(export_tasks["analysis_id"].unique())
    pseudonyms = {person: f"participant_{index:03d}" for index, person in enumerate(private_ids, start=1)}
    export_tasks["participant_code"] = export_tasks["analysis_id"].map(pseudonyms)
    export_tasks["zero_endpoint_continuity_applied"] = (
        export_tasks.switch_status.eq("below_range") & export_tasks.switch_upper.eq(0)
    )
    export_tasks = export_tasks.drop(columns=["student_id", "session_id", "analysis_id"])
    export_tasks.to_csv(HERE / "interval_pwf_task_data.csv", index=False)
    task_audit(tasks).to_csv(HERE / "interval_pwf_task_audit.csv", index=False)
    points.to_csv(HERE / "interval_pwf_point_estimates.csv", index=False)
    draws.to_csv(HERE / "interval_pwf_bootstrap_draws.csv", index=False)
    inference.to_csv(HERE / "interval_pwf_inference.csv", index=False)

    metadata = {
        "run_status": "formal" if args.bootstrap >= 1000 else "smoke_test",
        "model": "interval-censored Normal model for latent log certainty equivalents",
        "utility": "CRRA power utility u(x)=x^rho",
        "probability_weighting": "Prelec w(p)=exp[-delta*(-log(p))^gamma]",
        "parameters": list(PARAMETER_NAMES),
        "common_parameter": "rho",
        "condition_specific_parameters": ["gamma", "delta", "sigma"],
        "earlier_task_crosswalk": EARLIER_TASK_CROSSWALK,
        "zero_endpoint_continuity_yen": ZERO_ENDPOINT_CONTINUITY_YEN,
        "bootstrap": {
            "repetitions": args.bootstrap,
            "seed": args.seed + 100,
            "resampling_unit": "participant",
            "pooled_resampling": "stratified by collection wave",
            "confidence_interval": "percentile",
            "p_value": "null-centered participant bootstrap; Normal approximation also reported",
        },
        "point_optimization": {
            "method": "scipy.optimize.minimize L-BFGS-B",
            "multistarts": args.point_starts,
            "seed": args.seed,
            "bounds_natural_scale": {
                name: [float(low), float(high)]
                for name, low, high in zip(PARAMETER_NAMES, LOWER_NATURAL, UPPER_NATURAL)
            },
        },
        "elapsed_seconds": time.time() - started,
    }
    (HERE / "interval_pwf_run_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(inference.to_string(index=False), flush=True)
    print(f"elapsed_seconds={metadata['elapsed_seconds']:.1f}", flush=True)


if __name__ == "__main__":
    main()
