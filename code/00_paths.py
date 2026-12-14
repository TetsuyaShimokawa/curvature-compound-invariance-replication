# -*- coding: utf-8 -*-
"""Shared paths and data loading for the replication package.

Nothing needs editing. All locations are resolved from this file's own
position, so the package runs from wherever it is unpacked.

    python 00_paths.py       # prints 75 participants / 900 tasks / 375 trials

Layout assumed:

    <package>/code/00_paths.py            this file
    <package>/source/results/...          data and the authors' loader modules
    <package>/source/reference/...        one estimate table the scripts read
    <package>/output/                     everything the scripts write
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)

PKG = os.path.join(_ROOT, "source", "results")
Y15 = os.path.join(PKG, "20260715")
SUB = os.path.join(Y15, "paper_submission_20260721")
FA = os.path.join(_ROOT, "source", "reference")
OUT = os.path.join(_ROOT, "output")
os.makedirs(OUT, exist_ok=True)

RAW_CI = os.path.join(Y15, "ci_results_2026-07-15_14.csv")     # 390 rows, 78 x 5
RAW_PWF = os.path.join(Y15, "pwf_results_2026-07-15_14.csv")   # 936 rows, 78 x 12

# Structural parameters from primary_point_estimates.csv, row `no_cp`.
RHO = 1.186308      # utility curvature
GAM = 0.710266      # Prelec curvature gamma, no cognitive pressure
DEL = 1.055579      # Prelec elevation delta, no cognitive pressure


def setup():
    """Put the loader modules on sys.path and chdir so relative loads work."""
    for p in (PKG, Y15, SUB, FA):
        if p not in sys.path:
            sys.path.insert(0, p)
    os.chdir(SUB)


def load():
    """Return (sessions, pwf, ci) for the 75-participant analytic sample.

    Always go through analyze_pwf_ci_20260715.load_clean_data(); it
    applies the device-based exclusion and the dtype coercions in one place.
    """
    setup()
    import analyze_pwf_ci_20260715 as prereg
    res = prereg.load_clean_data()
    sessions, pwf, ci = res[0], res[1], res[2]
    assert pwf.student_id.nunique() == 75, pwf.student_id.nunique()
    assert len(pwf) == 900 and len(ci) == 375, (len(pwf), len(ci))
    return sessions, pwf, ci


def pwf_task_frame():
    """900-row PWF frame with (probability, high, low, condition_index) attached."""
    import pandas as pd
    _s, pwf, _ci = load()
    import interval_pwf_model as ipm
    tasks = pwf.copy()
    tasks["canonical_task_id"] = tasks["task_id"]
    specs = pd.DataFrame([{"canonical_task_id": k, "probability": p,
                           "high": h, "low": lo}
                          for k, (p, h, lo) in ipm.TASK_SPECS.items()])
    tasks = tasks.merge(specs, on="canonical_task_id", how="left",
                        validate="many_to_one")
    tasks["condition_index"] = tasks["task_mode"].map(ipm.CONDITION_INDEX)
    for c in ("switch_lower", "switch_upper"):
        tasks[c] = pd.to_numeric(tasks[c], errors="coerce")
    assert tasks[["probability", "high", "low", "condition_index"]].notna().all().all()
    return tasks


# Optimizer settings that MUST be used for any hand-written likelihood here.
# The scipy default finite-difference step (eps=1e-8) causes a false convergence
# at nit=1 on these likelihoods.  See README.md.
LBFGSB_OPTIONS = {"maxiter": 20000, "maxfun": 60000,
                  "ftol": 1e-15, "gtol": 1e-10, "eps": 1e-6}

if __name__ == "__main__":
    s, p, c = load()
    print("sessions %d | pwf %d rows / %d people | ci %d rows"
          % (len(s), len(p), p.student_id.nunique(), len(c)))
    print("pwf conditions:", p.task_mode.value_counts().to_dict())
