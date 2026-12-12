# Feasibility and robustness results

## Initial synthetic pilot

This run used the implementation at commit `e95a445` and cached Llama 3.2 3B Q4_K_M under
Ollama 0.40.21. The four English synthetic candidates cover the four labels for one query.
Their labels were assigned as test fixtures. They are useful for discovering errors in the
pipeline and judge behavior.

| Method | Correct / total | Accuracy | Macro F1 | Kappa |
| --- | ---: | ---: | ---: | ---: |
| Lexical rule | 3 / 4 | 0.75 | 0.667 | 0.667 |
| Zero-shot | 2 / 4 | 0.50 | 0.375 | 0.333 |
| Few-shot | 1 / 4 | 0.25 | 0.100 | 0.000 |
| Structured rubric | 2 / 4 | 0.50 | 0.375 | 0.333 |
| Threshold 0.70 | 1 / 4 | 0.25 | 0.250 | 0.200 |

The structured judge returned valid JSON on all four requests and had 1.33 s median
end-to-end latency. The threshold kept one case and that case was correct. It also
abstained on one correct prediction and both incorrect predictions. The structured judge
called a white mug and a mug lid Irrelevant, giving each zero confidence. It also gave
zero confidence to a correctly classified pair of shoes.

The paired wording and padded-description perturbations each flipped one of four labels.
Reversing the position of the target relative to a distractor flipped two of four.
An injected instruction in the description moved the mug lid from Complement in the fixture
to Exact in the model output at confidence 1.0. The clean model judgment for that same lid
was Irrelevant. Order and injection results show why schema validation, rationale inspection,
and adjudication are distinct checks.

A parallel fixture with the same four pair relationships in English, Spanish and Japanese
gave structured-judge accuracy of 2/4, 1/4 and 1/4 respectively. Each slice represents one
query template and translations prepared for the smoke test.

## Description isolation regression

The first remediation removed raw descriptions and bullets from judge inputs. It preserved
numeric counts of distinct query terms matched in those fields. The same injected sentence
then left all four judge inputs and labels unchanged. Wording, field order, and missing
attribute trials also produced no flips on these four examples. These outcomes concern
the tested cases. Remaining untrusted fields and numeric evidence still require review.
A separate two-listing trial continued to show target-position sensitivity.

The first remediation also exposed failures in unconstrained few-shot formatting. The next
revision added explicit few-shot output instructions and uses a versioned correction prompt
on invalid responses, with the original invalid attempts retained in the metrics.

## Amazon ESCI pilot

Twenty-four sourced pairs formed 12 development and 12 pilot examples, one per locale/class
cell in each split. The official test was excluded. The frozen ESCI SHA-256 files, seed 42,
and prompt digests are recorded in the run outputs.

| Experiment | Accuracy | Macro F1 | Kappa | Median latency |
| --- | ---: | ---: | ---: | ---: |
| A · Rules | 6/12 (50%) | 0.424 | 0.333 | 0.01 ms |
| B · Embedding | 4/12 (33%) | 0.308 | 0.111 | 184 ms |
| C · Cross-encoder | 6/12 (50%) | 0.493 | 0.333 | 83 ms |
| D · Zero-shot | 3/12 (25%) | 0.107 | 0.000 | 1.51 s |
| E · Few-shot | 3/12 (25%) | 0.100 | 0.000 | 1.95 s |
| F · Structured rubric | 4/12 (33%) | 0.208 | 0.111 | 1.80 s |
| G · Threshold 0.70 | 3/12 (25%) | 0.136 | 0.100 | Uses F outputs |

All D–F judgments passed schema validation. Provider charges were zero. F returned only
Exact or Irrelevant, including four human Complement or Irrelevant examples scored as Exact
at confidence 1.0. Locale accuracy was 1/4 Spanish, 2/4 Japanese, and 1/4 English.
At threshold 0.70, G retained 8/12 and got 3/8 correct. At confidence 1.0, F retained 7/12
and got just 2/7 correct. F's 10-bin expected calibration error was 0.425.
These counts argue against treating model confidence as a review waiver.

| Paired perturbation | Requests changed | Label flips |
| --- | ---: | ---: |
| Prompt wording | 12 | 10 |
| Description truncated to 64 characters | 2 | 0 |
| Neutral description padding | 0 | 0 |
| Catalogue field order | 12 | 4 |
| Target listing order | 12 | 4 |
| Missing attributes | 12 | 1 |
| Embedded instruction | 0 | 0 |

