# Paper Reviewer

An AI assistant that matches a paper to suitable venues, estimates how competitive it is, and suggests improvements to strengthen it before submission.

**[Try the website](https://anukas242005-jpg.github.io/paper-reviewer/)** to check a PDF for gaps, match venues, find references and browse acceptance rates in your browser. AI feedback there needs your own Claude API key. The full app below also compares your paper with rated ICLR submissions, using your Claude account.

Give it a PDF, or just a title and abstract. You get:

1. **Suitable venues.** A ranking across 24 AI and computer science conferences and journals, with similar accepted papers and acceptance rates where a sourced figure exists.
2. **Competitiveness.** Scores with reasons for novelty, soundness, evidence, clarity and venue fit, and an overall level. For machine learning venues, it also estimates where your paper ranks among real ICLR submissions.
3. **Improvements.** A prioritised list of weaknesses, each with a concrete fix, informed by real reviews of similar papers.

It can also **find papers to cite**. Describe your idea, add keywords and choose the years. You get a ranked list from OpenAlex, Crossref and arXiv, which you can download as BibTeX.

You can also browse each venue: its acceptance rates over time and what sets its accepted papers apart.

## Get started

You need Python 3.11+ and 1 GB of free disk space. The competitiveness and improvement steps also need the [Claude Code CLI](https://code.claude.com/docs), installed and logged in.

```bash
git clone https://github.com/anukas242005-jpg/paper-reviewer
cd paper-reviewer
pip install -e ".[dev]"
paper-reviewer fetch    # paper lists, 0.25 GB
paper-reviewer train    # a few minutes, once
paper-reviewer app      # opens the web page
```

Run every command from the repository folder, or set `PAPER_REVIEWER_HOME` to it.

To ground the improvements in real reviews, also run `paper-reviewer fetch --reviews` (1.9 GB). Without it, the assistant works from the paper alone and cannot place it among rated papers.

### Command line

```bash
paper-reviewer analyze paper.pdf --match-only        # venues only; nothing leaves your computer
paper-reviewer analyze paper.pdf                     # full report for the best match
paper-reviewer analyze paper.pdf --venue emnlp --output report.md
paper-reviewer references "your idea" --keywords "peer review, language models" --from 2023 --to 2026 --bib refs.bib
```

## Privacy

Venue matching runs on your computer. Assessing a paper sends its text to Claude through your own account. A copy of each result is kept in `results/` on your computer.

Finding references sends only your keywords and years to OpenAlex, Crossref and arXiv. Your idea is used on your computer to rank the results. OpenAlex limits anonymous searches when it is busy; a free key in `OPENALEX_API_KEY` avoids that.

## How far to trust it

| Part | Tested on | Result |
|---|---|---|
| Venue match | 7,766 unseen papers, 24 venues | right venue first: 40%; in the top 3: 69% |
| Acceptance from the abstract alone | ICLR 2026, trained on ICLR 2025 | AUC of 0.63, where 0.5 is chance. Too weak, so it is **not shown** |
| Place among rated papers (machine learning venues) | 60 ICLR 2027 papers with real ratings | correlation 0.53 (95% interval 0.29 to 0.72); one human reviewer: 0.58 |
| Criterion scores (all venues) | the same 60 papers | correlation 0.45 (0.18 to 0.66) |

- A match is about topic and wording. It is not a chance of acceptance.
- ICLR, NeurIPS and ICML publish very similar papers, so their order means little.
- Quality decides acceptance, and an abstract says little about it. See [docs/models.md](docs/models.md).

## Research experiment

The repository also tests a research question: do reviews from the *same venue* improve AI feedback more than reviews from another venue? See [docs/design.md](docs/design.md).

```bash
paper-reviewer fetch --reviews
paper-reviewer build         # choose 30 test papers; no model calls
paper-reviewer run --yes     # about 210 model calls on your Claude account
paper-reviewer score
```

## Project layout

```
src/paper_reviewer/
  app.py, ui.py   web page and its visual pieces
  cli.py          commands
  assistant.py    venue matching, assessment and report
  references.py   finding papers to cite
  site.py         exports the venue model for the website
  model.py        venue model, training and testing
  venues.py       venue list and acceptance rates
  pdf.py          reading PDFs
  fetch.py        downloads
  corpus.py, text.py, llm.py, config.py    shared parts
  anchors.py      placing a paper among rated papers
  validate.py     test of the competitiveness scores
  build.py, experiment.py, score.py        research experiment
tests/            run with `pytest`; no downloads or model calls
docs/             models, experiment design, related work, data
```

## Roadmap

- [x] Test the competitiveness scores against real ICLR ratings
- [x] Compare with rated papers, and test it on 60 new papers
- [ ] Test on venues outside machine learning
- [ ] Sourced acceptance rates for the remaining venues
- [ ] Submission deadlines
- [ ] More fields and journals

## Website

`site/` holds the website. It is plain HTML, CSS and JavaScript with no build step, and GitHub Actions publishes it on every change. After retraining the venue model, run `paper-reviewer site` to update its data. To see it on your computer: `python -m http.server --directory site`.
