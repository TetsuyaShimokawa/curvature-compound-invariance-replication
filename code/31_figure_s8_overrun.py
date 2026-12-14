# -*- coding: utf-8 -*-
"""Online Appendix figure: distribution of time-pressure timeout overruns.

A timed-out task is one completed after the 12-second deadline had elapsed.
Overrun = response_time_ms / 1000 - 12; the database field time_over_seconds is
its ceiling and is not used.  Reproduces the numbers quoted in the caption:

    35 tasks from 32 participants, all in the time-pressure condition
    mean 2.610 s, median 1.300 s, interquartile range 0.728--2.738 s
    33 of 35 (94.3%) shorter than six seconds; the other two 13.164 and 21.072 s
    recorded response times 12.0 to 33.1 s, median 13.3 s

Writes output/figures/figure_s8_timeout_overrun_distribution.png (and .pdf) and
output/figure_s8_timeout_overruns.csv.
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
DEADLINE_S = 12.0
BLUE = "#2F6EAE"
EDGE = "#1F3550"
INK = "#2B2B2B"
GRID = "#D9D9D9"

_s, pwf, _ci = P.load()
t = pwf[pwf["timed_out"].astype(str).str.lower().isin(["t", "true", "1"])].copy()
t["rt_s"] = pd.to_numeric(t["response_time_ms"]) / 1000.0
t["overrun_s"] = t["rt_s"] - DEADLINE_S
t = t.sort_values("overrun_s")

o = t["overrun_s"].to_numpy()
q1, q3 = np.quantile(o, [0.25, 0.75])
print("timed-out tasks %d from %d participants; conditions %s"
      % (len(t), t.student_id.nunique(), sorted(t.task_mode.unique())))
print("all two-sided intervals: %s; switch row recorded: %s"
      % (bool(pd.to_numeric(t.switch_lower, errors="coerce").notna().all()
              and pd.to_numeric(t.switch_upper, errors="coerce").notna().all()),
         bool(t.switch_row.notna().all())))
print("response time %.1f to %.1f s, median %.1f s"
      % (t.rt_s.min(), t.rt_s.max(), t.rt_s.median()))
print("overrun mean %.3f, median %.3f, IQR %.3f--%.3f s"
      % (o.mean(), np.median(o), q1, q3))
print("shorter than six seconds: %d of %d (%.1f%%); remaining %s"
      % ((o < 6).sum(), len(o), 100 * (o < 6).mean(),
         ", ".join("%.3f" % v for v in o[o >= 6])))
t[["student_id", "task_id", "response_time_ms", "time_over_seconds", "overrun_s"]] \
    .to_csv(os.path.join(P.OUT, "figure_s8_timeout_overruns.csv"), index=False)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.edgecolor": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "text.color": INK,
})
fig, ax = plt.subplots(figsize=(10, 5.4))
bins = np.arange(0, np.ceil(o.max()) + 1, 1.0)
ax.hist(o, bins=bins, rwidth=0.9, color=BLUE, edgecolor=EDGE, linewidth=0.8, zorder=2)
ax.plot(o, np.full_like(o, 0.08), "|", color=EDGE, markersize=6, alpha=0.6, zorder=3)
ax.set_xlim(0, bins[-1] + 0.5)
ax.set_ylim(0, 15)
ax.set_xticks([0, 1, 2, 3, 4, 5, 6, 10, 14, 18, 22])
ax.set_yticks(range(0, 15, 2))
ax.set_xlabel("Seconds beyond the 12-second deadline", labelpad=10)
ax.set_ylabel("Number of tasks", labelpad=10)
ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
stem = os.path.join(FIGDIR, "figure_s8_timeout_overrun_distribution")
fig.savefig(stem + ".png", dpi=300)
fig.savefig(stem + ".pdf", metadata={"CreationDate": None, "ModDate": None})
plt.close(fig)
print("wrote", stem + ".png")
