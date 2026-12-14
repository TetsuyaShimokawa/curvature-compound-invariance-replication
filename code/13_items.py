# -*- coding: utf-8 -*-
"""Realized item distribution in the compound invariance task, analytic sample."""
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
sys.stdout.reconfigure(encoding="utf-8")

PKG = (_PKGROOT)
Y15 = os.path.join(PKG, "20260715")
SUB = os.path.join(Y15, "paper_submission_20260721")
FA = _REF
for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(SUB)
import analyze_pwf_ci_20260715 as prereg

_s, _pwf, d, _c, _t = prereg.load_clean_data()
for c in ("p", "q", "r", "s", "x", "y", "x_prime", "y_prime",
          "pn", "qn", "rn", "sn", "n"):
    d[c] = pd.to_numeric(d[c], errors="coerce")
print("analytic sample: %d trials, %d participants"
      % (len(d), d.student_id.nunique()))

print("\n" + "=" * 84)
print("Realized probability grid by compounding integer")
GRID = [round(0.30 + 0.05 * k, 2) for k in range(11)]
for nn in (2, 3):
    sub = d[d.n == nn]
    print("\n N=%d  (%d trials, %d participants)  floor from the 0.05 rule: %.4f"
          % (nn, len(sub), sub.student_id.nunique(), 0.05 ** (1.0 / nn)))
    hdr = "        " + "".join("%6.2f" % g for g in GRID)
    print(hdr)
    for c in ("p", "q", "r"):
        vc = sub[c].round(2).value_counts()
        row = "".join(("%6d" % vc[g]) if g in vc else "     .".rjust(6)
                      for g in GRID)
        print("   %-4s %s" % (c, row))

print("\n" + "=" * 84)
print("Compounded probabilities at the final comparison")
for nn in (2, 3):
    sub = d[d.n == nn]
    print("  N=%d  r^N [%.4f, %.4f]   s^N [%.4f, %.4f]"
          % (nn, sub.rn.min(), sub.rn.max(), sub.sn.min(), sub.sn.max()))

print("\n" + "=" * 84)
print("Example chains")
key = "trial" if "trial" in d.columns else d.columns[0]
ex = d.sort_values(["student_id", key]).groupby("student_id").head(1).head(6)
cols = ["n", "amount_level", "p", "q", "x", "y", "r", "s",
        "x_prime", "y_prime", "rn", "sn", "choice"]
print(ex[cols].to_string(index=False))
ex[cols].to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "ci_example_chains.csv"), index=False)
print("\nwrote ci_example_chains.csv")
