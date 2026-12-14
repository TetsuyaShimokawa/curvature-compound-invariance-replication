from __future__ import annotations

"""Primary task-level normalized-CE interval model for H1 and H2.

For each MPL lottery, the latent outcome is z=(CE-L)/(H-L).  Its mean is the
normalized certainty equivalent implied by CRRA utility and a two-parameter
Prelec function.  An observed switch interval contributes a Normal interval
probability, and below/above-range choices are censored at z=0 and z=1.  This
scale handles zero-yen endpoints directly and makes noise comparable across
lotteries with different monetary ranges.
"""

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special, stats

import interval_pwf_model as source


HERE = Path(__file__).resolve().parent
CONTRASTS = (
    ("gamma_time_pressure_minus_no_cp", "less", "H1a"),
    ("gamma_memory_pressure_minus_no_cp", "less", "H1b"),
    ("delta_time_pressure_minus_no_cp", "two-sided", "H2"),
    ("delta_memory_pressure_minus_no_cp", "two-sided", "H2"),
)
PARAMETER_NAMES = source.PARAMETER_NAMES
LOWER_NATURAL = np.array([0.10] + [0.05] * 3 + [0.05] * 3 + [0.002] * 3)
UPPER_NATURAL = np.array([3.00] + [5.00] * 3 + [5.00] * 3 + [1.000] * 3)
LOWER = np.log(LOWER_NATURAL)
UPPER = np.log(UPPER_NATURAL)
BOUNDS = list(zip(LOWER, UPPER))


@dataclass(frozen=True)
class Data:
    probability: np.ndarray
    high: np.ndarray
    low: np.ndarray
    condition: np.ndarray
    status: np.ndarray
    lower_z: np.ndarray
    upper_z: np.ndarray

    @property
    def n(self) -> int:
        return len(self.probability)


def to_data(tasks: pd.DataFrame) -> Data:
    status = tasks.switch_status.map({"bracketed": 0, "above_range": 1, "below_range": 2}).to_numpy(int)
    high = tasks.high.to_numpy(float)
    low = tasks.low.to_numpy(float)
    span = high - low
    switch_lower = tasks.switch_lower.to_numpy(float)
    switch_upper = tasks.switch_upper.to_numpy(float)
    lower_z = np.full(len(tasks), -np.inf)
    upper_z = np.full(len(tasks), np.inf)
    finite_lower = np.isfinite(switch_lower)
    finite_upper = np.isfinite(switch_upper)
    lower_z[finite_lower] = (switch_lower[finite_lower] - low[finite_lower]) / span[finite_lower]
    upper_z[finite_upper] = (switch_upper[finite_upper] - low[finite_upper]) / span[finite_upper]
    if np.any(lower_z[finite_lower] < -1e-12) or np.any(lower_z[finite_lower] > 1 + 1e-12):
        raise ValueError("A normalized lower endpoint lies outside [0,1].")
    if np.any(upper_z[finite_upper] < -1e-12) or np.any(upper_z[finite_upper] > 1 + 1e-12):
        raise ValueError("A normalized upper endpoint lies outside [0,1].")
    return Data(
        probability=tasks.probability.to_numpy(float),
        high=high,
        low=low,
        condition=tasks.condition_index.to_numpy(int),
        status=status,
        lower_z=lower_z,
        upper_z=upper_z,
    )


def subset(data: Data, indices: np.ndarray) -> Data:
    return Data(**{name: getattr(data, name)[indices] for name in data.__dataclass_fields__})


def unpack(parameters: np.ndarray) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    natural = np.exp(parameters)
    return natural[0], natural[1:4], natural[4:7], natural[7:10]


def predicted_z(parameters: np.ndarray, data: Data) -> tuple[np.ndarray, np.ndarray]:
    rho, gamma, delta, sigma = unpack(parameters)
    mode = data.condition
    weight = np.exp(-delta[mode] * np.power(-np.log(data.probability), gamma[mode]))
    expected_utility = weight * np.power(data.high, rho) + (1.0 - weight) * np.where(
        data.low > 0, np.power(data.low, rho), 0.0
    )
    ce = np.power(np.maximum(expected_utility, np.finfo(float).tiny), 1.0 / rho)
    z = (ce - data.low) / (data.high - data.low)
    return z, sigma[mode]


