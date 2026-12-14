# -*- coding: utf-8 -*-
"""Verify two reviewer claims that bear on the headline calibration.

(1) Does a systematic mean shift in eta_4 account for the central magnitude of
    |eta_4|, leaving little for variance propagation?
(2) Do trials with s^N < 0.05 behave differently?
"""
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

RHO, GAM = 1.186308, 0.710266
RES = 0.031
d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
for c in ("eps1", "eps2", "eps3", "eps4"):
    d["eta" + c[-1]] = d[c] / RHO
N = d.n.to_numpy(float)
MULT = np.sqrt(1.0 + 2.0 * N ** (2 * GAM))
d["sat"] = (d.resp == 0).astype(int)

print("=" * 84)
print("(1) MEAN SHIFT IN THE RESIDUALS")
for c in ("eta1", "eta2", "eta3", "eta4"):
    v = d[c]
    print("  %-5s mean %+.4f   median %+.4f   sd %.4f   sd(demeaned) %.4f"
          % (c, v.mean(), v.median(), v.std(), (v - v.mean()).std()))
print()
print("  median |eta4|            : %.4f" % d.eta4.abs().median())
print("  |mean eta4|              : %.4f" % abs(d.eta4.mean()))
pred = d.eta3.mean() + (N ** GAM) * (d.eta2.mean() - d.eta1.mean())
print("  mean eta3 + N^g(mean eta2 - mean eta1) : %+.4f  (identity check vs %+.4f)"
      % (pred.mean(), d.eta4.mean()))

print("\n" + "=" * 84)
print("(2) CALIBRATION WITH AND WITHOUT A FREE MEAN")


def rate_zero_mean(tau, sigma):
    return float(np.mean(2 * norm.cdf(tau / (sigma * MULT)) - 1))


def rate_with_mean(tau, sigma, mu):
    z_hi = (tau - mu) / (sigma * MULT)
    z_lo = (-tau - mu) / (sigma * MULT)
    return float(np.mean(norm.cdf(z_hi) - norm.cdf(z_lo)))


RATE = d.sat.mean()
k = brentq(lambda t: rate_zero_mean(t, 1.0) - RATE, 1e-6, 30)
print("  observed rate            : %.4f" % RATE)
print("  tau/sigma, mean fixed at 0: %.4f" % k)
for sg in (0.204, 0.307):
    print("     sigma=%.3f -> tau=%.4f  (ratio to resolution %.1f)"
          % (sg, k * sg, k * sg / RES))

mu4 = d.eta4.mean()
print("\n  now allowing the observed mean shift mu = %+.4f" % mu4)
for sg in (0.204, 0.307):
    try:
        t2 = brentq(lambda t: rate_with_mean(t, sg, mu4) - RATE, 1e-6, 30)
        print("     sigma=%.3f -> tau=%.4f  (ratio to resolution %.1f)"
              % (sg, t2, t2 / RES))
    except ValueError:
        print("     sigma=%.3f -> no solution in range" % sg)

print("\n  For reference: rate predicted with tau = resolution and mu = 0 / mu observed")
for sg in (0.204, 0.307):
    print("     sigma=%.3f : %.4f  /  %.4f"
          % (sg, rate_zero_mean(RES, sg), rate_with_mean(RES, sg, mu4)))

print("\n" + "=" * 84)
print("(3) TRIALS WITH s^N BELOW THE INTENDED FLOOR")
if "sn" in d.columns:
    lo = d.sn < 0.05
    print("  trials with s^N < 0.05 : %d of %d" % (lo.sum(), len(d)))
    for lab, sub in (("s^N <  0.05", d[lo]), ("s^N >= 0.05", d[~lo])):
        if len(sub) == 0:
            continue
        print("    %-12s n=%3d  rate %.4f  median |eta4| %.4f"
              % (lab, len(sub), sub.sat.mean(), sub.eta4.abs().median()))
    ids = d.student_id.unique()
    IDX = {i: np.flatnonzero(d.student_id.to_numpy() == i) for i in ids}
    rng = np.random.default_rng(7)
    diffs = []
    for _ in range(20000):
        pick = rng.choice(ids, len(ids), replace=True)
        idx = np.concatenate([IDX[i] for i in pick])
        s = d.sat.to_numpy()[idx]
        m = (d.sn.to_numpy()[idx] < 0.05)
        if m.sum() < 5 or (~m).sum() < 5:
            continue
        diffs.append(s[m].mean() - s[~m].mean())
    diffs = np.array(diffs)
    obs = d[lo].sat.mean() - d[~lo].sat.mean()
    print("    difference %+.4f   95%% CI [%+.4f, %+.4f]"
          % (obs, np.percentile(diffs, 2.5), np.percentile(diffs, 97.5)))
