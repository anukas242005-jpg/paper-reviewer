# Related work

Checked in December 2026. This was a quick search, not a systematic review.

| Work | What it does | Difference |
|---|---|---|
| [PeerCheck](https://arxiv.org/abs/2606.20897) | Retrieves human reviews to improve generated reviews; the effect varies by model | No same-venue against other-venue comparison found |
| [PaperScope](https://github.com/lakshayxi/paperscope) | Compares ICLR-calibrated with generic reviews | Abstracts only, one venue, no other-venue control |
| [CSPaper Review](https://aclanthology.org/2025.inlg-demos.2.pdf) | Free conference-specific reviews | No test found of whether the venue-specific part helps |
| [paperreview.ai](https://paperreview.ai) | Free detailed feedback with a target venue option | A service, not a controlled comparison |
| [Callboard](https://arxiv.org/abs/2612.11364) | Venue recommendation and submission planning | About where to submit, not how to improve the paper |
| [AI-assisted peer review across communities](https://arxiv.org/abs/2608.03581) | Evaluates generated reviews for ICLR and Nature Communications | Uses venue guidelines in prompts, not a venue-matched retrieval test |

The assistant combines ideas that exist separately in these tools, so it is not claimed as new research. The controlled comparison in [design.md](design.md) is the intended research contribution.
