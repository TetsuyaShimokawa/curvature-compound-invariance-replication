# -*- coding: utf-8 -*-
"""Descriptive statistics for the 900 certainty-equivalent observations.

The appendix reports estimates from these observations but never summarises the
observations themselves.  This produces the summary, by lottery and by
condition, on the normalized scale z = (CE - low) / (high - low), together with
the extremes that bear on an outlier policy for the free-entry fields.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys
import os
import importlib.util
import numpy as np
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 60)

CODE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("p0", os.path.join(CODE, "00_paths.py"))
p0 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p0)
tasks = p0.pwf_task_frame()
import interval_pwf_model as ipm                            # noqa: E402

LAB = {0: "no load", 1: "deadline", 2: "number memory"}
tasks["condition"] = tasks.condition_index.map(LAB)
tasks["lo_z"] = (tasks.switch_lower - tasks.low) / (tasks.high - tasks.low)
tasks["hi_z"] = (tasks.switch_upper - tasks.low) / (tasks.high - tasks.low)
tasks["mid_z"] = tasks[["lo_z", "hi_z"]].mean(axis=1)
tasks["width_z"] = tasks.hi_z - tasks.lo_z

print("observations %d   participants %d" % (len(tasks), tasks.student_id.nunique()))
print("\n" + "=" * 96)
print("A. by lottery (normalized midpoint of the bracket)")
g = tasks.groupby("canonical_task_id")
tab = pd.DataFrame({
    "p": g.probability.first(), "H": g.high.first(), "low": g.low.first(),
    "n": g.mid_z.size(), "mean": g.mid_z.mean(), "sd": g.mid_z.std(),
    "p25": g.mid_z.quantile(.25), "median": g.mid_z.median(),
    "p75": g.mid_z.quantile(.75), "min": g.mid_z.min(), "max": g.mid_z.max(),
}).sort_values("p")
print(tab.to_string(float_format=lambda v: "%.3f" % v))

print("\n" + "=" * 96)
print("B. by condition")
g2 = tasks.groupby("condition")
print(pd.DataFrame({
    "n": g2.mid_z.size(), "participants": g2.student_id.nunique(),
    "mean": g2.mid_z.mean(), "sd": g2.mid_z.std(), "median": g2.mid_z.median(),
    "min": g2.mid_z.min(), "max": g2.mid_z.max(),
    "mean width": g2.width_z.mean(),
}).to_string(float_format=lambda v: "%.4f" % v))

print("\n" + "=" * 96)
print("C. bracket type")
print(tasks.switch_status.value_counts().to_string())
print("  two-sided (bracketed): %d   one-sided: %d"
      % ((tasks.switch_status == "bracketed").sum(),
         (tasks.switch_status != "bracketed").sum()))
print("  switch row 1 (bottom of list): %d   row 20 (top): %d"
      % ((tasks.switch_row == 1).sum(), (tasks.switch_row == 20).sum()))

print("\n" + "=" * 96)
print("D. risk premium: normalized midpoint minus normalized expected value")
tasks["ev_z"] = tasks.probability          # (p*H+(1-p)*low - low)/(H-low) = p
tasks["prem"] = tasks.mid_z - tasks.ev_z
print(tasks.groupby("condition").prem.agg(
    ["mean", "std", "median"]).to_string(float_format=lambda v: "%.4f" % v))
print("\n  by probability level")
print(tasks.groupby("probability").prem.agg(
    ["size", "mean", "median"]).to_string(float_format=lambda v: "%.4f" % v))

print("\n" + "=" * 96)
print("E. extremes relevant to an outlier policy")
print("  normalized midpoint below 0 : %d" % (tasks.mid_z < 0).sum())
print("  normalized midpoint above 1 : %d" % (tasks.mid_z > 1).sum())
print("  bracket outside [0,1]       : %d"
      % ((tasks.lo_z < 0) | (tasks.hi_z > 1)).sum())
print("  the CE task offers a fixed twenty-row menu, so no free entry occurs here.")

print("\n  compound invariance task, free numeric fields:")
d = pd.read_csv(p0.RAW_CI)
d["student_id"] = pd.to_numeric(d.student_id, errors="coerce").astype("int64")
keep = set(pd.to_numeric(p0.load()[1].student_id,
                         errors="coerce").dropna().astype("int64"))
d = d[d.student_id.isin(keep)]
for c, x in (("y", "x"), ("y_prime", "x_prime")):
    v = pd.to_numeric(d[c], errors="coerce")
    b = pd.to_numeric(d[x], errors="coerce")
    r = v / b
    print("   %-8s min %10.0f  max %10.0f | ratio to base: median %.2f  max %.2f  "
          ">10x: %d  >100x: %d"
          % (c, v.min(), v.max(), r.median(), r.max(), (r > 10).sum(),
             (r > 100).sum()))
s = pd.to_numeric(d["s"], errors="coerce")
print("   %-8s min %.4f  max %.4f" % ("s", s.min(), s.max()))
print("   entry ceiling was 1e8; the largest value recorded is %.0f"
      % max(pd.to_numeric(d.y, errors="coerce").max(),
            pd.to_numeric(d.y_prime, errors="coerce").max()))