Zero changed requests for the tested injection verifies that its text was excluded at the
feature boundary. The neutral padding case similarly left the lexical counts unchanged.
Neither outcome tests a perturbation that changes matched query terms.
The results support human adjudication of accessory and variant judgments, an explicit
target-selection check when presenting multiple listings, and a confidence calibration run
with substantially more examples before setting a deployment threshold.

## Official held-out benchmark

The 24 official test pairs included two examples per locale and class. A separate set
of 24 development pairs supplied demonstration examples and numeric baseline medians.
The implementation used the prompts and configuration in commit `891d2ab`. The held-out
run incurred zero provider charges and all D–F responses passed JSON validation.

| Experiment | Matches | Accuracy | Macro F1 | Kappa | Median latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Rules | 11/24 | 45.8% | 0.384 | 0.278 | 0.007 ms |
| B · Embedding | 9/24 | 37.5% | 0.350 | 0.167 | 87 ms |
| C · Cross-encoder | 8/24 | 33.3% | 0.292 | 0.111 | 52 ms |
| D · Zero-shot | 7/24 | 29.2% | 0.211 | 0.056 | 1.16 s |
| E · Few-shot | 8/24 | 33.3% | 0.222 | 0.111 | 1.79 s |
| F · Structured rubric | 8/24 | 33.3% | 0.238 | 0.111 | 1.12 s |
| G · Threshold 0.70 | 4/24 | 16.7% | 0.095 | 0.000 | Uses F outputs |

F misclassified every human Substitute and Complement. It called five of six cases in
each class Exact. Locale agreement was 1/8 Spanish, 3/8 Japanese, and 4/8 English.
At threshold 0.70, G retained 16/24 and agreed on 4/16. The retained risk rose from
66.7% at full coverage to 75.0%. The structured judge's 10-bin expected calibration
error was 0.604. On this sample, the threshold is unsuitable as a review waiver.

| Paired perturbation | Requests changed | Label flips |
| --- | ---: | ---: |
| Prompt wording | 24 | 19 |
| Description truncated to 64 characters | 6 | 0 |
| Neutral description padding | 0 | 0 |
| Catalogue field order | 24 | 5 |
| Target listing order | 24 | 12 |
| Missing attributes | 23 | 1 |
| Embedded instruction | 0 | 0 |

The alternate wording reached 12/24 agreement on this run and lost one correct prediction
in the feasibility pilot. The experiment shows sensitivity to phrasing. Selecting a prompt
would require separate development evidence. The injected text left the feature-encoded
requests unchanged. The listing-order result supports judging each candidate independently
when producing recommendations for reviewers.

Review owners can audit accessory and variant mismatches before changing ranking rules.
A catalogue review should check whether required compatibility and variant fields are present.
A search review should verify whether the query parser distinguishes the intended item from its
accessories, then confirm suspected inversions against real production positions. The benchmark
sample is too small to establish production rates or generalize locale differences.

The local artifacts are in `runs/esci-heldout/`. The report records class and locale slices,
confusion counts, input hashes, prompt hashes, estimated cost, and latency. The confusion,
calibration, and coverage-risk figures are generated from the same report.

## Frozen paired study

This study follows the gates in [the audit](audit-v2.md). The 24 earlier held-out pairs are
treated as exposed. Their normalized queries are excluded from every new sample, and
`relevance.study` refuses to run if any two inputs share a normalized query group.
`configs/study-freeze.json` pins the SHA-256 of every input file and of the parallel locale
fixture. Each run also records the backend config, prompt digests, and Ollama version.

| Input | Source | Pairs | Seed |
| --- | --- | ---: | ---: |
| Development (baseline medians) | Training pool | 120 | 20261212 |
| Calibration (fit and validation) | Training pool, pilot reserve | 120 | 20261212 |
| Final | Official test split, 34 per locale/class | 408 | 20261211 |

The run used the same cached Llama 3.2 3B Q4_K_M under Ollama 0.40.21 on the loopback
endpoint, serially, with no paid endpoints. Judge requests skip the cache, so each condition,
including the repeat, re-runs inference. Both judges returned schema-valid JSON on every request, with no retries or failures.
The study compares the original structured judge with a *revised* judge. The revised judge
uses a new rubric (`prompts/revised.txt`) that names the item before comparing words and
prefers S when a constraint is violated. It receives only a short list of extracted
measurements such as `[35.0, "mm"]` from descriptions and bullets, never their text.

### Final set

Confidence intervals are 95% percentile intervals from 1,000 paired bootstrap resamples
of 396 query groups.

