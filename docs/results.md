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
