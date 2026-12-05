"""Command line interface."""

import argparse
from pathlib import Path

from missing_premise import corpus
from missing_premise.dossier import write_jsonl


def build(args):
    public, reference = corpus.build_corpus()
    write_jsonl(args.data / "public.jsonl", public)
    write_jsonl(args.data / "reference" / "gold.jsonl", reference)
    words = [answer["words"] for answer in reference]
    print(f"{len(public)} dossiers written to {args.data}, {min(words)}-{max(words)} words each")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="missing_premise")
    commands = parser.add_subparsers(dest="command", required=True)

    build_parser = commands.add_parser("build", help="regenerate the corpus and its reference file")
    build_parser.add_argument("--data", type=Path, default=Path("data"))
    build_parser.set_defaults(run=build)

    args = parser.parse_args(argv)
    args.run(args)