def negative_log_likelihood(parameters: np.ndarray, data: Data) -> float:
    mean, scale = predicted_z(parameters, data)
    values = np.empty(data.n)
    bracketed = data.status == 0
    above = data.status == 1
    below = data.status == 2
    if np.any(bracketed):
        a = (data.lower_z[bracketed] - mean[bracketed]) / scale[bracketed]
        b = (data.upper_z[bracketed] - mean[bracketed]) / scale[bracketed]
        values[bracketed] = source.log_interval_probability(a, b)
    if np.any(above):
        z = (data.lower_z[above] - mean[above]) / scale[above]
        values[above] = special.log_ndtr(-z)
    if np.any(below):
        z = (data.upper_z[below] - mean[below]) / scale[below]
        values[below] = special.log_ndtr(z)
    if not np.isfinite(values).all():
        return 1e100
    return -float(values.sum())


def starts(seed: int, count: int) -> list[np.ndarray]:
    fixed = [
        [0.90, 0.75, 0.53, 0.52, 1.05, 1.00, 1.02, 0.18, 0.17, 0.17],
        [1.00, 0.65, 0.47, 0.55, 1.22, 1.14, 1.20, 0.12, 0.12, 0.14],
        [0.70, 1.00, 0.80, 0.90, 1.00, 1.00, 1.00, 0.25, 0.25, 0.25],
        [1.20, 0.50, 0.50, 0.50, 1.40, 1.20, 1.20, 0.08, 0.10, 0.12],
    ]
    result = [np.log(np.asarray(values, dtype=float)) for values in fixed]
    rng = np.random.default_rng(seed)
    while len(result) < count:
        candidate = rng.uniform(LOWER, UPPER)
        candidate[7:10] = rng.uniform(np.log(0.04), np.log(0.40), size=3)
        result.append(candidate)
    return result


def minimize(data: Data, start: np.ndarray) -> optimize.OptimizeResult:
    return optimize.minimize(
        negative_log_likelihood,
        np.clip(start, LOWER, UPPER),
        args=(data,),
        method="L-BFGS-B",
        bounds=BOUNDS,
        options={"maxiter": 500, "ftol": 1e-11, "gtol": 1e-6, "maxls": 40},
    )


def fit_multistart(data: Data, seed: int, count: int) -> optimize.OptimizeResult:
    finite = [fit for fit in (minimize(data, start) for start in starts(seed, count)) if np.isfinite(fit.fun)]
    if not finite:
        raise RuntimeError("All normalized-CE model starts failed.")
    return min(finite, key=lambda fit: fit.fun)


def fit_bootstrap(data: Data, point: np.ndarray, rng: np.random.Generator) -> optimize.OptimizeResult:
    fit = minimize(data, point)
    if fit.success and np.isfinite(fit.fun):
        return fit
    alternative = minimize(data, point + rng.normal(0.0, 0.07, len(point)))
    return min((fit, alternative), key=lambda item: item.fun if np.isfinite(item.fun) else np.inf)


def record(fit: optimize.OptimizeResult) -> dict[str, float]:
    natural = np.exp(fit.x)
    values = dict(zip(PARAMETER_NAMES, natural))
    values["gamma_time_pressure_minus_no_cp"] = natural[2] - natural[1]
    values["gamma_memory_pressure_minus_no_cp"] = natural[3] - natural[1]
    values["delta_time_pressure_minus_no_cp"] = natural[5] - natural[4]
    values["delta_memory_pressure_minus_no_cp"] = natural[6] - natural[4]
    return values


def participant_groups(tasks: pd.DataFrame) -> dict[str, np.ndarray]:
    return {
        participant: group.index.to_numpy(int)
        for participant, group in tasks.groupby("analysis_id", sort=False)
    }


