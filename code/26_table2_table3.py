# -*- coding: utf-8 -*-
"""Stage 6: assemble Table 2 and Table 3 of the main text.

Table 2 pairs, on a common scale, the indifference tolerance tau that the
accumulated-error account needs in order to reproduce the observed consistency
rate with the error g implied by the elicitation grid.  Table 3 compares the
curvature estimates with and without a uniform response component.

The inputs are produced by 01_build_frame.py (ci_frame.csv),
03b_bracket_resolution.py (grid widths), 06_tremble.py / 20_mixture_full_table.py
(mixture estimates) and 07_verify_convergence.py (primary interval model)."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, math, numpy as np, pandas as pd                      # noqa: E402
from scipy.stats import norm                                         # noqa: E402
from scipy.optimize import brentq                                    # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
OUT = _OUTDIR

RHO, GAM = 1.186308, 0.710266          # primary interval model, as elsewhere
RATE = 96 / 375                        # observed axiom-consistent rate

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
d["eta1"] = d.eps1 / RHO
d["eta2"] = d.eps2 / RHO
d["eta3"] = d.eps3 / RHO
Nv = d["n"].to_numpy()

print("=" * 96)
print("Table 2.  Indifference tolerance required by the accumulated-error account")
print("          and error implied by the elicitation grid")
print("=" * 96)

# --- tau/sigma from the observed rate, Proposition 2.1 and gamma ---------------
amp = np.sqrt(1.0 + 2.0 * Nv.astype(float) ** (2 * GAM))
k = brentq(lambda t: np.mean(2 * norm.cdf(t / amp) - 1) - RATE, 1e-6, 40)
print(f"\n  design mix: N=2 {(Nv == 2).sum()} trials, N=3 {(Nv == 3).sum()} trials")
print(f"  sd multiplier: N=2 {math.sqrt(1+2*2**(2*GAM)):.4f}, "
      f"N=3 {math.sqrt(1+2*3**(2*GAM)):.4f}")
print(f"  tau / sigma solved from the observed rate {RATE:.4f}: {k:.4f}")


def disp(cols):
    """IQR-based and conventional dispersion, averaged over the named residuals."""
    iqr = float(np.mean([(d[c].quantile(.75) - d[c].quantile(.25)) / 1.349
                         for c in cols]))
    sd = float(np.mean([(d[c] - d[c].mean()).std() for c in cols]))
    return iqr, sd


all3 = ("eta1", "eta2", "eta3")
free = ("eta1", "eta3")                # the two free-entry stages
i_all, s_all = disp(all3)
i_free, s_free = disp(free)

# --- g on the two scales, from the realized bracket widths --------------------
w_range = 1.0 / 19.0
g_range = w_range / math.sqrt(12.0)
W_LOG = 0.106                          # median bracket width in log money
g_log = W_LOG / math.sqrt(12.0)
print(f"\n  grid: width {w_range:.4f} of range -> g = {g_range:.4f} (range ratio)")
print(f"        width {W_LOG:.3f} in log money -> g = {g_log:.4f} (log ratio)")

# --- sigma_c from the certainty-equivalent task ------------------------------
sig_nl_primary, sig_nl_mixture = np.nan, np.nan
f = os.path.join(OUT, "mixture_full_summary.csv")
if os.path.exists(f):
    m = pd.read_csv(f).set_index(pd.read_csv(f).columns[0])
    if "sigma_NL" in m.index:
        sig_nl_mixture = float(m.loc["sigma_NL", "estimate"])
f = os.path.join(OUT, "tremble2_points.csv")
if os.path.exists(f) and np.isnan(sig_nl_primary):
    t = pd.read_csv(f)
    for c in t.columns:
        if c.lower() in ("sigma_ncp_base", "sigma_nl_base", "s_ncp_base"):
            sig_nl_primary = float(t[c].iloc[0])
if np.isnan(sig_nl_primary):
    sig_nl_primary = 0.1661            # printed by 06_tremble.py (base model)
if np.isnan(sig_nl_mixture):
    sig_nl_mixture = 0.1318

# The main-text table reports g to three decimals; the ratio column is formed
# from the reported value so that the printed row is internally consistent.
g_log_r, g_range_r = round(g_log, 3), round(g_range, 4)
print(f"  reported to three decimals: g = {g_log_r} (log), {g_range_r} (range)")

rows = [
    ("Compound-invariance residuals, IQR-based", "Log ratio", i_all, g_log_r),
    ("Compound-invariance residuals, standard deviation", "Log ratio", s_all, g_log_r),
    ("Same, excluding the stage with constrained input (IQR-based)",
     "Log ratio", i_free, g_log_r),
    ("Same, excluding the stage with constrained input (standard deviation)",
     "Log ratio", s_free, g_log_r),
    ("Certainty-equivalent interval likelihood, no load",
     "Range ratio", sig_nl_primary, g_range_r),
    ("Same, excluding the random-response component",
     "Range ratio", sig_nl_mixture, g_range_r),
]
tab = pd.DataFrame(
    [(lab, sc, sg, k * sg, g, k * sg / g) for lab, sc, sg, g in rows],
    columns=["Source of sigma", "Scale", "sigma", "tau=0.929*sigma", "g", "tau/g"])
print()
print(tab.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
tab.to_csv(os.path.join(OUT, "table2_calibration.csv"), index=False)
print("\n  wrote table2_calibration.csv")

print("\n" + "=" * 96)
print("Table 3.  Curvature with and without a uniform response component")
print("=" * 96)
g_nl_b, g_tp_b = 0.7103, 0.4757        # primary interval model (06_tremble base)
g_nl_m, g_tp_m = 0.7909, 0.6189        # mixture model
f = os.path.join(OUT, "mixture_full_summary.csv")
if os.path.exists(f):
    m = pd.read_csv(f)
    m = m.set_index(m.columns[0])
    for nm, key in (("g_nl_m", "gamma_NL"), ("g_tp_m", "gamma_TP")):
        if key in m.index:
            v = float(m.loc[key, "estimate"])
            if nm == "g_nl_m":
                g_nl_m = v
            else:
                g_tp_m = v

t3 = pd.DataFrame([
    ("No uniform component (Section 4.4)", g_nl_b, g_tp_b,
     g_tp_b - g_nl_b, math.log(g_tp_b / g_nl_b), sig_nl_primary),
    ("Uniform component included (Section 4.5)", g_nl_m, g_tp_m,
     g_tp_m - g_nl_m, math.log(g_tp_m / g_nl_m), sig_nl_mixture),
], columns=["Model", "gamma no load", "gamma time limit",
            "Difference, levels", "Difference, logs", "sigma_c no load"])
print()
print(t3.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
t3.to_csv(os.path.join(OUT, "table3_curvature.csv"), index=False)
print("\n  wrote table3_curvature.csv")

print(f"\n  share of the log effect retained: "
      f"{math.log(g_tp_m/g_nl_m)/math.log(g_tp_b/g_nl_b):.3f}")
print(f"  share of the level effect retained: "
      f"{(g_tp_m-g_nl_m)/(g_tp_b-g_nl_b):.3f}")
