"""Command line interface."""

import argparse
import json
from pathlib import Path

from missing_premise import (
    analysis,
    control,
    corpus,
    devset,
    gate,
    pipeline,
    providers,
    rules,
    scoring,
)
from missing_premise.dossier import read_jsonl, write_json, write_jsonl
from missing_premise.responses import Pending, Responses

EXHIBIT = Path("exhibit") / "sl5_sc29.json"


def load(data):
    public = {dossier["id"]: dossier for dossier in read_jsonl(data / "public.jsonl")}
    reference = read_jsonl(data / "reference" / "gold.jsonl")
    return public, reference


def build(args):
    sets = {args.data: corpus.build_corpus(), args.data / "silent": corpus.build_silent_slice()}
    for name, built in devset.build().items():
        sets[args.data / "dev" / name] = built
    for folder, (public, reference) in sets.items():
        write_jsonl(folder / "public.jsonl", public)
        write_jsonl(folder / "reference" / "gold.jsonl", reference)
        print(f"{len(public)} dossiers written to {folder}")


def replay(args):
    public, reference = load(args.data)
    for answer in reference:
        scoring.verify_reference(public[answer["id"]], answer)
    summary = rules.baseline(public, reference)
    write_json(args.results / "rules.json", summary)
    write_json(args.results / "constructed_control.json", control.tern_control(public, reference))
    write_json(args.results / "sl5_exhibit.json", control.exhibit(args.data / EXHIBIT))
    headline = {k: v for k, v in summary.items() if k not in ("by_stream", "by_hop")}
    print(json.dumps(headline))


def collect(args):
    settings = providers.load_settings(args.settings)[args.config]
    responses = Responses(args.runs / args.config / f"{args.seed}.jsonl")
    dossiers = [dossier for path in args.dossiers for dossier in read_jsonl(path)]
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
            if args.drafts_only and request["stage"] != "draft":
                break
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
    silent = args.data / "silent"
    slice_data = load(silent) if (silent / "public.jsonl").exists() else None
    report = analysis.matrix(public, reference, args.runs, configurations, slice_data)
    write_json(args.results / "matrix.json", report)
    if args.case:
        name, system, variant = args.case
        answer = next(a for a in reference if (a["system"], a["variant"]) == (system, variant))
        dossier = public[answer["id"]]
        responses = Responses(args.runs / name / f"{analysis.PRIMARY_SEED}.jsonl")
        case = analysis.worked_case(dossier, answer, pipeline.run(dossier, responses))
        write_json(args.results / "case.json", {"configuration": name, **case})
    for name, run in report["configurations"].items():
        print(f"{name}: {run['status']}, {run['completed_dossiers']} dossiers")


def check_gate(args):
    public, reference = load(args.data)
    report, cases = {}, {}
    for name in providers.load_settings(args.settings):
        responses = Responses(args.runs / name / f"{args.seed}.jsonl")
        report[name] = gate.check(public, reference, responses)
        cases[name] = gate.cases(public, reference, responses)
        row = report[name]
        print(
            f"{name}: {row['parseable_drafts']} of {row['lure_dossiers']} drafts parse, "
            f"{len(row['systems_with_addressable_errors'])} systems with addressable errors, "
            f"correction counts {row['correction_counts']}"
        )
    write_json(args.results / "gate.json", report)
    write_json(args.results / "gate_cases.json", cases)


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
    collect_parser.add_argument(
        "--dossiers",
        type=Path,
        nargs="+",
        default=[Path("data/public.jsonl"), Path("data/silent/public.jsonl")],
    )
    collect_parser.add_argument("--runs", type=Path, default=Path("runs"))
    collect_parser.add_argument("--settings", type=Path, default=Path("config/models.json"))
    collect_parser.add_argument(
        "--drafts-only", action="store_true", help="request the shared draft and no follow-up"
    )
    collect_parser.set_defaults(run=collect)

    gate_parser = commands.add_parser("gate", help="apply the development gate to collected drafts")
    gate_parser.add_argument("--data", type=Path, default=Path("data/dev/gate"))
    gate_parser.add_argument("--runs", type=Path, default=Path("runs-dev/gate"))
    gate_parser.add_argument("--results", type=Path, default=Path("results"))
    gate_parser.add_argument("--settings", type=Path, default=Path("config/models.json"))
    gate_parser.add_argument("--seed", type=int, default=17)
    gate_parser.set_defaults(run=check_gate)

    score_parser = commands.add_parser("score", help="score collected runs against the reference")
    score_parser.add_argument("--data", type=Path, default=Path("data"))
    score_parser.add_argument("--runs", type=Path, default=Path("runs"))
    score_parser.add_argument("--results", type=Path, default=Path("results"))
    score_parser.add_argument("--settings", type=Path, default=Path("config/models.json"))
    score_parser.add_argument(
        "--case",
        nargs=3,
        metavar=("CONFIG", "SYSTEM", "VARIANT"),
        help="also write one dossier of a run in full to case.json",
    )
    score_parser.set_defaults(run=score)

    args = parser.parse_args(argv)
    args.run(args)
