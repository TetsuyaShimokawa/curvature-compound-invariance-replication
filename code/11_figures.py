# -*- coding: utf-8 -*-
"""Three new figures for paper_new / paper_new_OA.

F1  calibration: predicted rate as a function of the tolerance, and the observed
    distribution of |eta_4| against the noise-only prediction
F2  random responding: curvature with and without the uniform component, and the
    estimated share of uniform responses by condition
F3  threshold robustness: load effect and consistency effect across splitting
    rules, with the equivalence bounds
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
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import norm
from scipy.optimize import brentq

sys.stdout.reconfigure(encoding="utf-8")
OUT = _OUTDIR
FIGDIR = _os.path.join(_OUTDIR, "figures")
_os.makedirs(FIGDIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9,
    "axes.labelsize": 9,
    "axes.titlesize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 200,
})
INK = "#1a1a1a"
BLUE = "#2166ac"
RED = "#b2182b"
GREY = "#8c8c8c"

GAM = 0.710266
RES = 0.031          # log-money resolution of the elicitation grid
RATE = 0.2560
rng = np.random.default_rng(20260805)

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
Nv = d.n.to_numpy(float)
MULT = np.sqrt(1.0 + 2.0 * Nv ** (2 * GAM))


def predicted_rate(tau, sigma):
    return float(np.mean(2 * norm.cdf(tau / (sigma * MULT)) - 1))


k_hat = brentq(lambda k: np.mean(2 * norm.cdf(k / MULT) - 1) - RATE, 1e-6, 30)
print("tau/sigma = %.4f" % k_hat)
for sg in (0.204, 0.307):
    print("  sigma=%.3f -> tau=%.4f ; rate if tau were the resolution %.4f -> %.4f"
          % (sg, k_hat * sg, RES, predicted_rate(RES, sg)))
rate_at_res = np.mean([predicted_rate(RES, s) for s in (0.204, 0.307)])
print("  average predicted rate at tau = resolution : %.4f" % rate_at_res)

# ---------------------------------------------------------------- F1
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.9))

a = ax[0]
taus = np.linspace(0.001, 0.55, 400)
for sg, ls, lab in ((0.204, "-", r"$\sigma=0.204$"), (0.307, "--", r"$\sigma=0.307$")):
    a.plot(taus, [predicted_rate(t, sg) for t in taus], ls, color=BLUE, lw=1.4,
           label=lab)
a.axhline(RATE, color=INK, lw=0.9, ls=":")
a.text(0.545, RATE + 0.012, "observed .256", ha="right", va="bottom", fontsize=7.5,
       color=INK)
a.axvspan(0, RES, color=GREY, alpha=0.28, lw=0)
a.text(RES + 0.012, 0.60, "tolerance the\nelicitation grid\ncan justify",
       fontsize=7.5, color=INK, va="top")
a.annotate("", xy=(RES, rate_at_res), xytext=(0.135, 0.11),
           arrowprops=dict(arrowstyle="->", lw=0.8, color=INK))
a.text(0.14, 0.10, "predicts %.3f" % rate_at_res, fontsize=7.5, color=INK,
       va="top")
for sg in (0.204, 0.307):
    a.plot([k_hat * sg], [RATE], "o", color=RED, ms=4, zorder=5)
a.set_xlim(0, 0.55)
a.set_ylim(0, 0.72)
a.set_xlabel(r"tolerance $\tau$ (log money)")
a.set_ylabel("predicted rate of\napproximate indifference")
a.set_title("(a) Calibration", loc="left")
a.legend(frameon=False, loc="lower right")

b = ax[1]
obs = np.sort(d.eta4.abs().to_numpy())
b.step(obs, np.arange(1, len(obs) + 1) / len(obs), color=INK, lw=1.5,
       label="observed")
for sg, ls in ((0.204, "-"), (0.307, "--")):
    sim = np.abs(rng.normal(0, 1, (600, len(d))) * (sg * MULT)).ravel()
    sim = np.sort(rng.choice(sim, 40000, replace=False))
    b.step(sim, np.arange(1, len(sim) + 1) / len(sim), ls, color=BLUE, lw=1.1,
           alpha=0.85, label=r"exact-axiom model, $\sigma=%.3f$" % sg)
b.axvline(RES, color=GREY, lw=1.0)
b.annotate("grid resolution", xy=(RES, 0.90), xytext=(0.30, 0.94),
           fontsize=7.5, color=INK, va="center",
           arrowprops=dict(arrowstyle="->", lw=0.8, color=GREY))
b.set_xlim(0, 1.5)
b.set_ylim(0, 1)
b.set_xlabel(r"$|\eta_4|$ (log money)")
b.set_ylabel("cumulative share of trials")
b.set_title("(b) Final-stage residuals", loc="left")
b.legend(frameon=False, loc="lower right")

fig.tight_layout()
fig.savefig(os.path.join(FIGDIR, "figure_n1_calibration.pdf"), bbox_inches="tight")
plt.close(fig)
print("F1 written")

# ---------------------------------------------------------------- F2
pts = pd.read_csv(os.path.join(OUT, "tremble2_points.csv"), index_col=0)
dr = pd.read_csv(os.path.join(OUT, "tremble2_draws.csv"))
base, trem = pts.loc["baseline"], pts.loc["tremble"]

fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.9))
a = ax[0]
xs = np.array([0, 1])
for lab, row, col, off, mk in (("without the uniform component", base, GREY, -0.09, "s"),
                               ("with the uniform component", trem, BLUE, 0.09, "o")):
    g = [row.g_ncp, row.g_tp]
    a.plot(xs + off, g, mk + "-", color=col, lw=1.3, ms=5, label=lab)
lo = np.percentile(dr.g_ncp, [2.5, 97.5]); hi = np.percentile(dr.g_tp, [2.5, 97.5])
a.errorbar([0 + 0.09, 1 + 0.09], [trem.g_ncp, trem.g_tp],
           yerr=[[trem.g_ncp - lo[0], trem.g_tp - hi[0]],
                 [lo[1] - trem.g_ncp, hi[1] - trem.g_tp]],
           fmt="none", ecolor=BLUE, elinewidth=1.0, capsize=2.5)
a.set_xticks(xs); a.set_xticklabels(["no load", "deadline"])
a.set_xlim(-0.4, 1.4); a.set_ylim(0.35, 0.95)
a.set_ylabel(r"fitted curvature $\gamma$")
a.set_title("(a) Curvature", loc="left")
a.legend(frameon=False, loc="upper right")

b = ax[1]
pi = [trem.pi_ncp, trem.pi_tp, trem.pi_nmp]
lohi = np.array([np.percentile(dr[c], [2.5, 97.5])
                 for c in ("pi_ncp", "pi_tp", "pi_nmp")])
xs3 = np.arange(3)
b.bar(xs3, pi, width=0.55, color=[GREY, BLUE, RED], alpha=0.85)
b.errorbar(xs3, pi, yerr=[np.array(pi) - lohi[:, 0], lohi[:, 1] - np.array(pi)],
           fmt="none", ecolor=INK, elinewidth=0.9, capsize=2.5)
b.set_xticks(xs3)
b.set_xticklabels(["no load", "deadline", "number\nmemory"])
b.set_ylim(0, 0.72)
b.set_ylabel("estimated share of\nuniform responses")
b.set_title("(b) Random responding", loc="left")

fig.tight_layout()
fig.savefig(os.path.join(FIGDIR, "figure_n2_random_responding.pdf"),
            bbox_inches="tight")
plt.close(fig)
print("F2 written")

# ---------------------------------------------------------------- F3
R = pd.read_csv(os.path.join(OUT, "twobytwo_thresholds.csv"))
R = R[(R.model == "main") & (R.threshold.isin([1, 2, 3]))].sort_values("threshold")

# bootstrap interval for the load effect at each threshold
load_ci = {}
for t in (1, 2, 3):
    dd = pd.read_csv(os.path.join(OUT, "twobytwo_draws_main_thr%d.csv" % t))
    v = np.log(dd.gamma_tp / dd.gamma_ncp)
    load_ci[t] = np.percentile(v, [2.5, 97.5])

fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.1))
a = ax[0]
y = np.arange(len(R))[::-1]
lc = np.array([load_ci[t] for t in R.threshold])
a.errorbar(R.a_load_logratio, y + 0.15,
           xerr=[R.a_load_logratio - lc[:, 0], lc[:, 1] - R.a_load_logratio],
           fmt="s", color=BLUE, ms=5, elinewidth=1.0, capsize=2.5,
           label="load effect")
a.errorbar(R.b_g_shift, y - 0.15,
           xerr=[R.b_g_shift - R.b_lo, R.b_hi - R.b_g_shift],
           fmt="o", color=RED, ms=5, elinewidth=1.0, capsize=2.5,
           label="consistency effect")
a.axvline(0, color=INK, lw=0.8)
a.set_yticks(y)
a.set_yticklabels([r"$\geq %d$" % t for t in R.threshold])
a.set_ylim(-0.75, len(R) - 0.25)
a.set_ylabel("splitting rule")
a.set_xlabel(r"shift in $\log\gamma$")
a.set_xlim(-0.65, 0.65)
a.set_title("(a) Effects across splitting rules", loc="left")
a.legend(frameon=False, loc="lower center", ncol=2, columnspacing=1.2)

b = ax[1]
for j, (_, r) in enumerate(R.iterrows()):
    yy = len(R) - 1 - j
    bound = abs(r.a_load_logratio)
    b.plot([-bound, bound], [yy, yy], color=GREY, lw=7, alpha=0.30,
           solid_capstyle="butt")
    b.plot([r.b_lo90, r.b_hi90], [yy, yy], color=RED, lw=1.8)
    b.plot([r.b_g_shift], [yy], "o", color=RED, ms=4.5)
b.axvline(0, color=INK, lw=0.8)
b.set_yticks(np.arange(len(R))[::-1])
b.set_yticklabels([r"$\geq %d$" % t for t in R.threshold])
b.set_ylim(-0.75, len(R) - 0.25)
b.set_xlabel("90% interval for the consistency effect")
b.set_xlim(-0.65, 0.65)
b.set_title("(b) Equivalence against the load effect", loc="left")
b.text(0.0, -0.55, "shaded band: $\\pm$ the load effect", ha="center",
       fontsize=7.5, color=INK)

fig.tight_layout()
fig.savefig(os.path.join(FIGDIR, "figure_n3_threshold_robustness.pdf"),
            bbox_inches="tight")
plt.close(fig)
print("F3 written")
print("\nfigures in", FIGDIR)
