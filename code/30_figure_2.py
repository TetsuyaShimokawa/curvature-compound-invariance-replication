# -*- coding: utf-8 -*-
"""Figure 2: final responses in the compound invariance task.

(a) composition of the 375 final Step 4 comparisons, with 95% percentile intervals
    from 50,000 participant bootstrap resamples (each resample keeps all five
    responses of a drawn participant);
(b) distribution of the number of departures out of five trials per participant.

The bootstrap follows run_ci_directional_analysis.py of the authors' review
package: seed 2026072501, multinomial participant weights, participants in the
order of the session table.  The intervals therefore reproduce
ci_directional_overall_three_categories.csv of that package to every digit:

    Lottery A      .440  [.378667, .504000]
    indifferent    .256  [.197333, .317333]
    Lottery B      .304  [.250667, .357333]

Writes output/figures/figure_2_ci_response_frequencies.pdf (and .png) and
output/figure_2_ci_response_frequencies.csv.
"""
import importlib
import os
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.stdout.reconfigure(encoding="utf-8")
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
P = importlib.import_module("00_paths")

FIGDIR = os.path.join(P.OUT, "figures")
os.makedirs(FIGDIR, exist_ok=True)

SEED = 2026072501
REPS = 50_000
DIRECTION = {"X": 1, "Indifferent": 0, "Y": -1}   # X = Lottery A, Y = Lottery B

BLUE = "#2166AC"
RED = "#B2182B"
LIGHT_GREY = "#D9D9D9"
INK = "#2B2B2B"
GRID = "#E6E6E6"

sessions, _pwf, ci = P.load()
ci = ci.copy()
ci["direction"] = ci["choice"].map(DIRECTION)
assert ci["direction"].notna().all()

# participants in session-table order, as in the original analysis
order = sessions["student_id"].tolist()
counts = (ci.assign(plus=ci.direction.eq(1), ind=ci.direction.eq(0),
                    minus=ci.direction.eq(-1))
          .groupby("student_id")[["plus", "ind", "minus"]].sum()
          .reindex(order).to_numpy(float))
assert counts.sum() == 375 and len(order) == 75

rng = np.random.default_rng(SEED)
weights = rng.multinomial(75, np.repeat(1.0 / 75, 75), size=REPS)
boot = weights @ counts / 375.0

labels = ["Lottery A", "Approximately\nindifferent", "Lottery B"]
point = counts.sum(axis=0) / 375.0
lo = np.quantile(boot, 0.025, axis=0)
hi = np.quantile(boot, 0.975, axis=0)
n_resp = counts.sum(axis=0).astype(int)

departures = ci.groupby("student_id")["direction"].apply(lambda x: int((x != 0).sum()))
dist = departures.value_counts().reindex(range(6), fill_value=0)

pd.DataFrame({"response": ["Lottery A", "Approximately indifferent", "Lottery B"],
              "count": n_resp, "proportion": point,
              "ci_low": lo, "ci_high": hi}).to_csv(
    os.path.join(P.OUT, "figure_2_ci_response_frequencies.csv"), index=False)

print("composition (375 final comparisons, 95% participant-bootstrap intervals)")
for lab, k, pt, a, b in zip(labels, n_resp, point, lo, hi):
    print("  %-26s %3d  %.3f  [%.3f, %.3f]" % (lab.replace("\n", " "), k, pt, a, b))
dep_total = int((ci.direction != 0).sum())
print("operational departures: %d/375 = %.1f%%" % (dep_total, 100 * dep_total / 375))
print("departures per participant:", dist.to_dict())
print("at least once %d, at least three times %d, all five %d"
      % ((departures >= 1).sum(), (departures >= 3).sum(), (departures == 5).sum()))

# ------------------------------------------------------------------ figure
plt.rcParams.update({
    "font.family": "STIXGeneral",
    "mathtext.fontset": "stix",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "axes.edgecolor": INK,
    "axes.linewidth": 0.8,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "hatch.color": "#333333",
    "pdf.fonttype": 42,
})
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.6))

colors = [BLUE, LIGHT_GREY, RED]
hatches = ["///", "..", "\\\\\\"]
for i in range(3):
    ax1.bar(i, point[i], width=0.62, color=colors[i], edgecolor=INK,
            linewidth=0.8, hatch=hatches[i], zorder=2)
    ax1.errorbar(i, point[i], yerr=[[point[i] - lo[i]], [hi[i] - point[i]]],
                 fmt="none", ecolor=INK, capsize=3, linewidth=0.9, zorder=3)
    ax1.text(i, hi[i] + 0.018, "%d (%.1f%%)" % (n_resp[i], 100 * point[i]),
             ha="center", va="bottom", fontsize=8.5)
ax1.set_xticks(range(3), labels)
ax1.set_ylim(0, 0.61)
ax1.set_yticks(np.arange(0, 0.61, 0.1))
ax1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
ax1.set_ylabel("Final responses")
ax1.set_title("(a) Response composition", loc="left", fontweight="bold")
ax1.text(0.5, 0.97, "Operational departures: %d/375 = %.1f%%"
         % (dep_total, 100 * dep_total / 375),
         transform=ax1.transAxes, ha="center", va="top", fontsize=8.5)
ax1.grid(axis="y", color=GRID, linewidth=0.7, zorder=0)
ax1.spines[["top", "right"]].set_visible(False)

bars = ax2.bar(dist.index, dist.values, width=0.72, color="#111111", zorder=2)
for x, v in zip(dist.index, dist.values):
    ax2.text(x, v + 0.5, str(int(v)), ha="center", va="bottom", fontsize=8.5)
ax2.set_xticks(range(6))
ax2.set_ylim(0, 35)
ax2.set_xlabel("Number of departures out of five trials")
ax2.set_ylabel("Participants")
ax2.set_title("(b) Participant-level departure counts", loc="left", fontweight="bold")
ax2.text(0.03, 0.95,
         "%d/75 departed at least once\n%d/75 departed at least three times\n"
         "%d/75 departed in all five trials"
         % ((departures >= 1).sum(), (departures >= 3).sum(), (departures == 5).sum()),
         transform=ax2.transAxes, ha="left", va="top", fontsize=8, linespacing=1.15)
ax2.grid(axis="y", color=GRID, linewidth=0.7, zorder=0)
ax2.spines[["top", "right"]].set_visible(False)

fig.tight_layout(w_pad=2.5)
stem = os.path.join(FIGDIR, "figure_2_ci_response_frequencies")
fig.savefig(stem + ".pdf", bbox_inches="tight",
            metadata={"CreationDate": None, "ModDate": None})
fig.savefig(stem + ".png", dpi=300, bbox_inches="tight")
plt.close(fig)
print("wrote", stem + ".pdf")
