# Data

`paper-reviewer fetch` downloads fixed versions of two public Hugging Face datasets.

| Dataset | Used for |
|---|---|
| [latkes/ai-research-index-iclr-openreview](https://huggingface.co/datasets/latkes/ai-research-index-iclr-openreview) | Accepted papers for all 24 venues; with `--reviews`, also ICLR 2026 and NeurIPS 2025 reviews and ICLR 2027 paper text |
| [nielsr/iclr-2027-reviews](https://huggingface.co/datasets/nielsr/iclr-2027-reviews) | With `--reviews`: ICLR 2027 reviews and submission details, for the experiment |

The first has mixed licences, recorded per item. The second is published under CC BY 4.0. Papers and reviews belong to their authors.

For that reason `data/` and `results/` are not committed. Cite the OpenReview page when quoting a review.

## Acceptance rates

`src/paper_reviewer/resources/acceptance_rates.csv` comes from [OpenAccept](https://openaccept.org), licensed CC BY-SA 4.0, collected in December 2026. Each row links to its page. Findings papers are left out, and so is ICLR 2027, because its decisions were not public in our data.

OpenAccept is not an official source. As a check, its accepted counts are within 1% of the papers in our data for ICLR 2026, NeurIPS 2025, ICML 2026, AAAI 2026, ACL 2026, EMNLP 2025 and CVPR 2026. Venues without a figure there show none.
