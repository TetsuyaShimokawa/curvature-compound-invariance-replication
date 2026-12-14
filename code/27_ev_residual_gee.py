# -*- coding: utf-8 -*-
"""Stage 6: Section 4.3 of the main text, end to end.

The departure indicator is regressed on the absolute objective expected-value
residual |e4|, on the absolute axiom residual |eta4|, and on both jointly.

Section E of the Online Appendix describes the departure model as a logistic
generalized estimating equation containing |e4|, indicators for trial position,
an indicator for N = 3 and an indicator for high stakes, with an exchangeable
working correlation and participant-level robust standard errors, and states
that reported probabilities are marginal predictions averaged over the observed
distribution of the remaining covariates.  That specification is estimated here
as `GEE with controls`.

Two further estimators are reported for comparison, because the specifications
containing |eta4| have been quoted from a plain logit with a participant-cluster
bootstrap and no controls:

  `GEE, no controls`      the same GEE without the position, N and stake terms
  `cluster bootstrap`     plain logit with a participant-cluster bootstrap

Running this script makes every number quoted in Section 4.3 reproducible and
shows which estimator each one comes from."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd                            # noqa: E402
import statsmodels.api as sm                                         # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
OUT = _OUTDIR
rng = np.random.default_rng(20261008)
B = int(os.environ.get("BOOT", "4000"))

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
d["abs_e4"] = d.e4.abs()
d["abs_eta4"] = d.eta4.abs()
d["n3"] = (d.n == 3).astype(float)
d["high"] = (d.amount_multiplier > 1).astype(float)
TPOS = pd.get_dummies(d.trial.astype(int), prefix="t", drop_first=True).astype(float)
y = d.departure.values.astype(float)
CTRL = ["n3", "high"]

print("=" * 96)
print("N. Section 4.3: departure on the objective and the axiom residual")
print("=" * 96)
print(f"  trials {len(d)}  participants {d.student_id.nunique()}  "
      f"departure rate {d.departure.mean():.4f}")
print("\n  Correlation between the two residuals")
print(f"    corr(e4, eta4)     = {d.e4.corr(d.eta4):+.4f}")
print(f"    corr(|e4|, |eta4|) = {d.abs_e4.corr(d.abs_eta4):+.4f}")


def design(cols, controls):
    parts = [d[cols]]
    if controls:
        parts += [d[CTRL], TPOS]
    return sm.add_constant(pd.concat(parts, axis=1), has_constant="add")


def gee(cols, controls):
    X = design(cols, controls)
    m = sm.GEE(y, X, groups=d.student_id.values,
               family=sm.families.Binomial(),
               cov_struct=sm.cov_struct.Exchangeable()).fit()
    X0 = X.copy()
    for c in cols:
        X0[c] = 0.0
    marg = float(np.mean(1 / (1 + np.exp(-X0.values @ m.params.values))))
    r = pd.DataFrame({"term": list(X.columns), "coef": m.params.values,
                      "robust_se": m.bse.values, "p": m.pvalues.values})
    r = r[r.term.isin(["const"] + cols)].reset_index(drop=True)
    return r, float(m.cov_struct.dep_params), marg


def boot(cols):
    X = design(cols, False)
    base = sm.Logit(y, X).fit(disp=0)
    g = [gg for _, gg in d.groupby("student_id")]
    n = len(g)
    dr = np.full((B, X.shape[1]), np.nan)
    for b in range(B):
        sb = pd.concat([g[i] for i in rng.integers(0, n, n)], ignore_index=True)
        if sb.departure.nunique() < 2:
            continue
        try:
            Xb = sm.add_constant(sb[cols].astype(float), has_constant="add")
            dr[b] = sm.Logit(sb.departure.values.astype(float),
                             Xb).fit(disp=0).params.values
        except Exception:
            continue
    dr = dr[~np.isnan(dr[:, 0])]
    lo, hi = np.percentile(dr, [2.5, 97.5], axis=0)
    p = [(np.sum(np.abs(dr[:, j] - dr[:, j].mean())
                 >= abs(base.params.values[j])) + 1) / (len(dr) + 1)
         for j in range(X.shape[1])]
    pr = 1.0 / (1.0 + np.exp(-dr[:, 0]))
    r = pd.DataFrame({"term": list(X.columns), "coef": base.params.values,
                      "ci_lo": lo, "ci_hi": hi, "boot_p": p})
    return r, (1 / (1 + np.exp(-base.params.values[0])),
               np.percentile(pr, 2.5), np.percentile(pr, 97.5))


rows = []
for cols in (["abs_e4"], ["abs_eta4"], ["abs_e4", "abs_eta4"]):
    print(f"\n{'=' * 96}\n  covariates: {cols}\n{'=' * 96}")

    r, alpha, marg = gee(cols, True)
    print(f"\n  GEE with controls (position, N=3, high stakes), "
          f"working correlation {alpha:.4f}")
    print(r.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(f"    marginal departure probability at zero: {marg:.4f}")
    for _, x in r.iterrows():
        rows.append(("GEE with controls", "+".join(cols), x.term, x.coef,
                     x.robust_se, x.p, marg))

    r2, alpha2, marg2 = gee(cols, False)
    print(f"\n  GEE, no controls, working correlation {alpha2:.4f}")
    print(r2.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(f"    marginal departure probability at zero: {marg2:.4f}")
    for _, x in r2.iterrows():
        rows.append(("GEE no controls", "+".join(cols), x.term, x.coef,
                     x.robust_se, x.p, marg2))

    r3, (p0, plo, phi) = boot(cols)
    print(f"\n  Cluster bootstrap, no controls (B={B})")
    print(r3.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(f"    departure probability at zero: {p0:.4f} [{plo:.4f},{phi:.4f}]")
    for _, x in r3.iterrows():
        rows.append(("cluster bootstrap", "+".join(cols), x.term, x.coef,
                     np.nan, x.boot_p, p0))

pd.DataFrame(rows, columns=["estimator", "spec", "term", "coef", "robust_se",
                            "p", "prob_at_zero"]).to_csv(
    os.path.join(OUT, "ev_residual_section43.csv"), index=False)
print("\n  wrote ev_residual_section43.csv")

print("\n" + "=" * 96)
print("O. Raw departure rates in bands of |e4| near zero (no model)")
print("=" * 96)
rows = []
for t in (0.02, 0.05, 0.10):
    s = d[d.abs_e4 <= t]
    rows.append((f"|e4| <= {t:.2f}", len(s), s.departure.mean()))
print(pd.DataFrame(rows, columns=["band", "n", "departure rate"])
      .to_string(index=False, float_format=lambda v: f"{v:.4f}"))

print("\n" + "=" * 96)
print("P. Mean of the objective expected-value residual")
print("=" * 96)
g = [gg.e4.to_numpy() for _, gg in d.groupby("student_id")]
n = len(g)
bs = np.array([np.concatenate([g[i] for i in rng.integers(0, n, n)]).mean()
               for _ in range(50000)])
print(f"  mean e4 = {d.e4.mean():+.4f}  "
      f"95% CI [{np.percentile(bs, 2.5):+.4f}, {np.percentile(bs, 97.5):+.4f}]")
