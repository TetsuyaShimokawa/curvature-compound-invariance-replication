# -*- coding: utf-8 -*-
"""What did the compound invariance task actually pay, and what did the middle
category pay? The delivered data carry payment columns."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import os
import sys
import json
import numpy as np
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
pd.set_option("display.width", 250)

Y15 = (_os.path.join(_PKGROOT, r"20260715"))
d = pd.read_csv(os.path.join(Y15, "ci_results_2026-07-15_14.csv"))
print("rows %d  participants %d" % (len(d), d.student_id.nunique()))

print("\n" + "=" * 80)
print("A. trial_payment_total by response")
print(d.groupby("choice").trial_payment_total.describe()[
    ["count", "mean", "std", "min", "50%", "max"]].to_string())

print("\n" + "=" * 80)
print("B. payment_details, one example per response category")
for ch, g in d.groupby("choice"):
    v = g.payment_details.dropna()
    print("\n--- choice = %s  (n=%d, non-null details %d) ---" % (ch, len(g), len(v)))
    if len(v):
        s = str(v.iloc[0])
        print(s[:700])

print("\n" + "=" * 80)
print("C. Does the middle category pay less?")
sub = d[d.trial_payment_total.notna()]
if len(sub):
    for ch in sorted(sub.choice.dropna().unique()):
        v = sub.loc[sub.choice == ch, "trial_payment_total"]
        print("   %-12s n=%3d  mean %.2f  zero-share %.3f"
              % (ch, len(v), v.mean(), (v == 0).mean()))

print("\n" + "=" * 80)
print("D. Per-participant total from the CI task")
tot = d.groupby("student_id").trial_payment_total.sum()
print("   mean %.1f  min %.1f  max %.1f" % (tot.mean(), tot.min(), tot.max()))
