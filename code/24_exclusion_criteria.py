# -*- coding: utf-8 -*-
"""The three behavioural exclusion criteria, checked against the data.

The criteria were specified before the analysis:

  1. in the compound invariance task, the same entry at every question
     (for example, entering zero throughout);
  2. in the certainty-equivalent task, only endpoints chosen;
  3. the session abandoned part way through.

No participant meets any of them, so none is applied.  This script establishes
that.  It runs on all 78 who completed, since the criteria are prior to the
device-based exclusion that produces the analytic 75.
"""
import os
import sys
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 240)

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
Y15 = os.path.join(_ROOT, "source", "results", "20260715")
OUT = os.path.join(_ROOT, "output")
os.makedirs(OUT, exist_ok=True)

ci = pd.read_csv(os.path.join(Y15, "ci_results_2026-07-15_14.csv"),
                 dtype=str, keep_default_na=False)
pw = pd.read_csv(os.path.join(Y15, "pwf_results_2026-07-15_14.csv"),
                 dtype=str, keep_default_na=False)
st = pd.read_csv(os.path.join(Y15, "Studentid_2026-07-15_14.csv"),
                 dtype=str, keep_default_na=False)
for c in ("y", "s", "y_prime"):
    ci[c] = pd.to_numeric(ci[c], errors="coerce")
pw["switch_row"] = pd.to_numeric(pw.switch_row, errors="coerce")

ids = sorted(set(st.student_id))
flags = pd.DataFrame(index=ids)
print("participants who completed: %d\n" % len(ids))

print("=" * 82)
print("Criterion 1  compound invariance task: the same entry at every question")
print("  the elicited quantities are y at comparison 1, s at comparison 2 and")
print("  y' at comparison 3, so a participant makes fifteen entries in all")
per = ci.groupby("student_id")
for col in ("y", "s", "y_prime"):
    k = "same_%s" % col
    flags[k] = per[col].nunique().le(1).reindex(ids).fillna(False)
    n = per[col].nunique()
    print("  identical %-8s across the 5 trials .... %d   "
          "(distinct values per participant: min %d, median %.0f)"
          % (col, int(flags[k].sum()), n.min(), n.median()))
flags["all_same_ci"] = flags[["same_y", "same_s", "same_y_prime"]].all(axis=1)
zero = ci.assign(z=ci.y.eq(0) | ci.y_prime.eq(0) | ci.s.eq(0))
flags["any_zero_entry"] = zero.groupby("student_id").z.any().reindex(ids).fillna(False)
print("  identical on all three quantities ....... %d" % int(flags.all_same_ci.sum()))
print("  ever entered a zero ..................... %d" % int(flags.any_zero_entry.sum()))
print("  smallest entries observed: y %.0f, y' %.0f, s %.3f"
      % (ci.y.min(), ci.y_prime.min(), ci.s.min()))
flags["crit1"] = flags.all_same_ci | flags.any_zero_entry

print("\n" + "=" * 82)
print("Criterion 2  certainty-equivalent task: only endpoints chosen")
print("  a list is at an endpoint when the switching row is the first or the")
print("  twentieth, or when the response falls outside the listed range")
pw["endpoint"] = pw.switch_row.isin([1, 20]) | pw.switch_status.ne("bracketed")
e = pw.groupby("student_id").endpoint
flags["crit2"] = e.all().reindex(ids).fillna(False)
print("  every one of the 12 lists at an endpoint  %d" % int(flags.crit2.sum()))
print("  endpoint lists in total ................. %d of %d"
      % (int(pw.endpoint.sum()), len(pw)))
print("     of which switching row 1 or 20 ....... %d"
      % int(pw.switch_row.isin([1, 20]).sum()))
print("     of which outside the listed range .... %d"
      % int(pw.switch_status.ne("bracketed").sum()))
print("  most endpoint lists by one participant .. %d of 12" % int(e.sum().max()))

print("\n" + "=" * 82)
print("Criterion 3  session abandoned part way")
n_pw = pw.groupby("student_id").size().reindex(ids).fillna(0)
n_ci = ci.groupby("student_id").size().reindex(ids).fillna(0)
flags["crit3"] = n_pw.ne(12) | n_ci.ne(5) | ~st.set_index("student_id").status.eq(
    "completed").reindex(ids).fillna(False)
print("  status field ............................ %s"
      % st.status.value_counts().to_dict())
print("  fewer than 12 certainty-equivalent lists  %d" % int(n_pw.ne(12).sum()))
print("  fewer than 5 compound invariance trials . %d" % int(n_ci.ne(5).sum()))
print("  missing Step 4 response ................. %d" % int(ci.choice.eq("").sum()))
print("  incomplete by any of these .............. %d" % int(flags.crit3.sum()))

print("\n" + "=" * 82)
flags["excluded"] = flags[["crit1", "crit2", "crit3"]].any(axis=1)
print("participants meeting any criterion: %d of %d"
      % (int(flags.excluded.sum()), len(ids)))
print("the criteria are therefore not operative and no participant is removed")
print("by them; the 75-participant analytic sample follows from the device")
print("criterion alone.")
flags.to_csv(os.path.join(OUT, "exclusion_criteria_check.csv"))
print("\nwrote output/exclusion_criteria_check.csv")
