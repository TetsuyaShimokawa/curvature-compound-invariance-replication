# -*- coding: utf-8 -*-
"""Stage 4: is the A-bias explained by objective EV?  Regressions with cluster inference."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
OUT = _OUTDIR
rng = np.random.default_rng(20260805)

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
dep = d[d.departure == 1].copy()

print("=" * 96)
print("F. Inside the |eta4| strata, what is e4 doing?  (is the eta4 result just e4 leaking?)")
rows = []
for c in (0.05, 0.10, 0.15, 0.20, 0.30, 99):
    s = dep[dep.eta4.abs() <= c]
    rows.append((c, len(s), s.chooseA.mean(), s.e4.mean(), s.e4.median(), (s.e4 > 0).mean()))
print(pd.DataFrame(rows, columns=["|eta4|<=", "n", "pi_A", "mean e4", "med e4", "share e4>0"])
      .to_string(index=False, float_format=lambda v: "%.4f" % v))

print("\n" + "=" * 96)
print("G. Cross-classify: choice by sign(e4) x sign(eta4)")
dd = dep[(np.sign(dep.e4) != 0) & (np.sign(dep.eta4) != 0)].copy()
dd["ce4"] = np.where(dd.e4 > 0, "e4>0", "e4<0")
dd["cet"] = np.where(dd.eta4 > 0, "eta4>0", "eta4<0")
g = dd.groupby(["ce4", "cet"]).agg(n=("chooseA", "size"), piA=("chooseA", "mean"))
print(g.to_string(float_format=lambda v: "%.4f" % v))


def cluster_logit(sub, xcols, B=4000):
    """logit of chooseA on xcols (with intercept); participant cluster bootstrap."""
    import statsmodels.api as sm
    X = sm.add_constant(sub[xcols].astype(float), has_constant="add")
    y = sub.chooseA.values.astype(float)
    base = sm.Logit(y, X).fit(disp=0)
    coefs = base.params.values
    groups = [gg for _, gg in sub.groupby("student_id")]
    n = len(groups)
    draws = np.full((B, len(coefs)), np.nan)
    for b in range(B):
        idx = rng.integers(0, n, n)
        sb = pd.concat([groups[i] for i in idx], ignore_index=True)
        if sb.chooseA.nunique() < 2:
            continue
        try:
            Xb = sm.add_constant(sb[xcols].astype(float), has_constant="add")
            draws[b] = sm.Logit(sb.chooseA.values.astype(float), Xb).fit(disp=0).params.values
        except Exception:
            continue
    ok = ~np.isnan(draws[:, 0])
    draws = draws[ok]
    lo, hi = np.percentile(draws, [2.5, 97.5], axis=0)
    # bootstrap two-sided p for H0: coef = 0 (null-centred)
    ps = []
    for j in range(len(coefs)):
        cen = draws[:, j] - draws[:, j].mean()
        ps.append((np.sum(np.abs(cen) >= abs(coefs[j])) + 1) / (len(cen) + 1))
    return pd.DataFrame({"term": ["const"] + xcols, "coef": coefs,
                         "ci_lo": lo, "ci_hi": hi, "boot_p": ps,
                         "B_ok": len(draws)})


print("\n" + "=" * 96)
print("H. Logit of Pr(choose A | departure).  Intercept = log-odds at the covariate zero point.")
for spec in (["e4"], ["eta4"], ["e4", "eta4"]):
    r = cluster_logit(dep, spec)
    r["implied_piA_at_0"] = np.nan
    r.loc[0, "implied_piA_at_0"] = 1 / (1 + np.exp(-r.loc[0, "coef"]))
    print("\n  --- covariates: %s ---" % spec)
    print(r.to_string(index=False, float_format=lambda v: "%.4f" % v))

print("\n" + "=" * 96)
print("I. Same on the DEPARTURE indicator (all 375) to connect with the paper's own GEE")
r = cluster_logit(d.assign(chooseA=d.departure), ["e4"])
print(r.to_string(index=False, float_format=lambda v: "%.4f" % v))
d2 = d.assign(chooseA=d.departure)
d2["abs_e4"] = d2.e4.abs()
r = cluster_logit(d2, ["abs_e4"])
r["implied"] = 1 / (1 + np.exp(-r.coef))
print("\n  |e4| version (paper's estimand: intercept -> departure prob at |e4|=0)")
print(r.to_string(index=False, float_format=lambda v: "%.4f" % v))
d2["abs_eta4"] = d2.eta4.abs()
r = cluster_logit(d2, ["abs_eta4"])
r["implied"] = 1 / (1 + np.exp(-r.coef))
print("\n  |eta4| version")
print(r.to_string(index=False, float_format=lambda v: "%.4f" % v))
