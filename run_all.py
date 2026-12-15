# -*- coding: utf-8 -*-
"""Run every analysis script in dependency order.

    python run_all.py            everything, about two hours
    python run_all.py --fast     only the scripts that finish in under a minute
    python run_all.py --list     print the order and stop

Each script is run as a separate process so that one failure does not stop the
rest; a summary is printed at the end and written to output/run_all_log.txt.
"""
import argparse
import io
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "code")
OUT = os.path.join(HERE, "output")
os.makedirs(OUT, exist_ok=True)

# (script, approximate minutes, needs)
ORDER = [
    ("00_paths.py", 0, "load check"),
    ("01_build_frame.py", 0, "writes ci_frame.csv"),
    ("03_calibration.py", 0, "needs 01"),
    ("03b_bracket_resolution.py", 0, ""),
    ("13_items.py", 0, ""),
    ("19_payment_columns.py", 0, ""),
    ("23_ce_descriptives.py", 0, ""),
    ("24_exclusion_criteria.py", 0, "behavioural exclusion criteria"),
    ("14_mean_shift.py", 0, "needs 01"),
    ("15_delta_rho.py", 0, "needs 01"),
    ("16_grid_only.py", 0, "needs 01"),
    ("17_threshold_rule.py", 0, "needs 01"),
    ("10_subgroup.py", 0, "needs 01"),
    ("04_ntest.py", 1, "needs 01"),
    ("05_direction.py", 3, "needs 01"),
    ("05b_regressions.py", 3, "needs 01"),
    ("07_verify_convergence.py", 2, ""),
    ("18_shrinkage.py", 10, ""),
    ("06_tremble.py", 17, "writes tremble2_points.csv"),
    ("20_mixture_full_table.py", 17, "writes mixture_full_draws.csv"),
    ("22_bootstrap_pvalues.py", 22, "needs 20"),
    ("08_twobytwo.py", 18, "writes twobytwo_thresholds.csv"),
    ("09_tost.py", 0, "needs 08"),
    ("11_figures.py", 1, "needs 06 and 08"),
    ("25_figure_n3_single_panel.py", 0, "one-panel variant, needs 08"),
    ("21_restore_excluded.py", 31, ""),
    ("26_table2_table3.py", 0, "assembles Tables 2 and 3, needs 01/06/20"),
    ("27_ev_residual_gee.py", 4, "Section 4.3 by GEE and cluster bootstrap"),
    ("28_ci_ev_residual_gee.py", 6, "Section 4.3 Models 1 and 2, ported GEE"),
    ("29_figures_1_and_4.py", 0, "Figures 1 and 4"),
    ("30_figure_2.py", 0, "Figure 2"),
    ("31_figure_s8_overrun.py", 0, "Online Appendix timeout-overrun figure"),
    ("32_dependence_and_deadline.py", 0,
     "Section 4.2 observed dependence, Section 4.4 deadline effect"),
]

ap = argparse.ArgumentParser()
ap.add_argument("--fast", action="store_true",
                help="only the scripts that finish in under a minute")
ap.add_argument("--list", action="store_true", help="print the order and stop")
args = ap.parse_args()

todo = [x for x in ORDER if not args.fast or x[1] == 0]
if args.list:
    for s, m, note in todo:
        print("  %-28s %3s min  %s" % (s, m or "<1", note))
    sys.exit(0)

print("running %d scripts, about %d minutes\n" % (todo and len(todo),
                                                  sum(m for _s, m, _n in todo)))
log, t0 = [], time.time()
for s, m, _note in todo:
    t = time.time()
    sys.stdout.write("  %-28s " % s)
    sys.stdout.flush()
    r = subprocess.run([sys.executable, os.path.join(CODE, s)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    dt = time.time() - t
    ok = r.returncode == 0
    print("%s  %5.0f s" % ("ok  " if ok else "FAIL", dt))
    log.append("=" * 78)
    log.append("%s   exit=%d   %.0f s" % (s, r.returncode, dt))
    log.append((r.stdout or "")[-4000:])
    if not ok:
        log.append("--- stderr ---")
        log.append((r.stderr or "")[-3000:])

io.open(os.path.join(OUT, "run_all_log.txt"), "w",
        encoding="utf-8").write("\n".join(log))
bad = [s for (s, _m, _n), line in zip(todo, log[1::4]) if "exit=0" not in line]
print("\ntotal %.0f min. full log in output/run_all_log.txt"
      % ((time.time() - t0) / 60))
print("failures:", bad or "none")
