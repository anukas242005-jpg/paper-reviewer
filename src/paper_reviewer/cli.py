"""Command line entry point."""

import argparse
import sys

from . import config


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="paper-reviewer", description=__import__("paper_reviewer").__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download the review datasets (about 1.9 GB)")
    p = sub.add_parser("review", help="get feedback on your own PDF")
    p.add_argument("pdf")
    p.add_argument("--venue", choices=sorted(config.VENUES), default="iclr")
    p.add_argument("--search-only", action="store_true", help="list similar papers without calling a model")
    sub.add_parser("build", help="experiment: choose test papers and retrieve reviews")
    p = sub.add_parser("run", help="experiment: generate and match feedback")
    p.add_argument("--limit", type=int, default=config.N_PAPERS, help="number of papers")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--yes", action="store_true", help="confirm that model calls may be made")
    sub.add_parser("score", help="experiment: print the results")
    args = parser.parse_args(argv)

    if args.command == "fetch":
        from .fetch import fetch

        fetch()
    elif args.command == "review":
        from .review import review

        review(args.pdf, args.venue, args.search_only)
    elif args.command == "build":
        from .build import build

        build()
    elif args.command == "run":
        from .experiment import run

        run(args.limit, args.workers, args.yes)
    else:
        from .score import score

        score()
