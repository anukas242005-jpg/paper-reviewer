"""Command line entry point."""

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from . import config
from .venues import CATALOG


def analyze(args):
    from . import assistant, model
    from .pdf import UnreadablePaper, read_pdf

    try:
        paper, trained = read_pdf(args.pdf), model.load()
    except (UnreadablePaper, FileNotFoundError) as e:
        raise SystemExit(str(e)) from e
    matches = assistant.match_venues(trained, paper.title, paper.abstract)
    if args.match_only:
        text = assistant.report(paper, matches)
    else:
        venue = CATALOG[args.venue] if args.venue else matches[0].venue
        text = assistant.report(paper, matches, assistant.evaluate(trained, paper, venue))
    print(text)
    if args.output:
        Path(args.output).write_text(text, "utf-8")


def find_references(args):
    from . import references

    try:
        papers, problems = references.find(
            args.idea, references.parse_keywords(args.keywords), args.first, args.last, args.count
        )
    except (ValueError, references.SearchFailed) as e:
        raise SystemExit(str(e)) from e
    for problem in problems:
        print(f"Note: {problem}\n")
    for i, p in enumerate(papers, 1):
        print(f"{i}. {p.title} ({p.year})\n   {', '.join(p.authors[:3])}\n   {p.url}")
    if not papers:
        print("No papers found. Try broader keywords or more years.")
    elif args.bib:
        Path(args.bib).write_text(references.bibtex(papers), "utf-8")
        print(f"\nSaved {len(papers)} references to {args.bib}")


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="paper-reviewer", description=__import__("paper_reviewer").__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("fetch", help="download paper lists (0.25 GB)")
    p.add_argument("--reviews", action="store_true", help="also download reviews (1.9 GB)")
    sub.add_parser("train", help="train the venue model (once)")
    sub.add_parser("evaluate", help="measure the models on unseen papers")
    p = sub.add_parser("analyze", help="match your PDF to venues, assess it and suggest improvements")
    p.add_argument("pdf")
    p.add_argument("--venue", choices=sorted(CATALOG), help="venue to assess for (default: best match)")
    p.add_argument("--match-only", action="store_true", help="only match venues; nothing is sent to Claude")
    p.add_argument("--output", help="also save the report to this Markdown file")
    p = sub.add_parser("references", help="find papers to cite for an idea")
    p.add_argument("idea", help="used only on this computer, to rank the results")
    p.add_argument("--keywords", required=True, help="separated by commas; sent to OpenAlex, Crossref and arXiv")
    p.add_argument("--from", dest="first", type=int, default=date.today().year - 5, metavar="YEAR")
    p.add_argument("--to", dest="last", type=int, default=date.today().year, metavar="YEAR")
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--bib", help="also save the list to this BibTeX file")
    sub.add_parser("site", help="export the trained model for the website in site/")
    sub.add_parser("app", help="open the web page")
    sub.add_parser("build", help="experiment: choose test papers and retrieve reviews")
    p = sub.add_parser("run", help="experiment: generate and match feedback")
    p.add_argument("--limit", type=int, default=config.N_PAPERS, help="number of papers")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--yes", action="store_true", help="confirm that model calls may be made")
    p = sub.add_parser("validate", help="compare competitiveness scores with real ICLR 2027 ratings")
    p.add_argument("--papers", type=int, default=60)
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--yes", action="store_true", help="confirm that model calls may be made")
    p = sub.add_parser("study", help="study of rated examples: run the next batch, or analyse when complete")
    p.add_argument("step", choices=["prepare", "run", "analyse"])
    p.add_argument("--batch", type=int, default=100, help="number of papers")
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--yes", action="store_true", help="confirm that model calls may be made")
    sub.add_parser("score", help="experiment: print the results")
    args = parser.parse_args(argv)

    if args.command == "fetch":
        from .fetch import fetch

        fetch(args.reviews)
    elif args.command == "train":
        from .model import train

        print(f"trained on {train()} papers")
    elif args.command == "evaluate":
        from .model import evaluate

        print(json.dumps(evaluate(), indent=2))
    elif args.command == "analyze":
        analyze(args)
    elif args.command == "references":
        find_references(args)
    elif args.command == "site":
        from .site import CASES, export

        export([(c["title"], c["abstract"]) for c in json.loads(CASES.read_text("utf-8"))])
    elif args.command == "app":
        # Only reachable from this computer, and no usage statistics.
        options = ["--server.address", "localhost", "--browser.gatherUsageStats", "false"]
        page = str(Path(__file__).with_name("app.py"))
        raise SystemExit(subprocess.run([sys.executable, "-m", "streamlit", "run", page, *options]).returncode)
    elif args.command == "build":
        from .build import build

        build()
    elif args.command == "validate":
        from .validate import validate

        print(json.dumps(validate(args.papers, args.workers, args.yes), indent=2))
    elif args.command == "study":
        from . import study

        if args.step == "prepare":
            study.prepare()
        elif args.step == "run":
            study.run(args.batch, args.workers, args.yes)
        else:
            print(json.dumps(study.analyse(), indent=2))
    elif args.command == "run":
        from .experiment import run

        run(args.limit, args.workers, args.yes)
    else:
        from .score import score

        score()