def sampled(groups: dict[str, np.ndarray], people: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return np.concatenate([groups[person] for person in rng.choice(people, size=len(people), replace=True)])


def bootstrap(
    tasks: pd.DataFrame,
    data: Data,
    points: dict[str, optimize.OptimizeResult],
    repetitions: int,
    seed: int,
) -> pd.DataFrame:
    groups = participant_groups(tasks)
    current = tasks.loc[tasks.collection_wave.eq("current_75"), "analysis_id"].drop_duplicates().to_numpy()
    additional = tasks.loc[tasks.collection_wave.eq("additional_8"), "analysis_id"].drop_duplicates().to_numpy()
    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = []
    for replicate in range(1, repetitions + 1):
        current_idx = sampled(groups, current, rng)
        additional_idx = sampled(groups, additional, rng)
        samples = {
            "pooled_83": np.concatenate([current_idx, additional_idx]),
            "current_75": current_idx,
            "additional_8": additional_idx,
        }
        row: dict[str, object] = {"replicate": replicate}
        for sample, indices in samples.items():
            fit = fit_bootstrap(subset(data, indices), points[sample].x, rng)
            row[f"{sample}_optimizer_success"] = bool(fit.success)
            row[f"{sample}_negative_log_likelihood"] = float(fit.fun)
            for name, value in record(fit).items():
                row[f"{sample}_{name}"] = value
        for contrast, _alternative, _hypothesis in CONTRASTS:
            row[f"interaction_additional_minus_current_{contrast}"] = (
                row[f"additional_8_{contrast}"] - row[f"current_75_{contrast}"]
            )
        rows.append(row)
        if replicate % 50 == 0 or replicate == repetitions:
            print(f"normalized bootstrap {replicate}/{repetitions}", flush=True)
    return pd.DataFrame(rows)


def infer_one(estimate: float, draws: np.ndarray, alternative: str) -> dict[str, float]:
    finite = draws[np.isfinite(draws)]
    se = float(finite.std(ddof=1))
    z = estimate / se
    result = {
        "estimate": estimate,
        "bootstrap_standard_error": se,
        "percentile_ci95_low": float(np.quantile(finite, 0.025)),
        "percentile_ci95_high": float(np.quantile(finite, 0.975)),
        "bootstrap_p_two_sided": source.centered_bootstrap_p(finite, estimate, "two-sided"),
        "normal_p_two_sided": float(2 * stats.norm.cdf(-abs(z))),
        "bootstrap_repetitions": len(finite),
    }
    if alternative == "less":
        result["bootstrap_p_one_sided_less"] = source.centered_bootstrap_p(finite, estimate, "less")
        result["normal_p_one_sided_less"] = float(stats.norm.cdf(z))
    else:
        result["bootstrap_p_one_sided_less"] = math.nan
        result["normal_p_one_sided_less"] = math.nan
    return result


def inference(points: pd.DataFrame, draws: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for contrast, alternative, hypothesis in CONTRASTS:
        for sample in ("pooled_83", "current_75", "additional_8"):
            estimate = float(points.loc[points["sample"].eq(sample), contrast].iloc[0])
            row: dict[str, object] = {
                "hypothesis": hypothesis,
                "estimand": contrast,
                "sample": sample,
                "participants": int(points.loc[points["sample"].eq(sample), "participants"].iloc[0]),
                "tasks": int(points.loc[points["sample"].eq(sample), "tasks"].iloc[0]),
                "alternative": alternative,
            }
            row.update(infer_one(estimate, draws[f"{sample}_{contrast}"].to_numpy(float), alternative))
            rows.append(row)
        current = float(points.loc[points["sample"].eq("current_75"), contrast].iloc[0])
        additional = float(points.loc[points["sample"].eq("additional_8"), contrast].iloc[0])
        estimate = additional - current
        row = {
            "hypothesis": f"wave interaction for {hypothesis}",
            "estimand": f"additional wave minus current wave difference in {contrast}",
            "sample": "wave_interaction",
            "participants": 83,
            "tasks": 996,
            "alternative": "two-sided",
        }
        row.update(
            infer_one(
                estimate,
                draws[f"interaction_additional_minus_current_{contrast}"].to_numpy(float),
                "two-sided",
            )
        )
        rows.append(row)
    result = pd.DataFrame(rows)
    result["holm_family"] = pd.NA
    result["bootstrap_p_holm_within_family"] = math.nan
    for sample in ("pooled_83", "current_75", "additional_8"):
        for family, hypotheses, p_column in (
            ("gamma cognitive-pressure contrasts", {"H1a", "H1b"}, "bootstrap_p_one_sided_less"),
            ("delta cognitive-pressure contrasts", {"H2"}, "bootstrap_p_two_sided"),
        ):
            mask = result["sample"].eq(sample) & result["hypothesis"].isin(hypotheses)
            indices = result.index[mask].tolist()
            if len(indices) != 2:
                raise ValueError(f"Expected two contrasts in {family} for {sample}.")
            p_values = result.loc[indices, p_column].to_numpy(float)
            order = np.argsort(p_values)
            adjusted = np.empty(2)
            running = 0.0
            for rank, ordered_position in enumerate(order):
                candidate = min(1.0, (2 - rank) * p_values[ordered_position])
                running = max(running, candidate)
                adjusted[ordered_position] = running
            result.loc[indices, "holm_family"] = family
            result.loc[indices, "bootstrap_p_holm_within_family"] = adjusted
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=2026072107)
    parser.add_argument("--point-starts", type=int, default=12)
    args = parser.parse_args()
    started = time.time()

    tasks = source.load_task_data().reset_index(drop=True)
    data = to_data(tasks)
    masks = {
        "pooled_83": np.ones(len(tasks), dtype=bool),
        "current_75": tasks.collection_wave.eq("current_75").to_numpy(),
        "additional_8": tasks.collection_wave.eq("additional_8").to_numpy(),
    }
    points: dict[str, optimize.OptimizeResult] = {}
    point_rows: list[dict[str, object]] = []
    for index, (sample, mask) in enumerate(masks.items()):
        print(f"normalized point fit: {sample}", flush=True)
        fit = fit_multistart(subset(data, np.flatnonzero(mask)), args.seed + index, args.point_starts)
        points[sample] = fit
        values = record(fit)
        row: dict[str, object] = {
            "sample": sample,
            "participants": int(tasks.loc[mask, "analysis_id"].nunique()),
            "tasks": int(mask.sum()),
            "negative_log_likelihood": float(fit.fun),
            "aic": float(2 * len(fit.x) + 2 * fit.fun),
            "optimizer_success": bool(fit.success),
            "optimizer_message": str(fit.message),
        }
        row.update(values)
        point_rows.append(row)
        print(f"  H1a effect={values['gamma_time_pressure_minus_no_cp']:.6f}", flush=True)

    point_table = pd.DataFrame(point_rows)
    draws = bootstrap(tasks, data, points, args.bootstrap, args.seed + 100)
    tests = inference(point_table, draws)
    point_table.to_csv(HERE / "normalized_interval_pwf_point_estimates.csv", index=False)
    draws.to_csv(HERE / "normalized_interval_pwf_bootstrap_draws.csv", index=False)
    tests.to_csv(HERE / "normalized_interval_pwf_inference.csv", index=False)
    audit = (
        tasks.groupby(["collection_wave", "task_mode", "switch_status"], as_index=False)
        .agg(tasks=("analysis_id", "size"), participants=("analysis_id", "nunique"))
    )
    audit.to_csv(HERE / "normalized_interval_pwf_task_audit.csv", index=False)
    metadata = {
        "run_status": "formal" if args.bootstrap >= 1000 else "smoke_test",
        "role": "primary task-level estimator",
        "outcome": "latent normalized certainty equivalent z=(CE-L)/(H-L)",
        "likelihood": "Normal interval and boundary-censoring probabilities",
        "utility": "u(x)=x^rho",
        "probability_weighting": "w(p)=exp[-delta*(-log p)^gamma]",
        "bootstrap_repetitions": args.bootstrap,
        "bootstrap_seed": args.seed + 100,
        "bootstrap_unit": "participant",
        "pooled_bootstrap": "stratified by collection wave",
        "point_multistarts": args.point_starts,
        "point_seed": args.seed,
        "elapsed_seconds": time.time() - started,
    }
    (HERE / "normalized_interval_pwf_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    print(tests.to_string(index=False), flush=True)
    print(f"elapsed_seconds={metadata['elapsed_seconds']:.1f}", flush=True)


if __name__ == "__main__":
    main()
