from __future__ import annotations

"""Reproducible analysis of the July 14--15, 2026 PWF/CI cohort.

The script implements the data-screening rules and the analysis hierarchy
fixed by the authors before the analysis was run.  It deliberately keeps the
structural
PWF model separate from the familiar CE/implied-weight plot: the former uses
all 20 MPL row choices stored in each task payload.
"""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from mobile_phone_sample_filter_20260721 import exclude_mobile_phone_sessions


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "results" / "20260715"
OUT = DATA_DIR / "analysis_78"
SESSIONS_CSV = DATA_DIR / "Studentid_2026-07-15_14.csv"
PWF_CSV = DATA_DIR / "pwf_results_2026-07-15_14.csv"
CI_CSV = DATA_DIR / "ci_results_2026-07-15_14.csv"
COMPREHENSION_CSV = DATA_DIR / "pwf_comprehension_events_2026-07-15_14.csv"

MODE_ORDER = ("normal", "time_pressure", "number_memory")
MODE_LABEL = {
    "normal": "No CP",
    "time_pressure": "Time Pressure",
    "number_memory": "Memory Pressure",
}
EPS = 1e-12
TRUE_STRINGS = {"true", "t", "1", "yes", "y"}
FALSE_STRINGS = {"false", "f", "0", "no", "n"}


def boolean_series(values: pd.Series, target: bool = True) -> pd.Series:
    """Read both JSON-style and Postgres CSV boolean encodings without treating blanks as false."""
    normalized = values.astype("string").str.strip().str.lower()
    return normalized.isin(TRUE_STRINGS if target else FALSE_STRINGS)


def sigmoid(value: np.ndarray) -> np.ndarray:
    clipped = np.clip(value, -35, 35)
    return 1.0 / (1.0 + np.exp(-clipped))


def percentile_interval(values: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        return math.nan, math.nan
    tail = (1.0 - level) / 2.0
    return float(np.quantile(values, tail)), float(np.quantile(values, 1.0 - tail))


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total == 0:
        return math.nan, math.nan
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total) / denom
    return center - half, center + half


def normal_two_sided_p(z: float) -> float:
    return float(math.erfc(abs(z) / math.sqrt(2.0)))


