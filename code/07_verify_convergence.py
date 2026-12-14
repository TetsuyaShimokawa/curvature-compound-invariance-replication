# -*- coding: utf-8 -*-
"""Did the 2x2 fits actually converge? Refit with a usable finite-difference step."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, math, numpy as np, pandas as pd
from scipy import optimize, special
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 60)

PKG = _PKGROOT
Y15 = os.path.join(PKG, "20260715"); SUB = os.path.join(Y15, "paper_submission_20260721")
FA = _REF
OUT = _OUTDIR
for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(SUB)
import analyze_pwf_ci_20260715 as prereg
import interval_pwf_model as ipm
import normalized_interval_pwf_model as normalized

_s, pwf, ci_raw, _c, _t = prereg.load_clean_data()
tasks = pwf.copy(); tasks["canonical_task_id"] = tasks["task_id"]
specs = pd.DataFrame([{"canonical_task_id": k, "probability": p, "high": h, "low": lo}
                      for k, (p, h, lo) in ipm.TASK_SPECS.items()])
tasks = tasks.merge(specs, on="canonical_task_id", how="left", validate="many_to_one")
tasks["condition_index"] = tasks["task_mode"].map(ipm.CONDITION_INDEX)
for c in ("switch_lower", "switch_upper"):
    tasks[c] = pd.to_numeric(tasks[c], errors="coerce")
sat = ci_raw.assign(b=ci_raw.ci_satisfied.astype(str).str.lower().isin(["t", "true", "1"]))
people = sat.groupby("student_id", as_index=False).agg(ci_consistent_responses=("b", "sum"))
base = normalized.to_data(tasks)
COND = base.condition; CP = (COND != 0).astype(float)


def nll(theta, dat, group, cp, with_inter=True):
    rho = math.exp(theta[0]); gam = np.exp(theta[1:4])
    gsh, gin = theta[4], (theta[5] if with_inter else 0.0)
    del_ = np.exp(theta[6:9]); dsh = theta[9]; din = theta[10] if with_inter else 0.0
    sig = np.exp(theta[11:14])
    g = gam[dat.condition] * np.exp(gsh * group + gin * group * cp)
    dd = del_[dat.condition] * np.exp(dsh * group + din * group * cp)
    w = np.exp(-dd * np.power(-np.log(dat.probability), g))
    eu = w * np.power(dat.high, rho) + (1 - w) * np.where(dat.low > 0, np.power(dat.low, rho), 0.0)
    ce = np.power(np.maximum(eu, np.finfo(float).tiny), 1.0 / rho)
    z = (ce - dat.low) / (dat.high - dat.low); s = sig[dat.condition]
    v = np.empty(dat.n)
    b = dat.status == 0; a = dat.status == 1; bl = dat.status == 2
    if b.any():
        v[b] = normalized.source.log_interval_probability((dat.lower_z[b] - z[b]) / s[b],
                                                          (dat.upper_z[b] - z[b]) / s[b])
    if a.any():
        v[a] = special.log_ndtr(-(dat.lower_z[a] - z[a]) / s[a])
    if bl.any():
        v[bl] = special.log_ndtr((dat.upper_z[bl] - z[bl]) / s[bl])
    return 1e100 if not np.isfinite(v).all() else -float(v.sum())


BOUNDS = [(math.log(.10), math.log(3.))] + [(math.log(.05), math.log(5.))] * 3 + \
         [(-2., 2.)] * 2 + [(math.log(.05), math.log(5.))] * 3 + [(-2., 2.)] * 2 + \
         [(math.log(.002), math.log(1.))] * 3
S0 = np.array([math.log(1.10), math.log(.71), math.log(.48), math.log(.58), 0., 0.,
               math.log(1.06), math.log(.97), math.log(1.04), 0., 0.,
               math.log(.17), math.log(.20), math.log(.19)])

print("%-6s %-4s %-9s %10s %6s %8s %9s %9s %9s" %
      ("model", "thr", "opts", "nll", "nit", "g_shift", "gam_ncp", "gam_tp", "load"))
res = []
for with_inter in (False, True):
    for thr in (1, 2, 3):
        gm = (people.set_index("student_id").ci_consistent_responses >= thr).astype(float)
        group = tasks.student_id.map(gm).to_numpy(float)
        for tag, opt in (("OLD", {"maxiter": 4000, "ftol": 1e-12}),
                         ("FIXED", {"maxiter": 20000, "maxfun": 60000, "ftol": 1e-15,
                                    "gtol": 1e-10, "eps": 1e-6})):
            best, nit = None, 0
            rs = np.random.default_rng(4242 + thr)
            for k in range(8 if tag == "FIXED" else 8):
                st = S0 if k == 0 else np.clip(S0 + rs.normal(0, .15, 14),
                                               [b[0] for b in BOUNDS], [b[1] for b in BOUNDS])
                r = optimize.minimize(nll, st, args=(base, group, CP, with_inter),
                                      method="L-BFGS-B", bounds=BOUNDS, options=opt)
                if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
                    best, nit = r, r.nit
            g = np.exp(best.x[1:4])
            load = math.log(g[1] / g[0])
            print("%-6s %-4d %-9s %10.4f %6d %8.4f %9.4f %9.4f %9.4f" %
                  ("inter" if with_inter else "main", thr, tag, best.fun, nit,
                   best.x[4], g[0], g[1], load))
            res.append(dict(model="inter" if with_inter else "main", thr=thr, opt=tag,
                            nll=best.fun, nit=nit, b=best.x[4], c=best.x[5] if with_inter else np.nan,
                            gam_ncp=g[0], gam_tp=g[1], load=load))
pd.DataFrame(res).to_csv(os.path.join(OUT, "verify2x2.csv"), index=False)
