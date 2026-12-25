# Study results: do rated examples help a model judge papers?

600 ICLR 2027 abstracts, 3,600 answers, finished 2026-12-25. The [plan](study-plan.md), analysis and paper sample were published before the first call.

**Answer: no clear benefit.** The main comparison just missed the bar set in the plan, and any benefit is small.

## Agreement with the mean reviewer rating

| Setup | Spearman | 95% interval |
|---|---|---|
| `none` | 0.435 | 0.368 to 0.498 |
| `none`, average of 3 | 0.440 | 0.373 to 0.502 |
| `narrow` | 0.423 | 0.354 to 0.487 |
| `wide` | 0.444 | 0.377 to 0.506 |
| `wide_reviews` | 0.442 | 0.376 to 0.505 |

For scale, one human reviewer agrees with the mean of the others at 0.389. The two are not strictly comparable, because the model is compared with the mean of all reviewers.

## Differences

| Comparison | Difference | 95% interval | p | p, Holm |
|---|---|---|---|---|
| **`wide` - `narrow` (main)** | +0.021 | -0.00001 to +0.042 | 0.050 | |
| `narrow` - `none` | -0.013 | -0.037 to +0.012 | 0.29 | 1.0 |
| `wide` - `none` | +0.008 | -0.015 to +0.031 | 0.47 | 1.0 |
| `wide_reviews` - `wide` | -0.001 | -0.019 to +0.016 | 0.87 | 1.0 |
| `wide` - `none` averaged | +0.004 | -0.016 to +0.024 | 0.69 | 1.0 |

## What this supports

- **Main comparison:** the plan required an interval that excludes zero. It does not, by a hair, so this is not counted as a difference. It is a weak hint that a wide range beats a narrow one.
- **No setup clearly beat giving no examples.** For `wide`, the interval leaves room for a gain of at most about 0.03.
- **Reviewers' criticisms added nothing measurable.**
- **Averaging three answers added little.** Repeated answers were almost identical (correlation 0.98).
- **No sign that the model copies the examples' ratings:** its estimates correlate with their mean percentile at 0.04 (`narrow`) and 0.06 (`wide`). Those means vary little, so this is a weak test.

## Departure from the plan

The plan specifies one model, `claude-sonnet-5-6`. For 12 papers, almost all on biology or chemistry, the Claude Code CLI also used `claude-sonnet-5-5` in 64 calls. This was found after the results were seen.

Without those 12 papers (588 left), the main difference is +0.019 (-0.003 to +0.041, p = 0.09), and no conclusion changes. This check was not planned.

The study also ran in several sessions, with 2 to 5 calls at a time, because of usage limits and low memory. Prompts and settings were the same throughout.

## Limits

One model, one conference, abstracts only. The result says nothing about full papers. The app's own placement step uses full papers and was tested separately on 60 of them, where its advantage over direct scoring was not established either.
