# Replication package

**Is Curvature a Property of the Person? Compound Invariance and Cognitive Load in the
Same Sample**
Tetsuya Shimokawa and Yuqin Xiao

This package contains the materials used to run the experiment, the experimental
data, and the analysis code for every number reported in the paper and in its online
appendix.

---

## Access to the data

The package has two parts.

- **Code, experiment materials and aggregate results** are public in the GitHub
  repository <https://github.com/TetsuyaShimokawa/curvature-compound-invariance-replication>.
- **Participant-level data** are deposited on Zenodo with restricted access
  (<https://doi.org/10.5281/zenodo.25229201>). The Zenodo record holds the complete package,
  including the files listed below. Editors and reviewers receive an access link
  with the submission. Other researchers can request access through the Zenodo
  record or from the corresponding author.

The participant-level files are

```
source/results/20260715/ci_results_2026-07-15_14.csv
source/results/20260715/pwf_results_2026-07-15_14.csv
source/results/20260715/Studentid_2026-07-15_14.csv
source/results/20260715/Studentid_agent_2026-07-15_14.csv
source/results/20260715/pwf_comprehension_events_2026-07-15_14.csv
output/ci_frame.csv
output/figure_s8_timeout_overruns.csv
code/ci_example_chains.csv
```

The last three are written by the scripts from the first five. If you obtained the
code from GitHub, place the five data files in `source/results/20260715/` before
running anything. The complete package from Zenodo runs as it is.

---

## Quick start

```bash
pip install -r requirements.txt
cd code
python 00_paths.py
```

`00_paths.py` prints

```
sessions 75 | pwf 900 rows / 75 people | ci 375 rows
pwf conditions: {'normal': 450, 'time_pressure': 375, 'number_memory': 75}
```

If it does, the package is working. Nothing needs to be edited: every path is
resolved from the location of the code itself, so the package runs from wherever it
is unpacked.

Then either run everything,

```bash
python run_all.py
```

or run individual scripts in the order given below. Results are written to
`output/`.

---

## Layout

```
replication_package/
├── README.md              this file
├── CHANGES.md             what changed in each version
├── DATA_DICTIONARY.md     every column of the data files
├── LICENSE                MIT license for the code
├── LICENSE-DATA.md        CC BY 4.0 for the data and the documentation
├── CITATION.cff
├── MANIFEST.md            every file, with row and column counts
├── requirements.txt
├── run_all.py             runs the scripts in dependency order
├── code/                  the analysis scripts, one block of results each
├── output/                everything the scripts write (created on first run)
├── experiment/            what the participants saw and the software that ran it
│   ├── instructions_ja.pdf
│   ├── instructions_en.pdf
│   └── app/               the web application
└── source/
    ├── reference/         estimate tables the scripts read (point estimates, bootstrap draws, curve grid)
    └── results/           the data and the loading code
        ├── analyze_pwf_ci_20260715.py
        ├── mobile_phone_sample_filter_20260721.py
        └── 20260715/
            ├── ci_results_2026-07-15_14.csv
            ├── pwf_results_2026-07-15_14.csv
            ├── Studentid_2026-07-15_14.csv
            ├── Studentid_agent_2026-07-15_14.csv
            ├── pwf_comprehension_events_2026-07-15_14.csv
            └── paper_submission_20260721/
                ├── interval_pwf_model.py
                └── normalized_interval_pwf_model.py
```

The nesting under `source/` is not decorative. The four modules in it resolve their
own data paths from their own position on disk, so the directory shape they expect is
reproduced exactly. Their executable content is what produced the published numbers.
Two edits were made for this release and neither touches any computation: the
analysis scripts in `code/` had one absolute path replaced, and
`analyze_pwf_ci_20260715.py` was given its present name, with six comments and one
output-directory name reworded to match. No statistical procedure, threshold, sample
rule or random seed was changed.

---

## Experiment materials

| File | Content |
|---|---|
| `experiment/instructions_ja.pdf` | the twelve-page instruction document as the participants received it, in Japanese |
| `experiment/instructions_en.pdf` | our English translation, covering the procedure, the practice items, the comprehension check with its six questions and correct answers, and every screen of the application. The text and screenshots are reproduced from Sections B and C of the online appendix, so section, table and figure numbers are those of the appendix |
| `experiment/app/` | the source of the web application that ran the experiment |

The experiment ran as a React and FastAPI web application at
`https://probweighting.vercel.app/`, with the responses written to a Postgres
database. Participants used their own devices in the classroom.
`experiment/app/README.md` documents deployment and
`experiment/app/README.local-experiment.md` documents a local run. The two
`.env.example` files hold placeholders only; no credentials are included, and the
application ships with no data.

The instructions, the comprehension check and every screen were in Japanese. The
experiment involved no deception, and every participant was paid according to the
incentive scheme described in the paper.

---

## Data

Five files, all from the sessions of 14 and 15 July 2026.

| File | Rows | Content |
|---|---|---|
| `Studentid_2026-07-15_14.csv` | 78 | one row per participant: assignment to the compounding integer and the stake level, completion status |
| `Studentid_agent_2026-07-15_14.csv` | 78 | the same participants with `terminal_type`, which drives the exclusion |
| `ci_results_2026-07-15_14.csv` | 390 | one row per compound invariance trial: the generated $p,q,r$ and amounts, the elicited $y,s,y'$, and the Step 4 response |
| `pwf_results_2026-07-15_14.csv` | 936 | one row per certainty-equivalent list: condition, switching row, bracket, response time, and a `payload` field holding all twenty row choices |
| `pwf_comprehension_events_2026-07-15_14.csv` | 99 | one row per comprehension-check attempt |

78 participants completed; three used a mobile telephone and are excluded, leaving
75. The exclusion is applied inside `load_clean_data()` and is reproduced by
`Studentid_agent_2026-07-15_14.csv`, whose `terminal_type` column reads
Windows PC 66, Mac 8, iPhone 3, iPad 1. Only the phone class is excluded; the tablet
is retained.

Three behavioural criteria were also set in advance: the same entry at every
question of the compound invariance task, only endpoints in the certainty-equivalent
task, and abandoning the session part way through. No participant meets any of them,
so none is operative. `24_exclusion_criteria.py` checks all three and writes
`output/exclusion_criteria_check.csv`.

**De-identification.** The identifiers in these files are already surrogates
assigned when the data were exported: participant numbers run consecutively from
8726922 and session identifiers are of the form `review-session-051`. Two further
columns, `name` (which held strings of the form `Participant 051`) and
`student_id_hash`, carried no analytic information and have been removed from this
release. Nothing else was altered, and no row was dropped. Gender is retained
because the paper reports its distribution.

---

## Order of execution

`01` writes `ci_frame.csv`, which most of the later scripts read, so run it first.
`09` needs `08`, and `11` needs `06` and `08`.

| Script | Produces | Approximate time |
|---|---|---|
| `00_paths.py` | check that the package loads | seconds |
| `01_build_frame.py` | `ci_frame.csv`; verifies the propagation identity | seconds |
| `03_calibration.py` | per-stage dispersion, the tolerance, reliability | seconds |
| `03b_bracket_resolution.py` | bracket width to measurement resolution | seconds |
| `04_ntest.py` | the split by compounding integer | ~1 min |
| `05_direction.py` | direction of departures | ~3 min |
| `05b_regressions.py` | the $e_4$ and $\eta_4$ conditional logits | ~3 min |
| `06_tremble.py` | the mixture with random responding | ~17 min |
| `07_verify_convergence.py` | convergence check for the joint model | ~2 min |
| `08_twobytwo.py` | load by consistency, thresholds 1--4 | ~18 min |
| `09_tost.py` | equivalence tests (needs `08`) | seconds |
| `10_subgroup.py` | the participants who never used the middle category | seconds |
| `11_figures.py` | the three figures (needs `06` and `08`) | ~1 min |
| `25_figure_n3_single_panel.py` | the one-panel variant of the third figure (needs `08`) | seconds |
| `13_items.py` | the realized item distribution and example chains | seconds |
| `14_mean_shift.py` | the mean shift in the residuals | seconds |
| `15_delta_rho.py` | $\delta/\rho$ across the two modules | seconds |
| `16_grid_only.py` | the grid-only counterfactual | seconds |
| `17_threshold_rule.py` | the threshold rule check | seconds |
| `18_shrinkage.py` | shrinkage against curvature | ~10 min |
| `19_payment_columns.py` | audit of the settlement columns | seconds |
| `20_mixture_full_table.py` | all thirteen mixture parameters | ~17 min |
| `21_restore_excluded.py` | the three excluded records restored | ~31 min |
| `22_bootstrap_pvalues.py` | bootstrap $p$ values for the two load contrasts | ~22 min |
| `23_ce_descriptives.py` | descriptive statistics for the 900 certainty equivalents | seconds |
| `24_exclusion_criteria.py` | the three behavioural exclusion criteria checked against the data | seconds |
| `26_table2_table3.py` | Tables 2 and 3 assembled (needs `01`, `06`, `20`) | < 1 min |
| `27_ev_residual_gee.py` | Section 4.3 under three estimators | ~4 min |
| `28_ci_ev_residual_gee.py` | Section 4.3 Models 1 and 2 | ~6 min |
| `29_figures_1_and_4.py` | Figure 1 (task structure) and Figure 4 (weighting curves) | seconds |
| `30_figure_2.py` | Figure 2 (final responses in the compound invariance task) | seconds |
| `31_figure_s8_overrun.py` | the Online Appendix figure of timeout overruns | seconds |
| `32_dependence_and_deadline.py` | Section 4.2: the correlation between stages and the tolerance when the observed dependence is used; Section 4.4: the deadline effect without a model | seconds |

Everything runs in about two hours. `run_all.py` does it in this order and skips
nothing.

**Two versions of the third figure.** `11_figures.py` writes
`figure_n3_threshold_robustness.pdf`, which has two panels, the second being the
equivalence test of the consistency effect against the load effect.
`25_figure_n3_single_panel.py` writes
`figure_n3_threshold_robustness_single.pdf`, which is the first panel alone. Both
read the same inputs and neither recomputes anything; which one a given draft uses
depends only on whether it makes the equivalence claim. Everything else in this
package is shared.

---

## One thing that will bite you if you write your own likelihood

With the default finite-difference step of `scipy.optimize.minimize`
(`method="L-BFGS-B"`, `eps=1e-8`) the mixture likelihood **converges falsely**. The
routine reports success after a single iteration with the mixture shares still at
their starting values, at a log-likelihood 45 units below the optimum. It was caught
only because the bootstrap interval endpoints equalled the point estimate.

Every likelihood here therefore uses

```python
{"maxiter": 20000, "maxfun": 60000, "ftol": 1e-15, "gtol": 1e-10, "eps": 1e-6}
```

together with a grid of starting values for the mixture shares, and the iteration
count is inspected for every reported fit. These settings are in
`00_paths.LBFGSB_OPTIONS`.

---

## Numbers you can check first

Running `00_paths.py`, `01_build_frame.py`, `03_calibration.py` and
`32_dependence_and_deadline.py` takes under a minute and reproduces the central
quantities:

| Quantity | Value |
|---|---|
| Participants / CE tasks / CI trials | 75 / 900 / 375 |
| Rate of the response the axiom predicts | .256 |
| Dispersion of a single elicitation, IQR and SD | 0.204 and 0.307 |
| Required tolerance $\tau$, stages treated as independent | 0.19 to 0.29 |
| Correlation of the residuals of stages 1 and 2 | 0.910 |
| Required tolerance $\tau$, observed dispersion of the final residual | 0.11 to 0.14 |
| Resolution of the twenty-row list | 0.031 |
| Deadline shift of the normalized certainty equivalent, low and high probability | +0.061 and −0.066 |

---

## Requirements

Python 3.10 or later with `numpy`, `pandas`, `scipy`, `statsmodels` and
`matplotlib`. Exact versions are not required; the results are not sensitive to
them, and every random seed is fixed in the scripts.

## License

The code (`code/`, `source/**/*.py`, `run_all.py`, `experiment/app/`) is released under
the MIT License; see `LICENSE`. The data, the instructions and the documentation are
released under the Creative Commons Attribution 4.0 International License; see
`LICENSE-DATA.md`.

## Contact

Tetsuya Shimokawa, School of Management, Tokyo University of Science.
simokawa@rs.tus.ac.jp
