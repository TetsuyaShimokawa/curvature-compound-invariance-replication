# -*- coding: utf-8 -*-
"""Section 4.2: the calibration when the observed dependence between stages is
used, and Section 4.4: the deadline effect without a model.

Part A (Section 4.2).  The benchmark of 03_calibration.py treats the residuals
of the first three stages as independent.  Stages 1 and 2 share the elicited
amount y, so their residuals are strongly correlated and the difference
eta2 - eta1, which the chain amplifies by N^gamma, is much less dispersed than
independence implies.  This part reports

  * the correlation of eta1 and eta2,
  * the standard deviation of the final residual eta4 by N, observed and as
    predicted under independence,
  * the tolerance tau that reproduces the observed rate of the middle response
    (.256) when the observed dispersion of eta4 is used, three ways, each as a
    multiple of the grid resolution 0.031,
  * the number of middle responses among the 96 trials with the smallest |eta4|.

Part B (Section 4.4).  The shift of the normalized certainty equivalent under
the deadline, separately for lotteries with probability below and above one
half, from a regression with participant and lottery fixed effects and standard
errors clustered by participant.  No utility or weighting function is involved.

Reads the data through 00_paths.py only.  Writes
output/dependence_and_deadline.csv.  Runs in seconds.
"""
import os
import sys
import importlib.util
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm
import statsmodels.formula.api as smf

sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 60)

CODE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("p0", os.path.join(CODE, "00_paths.py"))
p0 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p0)

_s, _pwf, ci = p0.load()
tasks = p0.pwf_task_frame()

par = pd.read_csv(os.path.join(p0.FA, "primary_point_estimates.csv")).iloc[0]
RHO, GAM, DEL = float(par.rho), float(par.gamma_no_cp), float(par.delta_no_cp)
CR = DEL / RHO
GRID = 0.031          # resolution of the twenty-row list, 03b_bracket_resolution.py
out = []              # (section, quantity, value)


def rec(section, quantity, value):
    out.append((section, quantity, float(value)))


# ------------------------------------------------------------------ Part A
print("=" * 96)
print("A. Section 4.2: residuals with c = delta/rho = %.4f, gamma = %.4f" % (CR, GAM))
ci = ci.copy()
for col in ("p", "q", "r", "s", "x", "y", "x_prime", "y_prime", "n"):
    ci[col] = pd.to_numeric(ci[col], errors="coerce").astype(float)


def H(p, q):
    return (-np.log(q)) ** GAM - (-np.log(p)) ** GAM


a = np.log(ci.y / ci.x)
b = np.log(ci.y_prime / ci.x_prime)
k = ci.n ** GAM
ci["eta1"] = CR * H(ci.p, ci.q) - a
ci["eta2"] = CR * H(ci.r, ci.s) - a
ci["eta3"] = CR * k * H(ci.p, ci.q) - b
ci["eta4"] = CR * k * H(ci.r, ci.s) - b
print("  identity eta4 = eta3 + N^gamma (eta2 - eta1): max |diff| = %.1e"
      % np.abs(ci.eta4 - (ci.eta3 + k * (ci.eta2 - ci.eta1))).max())


def iqr_sd(v):
    return (np.percentile(v, 75) - np.percentile(v, 25)) / 1.349


for e in ("eta1", "eta2", "eta3", "eta4"):
    print("  %s: mean %+.3f  sd %.3f  IQR-based sd %.3f"
          % (e, ci[e].mean(), ci[e].std(), iqr_sd(ci[e])))
sd_avg = float(np.mean([ci[e].std() for e in ("eta1", "eta2", "eta3")]))
iq_avg = float(np.mean([iqr_sd(ci[e]) for e in ("eta1", "eta2", "eta3")]))
print("  single elicitation: mean sd %.3f, mean IQR-based sd %.3f" % (sd_avg, iq_avg))

corr = ci[["eta1", "eta2", "eta3"]].corr()
print("\n  correlations among eta1..eta3:")
print(corr.round(3).to_string())
r12 = float(corr.loc["eta1", "eta2"])
print("\n  corr(eta1, eta2) = %.3f" % r12)
print("  sd(eta2 - eta1) = %.3f   (independence would give %.3f)"
      % ((ci.eta2 - ci.eta1).std(), np.sqrt(2) * sd_avg))
rec("4.2", "corr(eta1, eta2)", r12)
rec("4.2", "sd(eta2 - eta1)", (ci.eta2 - ci.eta1).std())


def indep(N):
    return np.sqrt(1 + 2 * N ** (2 * GAM))


