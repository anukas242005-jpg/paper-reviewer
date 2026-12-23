# Experiment design

**Question:** does pre-submission feedback from a language model improve when it sees reviews of similar papers from the *same venue*, or would reviews from any venue help as much?

## Setups

Every setup uses the same paper, model and instructions, and gives exactly 10 points.

| Setup | The model sees |
|---|---|
| `paper` | the paper |
| `paper_repeat` | the same again, to measure run-to-run noise |
| `venue_name` | the paper and the target venue's name |
| `other_reviews` | the above, plus weaknesses from 3 similar NeurIPS 2025 papers |
| `same_reviews` | the above, plus weaknesses from 3 similar ICLR 2026 papers |

The main comparison is `same_reviews` against `other_reviews`. The model is not told which venue the retrieved reviews came from.

## Test set

30 randomly chosen ICLR 2027 submissions with at least 3 public reviews. Their text dates from October 2026, before the reviews.

## Keeping the comparison fair

- **Venue names** are removed from papers and retrieved reviews, because ICLR submissions name the venue on page 1.
- **Accepted papers only** in both retrieval pools, because NeurIPS publishes few rejected ones.
- **Equal pool sizes**, because a larger pool gives closer matches.
- **Weaknesses only.** NeurIPS uses one box for strengths and weaknesses. Only the part after a weaknesses heading is kept, and reviews without one are dropped.
- **Blind matching.** The judge sees all points shuffled, without their setup.
- **One match per point**, so a point that bundles several criticisms gains nothing.

## Measures

- **Recall:** share of the real reviewers' distinct weaknesses that a setup finds.
- **Precision:** share of a setup's points that match a real weakness. An unmatched point is not necessarily wrong; reviewers miss things too.

Differences are paired by paper, with 95% bootstrap intervals.

## Known limits

- One target venue, one other venue and one model. The two retrieval pools also come from different review cycles.
- ICLR and NeurIPS are similar venues, so a small difference here would not rule out a larger one elsewhere.
- Some public reviews may be partly AI-written.
- A model extracts and matches the weaknesses. This needs checking against human labels.
- Reviewers' real criticisms are not the same thing as useful advice.
- 30 papers is a pilot. It is meant to estimate variance, not to settle the question.
