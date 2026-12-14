# -*- coding: utf-8 -*-
"""The calibration assumes participants report indifference when |eta4| < tau.
That rule implies departure rises with |eta4|. It does not, with the CE-module
delta/rho. Does it hold once eta4 is built from the delta/rho the CI module
itself implies?"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import os
import sys
import numpy as np
import pandas as pd
import statsmodels.api as sm
sys.stdout.reconfigure(encoding="utf-8")
OUT = _OUTDIR

GAM = 0.710266
d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
d["dep"] = (d.resp != 0).astype(int)
L = lambda pr: -np.log(pr.astype(float))


def eta4_of(dr, gam=GAM):
    return dr * (L(d.sn) ** gam - L(d.rn) ** gam) - np.log(d.y_prime / d.x_prime)


ids = d.student_id.to_numpy()
uniq = np.unique(ids)
IDX = {i: np.flatnonzero(ids == i) for i in uniq}
rng = np.random.default_rng(11)


def clustered_logit(x, y, B=2000):
    X = sm.add_constant(np.asarray(x, float))
    try:
        b0 = sm.Logit(y, X).fit(disp=0).params
    except Exception:
        return None
    draws = []
    for _ in range(B):
        pick = rng.choice(uniq, len(uniq), replace=True)
        idx = np.concatenate([IDX[i] for i in pick])
        try:
            draws.append(sm.Logit(y[idx], X[idx]).fit(disp=0).params)
        except Exception:
            pass
    D = np.array(draws)
    lo, hi = np.percentile(D[:, 1], [2.5, 97.5])
    cen = D[:, 1] - D[:, 1].mean()
    p = (np.sum(np.abs(cen) >= abs(b0[1])) + 1) / (len(D) + 1)
    return b0[1], lo, hi, p


print("=" * 84)
print("Departure regressed on |eta4|, under alternative delta/rho")
print("%-28s %9s %18s %8s" % ("delta/rho", "coef", "95% CI", "p"))
for lab, dr in (("0.890  (CE module)", 0.8898),
                ("1.482  (CI module implied)", 1.4821),
                ("1.449  (eta4 mean zero)", 1.4492)):
    e = eta4_of(dr).abs().to_numpy()
    r = clustered_logit(e, d.dep.to_numpy())
    if r:
        print("%-28s %+9.4f  [%+.3f, %+.3f] %8.4f" % (lab, r[0], r[1], r[2], r[3]))

print("\n  reference: |e4| (objective expected value)")
r = clustered_logit(d.e4.abs().to_numpy(), d.dep.to_numpy())
print("%-28s %+9.4f  [%+.3f, %+.3f] %8.4f" % ("|e4|", r[0], r[1], r[2], r[3]))

print("\n" + "=" * 84)
print("Departure rate by quintile of |eta4| built with delta/rho = 1.482")
e = eta4_of(1.4821).abs()
q = pd.qcut(e, 5, labels=False)
for k in range(5):
    m = q == k
    print("   Q%d  [%.3f, %.3f]  n=%3d  depart %.3f"
          % (k + 1, e[m].min(), e[m].max(), m.sum(), d.dep[m].mean()))

print("\n" + "=" * 84)
print("Same, restricted to trials where the two measures disagree most")
big = (d.e4.abs() < d.e4.abs().median())
print("  within trials with SMALL |e4| (n=%d):" % big.sum())
q2 = pd.qcut(e[big], 3, labels=False)
for k in range(3):
    m = q2 == k
    print("     T%d |eta4| [%.3f, %.3f] n=%3d  depart %.3f"
          % (k + 1, e[big][m].min(), e[big][m].max(), m.sum(),
             d.dep[big][m].mean()))
