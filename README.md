# paper-reviewer

Get feedback on a research paper **before** you submit it, based on what real reviewers said about similar papers.

This repository has two parts:

1. **A tool** that reads your PDF, finds similar accepted papers at ICLR or NeurIPS, and lists likely criticisms with a suggestion for each.
2. **An experiment** that tests whether reviews from the *same venue* help more than reviews from another venue.

> **Status:** early research project. The experiment has no results yet.

## Install

You need Python 3.11+, about 2 GB of disk space, and the [Claude Code CLI](https://code.claude.com/docs) installed and logged in.

```bash
git clone https://github.com/anukas242005-jpg/paper-reviewer
cd paper-reviewer
pip install -e ".[dev]"
paper-reviewer fetch      # downloads public review data into data/
```

Run every command from the repository folder, or set `PAPER_REVIEWER_HOME` to it.

## Review your own paper

```bash
paper-reviewer review my_paper.pdf --venue iclr
paper-reviewer review my_paper.pdf --venue neurips --search-only   # similar papers only, no model call
```

The first run for each venue takes about a minute longer, because it parses the reviews.

Without `--search-only`, your paper's text is sent to Claude. The feedback can be wrong, and it does not predict acceptance.

## Run the experiment

```bash
paper-reviewer build             # choose 30 test papers and retrieve reviews; no model calls
paper-reviewer run --limit 2 --yes   # small trial
paper-reviewer run --yes         # all 30 papers, about 210 model calls
paper-reviewer score
```

`run` uses your Claude account, so it does nothing without `--yes`. Finished calls are saved, and running it again continues where it stopped.

See [docs/design.md](docs/design.md) for the method and its limits, [docs/related-work.md](docs/related-work.md) for how this differs from existing tools, and [docs/data.md](docs/data.md) for data sources.

## Project layout

```
src/paper_reviewer/
  cli.py          commands
  config.py       settings and paths
  fetch.py        dataset download
  corpus.py       loading papers and reviews
  text.py         text cleaning and venue-name removal
  review.py       feedback on your own PDF
  build.py        experiment: test set and retrieval
  experiment.py   experiment: prompts, generation, blind matching
  score.py        experiment: metrics
  llm.py          cached model calls
tests/            run with `pytest`; no downloads or model calls
docs/             method, related work, data
```

## Roadmap

- [ ] Run the 30-paper pilot
- [ ] Check about 100 automatic matches by hand
- [ ] Choose the full study size from the pilot's variance
- [ ] Add more venues
- [ ] Suggest suitable venues for a paper
