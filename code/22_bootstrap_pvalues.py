# -*- coding: utf-8 -*-
"""Bootstrap p values for the two load contrasts the main text quotes.

The main text reports p=.001 for the contrast in the primary interval model and
p=.033 for the contrast in the mixture; neither had a counterpart in the
appendix.  Both are computed here with the rule used elsewhere in the package,
p = (#{|v - mean(v)| >= |point|} + 1) / (B + 1).
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys
import os
import math
import time
import argparse
import numpy as np
import pandas as pd
from scipy import optimize, special
sys.stdout.reconfigure(encoding="utf-8")

PKG = (_PKGROOT)
Y15 = os.path.join(PKG, "20260715")
SUB = os.path.join(Y15, "paper_submission_20260721")
FA = _REF
OUT = _OUTDIR
for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(SUB)
import analyze_pwf_ci_20260715 as prereg          # noqa: E402
import interval_pwf_model as ipm                            # noqa: E402
import normalized_interval_pwf_model as normalized          # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--boot", type=int, default=2000)
args = ap.parse_args()


def bp(v, point):
    v = np.asarray(v, float)
    return (np.sum(np.abs(v - v.mean()) >= abs(point)) + 1) / (len(v) + 1)


print("=== mixture model, from the saved draws of 20_mixture_full_table.py ===")
dr = pd.read_csv(os.path.join(OUT, "mixture_full_draws.csv"))
pt = {"dlog_gamma": -0.24523474072643123, "dgamma": -0.17201216102883943,
      "dpi": 0.12530884844133944}
for k, v in pt.items():
    print("  %-12s point %+.4f  B=%d  bootstrap p = %.4f"
          % (k, v, len(dr), bp(dr[k], v)))

print("\n=== primary interval model, fresh bootstrap saving the draws ===")
_s, cpwf, _c = prereg.load_clean_data()[:3]
tasks = cpwf.copy()
tasks["canonical_task_id"] = tasks["task_id"]
specs = pd.DataFrame([{"canonical_task_id": k, "probability": p, "high": h, "low": lo}
                      for k, (p, h, lo) in ipm.TASK_SPECS.items()])
tasks = tasks.merge(specs, on="canonical_task_id", how="left", validate="many_to_one")
tasks["condition_index"] = tasks["task_mode"].map(ipm.CONDITION_INDEX)
for c in ("switch_lower", "switch_upper"):
    tasks[c] = pd.to_numeric(tasks[c], errors="coerce")

TINY = np.log(np.finfo(float).tiny)
B0 = ([(math.log(.10), math.log(3.))]
      + [(math.log(.05), math.log(5.))] * 6
      + [(math.log(.002), math.log(1.))] * 3)
S0 = np.array([math.log(1.10), math.log(.71), math.log(.48), math.log(.58),
               math.log(1.06), math.log(.97), math.log(1.04),
               math.log(.17), math.log(.20), math.log(.19)])
OPT = {"maxiter": 20000, "maxfun": 60000, "ftol": 1e-15, "gtol": 1e-10, "eps": 1e-6}


def nll(theta, dat):
    rho = math.exp(theta[0])
    gam, dl, sg = np.exp(theta[1:4]), np.exp(theta[4:7]), np.exp(theta[7:10])
    c = dat.condition
    g, d_, s = gam[c], dl[c], sg[c]
    w = np.exp(-d_ * np.power(-np.log(dat.probability), g))
    eu = w * np.power(dat.high, rho) + (1 - w) * np.where(
        dat.low > 0, np.power(dat.low, rho), 0.0)
    ce = np.power(np.maximum(eu, np.finfo(float).tiny), 1.0 / rho)
    z = (ce - dat.low) / (dat.high - dat.low)
    v = np.empty(dat.n)
    b, a, bl = dat.status == 0, dat.status == 1, dat.status == 2
    if b.any():
        v[b] = normalized.source.log_interval_probability(
            (dat.lower_z[b] - z[b]) / s[b], (dat.upper_z[b] - z[b]) / s[b])
    if a.any():
        v[a] = special.log_ndtr(-(dat.lower_z[a] - z[a]) / s[a])
    if bl.any():
        v[bl] = special.log_ndtr((dat.upper_z[bl] - z[bl]) / s[bl])
    v = np.maximum(v, TINY)
    if not np.isfinite(v).all():
        return 1e100
    return -float(v.sum())


def fit(dat):
    best = None
    for j in range(3):
        st = S0.copy() if j == 0 else S0 + np.random.default_rng(
            100 + j).normal(0, .15, 10)
        st = np.clip(st, [b[0] for b in B0], [b[1] for b in B0])
        r = optimize.minimize(nll, st, args=(dat,), method="L-BFGS-B",
                              bounds=B0, options=OPT)
        if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
            best = r
    g = np.exp(best.x[1:4])
    return g[1] - g[0], math.log(g[1] / g[0])


t0 = time.time()
point_lvl, point_log = fit(normalized.to_data(tasks))
print("  point: level %+.4f   log %+.4f" % (point_lvl, point_log))
ids = tasks.student_id.unique()
IDX = {i: np.flatnonzero(tasks.student_id.to_numpy() == i) for i in ids}
rs = np.random.default_rng(4242)
lv, lg = [], []
for b in range(args.boot):
    pick = rs.choice(ids, len(ids), replace=True)
    v = np.concatenate([IDX[i] for i in pick])
    try:
        a_, b_ = fit(normalized.to_data(tasks.iloc[v]))
        lv.append(a_)
        lg.append(b_)
    except Exception:
        pass
    if (b + 1) % 500 == 0:
        print("  boot %d/%d (%.0f s)" % (b + 1, args.boot, time.time() - t0),
              flush=True)
pd.DataFrame({"dgamma": lv, "dlog": lg}).to_csv(
    os.path.join(OUT, "primary_contrast_draws.csv"), index=False)
print("\n  level contrast %+.4f  B=%d  95%% CI [%+.4f, %+.4f]  bootstrap p = %.4f"
      % (point_lvl, len(lv), np.percentile(lv, 2.5), np.percentile(lv, 97.5),
         bp(lv, point_lvl)))
print("  log   contrast %+.4f  B=%d  95%% CI [%+.4f, %+.4f]  bootstrap p = %.4f"
      % (point_log, len(lg), np.percentile(lg, 2.5), np.percentile(lg, 97.5),
         bp(lg, point_log)))
print("  smallest attainable p at B=%d is %.5f" % (len(lv), 1.0 / (len(lv) + 1)))
print("total %.0f s" % (time.time() - t0))
