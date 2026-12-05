"""Command line interface."""

import argparse
import json
from pathlib import Path

from missing_premise import analysis, control, corpus, pipeline, providers, rules, scoring
from missing_premise.dossier import read_jsonl, write_json, write_jsonl
from missing_premise.responses import Pending, Responses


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


def collect(args):
    settings = providers.load_settings(args.settings)[args.config]
    responses = Responses(args.runs / args.config / f"{args.seed}.jsonl")
    dossiers = read_jsonl(args.dossiers)
    client = None
    made = complete = 0
    for dossier in dossiers:
        while True:
            try:
                pipeline.run(dossier, responses)
                complete += 1
                break
            except Pending:
                if made >= args.limit:
                    break
            pending = responses.pending.values()
            request = next(item for item in pending if item["dossier"] == dossier["id"])
            client = client or providers.build(settings)
            reply = client.complete(
                request["prompt"],
                providers.output_cap(settings, request["stage"]),
                providers.request_seed(args.seed, dossier["id"], request["stage"]),
            )
            responses.add(request, reply.pop("status"), reply.pop("text"), **reply)
            made += 1
    print(f"{made} new responses; {complete} of {len(dossiers)} dossiers complete")


def score(args):
    public, reference = load(args.data)
    configurations = list(providers.load_settings(args.settings))
    report = analysis.matrix(public, reference, args.runs, configurations)
    write_json(args.results / "matrix.json", report)
    for name, run in report["configurations"].items():
        print(f"{name}: {run['status']}, {run['completed_dossiers']} dossiers")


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

    collect_parser = commands.add_parser(
        "collect", help="request model responses that a run still needs"
    )
    collect_parser.add_argument("--config", required=True, help="a name in the settings file")
    collect_parser.add_argument("--seed", type=int, default=17)
    collect_parser.add_argument("--limit", type=int, default=1, help="most new requests to make")
    collect_parser.add_argument("--dossiers", type=Path, default=Path("data/public.jsonl"))
    collect_parser.add_argument("--runs", type=Path, default=Path("runs"))
    collect_parser.add_argument("--settings", type=Path, default=Path("config/models.json"))
    collect_parser.set_defaults(run=collect)

    score_parser = commands.add_parser("score", help="score collected runs against the reference")
    score_parser.add_argument("--data", type=Path, default=Path("data"))
    score_parser.add_argument("--runs", type=Path, default=Path("runs"))
    score_parser.add_argument("--results", type=Path, default=Path("results"))
    score_parser.add_argument("--settings", type=Path, default=Path("config/models.json"))
    score_parser.set_defaults(run=score)

    args = parser.parse_args(argv)
    args.run(args)
