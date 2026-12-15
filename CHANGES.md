# Changes to the replication package

## Version 1.1.1 (15 December 2026)

The DOI of the Zenodo record that holds the complete package, <https://doi.org/10.5281/zenodo.25229201>,
was entered in `README.md` and `CITATION.cff`. Nothing else changed.

## Version 1.1 (15 December 2026)

One script was added. The data, the experimental application and the existing
analysis scripts are unchanged.

| Script | Produces | Run time |
|---|---|---|
| `code/32_dependence_and_deadline.py` | Section 4.2: the correlation of the residuals of stages 1 and 2, the dispersion of the final residual by compounding integer against the prediction under independence, and the tolerance that reproduces the observed rate of the middle response when the observed dispersion is used. Section 4.4: the deadline effect on the normalized certainty equivalent, without a model | seconds |

It is registered in `run_all.py` and writes `output/dependence_and_deadline.csv`.

| Reported quantity | Section | Check |
|---|---|---|
| correlation of the stage 1 and stage 2 residuals, 0.910 | 4.2 | 0.9099 |
| standard deviation of the final residual, 0.49 for $N=2$ and 0.39 for $N=3$ | 4.2 | 0.491, 0.391 |
| the same under independent stages, 0.77 and 1.00 | 4.2 | 0.773, 0.995 |
| tolerance reproducing the rate .256: 0.12 (IQR-based), 0.14 (standard deviation), 0.11 (lower 25.6% point of $\lvert\eta_4\rvert$) | 4.2 | 0.120, 0.142, 0.107 |
| the tolerance as a multiple of the grid resolution 0.031, 3.4 to 4.6 | 4.2 | 3.44, 3.87, 4.58 |
| middle responses among the 96 trials with the smallest $\lvert\eta_4\rvert$, 24 | 4.2 | 24 |
| deadline shift, low probability +0.061, high probability −0.066, difference 0.127, 675 lists | 4.4 | +0.0606, −0.0660, 0.1266, 675 |

The regression of Section 4.4 uses the two-sided brackets of the no-load and
deadline lists for lotteries with a probability other than one half, with
participant and lottery fixed effects and standard errors clustered by
participant.

`03_calibration.py` and `26_table2_table3.py` continue to report the benchmark in
which the three stages are treated as independent (tolerance 0.19 to 0.29).

## Version 1.0 (14 December 2026)

The data, the experimental application and the existing analysis scripts are
unchanged. Three scripts were added so that every quantity in the revised main
text is produced by a script in this package, and the bootstrap recomputation
was added to `output/`.

### New scripts

| Script | Produces | Run time |
|---|---|---|
| `code/26_table2_table3.py` | Table 2 (calibration, six rows) and Table 3 (curvature with and without a uniform component) | < 1 min |
| `code/27_ev_residual_gee.py` | Section 4.3 under three estimators side by side, so that the provenance of each reported figure is explicit | 4 min |
| `code/28_ci_ev_residual_gee.py` | Section 4.3 Models 1 and 2 as originally estimated | 6 min |

All three are registered in `run_all.py` and write CSV summaries to `output/`.

Previously the package produced the ingredients of Tables 2 and 3 but not the
assembled tables, did not compute the dispersion of the residuals excluding the
stage with the constrained input, and contained no generalized estimating
equation at all.

### Figure scripts

Every figure in the main text and the Online Appendix is now produced by a script in
this package. Previously Figures 1, 2 and 4 and the Online Appendix figure of timeout
overruns were made outside it.

| Script | Produces | Source |
|---|---|---|
| `code/29_figures_1_and_4.py` | Figure 1 (task structure) and Figure 4 (probability weighting curves) | copy of `generate_main_figures_1_and_4.py` from the review package; only the input and output paths changed |
| `code/30_figure_2.py` | Figure 2 (final responses in the compound invariance task) | new; the bootstrap reproduces `ci_directional_overall_three_categories.csv` of the review package to every digit |
| `code/31_figure_s8_overrun.py` | Online Appendix figure of timeout overruns, with every number in its caption | new |

Figure 4 reads three tables that `29` takes as given and that are now in
`source/reference/`: `primary_bootstrap_draws.csv` (the 2,000 participant-bootstrap
draws of the primary model), `curve_grid.csv` and `gender_weight_profile_points.csv`,
all copied unchanged from the review package. Figures 1 and 4 written by `29` are
pixel-identical to those in `figures/`. The original script for Figure 2 and for the
overrun figure was not preserved, so `30` and `31` were written from the data; the
numbers they print agree with the text and the captions, and the figures match the
published ones in content and layout.

### Provenance of the Section 4.3 figures

Section 4.3 reports two estimators. `28_ci_ev_residual_gee.py` is a port of

    .../prelec_review_package_20260729/project/results/20260715/
      paper_submission_20260721/submission_ready_75/reproducibility_formal75/
      formal75_analysis/ci_ev/run_ci_ev_residual_analysis.py

It keeps the formulas, the working correlation, the clustering and the
marginal-prediction convention of the original and reads the analysis frame
built by `01_build_frame.py` rather than rebuilding it from the raw exports,
because the original also imports a preregistration module that is not part of
this package.

| Reported quantity | Estimator | Script | Check |
|---|---|---|---|
| slope on `abs_e4` 1.067, robust se .364, p .003 | GEE, `violation ~ abs_e4 + C(trial) + n3 + high_stakes` | `28` | 1.0674, .3639, .0034 |
| departure probability at `e4 = 0`, .679 | marginal prediction from the same GEE | `28` | .6787 |
| probability of choosing A at `e4 = 0`, .521 | cluster-bootstrap logit, Online Appendix table "Direction of departures" | `05b` | .5208 |
| slope on `abs_eta4` 0.269, p .397 | cluster-bootstrap logit, no controls | `05b`, `27` | 0.2689, .3969 |
| joint `abs_e4` 1.081, `abs_eta4` −0.033 | cluster-bootstrap logit, no controls | `27` | 1.0813, −0.0327 |

Model 2 of `28` reproduces the stored
`model2_primary_gee_coefficients.csv` of the original analysis to every printed
digit, which is the check that the port is faithful. The working correlation of
Model 1 comes out as .1964 against the .197 quoted in the Online Appendix; the
appendix uses that figure only for a design-effect calculation, which gives an
effective sample of 210 either way.

Two points worth noting when the text is next revised. The equation displayed in
Section 4.3 omits the position, `N` and stake terms that are in the estimated
model. And the text describes .679 as the intercept transformed to a
probability; it is a marginal prediction averaged over the remaining covariates,
as the Online Appendix states. The GEE intercept is 0.435.

### Bootstrap recomputation at 2,000 replications

`output/bootstrap_2000/` holds the logs and summary files from re-running

* `06_tremble.py` and `20_mixture_full_table.py` (reported with 300 replications)
* `08_twobytwo.py` (reported with 600 replications)

with `--boot 2000`. Section I of the Online Appendix reports the comparison.
Point estimates are unchanged to four decimal places and no interval endpoint
moves by more than 0.04.