def mann_whitney(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """Two-sided Mann--Whitney U with tie-corrected normal approximation."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    values = np.concatenate([x, y])
    labels = np.concatenate([np.zeros(len(x), dtype=int), np.ones(len(y), dtype=int)])
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=float)
    tie_counts = []
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and values[order[end]] == values[order[start]]:
            end += 1
        ranks[order[start:end]] = (start + 1 + end) / 2.0
        tie_counts.append(end - start)
        start = end
    n1, n2 = len(x), len(y)
    rank_x = ranks[labels == 0].sum()
    u1 = rank_x - n1 * (n1 + 1) / 2.0
    mean_u = n1 * n2 / 2.0
    n = n1 + n2
    tie_term = sum(count**3 - count for count in tie_counts)
    variance = n1 * n2 / 12.0 * ((n + 1) - tie_term / max(n * (n - 1), 1))
    z = (u1 - mean_u) / math.sqrt(variance) if variance > 0 else math.nan
    return {
        "u": float(u1),
        "z": float(z),
        "p_two_sided": normal_two_sided_p(z) if math.isfinite(z) else math.nan,
        "median_group_1": float(np.median(x)),
        "median_group_2": float(np.median(y)),
    }


def holm_adjust(p_values: list[float]) -> list[float]:
    order = np.argsort(p_values)
    adjusted = [math.nan] * len(p_values)
    running = 0.0
    count = len(p_values)
    for rank, index in enumerate(order):
        candidate = min(1.0, (count - rank) * p_values[index])
        running = max(running, candidate)
        adjusted[index] = running
    return adjusted


def load_clean_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sessions = pd.read_csv(SESSIONS_CSV, dtype=str)
    sessions = sessions[
        sessions["student_id"].str.fullmatch(r"8726\d{3}", na=False)
        & sessions["status"].eq("completed")
    ].copy()
    if sessions["student_id"].duplicated().any():
        raise ValueError("Duplicate completed student IDs remain after the prespecified selection rule.")
    sessions, terminal_audit = exclude_mobile_phone_sessions(sessions)

    session_ids = set(sessions["session_id"])
    pwf = pd.read_csv(PWF_CSV, dtype=str)
    pwf = pwf[pwf["session_id"].isin(session_ids)].copy()
    ci = pd.read_csv(CI_CSV, dtype=str)
    ci = ci[ci["session_id"].isin(session_ids)].copy()
    comprehension = pd.read_csv(COMPREHENSION_CSV, dtype=str)
    comprehension = comprehension[comprehension["session_id"].isin(session_ids)].copy()

    if not pwf.groupby("session_id").size().eq(12).all():
        raise ValueError("Every retained participant must have 12 PWF tasks.")
    if not ci.groupby("session_id").size().eq(5).all():
        raise ValueError("Every retained participant must have 5 CI trials.")
    return sessions, pwf, ci, comprehension, terminal_audit


def parse_pwf_choices(pwf: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for task in pwf.itertuples(index=False):
        payload = json.loads(task.payload)
        choices = payload.get("choices", {})
        if task.task_id not in BRUHIN:
            raise ValueError(f"Unexpected PWF task ID: {task.task_id}")
        probability, high, low = BRUHIN[task.task_id]
        # The current payload retains choices but not the task rows themselves.
        # The 20 certainty amounts are deterministically generated in the app as
        # range(high, low, 20), with JavaScript Math.round at every row.
        certainty = {
            row: float(math.floor(high - (high - low) * (row - 1) / 19 + 0.5))
            for row in range(1, 21)
        }
        for row_number, choice in choices.items():
            row_int = int(row_number)
            rows.append(
                {
                    "student_id": str(task.student_id),
                    "session_id": str(task.session_id),
                    "task_id": str(task.task_id),
                    "task_mode": str(task.task_mode),
                    "row": row_int,
                    "choice_a": choice == "A",
                    "certainty": certainty.get(row_int, math.nan),
                    "high_payload": high,
                    "low_payload": low,
                    "p_payload": probability,
                }
            )
    result = pd.DataFrame(rows)
    return result


BRUHIN = {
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


def build_structural_rows(pwf: pd.DataFrame) -> pd.DataFrame:
    choice_rows = parse_pwf_choices(pwf)
    lookup = pd.DataFrame(
        [
            {"task_id": task_id, "p": p, "high": high, "low": low}
            for task_id, (p, high, low) in BRUHIN.items()
        ]
    )
    result = choice_rows.merge(lookup, on="task_id", how="left", validate="many_to_one")
    result["certainty"] = pd.to_numeric(result["certainty"], errors="coerce")
    result = result.dropna(subset=["p", "high", "low", "certainty"]).copy()
    result["mode_index"] = result["task_mode"].map({mode: index for index, mode in enumerate(MODE_ORDER)})
    if result["mode_index"].isna().any() or len(result) != len(pwf) * 20:
        raise ValueError("Could not reconstruct all 20 MPL choices per PWF task.")
    result["mode_index"] = result["mode_index"].astype(int)
    return result


def individual_model_free_curvature(pwf: pd.DataFrame) -> pd.DataFrame:
    """No-CP inverse-S index used for H3's rank-based fallback."""
    data = pwf.copy()
    data["estimate"] = pd.to_numeric(data["estimate"], errors="coerce")
    data = data[data["switch_status"].eq("bracketed") & data["estimate"].notna()].copy()
    rows: list[dict[str, float | str]] = []
    for student_id, person in data.groupby("student_id", sort=False):
        equations = []
        for item in person.itertuples(index=False):
            if item.task_id not in BRUHIN or float(item.estimate) <= 0:
                continue
            p, high, low = BRUHIN[item.task_id]
            equations.append((float(item.estimate), p, high, low))
        if len(equations) < 3:
            continue
        def loss(alpha: float) -> float:
            residuals = []
            for ce, p, high, low in equations:
                prediction = (p * high**alpha + (1.0 - p) * low**alpha) ** (1.0 / alpha)
                residuals.append((math.log(prediction) - math.log(ce)) ** 2)
            return float(np.mean(residuals))
        grid = np.linspace(0.20, 2.50, 461)
        alpha = float(grid[int(np.argmin([loss(value) for value in grid]))])
        baseline = person[person["task_mode"].eq("normal")]
        implied = []
        for item in baseline.itertuples(index=False):
            if item.task_id not in BRUHIN or float(item.estimate) <= 0:
                continue
            p, high, low = BRUHIN[item.task_id]
            denominator = high**alpha - low**alpha
            if denominator <= 0:
                continue
            weight = (float(item.estimate) ** alpha - low**alpha) / denominator
            if np.isfinite(weight):
                implied.append((p, float(np.clip(weight, 1e-5, 1.0 - 1e-5))))
        low_side = [weight - p for p, weight in implied if p < 0.5]
        high_side = [weight - p for p, weight in implied if p > 0.5]
        if not low_side or not high_side:
            continue
        rows.append(
            {
                "student_id": str(student_id),
                "alpha_for_index": alpha,
                "n_no_cp_points": len(implied),
                "mean_w_minus_p_low": float(np.mean(low_side)),
                "mean_w_minus_p_high": float(np.mean(high_side)),
                "curvature_index": float(np.mean(low_side) - np.mean(high_side)),
            }
        )
    return pd.DataFrame(rows)


def nll_cp(params: np.ndarray, data: dict[str, np.ndarray]) -> float:
    rho = math.exp(params[0])
    gamma = np.exp(params[1:4])
    delta = np.exp(params[4:7])
    mu = np.exp(params[7:10])
    mode = data["mode"]
    w = np.exp(-delta[mode] * np.power(-np.log(data["p"]), gamma[mode]))
    high = data["high"]
    va = w + (1.0 - w) * np.power(data["low"] / high, rho)
    vb = np.power(np.clip(data["certainty"] / high, EPS, None), rho)
    prob_a = sigmoid((va - vb) / mu[mode])
    y = data["choice_a"]
    return -float(np.sum(y * np.log(np.clip(prob_a, EPS, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - prob_a, EPS, 1.0))))


def nll_ci_group(params: np.ndarray, data: dict[str, np.ndarray]) -> float:
    rho = math.exp(params[0])
    gamma_base = np.exp(params[1:4])
    gamma_group_effect = params[4]
    delta_base = np.exp(params[5:8])
    delta_group_effect = params[8]
    mu = np.exp(params[9:12])
    mode = data["mode"]
    group = data["ci_group"]
    gamma = gamma_base[mode] + group * gamma_group_effect
    delta = delta_base[mode] + group * delta_group_effect
    if np.any(gamma <= 0.05) or np.any(delta <= 0.05):
        return 1e50
    w = np.exp(-delta * np.power(-np.log(data["p"]), gamma))
    high = data["high"]
    va = w + (1.0 - w) * np.power(data["low"] / high, rho)
    vb = np.power(np.clip(data["certainty"] / high, EPS, None), rho)
    prob_a = sigmoid((va - vb) / mu[mode])
    y = data["choice_a"]
    return -float(np.sum(y * np.log(np.clip(prob_a, EPS, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - prob_a, EPS, 1.0))))


LOWER_CP = np.log(np.array([0.20, 0.15, 0.15, 0.15, 0.05, 0.05, 0.05, 0.005, 0.005, 0.005]))
UPPER_CP = np.log(np.array([2.50, 2.50, 2.50, 2.50, 5.00, 5.00, 5.00, 2.00, 2.00, 2.00]))
LOWER_GROUP = np.array([
    math.log(0.20), math.log(0.15), math.log(0.15), math.log(0.15), -1.50,
    math.log(0.05), math.log(0.05), math.log(0.05), -3.00,
    math.log(0.005), math.log(0.005), math.log(0.005),
])
UPPER_GROUP = np.array([
    math.log(2.50), math.log(2.50), math.log(2.50), math.log(2.50), 1.50,
    math.log(5.00), math.log(5.00), math.log(5.00), 3.00,
    math.log(2.00), math.log(2.00), math.log(2.00),
])


def coordinate_optimize(
    objective,
    start: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    max_rounds: int = 24,
) -> tuple[np.ndarray, float]:
    params = np.clip(np.asarray(start, dtype=float), lower, upper)
    best = objective(params)
    steps = np.full(len(params), 0.24)
    for _ in range(max_rounds):
        improved = False
        for index in range(len(params)):
            local_best = best
            local_params = params
            for direction in (-1.0, 1.0):
                candidate = params.copy()
                candidate[index] = np.clip(candidate[index] + direction * steps[index], lower[index], upper[index])
                value = objective(candidate)
                if value < local_best - 1e-7:
                    local_best = value
                    local_params = candidate
            if local_best < best - 1e-7:
                params, best = local_params, local_best
                improved = True
        if not improved:
            steps *= 0.55
            if float(np.max(steps)) < 0.003:
                break
    return params, float(best)


def fit_model(data: dict[str, np.ndarray], model: str) -> dict[str, float]:
    if model == "cp":
        objective = lambda params: nll_cp(params, data)
        lower, upper = LOWER_CP, UPPER_CP
        starts = [
            np.log([1.0, 0.65, 0.47, 0.55, 1.22, 1.14, 1.20, 0.07, 0.07, 0.07]),
            np.log([0.8, 0.8, 0.65, 0.7, 1.0, 1.0, 1.0, 0.12, 0.12, 0.12]),
            np.log([1.2, 0.5, 0.5, 0.5, 1.4, 1.2, 1.2, 0.04, 0.04, 0.04]),
        ]
    elif model == "ci_group":
        objective = lambda params: nll_ci_group(params, data)
        lower, upper = LOWER_GROUP, UPPER_GROUP
        starts = [
            np.array([math.log(1.0), math.log(0.65), math.log(0.47), math.log(0.55), 0.0, math.log(1.22), math.log(1.14), math.log(1.20), 0.0, math.log(0.07), math.log(0.07), math.log(0.07)]),
            np.array([math.log(0.8), math.log(0.8), math.log(0.65), math.log(0.7), -0.05, math.log(1.0), math.log(1.0), math.log(1.0), 0.0, math.log(0.12), math.log(0.12), math.log(0.12)]),
        ]
    else:
        raise ValueError(model)
    fits = [coordinate_optimize(objective, start, lower, upper) for start in starts]
    params, nll = min(fits, key=lambda item: item[1])
    if model == "cp":
        values = {
            "rho": math.exp(params[0]),
            "gamma_no_cp": math.exp(params[1]),
            "gamma_tp": math.exp(params[2]),
            "gamma_memory": math.exp(params[3]),
            "delta_no_cp": math.exp(params[4]),
            "delta_tp": math.exp(params[5]),
            "delta_memory": math.exp(params[6]),
            "mu_no_cp": math.exp(params[7]),
            "mu_tp": math.exp(params[8]),
            "mu_memory": math.exp(params[9]),
        }
        values["gamma_tp_minus_no_cp"] = values["gamma_tp"] - values["gamma_no_cp"]
        values["gamma_memory_minus_no_cp"] = values["gamma_memory"] - values["gamma_no_cp"]
        values["delta_tp_minus_no_cp"] = values["delta_tp"] - values["delta_no_cp"]
        values["delta_memory_minus_no_cp"] = values["delta_memory"] - values["delta_no_cp"]
    else:
        gamma_effect = params[4]
        delta_effect = params[8]
        values = {
            "rho": math.exp(params[0]),
            "gamma_no_cp_ci_inconsistent": math.exp(params[1]),
            "gamma_tp_ci_inconsistent": math.exp(params[2]),
            "gamma_memory_ci_inconsistent": math.exp(params[3]),
            "gamma_ci_consistent_effect": gamma_effect,
            "delta_no_cp_ci_inconsistent": math.exp(params[5]),
            "delta_tp_ci_inconsistent": math.exp(params[6]),
            "delta_memory_ci_inconsistent": math.exp(params[7]),
            "delta_ci_consistent_effect": delta_effect,
            "mu_no_cp": math.exp(params[9]),
            "mu_tp": math.exp(params[10]),
            "mu_memory": math.exp(params[11]),
        }
        values["gamma_no_cp_ci_consistent"] = values["gamma_no_cp_ci_inconsistent"] + gamma_effect
        values["delta_no_cp_ci_consistent"] = values["delta_no_cp_ci_inconsistent"] + delta_effect
        values["gamma_no_cp_group_difference"] = gamma_effect
        values["delta_no_cp_group_difference"] = delta_effect
    values["nll"] = nll
    values["n_choices"] = int(len(data["choice_a"]))
    return values


def as_arrays(rows: pd.DataFrame, ci_group: pd.Series | None = None) -> dict[str, np.ndarray]:
    result = {
        "p": rows["p"].to_numpy(float),
        "high": rows["high"].to_numpy(float),
        "low": rows["low"].to_numpy(float),
        "certainty": rows["certainty"].to_numpy(float),
        "mode": rows["mode_index"].to_numpy(int),
        "choice_a": rows["choice_a"].to_numpy(float),
    }
    if ci_group is not None:
        result["ci_group"] = ci_group.to_numpy(int)
    return result


def bootstrap_models(rows: pd.DataFrame, model: str, repetitions: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    student_ids = rows["student_id"].drop_duplicates().to_numpy()
    groups = {student_id: group.copy() for student_id, group in rows.groupby("student_id", sort=False)}
    collected: list[dict[str, float]] = []
    for draw in range(repetitions):
        sampled = rng.choice(student_ids, size=len(student_ids), replace=True)
        parts = []
        for replicate_index, student_id in enumerate(sampled):
            part = groups[student_id].copy()
            part["student_id"] = f"bootstrap-{draw}-{replicate_index}"
            parts.append(part)
        boot = pd.concat(parts, ignore_index=True)
        if model == "ci_group" and boot["ci_group_binary"].nunique() < 2:
            continue
        ci_binary = boot["ci_group_binary"] if model == "ci_group" else None
        values = fit_model(as_arrays(boot, ci_binary), model)
        values["draw"] = draw + 1
        collected.append(values)
    return pd.DataFrame(collected)


def make_feasibility(sessions: pd.DataFrame, pwf: pd.DataFrame, ci: pd.DataFrame, comp: pd.DataFrame) -> pd.DataFrame:
    pwf_counts = pwf.groupby("session_id").size()
    ci_counts = ci.groupby("session_id").size()
    return pd.DataFrame(
        [
            ("分析対象", "completed かつ学籍番号 8726xxx", f"{len(sessions)} 人", "可"),
            ("PWF H1a", "全被験者内 No CP 6問 / TP 5問", f"{int(pwf_counts.eq(12).sum())} 人、{len(pwf)} tasks", "可（primary）"),
            ("PWF H1b", "Memory 1問/人", f"{int((pwf.task_mode == 'number_memory').sum())} tasks", "可（識別は弱い secondary）"),
            ("PWF H2", "TP/Memory の delta shift", f"{len(pwf)} tasks", "可（secondary）"),
            ("PWF--CI H3", "CI 5問中3問以上で群分け", "CI整合群/非整合群を生成可能", "可（群不均衡に留意）"),
            ("CI H4/H5", "N と金額水準の between-subject 比較", f"{int(ci_counts.eq(5).sum())} 人、{len(ci)} trials", "可（secondary）"),
            ("process measures", "timeout / memory recall / RT", f"理解度イベント {len(comp)} 件", "可（exploratory）"),
        ],
        columns=["analysis", "required_data", "observed_data", "feasibility"],
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sessions, pwf, ci, comprehension, terminal_audit = load_clean_data()
    feasibility = make_feasibility(sessions, pwf, ci, comprehension)
    feasibility.to_csv(OUT / "analysis_feasibility.csv", index=False)

    # Data-quality and prespecified-exclusion audit.  No extra data-dependent
    # exclusion is made because the analysis plan sets no numerical threshold.
    pwf["timed_out_bool"] = boolean_series(pwf["timed_out"])
    pwf["memory_post_incorrect_bool"] = boolean_series(pwf["memory_post_correct"], target=False)
    pwf["bracketed_bool"] = pwf["switch_status"].eq("bracketed")
    audit = pd.DataFrame(
        [
            ("completed_8726_sessions_before_terminal_exclusion", int(terminal_audit["participants"].sum())),
            ("excluded_mobile_phone_sessions", int(terminal_audit.loc[~terminal_audit["included_analysis"], "participants"].sum())),
            ("retained_completed_sessions_non_iPhone", len(sessions)),
            ("unique_student_ids", sessions["student_id"].nunique()),
            ("seven_digit_8726_ids", sessions["student_id"].str.fullmatch(r"8726\d{3}").sum()),
            ("duplicate_completed_student_ids", int(sessions["student_id"].duplicated().sum())),
            ("PWF_tasks", len(pwf)),
            ("PWF_sessions_with_12_tasks", int(pwf.groupby("session_id").size().eq(12).sum())),
            ("CI_trials", len(ci)),
            ("CI_sessions_with_5_trials", int(ci.groupby("session_id").size().eq(5).sum())),
            ("PWF_timeouts", int(pwf["timed_out_bool"].sum())),
            ("PWF_memory_post_recall_incorrect", int(pwf["memory_post_incorrect_bool"].sum())),
            ("PWF_bracketed_CE_tasks", int(pwf["bracketed_bool"].sum())),
            ("PWF_comprehension_passed_events", int(comprehension["passed"].str.lower().eq("t").sum())),
        ],
        columns=["item", "value"],
    )
    audit.to_csv(OUT / "data_quality_audit.csv", index=False)
    terminal_audit.to_csv(OUT / "terminal_filter_summary.csv", index=False)

    assignment = (
        sessions.groupby(["ci_assigned_n", "ci_amount_level", "gender"], dropna=False)
        .size()
        .rename("participants")
        .reset_index()
        .sort_values(["ci_assigned_n", "ci_amount_level", "gender"])
    )
    assignment.to_csv(OUT / "ci_assignment_gender_balance.csv", index=False)

    structural_rows = build_structural_rows(pwf)
    structural_rows.to_csv(OUT / "pwf_mpl_row_choices.csv", index=False)

    # H1a/H1b/H2: joint choice model with common rho and CP-specific gamma,
    # delta, and logit scale mu.  Bootstrap resamples participants, not MPL rows.
    cp_fit = fit_model(as_arrays(structural_rows), "cp")
    cp_bootstrap = bootstrap_models(structural_rows, "cp", repetitions=200, seed=2026071501)
    cp_bootstrap.to_csv(OUT / "pwf_cp_cluster_bootstrap.csv", index=False)
    cp_rows = []
    for name, value in cp_fit.items():
        if name in {"nll", "n_choices"}:
            continue
        low, high = percentile_interval(cp_bootstrap[name].to_numpy(float))
        cp_rows.append({"parameter": name, "estimate": value, "ci95_low": low, "ci95_high": high, "bootstrap_B": len(cp_bootstrap)})
    pd.DataFrame(cp_rows).to_csv(OUT / "pwf_cp_structural_results.csv", index=False)

    # H3: CI-consistency classification (at least 3 of 5 Step-4
    # answers are Indifferent) and a group shift in gamma and delta.
    ci["ci_satisfied_bool"] = ci["ci_satisfied"].str.lower().eq("t")
    ci_person = (
        ci.groupby(["session_id", "student_id"], as_index=False)
        .agg(ci_satisfied_count=("ci_satisfied_bool", "sum"), ci_trials=("ci_satisfied_bool", "size"))
    )
    ci_person["ci_rate"] = ci_person["ci_satisfied_count"] / ci_person["ci_trials"]
    ci_person["ci_group"] = np.where(ci_person["ci_satisfied_count"] >= 3, "CI_consistent", "CI_inconsistent")
    ci_person["ci_group_binary"] = (ci_person["ci_group"] == "CI_consistent").astype(int)
    ci_person.to_csv(OUT / "ci_person_level.csv", index=False)
    h3_rows = structural_rows.merge(ci_person[["student_id", "ci_group", "ci_group_binary"]], on="student_id", how="left", validate="many_to_one")
    h3_fit = fit_model(as_arrays(h3_rows, h3_rows["ci_group_binary"]), "ci_group")
    h3_bootstrap = bootstrap_models(h3_rows, "ci_group", repetitions=200, seed=2026071502)
    h3_bootstrap.to_csv(OUT / "pwf_ci_group_cluster_bootstrap.csv", index=False)
    h3_results = []
    for name, value in h3_fit.items():
        if name in {"nll", "n_choices"}:
            continue
        low, high = percentile_interval(h3_bootstrap[name].to_numpy(float))
        h3_results.append({"parameter": name, "estimate": value, "ci95_low": low, "ci95_high": high, "bootstrap_B": len(h3_bootstrap)})
    pd.DataFrame(h3_results).to_csv(OUT / "pwf_ci_group_structural_results.csv", index=False)

    # H3 robustness: the rank-based fallback uses a participant
    # level inverse-S index from No-CP implied weights.  It is intentionally
    # model-free conditional on each participant's pooled utility correction.
    h3_index = individual_model_free_curvature(pwf).merge(
        ci_person[["student_id", "ci_group"]], on="student_id", how="left", validate="one_to_one"
    )
    h3_index.to_csv(OUT / "h3_model_free_curvature_index.csv", index=False)
    h3_inconsistent = h3_index.loc[h3_index["ci_group"].eq("CI_inconsistent"), "curvature_index"].to_numpy(float)
    h3_consistent = h3_index.loc[h3_index["ci_group"].eq("CI_consistent"), "curvature_index"].to_numpy(float)
    h3_mw = mann_whitney(h3_inconsistent, h3_consistent)
    h3_model_free = pd.DataFrame([{
        "comparison": "CI_consistent_minus_CI_inconsistent",
        "n_ci_inconsistent": len(h3_inconsistent),
        "n_ci_consistent": len(h3_consistent),
        "mean_ci_inconsistent": float(h3_inconsistent.mean()),
        "mean_ci_consistent": float(h3_consistent.mean()),
        "mean_difference": float(h3_consistent.mean() - h3_inconsistent.mean()),
        **h3_mw,
    }])
    h3_model_free.to_csv(OUT / "h3_model_free_mann_whitney.csv", index=False)

    # H4/H5: small-sample fallback on the participant-level CI rate.
    person = ci_person.merge(
        sessions[["student_id", "ci_assigned_n", "ci_amount_level", "ci_assignment_condition"]],
        on="student_id",
        how="left",
        validate="one_to_one",
    )
    comparisons = []
    for hypothesis, column, first, second, label_1, label_2 in [
        ("H4", "ci_assigned_n", "2", "3", "N=2", "N=3"),
        ("H5", "ci_amount_level", "low", "high", "Low", "High"),
    ]:
        group_1 = person.loc[person[column] == first, "ci_rate"].to_numpy(float)
        group_2 = person.loc[person[column] == second, "ci_rate"].to_numpy(float)
        mw = mann_whitney(group_1, group_2)
        rng = np.random.default_rng(2026071510 if hypothesis == "H4" else 2026071511)
        boot = []
        for _ in range(20000):
            boot.append(float(rng.choice(group_2, len(group_2), replace=True).mean() - rng.choice(group_1, len(group_1), replace=True).mean()))
        low, high = percentile_interval(np.asarray(boot))
        comparisons.append(
            {
                "hypothesis": hypothesis,
                "group_1": label_1,
                "group_2": label_2,
                "n_group_1": len(group_1),
                "n_group_2": len(group_2),
                "mean_rate_group_1": float(group_1.mean()),
                "mean_rate_group_2": float(group_2.mean()),
                "difference_group_2_minus_group_1": float(group_2.mean() - group_1.mean()),
                "difference_ci95_low": low,
                "difference_ci95_high": high,
                **mw,
            }
        )
    ci_tests = pd.DataFrame(comparisons)
    ci_tests["p_holm_H4_H5"] = holm_adjust(ci_tests["p_two_sided"].tolist())
    ci_tests.to_csv(OUT / "ci_h4_h5_tests.csv", index=False)

    ci_trial_summary = (
        ci.groupby(["n", "amount_level"], as_index=False)
        .agg(trials=("ci_satisfied_bool", "size"), ci_satisfied=("ci_satisfied_bool", "sum"), participants=("student_id", "nunique"))
        .sort_values(["n", "amount_level"])
    )
    ci_trial_summary["ci_rate"] = ci_trial_summary["ci_satisfied"] / ci_trial_summary["trials"]
    ci_trial_summary[["ci_rate_ci95_low", "ci_rate_ci95_high"]] = [wilson_interval(int(row.ci_satisfied), int(row.trials)) for row in ci_trial_summary.itertuples(index=False)]
    ci_trial_summary.to_csv(OUT / "ci_trial_summary_by_condition.csv", index=False)

    # A simple objective process summary; no post hoc response-time exclusion.
    pwf["response_time_seconds"] = pd.to_numeric(pwf["response_time_ms"], errors="coerce") / 1000.0
    process = (
        pwf.groupby("task_mode", as_index=False)
        .agg(
            tasks=("task_id", "size"),
            students=("student_id", "nunique"),
            median_response_seconds=("response_time_seconds", "median"),
            mean_response_seconds=("response_time_seconds", "mean"),
            timeouts=("timed_out_bool", "sum"),
            memory_post_recall_incorrect=("memory_post_incorrect_bool", "sum"),
        )
        .sort_values("task_mode")
    )
    process.to_csv(OUT / "pwf_process_measures.csv", index=False)

    overall_ci = int(ci["ci_satisfied_bool"].sum())
    ci_low, ci_high = wilson_interval(overall_ci, len(ci))
    report = {
        "cohort": {"completed_students": int(len(sessions)), "PWF_tasks": int(len(pwf)), "CI_trials": int(len(ci))},
        "h1_h2_structural": cp_fit,
        "h3_structural": h3_fit,
        "ci_overall": {"satisfied": overall_ci, "trials": int(len(ci)), "rate": overall_ci / len(ci), "ci95": [ci_low, ci_high]},
        "ci_groups": ci_person["ci_group"].value_counts().to_dict(),
        "bootstrap_repetitions": {"H1_H2": int(len(cp_bootstrap)), "H3": int(len(h3_bootstrap))},
    }
    (OUT / "analysis_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
