# Data

`paper-reviewer fetch` downloads fixed versions of two public Hugging Face datasets. Both are copies of public OpenReview records.

| Dataset | Used for |
|---|---|
| [nielsr/iclr-2027-reviews](https://huggingface.co/datasets/nielsr/iclr-2027-reviews) | ICLR 2027 reviews and submission details |
| [latkes/ai-research-index-iclr-openreview](https://huggingface.co/datasets/latkes/ai-research-index-iclr-openreview) | ICLR 2027 paper text; ICLR 2026 and NeurIPS 2025 papers, reviews and embeddings |

The first is published under CC BY 4.0. The second has mixed licences, recorded per item. Papers and reviews belong to their authors.

For that reason `data/` and `results/` are not committed. Cite the OpenReview page when quoting a review.
