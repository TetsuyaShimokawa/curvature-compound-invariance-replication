# -*- coding: utf-8 -*-
"""Stage 2: load the official formal-75 sample via the authors' own cleaning code,
build eps_1..eps_4 / eta_4, verify the propagation identity."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)

PKG = _PKGROOT
Y15 = os.path.join(PKG, "20260715")
FA = _REF
SUB = os.path.join(Y15, "paper_submission_20260721")
OUT = _OUTDIR

for p in (PKG, Y15, SUB, FA):
    if p not in sys.path:
        sys.path.insert(0, p)
os.chdir(PKG)
import analyze_pwf_ci_20260715 as prereg      # noqa: E402

res = prereg.load_clean_data()
print("load_clean_data returned %d objects" % len(res))
sessions, pwf, ci = res[0], res[1], res[2]
print("sessions %d | pwf %d | ci %d | ci participants %d"
      % (len(sessions), len(pwf), len(ci), ci.student_id.nunique()))

par = pd.read_csv(os.path.join(FA, "primary_point_estimates.csv")).iloc[0]
RHO, GAM, DEL = float(par.rho), float(par.gamma_no_cp), float(par.delta_no_cp)
SIG = float(par.sigma_no_cp)
print("\nrho=%.6f  gamma_NCP=%.6f  delta_NCP=%.6f  sigma_NCP=%.6f  (delta/rho=%.6f)"
      % (RHO, GAM, DEL, SIG, DEL / RHO))

d = ci.copy()
for c in ("p", "q", "r", "s", "pn", "qn", "rn", "sn", "x", "y", "x_prime", "y_prime", "n"):
    d[c] = pd.to_numeric(d[c], errors="coerce")


def L(pr):
    return -np.log(pr.astype(float))


d["eps1"] = DEL * (L(d.q) ** GAM - L(d.p) ** GAM) - RHO * np.log(d.y / d.x)
d["eps2"] = DEL * (L(d.s) ** GAM - L(d.r) ** GAM) - RHO * np.log(d.y / d.x)
d["eps3"] = DEL * (L(d.qn) ** GAM - L(d.pn) ** GAM) - RHO * np.log(d.y_prime / d.x_prime)
d["eps4"] = DEL * (L(d.sn) ** GAM - L(d.rn) ** GAM) - RHO * np.log(d.y_prime / d.x_prime)
d["eta4"] = d["eps4"] / RHO

d["e1"] = np.log(d.p * d.x / (d.q * d.y))
d["e2"] = np.log(d.r * d.x / (d.s * d.y))
d["e3"] = np.log(d.pn * d.x_prime / (d.qn * d.y_prime))
d["e4"] = np.log(d.rn * d.x_prime / (d.sn * d.y_prime))

amp = d.n.astype(float) ** GAM
print("\n=== identity  eps4 = eps3 + N^gamma (eps2 - eps1) ===")
print("max |diff| = %.3e" % np.max(np.abs(d.eps4 - (d.eps3 + amp * (d.eps2 - d.eps1)))))
print("=== identity  e4 = e3 + N (e2 - e1)   (paper's version) ===")
print("max |diff| = %.3e" % np.max(np.abs(d.e4 - (d.e3 + d.n * (d.e2 - d.e1)))))
print("amplification N^gamma : N=2 -> %.4f ,  N=3 -> %.4f" % (2 ** GAM, 3 ** GAM))

d["resp"] = d.choice.map({"X": 1, "Indifferent": 0, "Y": -1})
assert d.resp.notna().all(), d.choice.unique()
d["departure"] = (d.resp != 0).astype(int)
d["chooseA"] = np.where(d.resp == 1, 1.0, np.where(d.resp == -1, 0.0, np.nan))
print("\nresponses:", d.resp.value_counts().sort_index().to_dict(),
      "| departures:", int(d.departure.sum()))

print("\n=== descriptives ===")
print(d[["eps1", "eps2", "eps3", "eps4", "eta4", "e4"]].describe().T.to_string())
print("\nsign(eta4):", {int(k): int(v) for k, v in np.sign(d.eta4).value_counts().items()})
print("sign(e4)  :", {int(k): int(v) for k, v in np.sign(d.e4).value_counts().items()})
print("corr(eta4, e4) = %.4f" % d[["eta4", "e4"]].corr().iloc[0, 1])

d.to_csv(os.path.join(OUT, "ci_frame.csv"), index=False, encoding="utf-8")
print("\nsaved ci_frame.csv rows=%d cols=%d" % d.shape)
