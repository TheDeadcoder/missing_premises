"""Command line interface."""

import argparse
import json
from pathlib import Path

from missing_premise import control, corpus, rules, scoring
from missing_premise.dossier import read_jsonl, write_json, write_jsonl


def load(data):
    public = {dossier["id"]: dossier for dossier in read_jsonl(data / "public.jsonl")}
    reference = read_jsonl(data / "reference" / "gold.jsonl")
    return public, reference


def build(args):
    public, reference = corpus.build_corpus()
    write_jsonl(args.data / "public.jsonl", public)
    write_jsonl(args.data / "reference" / "gold.jsonl", reference)
    words = [answer["words"] for answer in reference]
    print(f"{len(public)} dossiers written to {args.data}, {min(words)}-{max(words)} words each")


def replay(args):
    public, reference = load(args.data)
    for answer in reference:
        scoring.verify_reference(public[answer["id"]], answer)
    summary = rules.baseline(public, reference)
    write_json(args.results / "rules.json", summary)
    write_json(args.results / "constructed_control.json", control.tern_control(public, reference))
    headline = {k: v for k, v in summary.items() if k not in ("by_stream", "by_hop")}
    print(json.dumps(headline))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="missing_premise")
    commands = parser.add_subparsers(dest="command", required=True)

    build_parser = commands.add_parser("build", help="regenerate the corpus and its reference file")
    build_parser.add_argument("--data", type=Path, default=Path("data"))
    build_parser.set_defaults(run=build)

    replay_parser = commands.add_parser(
        "replay", help="verify the reference file and score the rules baseline"
    )
    replay_parser.add_argument("--data", type=Path, default=Path("data"))
    replay_parser.add_argument("--results", type=Path, default=Path("results"))
    replay_parser.set_defaults(run=replay)

    args = parser.parse_args(argv)
    args.run(args)
