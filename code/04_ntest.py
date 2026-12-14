# -*- coding: utf-8 -*-
"""Can the calibration device be made PRODUCTIVE rather than merely destructive?

The noise-only (exact-CI) model does not just predict the overall rate .256 -- it predicts
how that rate must vary with the compounding factor N, because the amplification is N^gamma:

    sd(eta4) = sigma * sqrt(1 + 2 N^(2 gamma))     -> mult(2)=2.521, mult(3)=3.244
    P(satisfied | N) = 2*Phi( tau / (sigma * mult(N)) ) - 1

tau/sigma is pinned by the OVERALL rate, so the N-split is a genuine out-of-sample
prediction with ZERO free parameters. If the observed N-split departs from it, the data
contain CI information that the aggregate rate cannot deliver.
"""
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
_PKGROOT = _os.path.join(_ROOT, "source", "results")
_REF = _os.path.join(_ROOT, "source", "reference")
_OUTDIR = _os.path.join(_ROOT, "output")
import sys, os, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
OUT = _OUTDIR
rng = np.random.default_rng(20260804)

d = pd.read_csv(os.path.join(OUT, "ci_frame.csv"))
GAM = 0.710266
d["sat"] = (d.resp == 0).astype(int)
N = d.n.to_numpy(float)
mult = np.sqrt(1.0 + 2.0 * N ** (2 * GAM))
obs_overall = d.sat.mean()
print("overall satisfied rate = %.4f  (%d / %d)" % (obs_overall, d.sat.sum(), len(d)))
print("amplification multiplier: N=2 -> %.4f , N=3 -> %.4f"
      % (np.sqrt(1 + 2 * 2 ** (2 * GAM)), np.sqrt(1 + 2 * 3 ** (2 * GAM))))


def rate(k, m):            # k = tau/sigma
    return np.mean(2 * norm.cdf(k / m) - 1)


k_hat = brentq(lambda k: rate(k, mult) - obs_overall, 1e-6, 20)
print("\ntau/sigma pinned by the overall rate: %.4f" % k_hat)

print("\n=== zero-free-parameter prediction of the N-split ===")
rows = []
for n in (2, 3):
    m = mult[N == n]
    pred = rate(k_hat, m)
    o = d[d.n == n]
    obs = o.sat.mean()
    se = np.sqrt(obs * (1 - obs) / len(o))
    rows.append(dict(N=n, trials=len(o), obs=obs, se=se, pred=pred, diff=obs - pred))
    print("  N=%d  n=%3d  observed %.4f (se %.4f)   noise-only prediction %.4f   diff %+.4f"
          % (n, len(o), obs, se, pred, obs - pred))
R = pd.DataFrame(rows)
gap_obs = float(R.obs[R.N == 3].iloc[0] - R.obs[R.N == 2].iloc[0])
gap_pred = float(R.pred[R.N == 3].iloc[0] - R.pred[R.N == 2].iloc[0])
print("\n  observed  P(sat|N=3) - P(sat|N=2) = %+.4f" % gap_obs)
print("  predicted P(sat|N=3) - P(sat|N=2) = %+.4f   (noise-only MUST be negative)" % gap_pred)

# participant cluster bootstrap on the gap, and on (observed gap - predicted gap)
ids = d.student_id.unique()
IDX = {i: np.flatnonzero(d.student_id.to_numpy() == i) for i in ids}
bg, bd = [], []
for _ in range(20000):
    pick = rng.choice(ids, len(ids), replace=True)
    idx = np.concatenate([IDX[i] for i in pick])
    s = d.sat.to_numpy()[idx]; nn = N[idx]; mm = mult[idx]
    if (nn == 2).sum() < 5 or (nn == 3).sum() < 5:
        continue
    o2, o3 = s[nn == 2].mean(), s[nn == 3].mean()
    ov = s.mean()
    bg.append(o3 - o2)
    try:
        kb = brentq(lambda k: rate(k, mm) - ov, 1e-6, 20) if 0 < ov < 1 else np.nan
        p2 = rate(kb, mm[nn == 2]); p3 = rate(kb, mm[nn == 3])
        bd.append((o3 - o2) - (p3 - p2))
    except Exception:
        pass
bg = np.array(bg); bd = np.array(bd)
print("\n  cluster bootstrap (%d reps):" % len(bg))
print("    observed gap            %+.4f  95%% CI [%+.4f, %+.4f]"
      % (gap_obs, np.percentile(bg, 2.5), np.percentile(bg, 97.5)))
print("    excess over noise-only  %+.4f  95%% CI [%+.4f, %+.4f]  -> excludes 0: %s"
      % (gap_obs - gap_pred, np.percentile(bd, 2.5), np.percentile(bd, 97.5),
         np.percentile(bd, 2.5) > 0 or np.percentile(bd, 97.5) < 0))
p = (np.sum(np.abs(bd - bd.mean()) >= abs(gap_obs - gap_pred)) + 1) / (len(bd) + 1)
print("    bootstrap p (excess = 0): %.4f" % p)

print("\n=== same idea on the amount manipulation, if present ===")
if "amount_level" in d.columns:
    print(d.groupby("amount_level").agg(trials=("sat", "size"), sat=("sat", "mean")).to_string())
print("\n=== observed vs noise-only over the whole |eta4| distribution ===")
sig_grid = (0.204, 0.307)
for sg in sig_grid:
    tau = k_hat * sg
    print("  sigma=%.3f -> tau=%.3f :" % (sg, tau), end=" ")
    sim = rng.normal(0, 1, (4000, len(d))) * (sg * mult)
    pr = np.mean(np.abs(sim) < tau, axis=0)
    print("mean predicted %.4f | observed %.4f" % (pr.mean(), obs_overall))
q = np.abs(d.eta4)
print("\n  observed |eta4| quantiles: " +
      "  ".join("%d%%=%.3f" % (p_, q.quantile(p_ / 100)) for p_ in (10, 25, 50, 75, 90)))
for sg in sig_grid:
    s = np.abs(rng.normal(0, 1, 200000) * sg * np.repeat(mult, 200000 // len(mult) + 1)[:200000])
    print("  noise-only |eta4| (sigma=%.3f):   " % sg +
          "  ".join("%d%%=%.3f" % (p_, np.percentile(s, p_)) for p_ in (10, 25, 50, 75, 90)))
R.to_csv(os.path.join(OUT, "ntest.csv"), index=False)
