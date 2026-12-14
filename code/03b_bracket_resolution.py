# -*- coding: utf-8 -*-
"""Is tau measurement error or preference imprecision?

If the design repeats an identical (probability, high, low) within the same condition for
the same participant, test-retest pins the MEASUREMENT component of sigma independently of
the CI violation rate -- which is exactly what breaks the circularity of the noise defence.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)

PKG = _PKGROOT
Y15 = os.path.join(PKG, "20260715"); SUB = os.path.join(Y15, "paper_submission_20260721")
FA = _REF
OUT = _OUTDIR
for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(SUB)
import analyze_pwf_ci_20260715 as prereg
import interval_pwf_model as ipm

_s, pwf, ci, _c, _t = prereg.load_clean_data()

print("=== PWF design: TASK_SPECS ===")
spec = pd.DataFrame([{"task_id": k, "p": p, "high": h, "low": lo}
                     for k, (p, h, lo) in ipm.TASK_SPECS.items()])
print(spec.to_string(index=False))
print("\ndistinct (p,high,low) triples: %d out of %d task ids"
      % (spec[["p", "high", "low"]].drop_duplicates().shape[0], len(spec)))
dups = spec.groupby(["p", "high", "low"]).task_id.apply(list)
rep = dups[dups.apply(len) > 1]
print("REPEATED triples:", "none" if rep.empty else "\n" + rep.to_string())

print("\n=== per-participant x condition x task coverage ===")
t = pwf.copy()
t["cond"] = t.task_mode
print(t.groupby(["cond"]).agg(rows=("task_id", "size"),
                              distinct_tasks=("task_id", "nunique"),
                              people=("student_id", "nunique")).to_string())
g = t.groupby(["student_id", "cond", "task_id"]).size()
print("max rows for a single (person, condition, task): %d" % g.max())
print("any within-cell repeats: %s" % (g > 1).any())

print("\n=== CI module: does any participant see the same CI item twice? ===")
key = ["p", "q", "r", "s", "x", "y", "x_prime", "y_prime", "n"]
key = [k for k in key if k in ci.columns]
gg = ci.groupby(["student_id"] + key).size()
print("max rows for a single (person, CI item): %d ; repeats present: %s"
      % (gg.max(), (gg > 1).any()))
print("distinct CI items overall: %d ; rows per person: %.2f"
      % (ci[key].drop_duplicates().shape[0], len(ci) / ci.student_id.nunique()))

print("\n=== the same (p,high,low) across CONDITIONS = a within-person replicate ===")
print("(not a clean test-retest -- condition is the treatment -- but it bounds sigma)")
piv = t.pivot_table(index=["student_id", "task_id"], columns="cond",
                    values="switch_lower", aggfunc="first")
print(piv.notna().sum().to_dict())
cols = [c for c in piv.columns]
for i in range(len(cols)):
    for j in range(i + 1, len(cols)):
        a, b = piv[cols[i]], piv[cols[j]]
        m = a.notna() & b.notna()
        if m.sum() > 10:
            print("  %s vs %s : n=%d  r=%.4f" % (cols[i], cols[j], m.sum(),
                                                 np.corrcoef(a[m], b[m])[0, 1]))

print("\n=== bracket WIDTH: the hard floor on measurement resolution ===")
t["lo_"] = pd.to_numeric(t.switch_lower, errors="coerce")
t["hi_"] = pd.to_numeric(t.switch_upper, errors="coerce")
t = t.merge(spec.rename(columns={"task_id": "tid"}), left_on="task_id", right_on="tid",
            how="left")
t["width_z"] = (t.hi_ - t.lo_) / (t.high - t.low)
br = t[t.switch_status == "bracketed"]
print("bracketed rows: %d / %d" % (len(br), len(t)))
print("bracket width in normalized z units: mean %.4f  median %.4f  min %.4f  max %.4f"
      % (br.width_z.mean(), br.width_z.median(), br.width_z.min(), br.width_z.max()))
print("  -> implied resolution sd (uniform within bracket) = width/sqrt(12) = %.4f"
      % (br.width_z.median() / np.sqrt(12)))
print("\nCompare: sigma estimated by the model = 0.166 (NCP) / 0.203 (TP) / 0.189 (NMP)")
print("         sigma measured from CI-module residuals (eta units) = 0.204 - 0.307")
