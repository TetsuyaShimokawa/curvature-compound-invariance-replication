# -*- coding: utf-8 -*-
"""Tremble test, done properly: log-space mixture on the package likelihood.

   log p = logaddexp( log(1-pi_c) + log P_normal , log(pi_c) + log(uniform mass) )

R2 for the paper: does the cognitive-load effect on gamma survive allowing load to raise
the rate of pure random responding?
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, math, time, argparse, numpy as np, pandas as pd
from scipy import optimize, special, stats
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

ap = argparse.ArgumentParser()
ap.add_argument("--boot", type=int, default=300)
ap.add_argument("--starts", type=int, default=12)
args = ap.parse_args()

_s, pwf, _ci, _c, _t = prereg.load_clean_data()
tasks = pwf.copy(); tasks["canonical_task_id"] = tasks["task_id"]
specs = pd.DataFrame([{"canonical_task_id": k, "probability": p, "high": h, "low": lo}
                      for k, (p, h, lo) in ipm.TASK_SPECS.items()])
tasks = tasks.merge(specs, on="canonical_task_id", how="left", validate="many_to_one")
tasks["condition_index"] = tasks["task_mode"].map(ipm.CONDITION_INDEX)
for c in ("switch_lower", "switch_upper"):
    tasks[c] = pd.to_numeric(tasks[c], errors="coerce")
SID = tasks.student_id.to_numpy()
print("tasks %d  people %d" % (len(tasks), tasks.student_id.nunique()))

TINY = np.log(np.finfo(float).tiny)


def prep(dat):
    """log of the uniform-component mass for each observation, in normalized z space."""
    u = np.empty(dat.n)
    b = dat.status == 0; a = dat.status == 1; bl = dat.status == 2
    u[b] = np.clip(dat.upper_z[b] - dat.lower_z[b], 1e-12, 1.0)
    u[a] = np.clip(1.0 - dat.lower_z[a], 1e-12, 1.0)
    u[bl] = np.clip(dat.upper_z[bl], 1e-12, 1.0)
    return np.log(u)


def nll(theta, dat, logu, tremble):
    rho = math.exp(theta[0]); gam = np.exp(theta[1:4])
    dl = np.exp(theta[4:7]); sg = np.exp(theta[7:10])
    c = dat.condition
    g = gam[c]; d = dl[c]; s = sg[c]
    w = np.exp(-d * np.power(-np.log(dat.probability), g))
    eu = w * np.power(dat.high, rho) + (1 - w) * np.where(dat.low > 0, np.power(dat.low, rho), 0.0)
    ce = np.power(np.maximum(eu, np.finfo(float).tiny), 1.0 / rho)
    z = (ce - dat.low) / (dat.high - dat.low)
    v = np.empty(dat.n)
    b = dat.status == 0; a = dat.status == 1; bl = dat.status == 2
    if b.any():
        v[b] = normalized.source.log_interval_probability((dat.lower_z[b] - z[b]) / s[b],
                                                          (dat.upper_z[b] - z[b]) / s[b])
    if a.any():
        v[a] = special.log_ndtr(-(dat.lower_z[a] - z[a]) / s[a])
    if bl.any():
        v[bl] = special.log_ndtr((dat.upper_z[bl] - z[bl]) / s[bl])
    v = np.maximum(v, TINY)
    if tremble:
        lp = special.log_expit(theta[10:13])[c]          # log pi
        l1 = special.log_expit(-theta[10:13])[c]         # log(1-pi)
        v = np.logaddexp(l1 + v, lp + logu)
    if not np.isfinite(v).all():
        return 1e100
    return -float(v.sum())


B0 = [(math.log(.10), math.log(3.))] + [(math.log(.05), math.log(5.))] * 3 + \
     [(math.log(.05), math.log(5.))] * 3 + [(math.log(.002), math.log(1.))] * 3
BT = B0 + [(-9.0, 1.5)] * 3
S0 = np.array([math.log(1.10), math.log(.71), math.log(.48), math.log(.58),
               math.log(1.06), math.log(.97), math.log(1.04),
               math.log(.17), math.log(.20), math.log(.19), -3.0, -3.0, -3.0])
OPT = {"maxiter": 20000, "maxfun": 60000, "ftol": 1e-15, "gtol": 1e-10, "eps": 1e-6}
PI0 = (0.002, 0.01, 0.04, 0.10, 0.20, 0.35)


def fit(dat, logu, tremble, seed, nstart):
    rs = np.random.default_rng(seed); bnd = BT if tremble else B0
    k = 13 if tremble else 10
    best = None
    starts = []
    if tremble:
        for p0 in PI0:
            s = S0.copy(); s[10:13] = math.log(p0 / (1 - p0)); starts.append(s)
    else:
        starts.append(S0[:10].copy())
    while len(starts) < max(nstart, len(starts)):
        starts.append(starts[len(starts) % (len(PI0) if tremble else 1)] + rs.normal(0, .2, k))
    for st in starts[:max(nstart, len(PI0) if tremble else 1)]:
        st = np.clip(st, [b[0] for b in bnd], [b[1] for b in bnd])
        try:
            r = optimize.minimize(nll, st, args=(dat, logu, tremble), method="L-BFGS-B",
                                  bounds=bnd, options=OPT)
        except Exception:
            continue
        if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
            best = r
    return best


def rep(x, tremble):
    g = np.exp(x[1:4]); s = np.exp(x[7:10])
    pi = special.expit(x[10:13]) if tremble else np.zeros(3)
    return dict(g_ncp=g[0], g_tp=g[1], g_nmp=g[2],
                dgamma=g[1] - g[0], dlog=math.log(g[1] / g[0]),
                s_ncp=s[0], s_tp=s[1], s_nmp=s[2],
                pi_ncp=pi[0], pi_tp=pi[1], pi_nmp=pi[2], rho=math.exp(x[0]))


dat = normalized.to_data(tasks); logu = prep(dat)
t0 = time.time(); pts = {}
for tr in (False, True):
    f = fit(dat, logu, tr, 11, args.starts)
    r = rep(f.x, tr); r["nll"] = f.fun; r["nit"] = f.nit
    pts["tremble" if tr else "baseline"] = r
    print("[%-8s] nll=%.4f nit=%d | gamma %.4f/%.4f/%.4f  dlog=%+.4f | sigma %.4f/%.4f/%.4f | "
          "pi %.4f/%.4f/%.4f" % ("tremble" if tr else "base", f.fun, f.nit,
                                 r["g_ncp"], r["g_tp"], r["g_nmp"], r["dlog"],
                                 r["s_ncp"], r["s_tp"], r["s_nmp"],
                                 r["pi_ncp"], r["pi_tp"], r["pi_nmp"]), flush=True)
lr = 2 * (pts["baseline"]["nll"] - pts["tremble"]["nll"])
print("\nLR (3 df): %.3f  p=%.4g" % (lr, 1 - stats.chi2.cdf(lr, 3)))
print("load effect  baseline %+.4f  ->  tremble %+.4f   (retained %.0f%%)"
      % (pts["baseline"]["dlog"], pts["tremble"]["dlog"],
         100 * pts["tremble"]["dlog"] / pts["baseline"]["dlog"]))

ids = np.unique(SID); IDX = {i: np.flatnonzero(SID == i) for i in ids}
rs = np.random.default_rng(31337); rows = []
for b in range(args.boot):
    pick = rs.choice(ids, len(ids), replace=True)
    idx = np.concatenate([IDX[i] for i in pick])
    sub = normalized.to_data(tasks.iloc[idx]); lu = prep(sub)
    f = fit(sub, lu, True, 5000 + b, 3)
    if f is not None and np.isfinite(f.fun):
        rows.append(rep(f.x, True))
dr = pd.DataFrame(rows); dr.to_csv(os.path.join(OUT, "tremble2_draws.csv"), index=False)
print("\n=== tremble model, participant bootstrap (%d ok) ===" % len(dr))
for col in ("dlog", "dgamma", "g_ncp", "g_tp", "pi_ncp", "pi_tp", "pi_nmp", "s_ncp", "s_tp"):
    v = dr[col].to_numpy(float); pt = pts["tremble"][col]
    p = (np.sum(np.abs(v - v.mean()) >= abs(pt)) + 1) / (len(v) + 1)
    print("  %-7s point %+.4f  95%% CI [%+.4f, %+.4f]  boot p=%.4f"
          % (col, pt, np.percentile(v, 2.5), np.percentile(v, 97.5), p))
d = dr.pi_tp - dr.pi_ncp
print("\n  pi_tp - pi_ncp: point %+.4f  95%% CI [%+.4f, %+.4f]"
      % (pts["tremble"]["pi_tp"] - pts["tremble"]["pi_ncp"],
         np.percentile(d, 2.5), np.percentile(d, 97.5)))
pd.DataFrame(pts).T.to_csv(os.path.join(OUT, "tremble2_points.csv"))
print("\ntotal %.0f s" % (time.time() - t0))
