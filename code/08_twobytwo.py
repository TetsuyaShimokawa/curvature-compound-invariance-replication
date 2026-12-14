# -*- coding: utf-8 -*-
"""Stage 6: one-stage 2x2 (cognitive load x CI-consistency) on the normalized interval
likelihood, across CI thresholds, with an explicit interaction term."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, math, time, argparse, numpy as np, pandas as pd
from scipy import optimize, special
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 60)

PKG = _PKGROOT
Y15 = os.path.join(PKG, "20260715")
SUB = os.path.join(Y15, "paper_submission_20260721")
FA = _REF
OUT = _OUTDIR
for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(SUB)

import analyze_pwf_ci_20260715 as prereg      # noqa: E402
import interval_pwf_model as ipm                       # noqa: E402
import normalized_interval_pwf_model as normalized     # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--boot", type=int, default=400)
ap.add_argument("--starts", type=int, default=8)
args = ap.parse_args()

# ---- build the 75-participant PWF task frame directly (skip the absent 8-person wave)
_sess, pwf, ci_raw, _c, _t = prereg.load_clean_data()
tasks = pwf.copy()
tasks["canonical_task_id"] = tasks["task_id"]
specs = pd.DataFrame([{"canonical_task_id": k, "probability": p, "high": h, "low": lo}
                      for k, (p, h, lo) in ipm.TASK_SPECS.items()])
tasks = tasks.merge(specs, on="canonical_task_id", how="left", validate="many_to_one")
tasks["condition_index"] = tasks["task_mode"].map(ipm.CONDITION_INDEX)
for c in ("switch_lower", "switch_upper"):
    tasks[c] = pd.to_numeric(tasks[c], errors="coerce")
assert len(tasks) == 900 and tasks.student_id.nunique() == 75
assert tasks[["probability", "high", "low", "condition_index"]].notna().all().all()

sat = ci_raw.assign(b=ci_raw.ci_satisfied.astype(str).str.lower().isin(["t", "true", "1"]))
people = sat.groupby("student_id", as_index=False).agg(ci_consistent_responses=("b", "sum"))
print("tasks %d  people %d" % (len(tasks), len(people)))
print("condition counts:", tasks.condition_index.value_counts().sort_index().to_dict())
print("ci_consistent_responses distribution:",
      people.ci_consistent_responses.value_counts().sort_index().to_dict())

base = normalized.to_data(tasks)
COND = base.condition            # 0 = no CP, 1 = time pressure, 2 = number memory
CP = (COND != 0).astype(float)
SID = tasks.student_id.to_numpy()
NP_ = 13                          # rho, gamma[3], g_shift, g_inter, delta[3], d_shift, d_inter, ... see unpack2


def unpack2(theta):
    rho = math.exp(theta[0])
    gam = np.exp(theta[1:4])
    gsh, gin = theta[4], theta[5]
    del_ = np.exp(theta[6:9])
    dsh, din = theta[9], theta[10]
    sig = np.exp(theta[11:14])
    return rho, gam, gsh, gin, del_, dsh, din, sig


def nll(theta, dat, group, cp, with_inter=True):
    rho, gam, gsh, gin, del_, dsh, din, sig = unpack2(theta)
    if not with_inter:
        gin = 0.0; din = 0.0
    g = gam[dat.condition] * np.exp(gsh * group + gin * group * cp)
    dd = del_[dat.condition] * np.exp(dsh * group + din * group * cp)
    w = np.exp(-dd * np.power(-np.log(dat.probability), g))
    eu = w * np.power(dat.high, rho) + (1 - w) * np.where(dat.low > 0, np.power(dat.low, rho), 0.0)
    ce = np.power(np.maximum(eu, np.finfo(float).tiny), 1.0 / rho)
    z = (ce - dat.low) / (dat.high - dat.low)
    s = sig[dat.condition]
    v = np.empty(dat.n)
    b = dat.status == 0; a = dat.status == 1; bl = dat.status == 2
    if b.any():
        lo = (dat.lower_z[b] - z[b]) / s[b]; hi = (dat.upper_z[b] - z[b]) / s[b]
        v[b] = normalized.source.log_interval_probability(lo, hi)
    if a.any():
        v[a] = special.log_ndtr(-(dat.lower_z[a] - z[a]) / s[a])
    if bl.any():
        v[bl] = special.log_ndtr((dat.upper_z[bl] - z[bl]) / s[bl])
    if not np.isfinite(v).all():
        return 1e100
    return -float(v.sum())


BOUNDS = [(math.log(0.10), math.log(3.0))] + [(math.log(0.05), math.log(5.0))] * 3 + \
         [(-2.0, 2.0)] * 2 + [(math.log(0.05), math.log(5.0))] * 3 + [(-2.0, 2.0)] * 2 + \
         [(math.log(0.002), math.log(1.0))] * 3


def fit(dat, group, cp, seed, n_starts, with_inter=True):
    rs = np.random.default_rng(seed)
    best = None
    base0 = np.array([math.log(1.10),
                      math.log(0.71), math.log(0.48), math.log(0.58), 0.0, 0.0,
                      math.log(1.06), math.log(0.97), math.log(1.04), 0.0, 0.0,
                      math.log(0.17), math.log(0.20), math.log(0.19)])
    for k in range(n_starts):
        st = base0 if k == 0 else base0 + rs.normal(0, 0.15, NP_ + 1)
        st = np.clip(st, [b[0] for b in BOUNDS], [b[1] for b in BOUNDS])
        try:
            r = optimize.minimize(nll, st, args=(dat, group, cp, with_inter),
                                  method="L-BFGS-B", bounds=BOUNDS,
                                  options={"maxiter": 4000, "ftol": 1e-12})
        except Exception:
            continue
        if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
            best = r
    return best


def summarize(theta):
    rho, gam, gsh, gin, del_, dsh, din, sig = unpack2(theta)
    return dict(rho=rho, gamma_ncp=gam[0], gamma_tp=gam[1], gamma_nmp=gam[2],
                g_shift=gsh, g_inter=gin, delta_ncp=del_[0], d_shift=dsh, d_inter=din)


ids = np.unique(SID)
IDX = {i: np.flatnonzero(SID == i) for i in ids}
results, draws_all = [], {}
t0 = time.time()

for with_inter in (False, True):
    tag = "inter" if with_inter else "main"
    for thr in (1, 2, 3, 4):
        grp_map = (people.set_index("student_id").ci_consistent_responses >= thr).astype(float)
        group = tasks.student_id.map(grp_map).to_numpy(float)
        n1 = int(grp_map.sum()); n0 = int((1 - grp_map).sum())
        pt = fit(base, group, CP, 20260807 + thr, args.starts, with_inter=with_inter)
        s = summarize(pt.x)
        rs = np.random.default_rng(90000 + thr + (500 if with_inter else 0))
        rows = []
        for b in range(args.boot):
            pick = rs.choice(ids, len(ids), replace=True)
            idx = np.concatenate([IDX[i] for i in pick])
            sub = normalized.to_data(tasks.iloc[idx])
            fb = fit(sub, group[idx], CP[idx], 700000 + b, 1, with_inter=with_inter)
            if fb is not None and np.isfinite(fb.fun):
                rows.append(summarize(fb.x))
        dr = pd.DataFrame(rows)
        draws_all[(tag, thr)] = dr

        def stat(col, sesoi=None):
            v = dr[col].to_numpy(float)
            lo, hi = np.percentile(v, [2.5, 97.5])
            lo90, hi90 = np.percentile(v, [5.0, 95.0])
            cen = v - v.mean()
            p = (np.sum(np.abs(cen) >= abs(s[col])) + 1) / (len(v) + 1)
            tost = None
            if sesoi is not None:
                tost = bool(lo90 > -sesoi and hi90 < sesoi)
            return lo, hi, p, lo90, hi90, tost

        load = math.log(s["gamma_tp"] / s["gamma_ncp"])
        SESOI = abs(load) / 2.0
        gl, gh, gp, gl90, gh90, gtost = stat("g_shift", SESOI)
        il, ih, ip, il90, ih90, itost = stat("g_inter", SESOI) if with_inter else (np.nan,) * 6
        row = dict(model=tag, threshold=thr, n_consistent=n1, n_inconsistent=n0,
                   gamma_ncp=s["gamma_ncp"], gamma_tp=s["gamma_tp"], gamma_nmp=s["gamma_nmp"],
                   a_load_logratio=load, SESOI=SESOI,
                   b_g_shift=s["g_shift"], b_lo=gl, b_hi=gh, b_p=gp,
                   b_lo90=gl90, b_hi90=gh90, b_TOST_pass=gtost,
                   c_g_inter=s["g_inter"] if with_inter else np.nan,
                   c_lo=il, c_hi=ih, c_p=ip,
                   c_MDE=2.8 * (dr["g_inter"].std() if with_inter else np.nan),
                   d_shift=s["d_shift"], boot_ok=len(dr))
        results.append(row)
        print("[%s] thr>=%d n=%2d/%2d | load=%+.4f | b=%+.4f [%.3f,%.3f] p=%.3f TOST=%s | c=%s  (%.0fs)"
              % (tag, thr, n1, n0, load, s["g_shift"], gl, gh, gp, gtost,
                 ("%+.4f [%.3f,%.3f] p=%.3f" % (s["g_inter"], il, ih, ip)) if with_inter else "-",
                 time.time() - t0), flush=True)

R = pd.DataFrame(results)
R.to_csv(os.path.join(OUT, "twobytwo_thresholds.csv"), index=False)
print("\n=== 2x2 across CI thresholds (one-stage normalized interval likelihood) ===")
print(R.to_string(index=False, float_format=lambda v: "%.4f" % v))
for (tag, thr), dr in draws_all.items():
    dr.to_csv(os.path.join(OUT, "twobytwo_draws_%s_thr%d.csv" % (tag, thr)), index=False)
print("\ntotal %.0f s" % (time.time() - t0))
