# -*- coding: utf-8 -*-
"""Is the load effect a change in curvature, or shrinkage toward the midpoint?

Model S : one common gamma; the deadline shrinks the predicted CE toward 0.5
          z_hat_c = lam_c * z_hat(gamma) + (1 - lam_c) * 0.5,  lam_NL = 1
Model G : lam = 1 throughout; curvature free by condition   (the paper's model)
Both carry the same number of free parameters, so the log likelihoods compare
directly.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import os
import sys
import math
import numpy as np
import pandas as pd
from scipy import optimize, special
sys.stdout.reconfigure(encoding="utf-8")

PKG = (_PKGROOT)
Y15 = os.path.join(PKG, "20260715")
SUB = os.path.join(Y15, "paper_submission_20260721")
FA = _REF
for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(SUB)
import analyze_pwf_ci_20260715 as prereg
import interval_pwf_model as ipm
import normalized_interval_pwf_model as normalized

_s, pwf, _ci, _c, _t = prereg.load_clean_data()
tk = pwf.copy()
tk["canonical_task_id"] = tk["task_id"]
spec = pd.DataFrame([{"canonical_task_id": k, "probability": p, "high": h, "low": lo}
                     for k, (p, h, lo) in ipm.TASK_SPECS.items()])
tk = tk.merge(spec, on="canonical_task_id", how="left", validate="many_to_one")
tk["condition_index"] = tk["task_mode"].map(ipm.CONDITION_INDEX)
for c in ("switch_lower", "switch_upper"):
    tk[c] = pd.to_numeric(tk[c], errors="coerce")
dat = normalized.to_data(tk)
OPT = {"maxiter": 20000, "maxfun": 60000, "ftol": 1e-15, "gtol": 1e-10, "eps": 1e-6}


def loglik(theta, model):
    rho = math.exp(theta[0])
    if model == "G":                      # curvature free, no shrinkage
        gam = np.exp(theta[1:4])[dat.condition]
        dl = math.exp(theta[4])
        lam = np.ones(dat.n)
    else:                                 # one curvature, shrinkage free
        gam = np.full(dat.n, math.exp(theta[1]))
        dl = math.exp(theta[2])
        lam_c = np.array([1.0, special.expit(theta[3]), special.expit(theta[4])])
        lam = lam_c[dat.condition]
    sg = np.exp(theta[5:8])[dat.condition]
    w = np.exp(-dl * np.power(-np.log(dat.probability), gam))
    eu = w * np.power(dat.high, rho) + (1 - w) * np.where(dat.low > 0,
                                                          np.power(dat.low, rho), 0.)
    ce = np.power(np.maximum(eu, np.finfo(float).tiny), 1. / rho)
    z = (ce - dat.low) / (dat.high - dat.low)
    z = lam * z + (1.0 - lam) * 0.5
    v = np.empty(dat.n)
    b = dat.status == 0; a = dat.status == 1; bl = dat.status == 2
    if b.any():
        v[b] = normalized.source.log_interval_probability(
            (dat.lower_z[b] - z[b]) / sg[b], (dat.upper_z[b] - z[b]) / sg[b])
    if a.any():
        v[a] = special.log_ndtr(-(dat.lower_z[a] - z[a]) / sg[a])
    if bl.any():
        v[bl] = special.log_ndtr((dat.upper_z[bl] - z[bl]) / sg[bl])
    return 1e100 if not np.isfinite(v).all() else -float(v.sum())


B = [(math.log(.1), math.log(3.))] + [(math.log(.05), math.log(5.))] * 4 + \
    [(math.log(.002), math.log(1.))] * 3
Bs = [(math.log(.1), math.log(3.))] + [(math.log(.05), math.log(5.))] * 2 + \
     [(-6., 6.)] * 2 + [(math.log(.002), math.log(1.))] * 3
rng = np.random.default_rng(3)

res = {}
for model, bnd, st0 in (
        ("G", B, np.array([math.log(1.1), math.log(.71), math.log(.48), math.log(.58),
                           math.log(1.05), math.log(.17), math.log(.20), math.log(.19)])),
        ("S", Bs, np.array([math.log(1.1), math.log(.71), math.log(1.05),
                            1.0, 1.0, math.log(.17), math.log(.20), math.log(.19)]))):
    best = None
    for k in range(14):
        st = st0 if k == 0 else np.clip(st0 + rng.normal(0, .3, 8),
                                        [x[0] for x in bnd], [x[1] for x in bnd])
        try:
            r = optimize.minimize(loglik, st, args=(model,), method="L-BFGS-B",
                                  bounds=bnd, options=OPT)
        except Exception:
            continue
        if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
            best = r
    res[model] = best
    print("model %s : nll = %.4f   nit=%d   params=8" % (model, best.fun, best.nit))

g = res["G"].x
s = res["S"].x
print("\nModel G (paper's): gamma NL %.4f  TP %.4f  NM %.4f | delta %.4f"
      % (*np.exp(g[1:4]), math.exp(g[4])))
print("Model S (shrinkage): gamma %.4f | delta %.4f | lambda TP %.4f  NM %.4f"
      % (math.exp(s[1]), math.exp(s[2]),
         special.expit(s[3]), special.expit(s[4])))
d = res["S"].fun - res["G"].fun
print("\nlog-likelihood difference (S minus G) : %+.3f" % d)
print("  -> %s fits better by %.2f log-likelihood units"
      % ("curvature (G)" if d > 0 else "SHRINKAGE (S)", abs(d)))
