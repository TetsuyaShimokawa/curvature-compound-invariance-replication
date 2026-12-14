# -*- coding: utf-8 -*-
"""Single-panel version of the threshold-robustness figure.

The two-panel figure written by 11_figures.py carries an equivalence test in its
second panel.  The v2 draft of the paper does not make the equivalence claim, so
this produces the same first panel on its own, at a width suited to a single
panel.  It reads the same inputs as 11_figures.py and writes alongside it.

    python 08_twobytwo.py      # must be run first, about 18 minutes
    python 25_figure_n3_single_panel.py
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_OUTDIR = _os.path.join(_ROOT, "output")
import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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

R = pd.read_csv(os.path.join(OUT, "twobytwo_thresholds.csv"))
R = R[(R.model == "main") & (R.threshold.isin([1, 2, 3]))].sort_values("threshold")

load_ci = {}
for t in (1, 2, 3):
    dd = pd.read_csv(os.path.join(OUT, "twobytwo_draws_main_thr%d.csv" % t))
    v = np.log(dd.gamma_tp / dd.gamma_ncp)
    load_ci[t] = np.percentile(v, [2.5, 97.5])

fig, a = plt.subplots(figsize=(4.6, 2.9))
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
a.legend(frameon=False, loc="lower center", ncol=2, columnspacing=1.2)

fig.tight_layout()
p = os.path.join(FIGDIR, "figure_n3_threshold_robustness_single.pdf")
fig.savefig(p, bbox_inches="tight")
plt.close(fig)
print("written:", p)
for _, r in R.iterrows():
    print("  threshold >=%d  load %+.4f [%+.4f, %+.4f]   b %+.4f [%+.4f, %+.4f]"
          % (r.threshold, r.a_load_logratio, load_ci[r.threshold][0],
             load_ci[r.threshold][1], r.b_g_shift, r.b_lo, r.b_hi))
