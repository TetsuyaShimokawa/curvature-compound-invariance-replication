# -*- coding: utf-8 -*-
"""Stage 5: calibration benchmark + reliability of the CI-consistency measure."""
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
rng = np.random.default_rng(20260806)

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
RHO, GAM = 1.186308, 0.710266
d["eta1"] = d.eps1 / RHO; d["eta2"] = d.eps2 / RHO; d["eta3"] = d.eps3 / RHO

print("=" * 96)
print("J. |eta4| and |e4| by observed response category")
d["cat"] = d.resp.map({1: "A", 0: "Indifferent", -1: "B"})
print(d.groupby("cat")[["eta4", "e4"]].agg(["count", "mean", "median"]).to_string())
print()
print(d.groupby("cat")[["eta4", "e4"]].apply(lambda g: pd.Series(
    {"med|eta4|": g.eta4.abs().median(), "med|e4|": g.e4.abs().median()})).to_string())

print("\n" + "=" * 96)
print("K. Per-step elicitation noise, measured from the data (eta scale = value log-ratio)")
for c in ("eta1", "eta2", "eta3"):
    v = d[c]
    print("  %s: mean %+.4f  sd %.4f  |  demeaned sd %.4f  IQR %.4f"
          % (c, v.mean(), v.std(), (v - v.mean()).std(), v.quantile(.75) - v.quantile(.25)))
sd_step = float(np.mean([ (d[c]-d[c].mean()).std() for c in ("eta1","eta2","eta3") ]))
# robust version from IQR (less driven by the few huge outliers)
sd_rob = float(np.mean([ (d[c].quantile(.75)-d[c].quantile(.25))/1.349 for c in ("eta1","eta2","eta3") ]))
print("  --> average per-step sd:  sd(demeaned) = %.4f ,  sd(IQR-robust) = %.4f" % (sd_step, sd_rob))

print("\n" + "=" * 96)
print("L. CALIBRATION: a CI-consistent agent with per-step noise sigma, tolerance tau")
print("   eta4 = eta3 + N^gamma (eta2 - eta1);  sd(eta4) = sigma*sqrt(1 + 2 N^(2gamma))")
Nv = d.n.values.astype(float)
amp = Nv ** GAM
scale_mult = np.sqrt(1.0 + 2.0 * Nv ** (2 * GAM))
print("   design mix: N=2 %d trials, N=3 %d trials" % ((Nv == 2).sum(), (Nv == 3).sum()))
print("   sd multiplier: N=2 -> %.4f , N=3 -> %.4f" % (np.sqrt(1+2*2**(2*GAM)), np.sqrt(1+2*3**(2*GAM))))

from scipy.stats import norm
rows = []
for sig in (0.10, 0.15, 0.20, sd_rob, 0.30, sd_step, 0.40):
    for tau in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50):
        rate = np.mean(2 * norm.cdf(tau / (sig * scale_mult)) - 1)
        rows.append((sig, tau, rate))
cal = pd.DataFrame(rows, columns=["sigma", "tau", "indiff_rate"])
piv = cal.pivot(index="sigma", columns="tau", values="indiff_rate")
print("\n   Predicted 'approximately indifferent' rate under EXACT CI:")
print(piv.to_string(float_format=lambda v: "%.3f" % v))

print("\n   tau that reproduces the observed .256, by sigma:")
for sig in (0.15, 0.20, sd_rob, 0.30, sd_step, 0.40):
    lo, hi = 1e-4, 5.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        r = np.mean(2 * norm.cdf(mid / (sig * scale_mult)) - 1)
        if r < 0.256: lo = mid
        else: hi = mid
    print("     sigma=%.4f  ->  tau=%.4f   (tau/sigma = %.2f)" % (sig, mid, mid / sig))

print("\n" + "=" * 96)
print("M. RELIABILITY of the CI-consistency measure (indifferent count out of 5)")
cnt = d.groupby("student_id").apply(lambda g: (g.resp == 0).sum(), include_groups=False)
dist = cnt.value_counts().sort_index()
print("  distribution:", dist.to_dict())
m, v = cnt.mean(), cnt.var(ddof=0)
pbar = m / 5.0
binom = 5 * pbar * (1 - pbar)
print("  mean=%.4f  total var=%.4f  binomial component=%.4f  between=%.4f"
      % (m, v, binom, v - binom))
print("  RELIABILITY (ICC) = %.4f" % ((v - binom) / v))
# Spearman-Brown from trial-level ICC of the departure indicator
import itertools
rho_t = []
for _, g in d.groupby("student_id"):
    z = (g.resp == 0).astype(float).values
    for a, b in itertools.combinations(range(len(z)), 2):
        rho_t.append((z[a], z[b]))
rho_t = np.array(rho_t)
r_trial = np.corrcoef(rho_t[:, 0], rho_t[:, 1])[0, 1]
print("  trial-level ICC (pairwise) = %.4f  ->  Spearman-Brown(5) = %.4f"
      % (r_trial, 5 * r_trial / (1 + 4 * r_trial)))

print("\n" + "=" * 96)
print("N. Same reliability for the DIRECTIONAL measure pi_A,i")
sub = d[d.departure == 1]
pa_i = sub.groupby("student_id").chooseA.agg(["sum", "count"])
pa_i = pa_i[pa_i["count"] >= 2]
print("  participants with >=2 departures: %d" % len(pa_i))
ph = pa_i["sum"] / pa_i["count"]
vtot = ph.var(ddof=0)
vbin = np.mean(ph.mean() * (1 - ph.mean()) / pa_i["count"])
print("  var(p_i)=%.4f  expected binomial=%.4f  between=%.4f  reliability=%.4f"
      % (vtot, vbin, vtot - vbin, max(0.0, (vtot - vbin) / vtot)))
