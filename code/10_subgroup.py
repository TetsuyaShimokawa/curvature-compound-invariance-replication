# -*- coding: utf-8 -*-
"""Does the calibration conclusion depend on the participants who never use the
middle category? They supply 145 of the 279 departures, so a response style
confined to them would inflate the overall rate."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 220)
OUT = _OUTDIR

GAM = 0.710266
RES = 0.031            # log-money resolution of the elicitation grid

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
d["sat"] = (d.resp == 0).astype(int)
per = d.groupby("student_id").sat.sum()
never = set(per[per == 0].index)
d["never"] = d.student_id.isin(never)

mult = np.sqrt(1.0 + 2.0 * d.n.to_numpy(float) ** (2 * GAM))


def tau_over_sigma(rate, m):
    if not (0 < rate < 1):
        return np.nan
    return brentq(lambda k: np.mean(2 * norm.cdf(k / m) - 1) - rate, 1e-6, 30)


print("=" * 88)
print("A. Who never uses the middle category")
print("  participants never using it : %d of %d" % (len(never), per.size))
print("  trials they contribute      : %d of %d" % (d.never.sum(), len(d)))
print("  departures they contribute  : %d of %d"
      % (d[d.never].eval("resp != 0").sum(), (d.resp != 0).sum()))

print("\n" + "=" * 88)
print("B. Rate and implied tolerance, overall and excluding them")
for lab, sub in (("all 75 participants", d),
                 ("excluding the 29 never-users", d[~d.never])):
    m = np.sqrt(1.0 + 2.0 * sub.n.to_numpy(float) ** (2 * GAM))
    rate = sub.sat.mean()
    k = tau_over_sigma(rate, m)
    print("  %-30s n=%3d  rate=%.4f  tau/sigma=%.4f" % (lab, len(sub), rate, k))
    for sg in (0.204, 0.307):
        print("        sigma=%.3f -> tau=%.4f  -> tau/resolution = %.1fx"
              % (sg, k * sg, k * sg / RES))

print("\n" + "=" * 88)
print("C. Is the elicitation dispersion itself different in the two groups?")
for c in ("eps1", "eps2", "eps3"):
    if c not in d.columns:
        continue
    a = d.loc[~d.never, c] / 1.186308
    b = d.loc[d.never, c] / 1.186308
    print("  %s  users: sd %.4f iqr/1.349 %.4f | never-users: sd %.4f iqr/1.349 %.4f"
          % (c, a.std(), (a.quantile(.75) - a.quantile(.25)) / 1.349,
             b.std(), (b.quantile(.75) - b.quantile(.25)) / 1.349))

print("\n" + "=" * 88)
print("D. |eta4| in the two groups (if a response style, never-users should have")
print("   small |eta4| yet still depart)")
sub = d[d.resp != 0]
for lab, g in (("users", sub[~sub.never]), ("never-users", sub[sub.never])):
    v = g.eta4.abs()
    print("  %-12s n=%3d  median %.4f  share below 0.107 : %.3f"
          % (lab, len(v), v.median(), (v < 0.107).mean()))
allv = d.eta4.abs()
print("  reference: median |eta4| over all trials = %.4f" % allv.median())
