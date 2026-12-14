# Data dictionary

Columns that carry analytic content are described below. Columns not listed are
bookkeeping fields written by the application (row identifiers, versions,
timestamps) and are not used by any script.

---

## `ci_results_2026-07-15_14.csv` — 390 rows, one per compound invariance trial

Five trials for each of 78 participants. Analysis uses the 375 trials of the 75
retained participants.

### Assignment

| Column | Meaning |
|---|---|
| `student_id` | participant surrogate, `8726922`–`8726999` |
| `session_id` | session surrogate, one per participant |
| `gender` | `male` or `female` |
| `trial` | position of the trial within the participant's five |
| `n` | the compounding integer $N$, 2 or 3, assigned between participants |
| `amount_level` | `low` or `high`, assigned between participants |
| `amount_multiplier` | 1 for low stakes, 100 for high stakes |
| `ci_assignment_block` | the block of four participants covering the four joint cells |
| `ci_assignment_position` | position within that block |

### The four comparisons

The three elicited quantities are `y`, `s` and `y_prime`; everything else on this
list is set by the generator.

| Column | Meaning |
|---|---|
| `p`, `q` | probabilities of the first comparison, $L(p,x)\sim L(q,y)$, with $p>q$ |
| `x` | the experimenter-set amount, common to the first two comparisons |
| `y` | **elicited** at comparison 1 |
| `r` | probability of the second comparison, $L(r,x)\sim L(s,y)$ |
| `s` | **elicited** at comparison 2, entered in steps of 0.1 percentage points |
| `x_prime` | the experimenter-set amount of the third and fourth comparisons |
| `y_prime` | **elicited** at comparison 3, $L(p^N,x')\sim L(q^N,y')$ |
| `pn`, `qn`, `rn`, `sn` | the compounded probabilities $p^N,q^N,r^N,s^N$ |

### Response

| Column | Meaning |
|---|---|
| `choice` | the Step 4 response: `X` for Lottery A $=L(r^N,x')$, `Y` for Lottery B $=L(s^N,y')$, `Indifferent` for the middle button. The screen showed A and B; X and Y are the stored codes |
| `ci_satisfied` | `t` when `choice` is `Indifferent` |
| `response_time_ms` | time to the Step 4 response |
| `timed_out` | `f` in every trial: the compound invariance task had no deadline |

### Fields that carry no information in this release

`payment_details` is `{}` and `trial_payment_total` is `0` in all 390 trials. The
application settled payment at the final comparison but did not persist the
settlement to the export, so these two columns record nothing about what was paid.
`19_payment_columns.py` audits this. The payment rule itself is described in
Section 3 of the paper.

The nine `mirror_*` columns are empty in all 390 trials. The schema reserves them
for a mirrored presentation in which the two lotteries exchange screen positions;
that version was not run.

---

## `pwf_results_2026-07-15_14.csv` — 936 rows, one per certainty-equivalent list

Twelve lists for each of 78 participants. Analysis uses the 900 lists of the 75
retained participants.

| Column | Meaning |
|---|---|
| `student_id`, `session_id` | as above |
| `task_id` | `bruhin-sheet-1` … `bruhin-sheet-12`, the lottery, from the set of Bruhin, Fehr-Duda and Epper (2010) |
| `task_index` | position in the displayed sequence, 1 to 12 |
| `task_mode` | `normal` (450 tasks), `time_pressure` (375), `number_memory` (75) |
| `time_limit_seconds` | 12 in the deadline condition |
| `timed_out` | `t` for the 35 tasks answered after the deadline had elapsed. These are completed responses, not missing ones, and they enter the likelihood like any other |
| `time_over_seconds` | the ceiling of the overrun in seconds; the exact overrun is `response_time_ms` minus 12,000 |
| `switch_row` | the row the participant clicked, 1 to 20 |
| `switch_lower`, `switch_upper` | the sure amounts bounding the certainty equivalent. `switch_lower` is missing when the choice was at the bottom of the list |
| `switch_status` | `bracketed` (888), `above_range` (9), `below_range` (3) |
| `response_time_ms` | time to submit the list |
| `has_memory_task`, `memory_number`, `memory_input_post`, `memory_post_correct` | the number-memory condition; recall was correct for 72 of 75 |
| `payload` | JSON. Its `choices` field holds all twenty row choices, `A` or `B`. `parse_pwf_choices()` reads it to build the 18,000 rows used by the row-choice structural model. This field accounts for almost all of the file size |
| `prompt` | the Japanese instruction shown above the list |

The twenty sure amounts are not stored. They are generated deterministically by the
application as `floor(high - (high - low) * (row - 1) / 19 + 0.5)` for rows 1 to 20,
and `parse_pwf_choices()` regenerates them.

---

## `Studentid_2026-07-15_14.csv` — 78 rows, one per participant

Assignment and completion. `status` is `completed` for all 78. `ci_assigned_n` and
`ci_amount_level` repeat the between-participant assignment. `load_clean_data()`
selects on `status` and on a seven-digit participant number.

## `Studentid_agent_2026-07-15_14.csv` — 78 rows

The same participants with `terminal_type`: Windows PC 66, Mac 8, iPhone 3, iPad 1.
`mobile_phone_sample_filter_20260721.py` maps this to a brand-neutral device class
and excludes the phone class only, which removes three participants. The tablet is
retained.

## `pwf_comprehension_events_2026-07-15_14.csv` — 99 rows

One row per attempt at the six-question comprehension check. `outcome`, `passed`,
`attempt_number`, `correct_count` and `locked_after` record the attempt. Two
participants reached the three-attempt lock; both passed after an individual
explanation and took part.

---

## Derived file written by the code

`output/ci_frame.csv` — the 375 analysed trials with the elicitation residuals
$\eta_1,\dots,\eta_4$ and the objective expected-value residuals $e_1,\dots,e_4$
attached, together with `resp` (1 for Lottery A, 0 for indifferent, −1 for
Lottery B) and `departure`. Written by `01_build_frame.py` and read by most of the
later scripts.