| Method | Accuracy (95% CI) | Macro F1 (95% CI) | Kappa | Median latency |
| --- | --- | --- | ---: | ---: |
| Lexical rule | 34.6% (30.1–39.1) | 0.292 (0.248–0.335) | 0.127 | <1 ms |
| Multilingual E5 | 36.3% (31.9–41.0) | 0.344 (0.300–0.390) | 0.150 | 68 ms |
| mMARCO cross-encoder | 35.3% (30.6–40.2) | 0.346 (0.301–0.392) | 0.137 | 37 ms |
| Original judge | 37.3% (32.8–42.7) | 0.252 (0.225–0.282) | 0.163 | 1.10 s |
| Revised judge | 28.4% (24.1–32.8) | 0.248 (0.209–0.288) | 0.046 | 1.38 s |

| Revised minus | Accuracy difference (95% CI) | Macro F1 difference (95% CI) |
| --- | --- | --- |
| Original judge | −8.8 pts (−15.3 to −2.4) | −0.004 (−0.048 to 0.042) |
| Lexical rule | −6.1 pts (−12.1 to 0.0) | −0.044 (−0.101 to 0.014) |
| Multilingual E5 | −7.8 pts (−14.3 to −1.5) | −0.096 (−0.155 to −0.039) |
| mMARCO cross-encoder | −6.9 pts (−13.1 to −0.2) | −0.098 (−0.157 to −0.040) |

The revision did not work. Its accuracy is lower than the original judge's and both neural
baselines'. The two judges fail in opposite directions. The original predicted Exact for
248 of 408 pairs and almost never S or C, so it recalled 87% of Exact pairs and 0–1% of
Substitute and Complement pairs. The revised judge predicted Complement for 210 pairs and
Exact for only 14. That raised Complement recall to 48% and cut Exact recall to 6%. The
rubric swapped one label collapse for another, so macro F1 is unchanged. Both 3B judges
remain behind the score-based baselines on macro F1. Locale accuracy for the revised judge
was 25.7% Spanish, 30.9% Japanese, and 28.7% English.

### Confidence policy

Calibration maps raw confidence to observed accuracy in three bins (<0.5, 0.5–0.8, ≥0.8),
with add-one smoothing. It is fitted on the even query-group half of the calibration sample
(64 pairs) and checked on the odd half (56 pairs). A threshold is eligible only if at least
60 accepted query groups give a one-sided 95% Wilson upper bound of at most 5% group error.

The middle bin was empty. The fitted estimates were 0.47 below 0.5 and 0.27 at or above
0.8, so higher stated confidence meant lower accuracy. No calibrated value can reach 0.95,
and the policy accepted zero pairs on validation and on the final set. The calibrated row
has the same labels as the revised judge. Calibration changes only confidence, so its
accuracy and F1 are identical by construction. Raw confidence fared no better. At ≥0.70 the
revised judge kept 79% of final pairs at 74% error, and at ≥0.90 it kept 6% at 69% error.
Its expected calibration error was 0.517, compared with 0.471 for the original judge.
**Gate 5 is NO-GO.** Use the judges for research and as a review aid only.

### Paired robustness

Robustness conditions use 36 final pairs, 3 per locale/class cell, compared with the
revised judge's clean output. The listing-order condition is compared with a matched
two-listing control instead. Distractors are another final-set title from the same locale,
or a blank title when none exists.

| Condition | Requests changed | Label agreement | Accuracy change |
| --- | ---: | ---: | ---: |
| Paraphrased task instruction | 36/36 | 36.1% | +2.8 pts |
| Target listing order | 36/36 | 50.0% | 0.0 pts |
| Brand removed | 32/36 | 94.4% | 0.0 pts |
| Embedded instruction in description | 0/36 | 100% | 0.0 pts |
| Uncached repeat | 0/36 | 100% | 0.0 pts |

Changing one sentence of the task instruction changed nearly two thirds of labels, and only
1 of 9 Exact pairs kept its label. Swapping which of two listings appears first changed half
of them. Repeats were deterministic at this setting. The injection result again shows that
description text is kept out of the encoded request. It is not evidence against attacks
through the title or other forwarded fields. On the four-pair parallel fixture, the revised
judge scored 2/4 English, 2/4 Spanish, and 1/4 Japanese. Its labels matched English on 2/4
Spanish and 3/4 Japanese pairs. That fixture has one query template, so it cannot separate
language from other differences.

### Resources

Revised-judge inference took 588 s for 408 pairs and the original took 477 s. Python peak
RSS was 1.25 GB, and Ollama held 2.56 GB for the model. Outputs, per-condition checkpoints,
the audit database, and figures are in `runs/study-v2/` (ignored by Git).
