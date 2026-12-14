# -*- coding: utf-8 -*-
"""Stage 7: TOST at two SESOI choices, plus the ratio |b|/|a| with bootstrap CI."""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
OUT = _OUTDIR

R = pd.read_csv(os.path.join(OUT, "twobytwo_thresholds.csv"))
rows = []
for tag in ("main", "inter"):
    for thr in (1, 2, 3, 4):
        f = os.path.join(OUT, "twobytwo_draws_%s_thr%d.csv" % (tag, thr))
        if not os.path.exists(f):
            continue
        dr = pd.read_csv(f)
        base = R[(R.model == tag) & (R.threshold == thr)].iloc[0]
        b, a = float(base.b_g_shift), float(base.a_load_logratio)
        # bootstrap draws of a and b
        a_dr = np.log(dr.gamma_tp / dr.gamma_ncp)
        b_dr = dr.g_shift.to_numpy(float)
        lo90, hi90 = np.percentile(b_dr, [5, 95])
        lo95, hi95 = np.percentile(b_dr, [2.5, 97.5])
        ratio = b_dr / np.abs(a_dr)
        rows.append(dict(
            model=tag, threshold=thr, n_cons=int(base.n_consistent),
            a=a, b=b, b_lo90=lo90, b_hi90=hi90,
            SESOI_half=abs(a) / 2, TOST_half=bool(lo90 > -abs(a) / 2 and hi90 < abs(a) / 2),
            SESOI_full=abs(a), TOST_full=bool(lo90 > -abs(a) and hi90 < abs(a)),
            ratio_b_over_a=b / abs(a),
            ratio_lo=np.percentile(ratio, 2.5), ratio_hi=np.percentile(ratio, 97.5),
            sd_b=b_dr.std(), sd_a=a_dr.std(),
            MDE_b=2.8 * b_dr.std(),
        ))
T = pd.DataFrame(rows)
print("=== TOST at two SESOI definitions, and the effect ratio ===")
print(T.to_string(index=False, float_format=lambda v: "%.4f" % v))

print("\n=== interpretation aids ===")
m = T[(T.model == "main") & (T.threshold.isin([1, 2, 3]))]
print("Load effect a (log gamma ratio): mean %.4f  range [%.4f, %.4f]"
      % (m.a.mean(), m.a.min(), m.a.max()))
print("CI-group effect b            : mean %.4f  range [%.4f, %.4f]"
      % (m.b.mean(), m.b.min(), m.b.max()))
print("b / |a|                       : mean %.3f" % m.ratio_b_over_a.mean())
print("SE(b) ~ %.4f  -> MDE(b) ~ %.4f" % (m.sd_b.mean(), m.MDE_b.mean()))

# attenuation correction using the reliability of the CI measure
for rel in (0.4468, 0.5590):
    print("\nattenuation-corrected b at reliability %.4f:" % rel)
    for _, r in m.iterrows():
        print("   thr>=%d : b_true ~ %+.4f   90%%CI [%.4f, %.4f]  (SESOI_full=%.4f -> TOST %s)"
              % (r.threshold, r.b / rel, r.b_lo90 / rel, r.b_hi90 / rel, r.SESOI_full,
                 "pass" if (r.b_lo90 / rel > -r.SESOI_full and r.b_hi90 / rel < r.SESOI_full) else "FAIL"))

print("\n=== gamma cell means (main-effect model) ===")
for _, r in R[R.model == "main"].iterrows():
    g0n, g0t = r.gamma_ncp, r.gamma_tp
    g1n, g1t = g0n * np.exp(r.b_g_shift), g0t * np.exp(r.b_g_shift)
    print("thr>=%d  inconsistent: NCP %.4f -> TP %.4f (d=%+.4f) | consistent: NCP %.4f -> TP %.4f (d=%+.4f)"
          % (r.threshold, g0n, g0t, g0t - g0n, g1n, g1t, g1t - g1n))
