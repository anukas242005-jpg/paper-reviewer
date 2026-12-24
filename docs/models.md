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

**This has not been validated yet.** The planned test compares it with real reviewer ratings of ICLR 2027 submissions.

Only ICLR and NeurIPS reviews are used as evidence. For other venues the assistant uses ICLR reviews and says so.
