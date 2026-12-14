# -*- coding: utf-8 -*-
"""Recompute the calibration using the delta/rho implied by the CI module itself,
and check sensitivity of the headline ratio to gamma."""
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
from scipy.optimize import brentq
sys.stdout.reconfigure(encoding="utf-8")
OUT = _OUTDIR
RES = 0.031

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
d["sat"] = (d.resp == 0).astype(int)
RATE = d.sat.mean()


def L(pr):
    return -np.log(pr.astype(float))


def build(dr, gam):
    """residuals on the log-money scale for a given delta/rho and gamma"""
    e1 = dr_ * (L(d.q) ** gam - L(d.p) ** gam) - np.log(d.y / d.x)
    return e1


def residuals(dratio, gam):
    a = dratio * (L(d.q) ** gam - L(d.p) ** gam) - np.log(d.y / d.x)
    b = dratio * (L(d.s) ** gam - L(d.r) ** gam) - np.log(d.y / d.x)
    c = dratio * (L(d.qn) ** gam - L(d.pn) ** gam) - np.log(d.y_prime / d.x_prime)
    e = dratio * (L(d.sn) ** gam - L(d.rn) ** gam) - np.log(d.y_prime / d.x_prime)
    return a, b, c, e


def calib(gam, sigma):
    m = np.sqrt(1.0 + 2.0 * d.n.to_numpy(float) ** (2 * gam))
    k = brentq(lambda t: np.mean(2 * norm.cdf(t / m) - 1) - RATE, 1e-6, 40)
    return k, k * sigma


print("=" * 84)
print("Calibration under alternative delta/rho and gamma")
print("%-26s %8s %8s %8s %10s" % ("specification", "sd(IQR)", "sd", "tau", "ratio"))
for lab, dr, gm in (("CE module (as reported)", 0.8898, 0.710266),
                    ("CI module implied", 1.4821, 0.710266),
                    ("CE module, gamma=.634", 0.8898, 0.634),
                    ("CE module, gamma=.791", 0.8898, 0.791),
                    ("CI module, gamma=.634", 1.4821, 0.634),
                    ("CI module, gamma=.791", 1.4821, 0.791)):
    a, b, c, e = residuals(dr, gm)
    st = np.mean([(v.quantile(.75) - v.quantile(.25)) / 1.349 for v in (a, b, c)])
    sd = np.mean([(v - v.mean()).std() for v in (a, b, c)])
    k, tau_lo = calib(gm, st)
    _, tau_hi = calib(gm, sd)
    print("%-26s %8.4f %8.4f  %.3f-%.3f  %4.1f-%4.1fx"
          % (lab, st, sd, tau_lo, tau_hi, tau_lo / RES, tau_hi / RES))

print("\n" + "=" * 84)
print("Mean of the final residual under each delta/rho (gamma=.710)")
for lab, dr in (("CE module", 0.8898), ("CI module implied", 1.4821)):
    a, b, c, e = residuals(dr, 0.710266)
    print("  %-20s mean eta1..4 = %+.3f %+.3f %+.3f %+.3f  | median |eta4| %.4f"
          % (lab, a.mean(), b.mean(), c.mean(), e.mean(), e.abs().median()))

print("\n" + "=" * 84)
print("What delta/rho makes the residuals mean-zero?")
for j, nm in enumerate(("eta1", "eta2", "eta3", "eta4")):
    f = lambda x: residuals(x, 0.710266)[j].mean()
    try:
        root = brentq(f, 0.2, 6.0)
        print("  %-5s mean zero at delta/rho = %.4f" % (nm, root))
    except ValueError:
        print("  %-5s no root in [0.2, 6]" % nm)
