# -*- coding: utf-8 -*-
"""The reviewer claims a fully internally consistent 'grid noise only' world
(tau = sigma = 0.031) reproduces the observed rate. Check whether that world
also reproduces the observed dispersion of the final residual, which is the
other moment the model must match."""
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
from scipy.stats import norm
sys.stdout.reconfigure(encoding="utf-8")
OUT = _OUTDIR

RHO, GAM = 1.186308, 0.710266
RES = 0.031
d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
for c in ("eps1", "eps2", "eps3", "eps4"):
    d["eta" + c[-1]] = d[c] / RHO
d["sat"] = (d.resp == 0).astype(int)
N = d.n.to_numpy(float)
MULT = np.sqrt(1.0 + 2.0 * N ** (2 * GAM))
RATE = d.sat.mean()


def rate(tau, sigma):
    return float(np.mean(2 * norm.cdf(tau / (sigma * MULT)) - 1))


print("=" * 82)
print("A. The reviewer's 'grid only' world: tau = sigma = %.3f" % RES)
print("   predicted rate                 : %.4f   (observed %.4f)" % (rate(RES, RES), RATE))
print("   -> the RATE is indeed reproduced")

print("\nB. But the same world must also reproduce the spread of eta4")
print("   model sd(eta4) = sigma * sqrt(1+2N^2g) :")
for sg, lab in ((RES, "grid only, sigma=0.031"),
                (0.204, "observed sigma (IQR)"),
                (0.307, "observed sigma (SD)")):
    pred_sd = np.mean(sg * MULT)
    print("     %-26s %.4f" % (lab, pred_sd))
print("   observed sd(eta4)                       : %.4f" % d.eta4.std())
print("   observed sd(eta4) demeaned              : %.4f" % (d.eta4 - d.eta4.mean()).std())
print("   observed IQR/1.349 of eta4              : %.4f"
      % ((d.eta4.quantile(.75) - d.eta4.quantile(.25)) / 1.349))
ratio = d.eta4.std() / np.mean(RES * MULT)
print("   -> grid-only world understates sd(eta4) by a factor of %.1f" % ratio)

print("\nC. And the spread of the earlier residuals it must also match")
for c in ("eta1", "eta2", "eta3"):
    print("   observed sd(%s) = %.4f   (grid-only world predicts %.4f)"
          % (c, d[c].std(), RES))

print("\n" + "=" * 82)
print("D. Does the threshold rule hold? Pr(depart) should rise with |eta4|")
d["dep"] = (d.resp != 0).astype(int)
q = pd.qcut(d.eta4.abs(), 5, labels=False)
print("   quintile of |eta4| : departure rate")
for k in range(5):
    m = q == k
    print("     Q%d  |eta4| in [%.3f, %.3f]  n=%3d  depart %.3f"
          % (k + 1, d.eta4.abs()[m].min(), d.eta4.abs()[m].max(), m.sum(),
             d.dep[m].mean()))
print()
qe = pd.qcut(d.e4.abs(), 5, labels=False)
print("   quintile of |e4|   : departure rate")
for k in range(5):
    m = qe == k
    print("     Q%d  |e4|   in [%.3f, %.3f]  n=%3d  depart %.3f"
          % (k + 1, d.e4.abs()[m].min(), d.e4.abs()[m].max(), m.sum(),
             d.dep[m].mean()))
