# Study plan: when do rated examples help a model judge papers?

**Status: final, 2026-12-24.** Published before any call was made for the 600 papers. Any later change will be listed at the end of this page.

## Why

Huang and Zhou ([arXiv 2610.41391](https://arxiv.org/abs/2610.41391)) showed a model three similar papers with their real scores. Agreement with reviewers was no better than without them (0.37 against 0.42). They suggest the examples covered too narrow a range of scores.

Our own [60-paper test](models.md) gave 0.53 with a wide range of examples and 0.45 without, but the two versions also asked for different kinds of answer, so it does not show that the examples were the cause.

## Setups

Same model, same abstract, same question and same form of answer: a percentile from 0 to 100.

| Setup | The model also sees |
|---|---|
| `none` | nothing |
| `narrow` | 6 similar ICLR 2026 papers with middling ratings, and their percentiles |
| `wide` | 6 similar papers from low to high ratings, and their percentiles |
| `wide_reviews` | the same as `wide`, plus what reviewers criticised |

`narrow` and `wide` share two papers. The other four are paired so that each pair is equally similar to the test paper and has the same position in the prompt.

Extra control: `none` is asked three times and averaged, because averaging alone can improve agreement.

## Papers

A random sample of ICLR 2027 submissions with at least 3 ratings and an abstract of at least 500 characters. Withdrawn and rejected submissions are included. The 90 papers used in earlier tests are excluded. Likely earlier versions of the same paper are never used as examples.

The 600 paper IDs were drawn before this plan was published. SHA-256 of the IDs, one per line: `7f715e8e8c0e995c16bd251eac40392650398440478dc3eb2e376c3941bffbae`.

## Measures

- **Main measure:** Spearman correlation between the percentile and the mean reviewer rating.
- **Main comparison:** `wide` minus `narrow`. It tests the explanation above directly.
- **Secondary, with Holm correction:** `narrow` minus `none`, `wide` minus `none`, `wide_reviews` minus `wide`, and `wide` minus the averaged `none`.
- **Descriptive:** spread of the estimates, and their correlation with the examples' mean percentile.

`none` in the comparisons is its first answer; the averaged version is named separately.

Differences are paired by paper, with 95% intervals and two-sided p-values from 10,000 bootstrap samples. The main comparison counts as a difference if its interval excludes zero. Every result is reported, whichever way it goes.

## Size

600 papers, 6 calls each (3 for `none`, 1 for each other setup).

In simulations with an agreement of 0.45 with reviewers, 600 papers give 80% power to detect a gap of about 0.03 if two setups' estimates correlate at 0.95, and about 0.05 if they correlate at 0.90. For 1,000 papers the figures are 0.03 and 0.04.

## Running it

The study runs in batches because of usage limits. Failed calls are retried until every paper has all 6 answers. The analysis refuses to run before all 600 papers are done, so results cannot influence when to stop.

## Trial (2026-12-24)

10 papers that were already used, 40 calls, no failures, about 1 minute, $0.81 at list price.

| Setup | Mean cost per call |
|---|---|
| `none` | $0.009 |
| `narrow` | $0.021 |
| `wide` | $0.021 |
| `wide_reviews` | $0.030 |

That is about $0.10 per paper with the repeats, or $59 for 600 papers.

The setups gave similar estimates: `wide` and `narrow` differed by 1.9 points out of 100 on average (correlation 0.985). A small effect, or none, is therefore a likely outcome. Only this similarity and the cost were used for planning. The correlations with reviewers from 10 papers are far too uncertain to use.

## Known limits

- One model, one conference, abstracts only.
- The examples come from ICLR 2026 and the test papers from ICLR 2027, which used different rating scales. Percentiles make them comparable only roughly.
- Reviewers disagree with each other, which limits the agreement any method can reach.

## Changes after publication

- 2026-12-25: the study is complete. See [the results](study-results.md), including one departure from this plan: 12 papers were partly judged by a second model.