print("\n  standard deviation of the final residual eta4")
for N in (2, 3):
    v = ci.eta4[ci.n == N]
    print("    N=%d: observed sd %.3f (IQR-based %.3f) | independence predicts "
          "%.3f (IQR-based %.3f)"
          % (N, v.std(), iqr_sd(v), sd_avg * indep(N), iq_avg * indep(N)))
    rec("4.2", "sd(eta4) observed, N=%d" % N, v.std())
    rec("4.2", "sd(eta4) under independence, N=%d" % N, sd_avg * indep(N))

n_tr = len(ci)
n_mid = int((ci.choice == "Indifferent").sum())
target = n_mid / n_tr
K = {N: int((ci.n == N).sum()) for N in (2, 3)}
print("\n  middle responses %d of %d = %.3f" % (n_mid, n_tr, target))


def rate(t, sds):
    return sum(K[N] / n_tr * (2 * norm.cdf(t / sds[N]) - 1) for N in (2, 3))


print("  tolerance tau reproducing that rate from the observed dispersion of eta4")
for lab, f in (("IQR-based sd, normal", iqr_sd), ("sd, normal", lambda v: v.std())):
    sds = {N: f(ci.eta4[ci.n == N]) for N in (2, 3)}
    t = brentq(lambda t: rate(t, sds) - target, 1e-4, 5)
    print("    %-22s tau = %.3f   tau / grid = %.1f" % (lab, t, t / GRID))
    rec("4.2", "tau, " + lab, t)
    rec("4.2", "tau / grid, " + lab, t / GRID)
t_emp = float(np.quantile(np.abs(ci.eta4), target))
print("    %-22s tau = %.3f   tau / grid = %.1f"
      % ("empirical |eta4|", t_emp, t_emp / GRID))
rec("4.2", "tau, lower %.1f%% point of |eta4|" % (100 * target), t_emp)
rec("4.2", "tau / grid, empirical", t_emp / GRID)

small = ci.loc[ci.eta4.abs().sort_values(kind="stable").index[:n_mid]]
hits = int((small.choice == "Indifferent").sum())
print("  middle responses among the %d trials with the smallest |eta4|: %d "
      "(chance %.1f)" % (n_mid, hits, n_mid * n_mid / n_tr))
print("  share of trials with |eta4| below the grid resolution: %.3f"
      % (ci.eta4.abs() < GRID).mean())
rec("4.2", "middle responses among the %d smallest |eta4|" % n_mid, hits)

# ------------------------------------------------------------------ Part B
print("\n" + "=" * 96)
print("B. Section 4.4: deadline effect on the normalized certainty equivalent")
tasks["z"] = ((tasks.switch_lower + tasks.switch_upper) / 2 - tasks.low) \
    / (tasks.high - tasks.low)
m = tasks[(tasks.switch_status == "bracketed")
          & (tasks.task_mode != "number_memory")
          & (tasks.probability != 0.5)].copy()
m["T"] = (m.task_mode == "time_pressure").astype(int)
m["Tlow"] = m["T"] * (m.probability < 0.5)
m["Thigh"] = m["T"] * (m.probability > 0.5)
fit = smf.ols("z ~ Tlow + Thigh + C(student_id) + C(canonical_task_id)", m).fit(
    cov_type="cluster", cov_kwds={"groups": m.student_id})
diff = fit.params.Tlow - fit.params.Thigh
tt = fit.t_test("Tlow - Thigh = 0")
print("  lists used %d (two-sided brackets, no-load and deadline, p != 0.5), "
      "participants %d" % (len(m), m.student_id.nunique()))
print("  low probability : %+.3f  (se %.3f)" % (fit.params.Tlow, fit.bse.Tlow))
print("  high probability: %+.3f  (se %.3f)" % (fit.params.Thigh, fit.bse.Thigh))
print("  difference      : %.3f  (se %.3f, p %.4f)"
      % (diff, float(tt.sd.item()), float(tt.pvalue)))
rec("4.4", "lists used", len(m))
rec("4.4", "deadline shift, low probability", fit.params.Tlow)
rec("4.4", "se, low probability", fit.bse.Tlow)
rec("4.4", "deadline shift, high probability", fit.params.Thigh)
rec("4.4", "se, high probability", fit.bse.Thigh)
rec("4.4", "difference", diff)
rec("4.4", "se, difference", float(tt.sd.item()))

mu = tasks[tasks.task_mode != "number_memory"].groupby(
    ["canonical_task_id", "task_mode"]).z.mean().unstack()
mu.insert(0, "probability", tasks.groupby("canonical_task_id").probability.first())
print("\n  mean normalized certainty equivalent by lottery")
print(mu.sort_values("probability").round(3).to_string())

res = pd.DataFrame(out, columns=["section", "quantity", "value"])
res.to_csv(os.path.join(p0.OUT, "dependence_and_deadline.csv"), index=False,
           encoding="utf-8")
print("\nsaved dependence_and_deadline.csv rows=%d" % len(res))
