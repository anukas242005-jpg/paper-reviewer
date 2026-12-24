# Models

## Venue matching

A logistic model per venue, over the words and word pairs in titles and abstracts (TF-IDF). It is trained on recent accepted main-track papers from 24 venues, at most 3,000 per venue.

Venue names, links, LaTeX and punctuation are removed first, so the model cannot use formatting differences between data sources.

Tested on a random 20% of papers held out from training:

| Measure | Result |
|---|---|
| Papers | 7,766 |
| Right venue ranked first | 40% |
| Right venue in the top 3 | 69% |
| Right venue in the top 5 | 84% |
| Always guessing the largest venue | 8% |

It is strong for venues with a distinct topic, such as CHI and Interspeech. It is weak for NeurIPS, ICLR and UAI, which overlap with others, and for TACL, which has few papers here.

"Right" means the venue that published the paper. Many papers would suit several venues, so this understates how useful the list is. It also cannot show whether a paper is good enough.

## Predicting acceptance: tested and left out

We trained a similar model on ICLR 2025 decisions and tested it on ICLR 2026, using titles and abstracts only.

| Measure | Result |
|---|---|
| Papers tested | 18,906 |
| AUC (0.5 is chance, 1 is perfect) | 0.63 (95% interval 0.62 to 0.64) |
| Accepted, all papers | 28% |
| Accepted, highest-scoring fifth | 42% |
| Accepted, lowest-scoring fifth | 16% |

Withdrawn papers count as not accepted; desk rejections are left out. We had decided beforehand to show an estimate only if the AUC reached 0.65. It did not, so the app does not show one.

## Competitiveness

Claude reads the paper, the venue's acceptance rate and, if downloaded, reviewers' criticisms of three similar papers. It scores five criteria from 1 to 5, picks one of three levels and lists improvements.

### First test

We assessed 30 ICLR 2027 submissions and compared the mean of the five scores with the mean reviewer rating. The measure was fixed before the run.

| Measure | Spearman correlation |
|---|---|
| Assistant and mean reviewer rating | 0.36 (95% interval -0.03 to 0.68) |
| One human reviewer and the mean of the others | 0.51 |

Papers called "needs major work" had a mean rating of 2.04, and "borderline" papers 2.57. No paper was called "competitive". Ratings in this data run from 1 to 4, and the average is about 2.2. The gap of 0.53 has a 95% interval of 0.23 to 0.83, but it was not the main measure, so it needs confirming on new papers.

What this means:

- The scores point in the right direction, but with 30 papers the true correlation could be near zero or fairly strong.
- The five criteria are not reliable on their own. Clarity showed no relation to the ratings.
- The assistant rarely uses the ends of the scale, so small score differences mean little.
- Ratings are not decisions, and this covers one venue.

### Second test: comparing with rated papers

The first version scored each paper on its own and rarely left the middle of the scale. The second shows Claude six similar ICLR 2026 submissions, two from each third of the ratings, with their abstracts, percentiles and reviewers' criticisms, and asks where the paper belongs among them.

Both versions were run on the same 60 ICLR 2027 papers, none of them used before. The main measure and the rule for switching were committed before the run: switch only if the correlation is higher and its own interval excludes zero.

| Measure | Spearman correlation | 95% interval |
|---|---|---|
| Placement among rated papers | 0.53 | 0.29 to 0.72 |
| Mean of the five direct scores | 0.45 | 0.18 to 0.66 |
| Difference | +0.09 | -0.10 to +0.27 |
| One human reviewer and the mean of the others | 0.58 | |

The rule was met, so the app uses placement as its headline.

- **The improvement itself is not established.** The interval of the difference includes zero.
- It separates the weakest third (mean rating 1.70) from the rest well, but hardly separates the middle (2.37) from the top third (2.46).
- It tends to be strict: the median estimate was 39, and the highest 77.
- The gap between "needs major work" (1.94) and "borderline" (2.48) seen in the first test appeared again, with an interval of 0.25 to 0.81.

Placement is offered only for full papers at machine learning venues, because it was tested on ICLR alone. Other venues show the direct level, which has not been tested outside ICLR either.

To repeat the test: `paper-reviewer validate --yes`, after `fetch --reviews`, `train` and `build`. It makes 120 model calls. All 90 papers have now been seen, so future changes need new ones.

### Evidence used for improvements

Only ICLR and NeurIPS reviews are used as evidence. For other venues the assistant uses ICLR reviews and says so.
