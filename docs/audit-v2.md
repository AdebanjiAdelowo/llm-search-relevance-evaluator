# Audit of df6d847

The original report and outputs are preserved under their original paths. The 24 examples
are an exposed historical benchmark. Their normalized queries are excluded from the new holdout.

Amazon's label mapping agrees with the enum and parquet codes. E is Exact, S is Substitute,
C is Complement, and I is Irrelevant. The source defines labels relative to shopper intent.
[Amazon ESCI release](https://github.com/amazon-science/esci-data) ·
[Dataset paper](https://arxiv.org/abs/2206.06588)

## Record review

Each row lists the human label, the lexical prediction, and the original structured prediction.

| Example | Human | Lexical | Judge | Audit observation |
| --- | --- | --- | --- | --- |
| 2133489 | C | S | E | Stylus treated as the tablet. |
| 887920 | C | I | I | Mount names a different Garmin line. Compatibility is ambiguous. |
| 553105 | E | E | I | Broad kitchen query leaves toy versus actual kitchen ambiguous. |
| 755558 | E | E | E | Programmable outlet timer satisfies the request. |
| 1292924 | I | I | E | Mop treated as the requested manifestation manual. |
| 1931316 | I | I | S | Generic women's top overlooks the named motif. |
| 1402973 | S | I | I | Alternate laptop model dismissed despite category and use overlap. |
| 1964734 | S | S | E | Focal-length mismatch ignored. |
| 2469175 | C | E | E | Query explicitly mentions a phone case. Human C merits adjudication. |
| 2611713 | C | I | E | Blouse treated as the whole uniform. |
| 2295415 | E | I | I | Japanese toothpaste query interpreted literally as powder. |
| 2404391 | E | I | E | Warmer bundle contains the requested fuel. |
| 1646245 | I | I | I | PC handbrake does not satisfy a PS3 game query. |
| 2352064 | I | I | I | Generic goal-setting book leaves the intended reference unclear. |
| 2074221 | S | I | E | Alternative glove brand treated as exact. |
| 2550930 | S | I | E | Query is broad. Evidence for the reference's substitute distinction is limited. |
| 105548 | C | I | E | Case treated as a nylon strap despite form and material mismatch. |
| 274222 | C | I | E | Related cookware treated as the specified vessel. |
| 1340791 | E | S | E | Tungsten wedding band fulfills the intent. |
| 317676 | E | I | E | Electric kettle fulfills the intent. |
| 1251206 | I | I | I | Apparel is unrelated to rings. |
| 2122794 | I | I | I | Peeler cannot replace an egg slicer. |
| 1061886 | S | S | E | Brand mismatch overlooked on an otherwise viable pool. |
| 13026 | S | S | E | Gel, bold point, and stated negation all missed. |

## Validity and implementation

- Structured responses passed Pydantic validation, including a bounded confidence and enum label.
  The rationale can still assert unavailable product details. Invalid JSON gets a corrective
  retry. Exhausted retries return a failure rather than substituting a rule prediction. Cache
  hits suppress repeated inference, so they cannot measure fixed-setting repeatability.
- Description and bulletin word counts discard order, negation, compatibility statements,
  units, and which term matched. They cannot substantiate detailed product claims. For Japanese,
  the Unicode word pattern also merges adjacent unspaced text. The catalogue retains useful
  details in many titles, so these limitations do not explain all errors.
- Wording changes also changed definitions and instructions, so its effect measures a prompt
  bundle. Position reversal holds two listings fixed, but many distractors are blank and the
  contrast is separate from the single-listing judge. Missing-attribute trials simultaneously
  remove brand, color, and bulletin evidence. Catalogue field order changes serialization order.
- Description padding and the tested injection produced identical encoded requests. Shortening
  often did the same. Those are isolation checks. Neither is evidence against an attack that
  changes features or enters through another field. The initial locale comparison is observational.
- The balanced sample has 24 pairs and no uncertainty intervals. Nearest-class-median
  conversion of one retrieval score cannot reliably distinguish replacement from companion.
  Raw confidence is unvalidated and was misleading under the previous threshold.

## Milestones and gates

1. **Audit**. GO after accounting for all 24 records and preserving original artifacts.
2. **Freeze**. GO with 408 official-test pairs, 34 per locale/class cell, no overlap with
   exposed normalized queries, exact source and sample digests, and separate training-pool
   development and calibration samples.
3. **Implement and lock**. GO after offline tests verify isolation, matched controls, and
   query-cluster statistics. Compare the same 3B model and existing baselines on identical pairs.
4. **Benchmark**. GO with cached weights, a serial runtime, and no paid endpoints. Keep
   condition-level outputs and document resource limits.
5. **Release**. Research and review-assistance only unless an independent validation policy
   supports a 5% maximum error target with sufficient accepted query clusters.
