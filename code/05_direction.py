# -*- coding: utf-8 -*-
"""Stage 3: directional symmetry test, unconditional and conditional on eta_4."""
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
rng = np.random.default_rng(20260804)

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
pid = d["student_id"].values
dep = d[d.departure == 1].copy()
print("departures: %d from %d participants" % (len(dep), dep.student_id.nunique()))


def cluster_boot_prop(sub, col, B=20000):
    """participant cluster bootstrap of mean(col)"""
    groups = [g[col].values for _, g in sub.groupby("student_id")]
    n = len(groups)
    out = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, n)
        v = np.concatenate([groups[i] for i in idx])
        out[b] = v.mean()
    return np.percentile(out, [2.5, 97.5]), out


def sign_flip_p(sub, col, B=50000):
    """two-sided participant-level sign-flip permutation test of mean(col)=0.5"""
    g = sub.groupby("student_id")[col].agg(["sum", "count"])
    dev = (g["sum"] - 0.5 * g["count"]).values          # participant contribution
    obs = dev.sum()
    n = len(dev)
    cnt = 0
    for b in range(B):
        sgn = rng.choice([-1.0, 1.0], n)
        if abs((dev * sgn).sum()) >= abs(obs) - 1e-12:
            cnt += 1
    return (cnt + 1) / (B + 1), obs


print("\n" + "=" * 96)
print("A. UNCONDITIONAL directional test  H0: pi_A = 0.5")
pa = dep.chooseA.mean()
ci_, _ = cluster_boot_prop(dep, "chooseA")
p_sf, obs = sign_flip_p(dep, "chooseA")
print("  pi_A = %.4f  (%d/%d)   cluster-boot 95%% CI [%.4f, %.4f]   sign-flip p = %.4f"
      % (pa, dep.chooseA.sum(), len(dep), ci_[0], ci_[1], p_sf))

print("\n" + "=" * 96)
print("B. Does the choice follow sign(eta_4) or sign(e_4)?")
for v in ("eta4", "e4"):
    dd = dep[np.sign(dep[v]) != 0]
    match = (np.sign(dd[v]) == np.where(dd.chooseA == 1, 1, -1)).mean()
    print("  align with sign(%-4s) = %.4f   (n=%d)" % (v, match, len(dd)))
    ct = pd.crosstab(np.sign(dd[v]), dd.chooseA)
    ct.index = ["%s<0" % v, "%s>0" % v]
    ct.columns = ["chose B", "chose A"]
    print(ct.to_string(), "\n")

print("=" * 96)
print("C. CONDITIONAL test: pi_A within strata of |eta_4|")
rows = []
for c in (0.02, 0.05, 0.10, 0.15, 0.20, 0.30):
    sub = dep[dep.eta4.abs() <= c]
    if len(sub) < 8:
        rows.append((c, len(sub), sub.student_id.nunique(), np.nan, np.nan, np.nan, np.nan))
        continue
    m = sub.chooseA.mean()
    ci2, _ = cluster_boot_prop(sub, "chooseA", B=20000)
    p2, _ = sign_flip_p(sub, "chooseA", B=50000)
    rows.append((c, len(sub), sub.student_id.nunique(), m, ci2[0], ci2[1], p2))
t = pd.DataFrame(rows, columns=["|eta4|<=", "n_dep", "n_part", "pi_A", "ci_lo", "ci_hi", "p_signflip"])
print(t.to_string(index=False, float_format=lambda v: "%.4f" % v))

print("\n" + "=" * 96)
print("D. Same but stratified on |e_4| (the paper's residual) for contrast")
rows = []
for c in (0.02, 0.05, 0.10, 0.20):
    sub = dep[dep.e4.abs() <= c]
    if len(sub) < 8:
        rows.append((c, len(sub), sub.student_id.nunique(), np.nan, np.nan, np.nan, np.nan)); continue
    m = sub.chooseA.mean()
    ci2, _ = cluster_boot_prop(sub, "chooseA", B=20000)
    p2, _ = sign_flip_p(sub, "chooseA", B=50000)
    rows.append((c, len(sub), sub.student_id.nunique(), m, ci2[0], ci2[1], p2))
print(pd.DataFrame(rows, columns=["|e4|<=", "n_dep", "n_part", "pi_A", "ci_lo", "ci_hi", "p_signflip"])
      .to_string(index=False, float_format=lambda v: "%.4f" % v))

print("\n" + "=" * 96)
print("E. What delta/rho would centre eta_4 at zero?  (diagnostic)")
d2 = d.copy()
base = (-np.log(d2.sn)) ** 0.710266 - (-np.log(d2.rn)) ** 0.710266   # multiplies delta/rho
prz = np.log(d2.y_prime / d2.x_prime)
for k in (0.6, 0.7, 0.8, 0.889802, 1.0, 1.2, 1.5):
    eta = k * base - prz
    print("  delta/rho=%.4f -> mean eta4=%+.4f  median=%+.4f  share>0=%.3f"
          % (k, eta.mean(), eta.median(), (eta > 0).mean()))
sol = (prz / base).replace([np.inf, -np.inf], np.nan).median()
print("  delta/rho that makes the MEDIAN trial exactly indifferent = %.4f" % sol)
