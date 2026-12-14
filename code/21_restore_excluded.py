# -*- coding: utf-8 -*-
"""The three main quantities with the three excluded records restored.

Section A of the online appendix says their inclusion does not change the
conclusions.  Only the |e_4| regression was ever refitted with them.  This
refits the violation rate, the calibration and the load effect on curvature.

Everything is built from the raw files so that the 75- and 78-participant
samples go through identical code; the 75-participant column reproduces the
published numbers, which is the check that the construction is right.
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
from scipy.stats import norm
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 260)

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
ap.add_argument("--bootrate", type=int, default=50000)
args = ap.parse_args()

RAW_CI = os.path.join(Y15, "ci_results_2026-07-15_14.csv")
RAW_PWF = os.path.join(Y15, "pwf_results_2026-07-15_14.csv")
par = pd.read_csv(os.path.join(FA, "primary_point_estimates.csv")).iloc[0]
RHO, GAM, DEL = float(par.rho), float(par.gamma_no_cp), float(par.delta_no_cp)
GRID = 0.031                       # log-money resolution of the twenty-row list

_s, cpwf, cci = prereg.load_clean_data()[:3]
KEEP = set(pd.to_numeric(cpwf.student_id, errors="coerce").dropna().astype("int64"))


def ci_frame(sample):
    d = pd.read_csv(RAW_CI)
    d["student_id"] = pd.to_numeric(d.student_id, errors="coerce").astype("int64")
    if sample == 75:
        d = d[d.student_id.isin(KEEP)].copy()
    for c in ("p", "q", "r", "s", "pn", "qn", "rn", "sn",
              "x", "y", "x_prime", "y_prime", "n"):
        d[c] = pd.to_numeric(d[c], errors="coerce")

    def L(pr):
        return -np.log(pr.astype(float))

    d["eta1"] = (DEL * (L(d.q) ** GAM - L(d.p) ** GAM)) / RHO - np.log(d.y / d.x)
    d["eta2"] = (DEL * (L(d.s) ** GAM - L(d.r) ** GAM)) / RHO - np.log(d.y / d.x)
    d["eta3"] = (DEL * (L(d.qn) ** GAM - L(d.pn) ** GAM)) / RHO \
        - np.log(d.y_prime / d.x_prime)
    d["resp"] = d.choice.map({"X": 1, "Indifferent": 0, "Y": -1})
    return d.reset_index(drop=True)


def pwf_frame(sample):
    d = pd.read_csv(RAW_PWF)
    d["student_id"] = pd.to_numeric(d.student_id, errors="coerce").astype("int64")
    if sample == 75:
        d = d[d.student_id.isin(KEEP)].copy()
    d["canonical_task_id"] = d["task_id"]
    specs = pd.DataFrame([{"canonical_task_id": k, "probability": p,
                           "high": h, "low": lo}
                          for k, (p, h, lo) in ipm.TASK_SPECS.items()])
    d = d.merge(specs, on="canonical_task_id", how="left", validate="many_to_one")
    d["condition_index"] = d["task_mode"].map(ipm.CONDITION_INDEX)
    for c in ("switch_lower", "switch_upper"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.reset_index(drop=True)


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
    for jitter in range(3):
        st = S0.copy() if jitter == 0 else S0 + np.random.default_rng(
            100 + jitter).normal(0, .15, 10)
        st = np.clip(st, [b[0] for b in B0], [b[1] for b in B0])
        r = optimize.minimize(nll, st, args=(dat,), method="L-BFGS-B",
                              bounds=B0, options=OPT)
        if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
            best = r
    g = np.exp(best.x[1:4])
    return {"g_NL": g[0], "g_TP": g[1], "dgamma": g[1] - g[0],
            "dlog": math.log(g[1] / g[0]), "nll": best.fun}


def solve_t(target, nc):
    tot = sum(nc.values())

    def rate(t):
        return sum((c / tot) * (2 * norm.cdf(
            t / math.sqrt(1 + 2 * n ** (2 * GAM))) - 1) for n, c in nc.items())

    lo, hi = 1e-6, 20.0
    for _ in range(200):
        mid = .5 * (lo + hi)
        if rate(mid) < target:
            lo = mid
        else:
            hi = mid
    return mid


t0 = time.time()
res = {}
for sample in (75, 78):
    d = ci_frame(sample)
    ids = d.student_id.unique()
    idx = {i: np.flatnonzero(d.student_id.to_numpy() == i) for i in ids}
    r = (d.resp == 0).mean()

    rs = np.random.default_rng(20260807)
    bs = []
    for _ in range(args.bootrate):
        pick = rs.choice(ids, len(ids), replace=True)
        v = np.concatenate([idx[i] for i in pick])
        bs.append((d.resp.to_numpy()[v] == 0).mean())
    lo, hi = np.percentile(bs, [2.5, 97.5])

    nc = d.n.value_counts().to_dict()
    t = solve_t(r, nc)
    s_iqr = float(np.mean([(d[c].quantile(.75) - d[c].quantile(.25)) / 1.349
                           for c in ("eta1", "eta2", "eta3")]))
    s_sd = float(np.mean([(d[c] - d[c].mean()).std() for c in ("eta1", "eta2", "eta3")]))

    p = pwf_frame(sample)
    dat = normalized.to_data(p)
    pt = fit(dat)
    pids = p.student_id.unique()
    pidx = {i: np.flatnonzero(p.student_id.to_numpy() == i) for i in pids}
    rs2 = np.random.default_rng(4242)
    draws = []
    for b in range(args.boot):
        pick = rs2.choice(pids, len(pids), replace=True)
        v = np.concatenate([pidx[i] for i in pick])
        try:
            draws.append(fit(normalized.to_data(p.iloc[v]))["dgamma"])
        except Exception:
            pass
        if (b + 1) % 500 == 0:
            print("  [%d] boot %d/%d  (%.0f s)"
                  % (sample, b + 1, args.boot, time.time() - t0), flush=True)
    dl, dh = np.percentile(draws, [2.5, 97.5])

    res[sample] = {
        "participants": len(ids), "trials": len(d), "tasks": len(p),
        "rate": r, "rate_lo": lo, "rate_hi": hi,
        "N2": nc.get(2, 0), "N3": nc.get(3, 0),
        "tau_over_sigma": t, "sigma_iqr": s_iqr, "sigma_sd": s_sd,
        "tau_lo": t * s_iqr, "tau_hi": t * s_sd,
        "ratio_lo": t * s_iqr / GRID, "ratio_hi": t * s_sd / GRID,
        "gamma_NL": pt["g_NL"], "gamma_TP": pt["g_TP"],
        "dgamma": pt["dgamma"], "dgamma_lo": dl, "dgamma_hi": dh,
        "dlog": pt["dlog"], "nll": pt["nll"], "boot_ok": len(draws)}
    print("[%d done] %.0f s" % (sample, time.time() - t0), flush=True)

out = pd.DataFrame(res).T
out.to_csv(os.path.join(OUT, "restore_excluded_summary.csv"))
print("\n" + "=" * 78)
print("%-38s %14s %14s" % ("quantity", "75 (published)", "78 (restored)"))
print("-" * 78)
F = [("participants", "%d"), ("trials", "%d"), ("tasks", "%d"),
     ("N2", "%d"), ("N3", "%d"),
     ("rate", "%.4f"), ("rate_lo", "%.4f"), ("rate_hi", "%.4f"),
     ("tau_over_sigma", "%.4f"), ("sigma_iqr", "%.4f"), ("sigma_sd", "%.4f"),
     ("tau_lo", "%.4f"), ("tau_hi", "%.4f"),
     ("ratio_lo", "%.2f"), ("ratio_hi", "%.2f"),
     ("gamma_NL", "%.4f"), ("gamma_TP", "%.4f"),
     ("dgamma", "%.4f"), ("dgamma_lo", "%.4f"), ("dgamma_hi", "%.4f"),
     ("dlog", "%.4f"), ("nll", "%.3f")]
for k, f in F:
    print("%-38s %14s %14s" % (k, f % res[75][k], f % res[78][k]))
print("\nwrote restore_excluded_summary.csv   total %.0f s" % (time.time() - t0))
