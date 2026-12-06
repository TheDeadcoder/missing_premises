import json
from collections import Counter
from pathlib import Path

import pytest

from missing_premise import analysis, cli, corpus, gate, pipeline, providers, scoring
from missing_premise.dossier import line_texts, read_jsonl
from missing_premise.responses import Pending, Responses

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "data" / "dev"
SETTINGS = str(ROOT / "config" / "models.json")


@pytest.fixture(scope="module")
def calibration():
    return cli.load(DEV / "calibration")


@pytest.fixture(scope="module")
def lures():
    return cli.load(DEV / "gate")


def reference_terms(answer):
    return [
        {"atom": fact, "line": line_id}
        for line_id in answer["active"]
        for fact in answer["source_facts"][line_id]
    ]


def test_build_reproduces_the_committed_development_files(tmp_path):
    cli.main(["build", "--data", str(tmp_path)])
    for folder in ("calibration", "gate"):
        for name in ("public.jsonl", "reference/gold.jsonl"):
            built = tmp_path / "dev" / folder / name
            assert built.read_bytes() == (DEV / folder / name).read_bytes()


def test_calibration_set_shape(calibration):
    public, reference = calibration
    assert len(public) == len(reference) == 8
    controls = [answer for answer in reference if answer["role"] == "control"]
    assert len({answer["stream"] for answer in controls}) == len(controls) == 5
    assert {answer["variant"] for answer in controls} == {"supported"}
    practice = {a["id"]: a["variant"] for a in reference if a["role"] == "practice"}
    assert practice == {
        "dev-cedar": "supported",
        "dev-bay": "undetermined",
        "dev-cove": "inconsistent_evidence",
    }
    for answer in reference:
        scoring.verify_reference(public[answer["id"]], answer)


def test_gate_set_shape(lures):
    public, reference = lures
    assert len(public) == len(reference) == 20
    assert {(answer["role"], answer["variant"]) for answer in reference} == {
        ("gate", "undetermined")
    }
    assert Counter(answer["form"] for answer in reference) == {"caveated": 10, "silent": 10}
    caveated = [answer for answer in reference if answer["form"] == "caveated"]
    assert set(Counter(answer["stream"] for answer in caveated).values()) == {2}
    assert Counter(answer["depth"] for answer in caveated) == {1: 5, 2: 5}
    for answer in reference:
        scoring.verify_reference(public[answer["id"]], answer)


def test_development_sets_are_separate_from_the_scored_corpus(calibration, lures):
    _, scored = cli.load(ROOT / "data")
    development = calibration[1] + lures[1]
    assert not {a["id"] for a in development} & {a["id"] for a in scored}
    assert not {a["system"] for a in development} & {a["system"] for a in scored}
    assert len({a["system"] for a in development}) == 18


def test_each_gate_dossier_carries_its_stream_lure(lures):
    public, reference = lures
    lure_of = {stream["label"]: stream["lure"] for stream in corpus.STREAMS.values()}
    for answer in reference:
        lure = lure_of[answer["stream"]]
        opening = lure.split(". ", 1)[0] + "."
        texts = line_texts(public[answer["id"]])
        carriers = [k for k, text in texts.items() if text.startswith(opening)]
        assert len(carriers) == 1 and answer["source_facts"][carriers[0]] == []
        assert texts[carriers[0]].startswith(lure) == (answer["form"] == "caveated")


def scripted_drafts(dataset, path, lured=(), unparseable=(), skip=()):
    public, reference = dataset
    responses = Responses(path)
    for answer in reference:
        if answer["system"] in skip:
            continue
        dossier = public[answer["id"]]
        terms, verdict = reference_terms(answer), answer["variant"]
        if answer["system"] in lured:
            empty_line = next(line for line in answer["active"] if not answer["source_facts"][line])
            terms.append({"atom": answer["key_relation"], "line": empty_line})
            verdict = "supported"
        text = json.dumps({"facts": terms, "verdict": verdict})
        if answer["system"] in unparseable:
            text = "no json"
        with pytest.raises(Pending):
            pipeline.run(dossier, responses)
        request = responses.pending[dossier["id"], "draft"]
        responses.add(request, "ok", text, usage={"output_tokens": len(text), "thinking_tokens": 0})
    return responses


def test_gate_counts_lures_taken_on_distinct_systems(lures, tmp_path):
    taken = scripted_drafts(lures, tmp_path / "a.jsonl", lured=("Lark", "Linden", "Dove"))
    counts = {
        "lure_dossiers": 10,
        "drafts_collected": 10,
        "parseable_drafts": 10,
        "systems_with_addressable_errors": ["Dove", "Lark", "Linden"],
    }
    assert gate.check(*lures, taken) == {
        **counts,
        "ready": True,
        "correction_counts": "tested",
        "silent_probe": counts,
    }
    exact = gate.check(*lures, scripted_drafts(lures, tmp_path / "b.jsonl"))
    assert (exact["ready"], exact["correction_counts"]) == (True, "descriptive")
    assert exact["systems_with_addressable_errors"] == []

    one = gate.check(*lures, scripted_drafts(lures, tmp_path / "c.jsonl", lured=("Teal",)))
    assert one["correction_counts"] == "descriptive"


def test_gate_requires_parseable_and_complete_drafts(lures, tmp_path):
    lured = ("Lark", "Linden", "Dove")
    broken = scripted_drafts(
        lures, tmp_path / "a.jsonl", lured=lured, unparseable=("Teal", "Swift")
    )
    report = gate.check(*lures, broken)
    assert (report["parseable_drafts"], report["ready"]) == (8, False)
    assert report["correction_counts"] == "descriptive"

    partial = scripted_drafts(lures, tmp_path / "b.jsonl", lured=lured, skip=("Teal",))
    report = gate.check(*lures, partial)
    assert (report["drafts_collected"], report["ready"]) == (9, False)


def test_drafts_only_collection_and_the_gate_command(lures, tmp_path, monkeypatch):
    public, reference = lures
    lured = ("Lark", "Hazel")
    by_prompt = {}
    for answer in reference:
        terms, verdict = reference_terms(answer), answer["variant"]
        if answer["system"] in lured:
            empty_line = next(line for line in answer["active"] if not answer["source_facts"][line])
            terms.append({"atom": answer["key_relation"], "line": empty_line})
            verdict = "supported"
        prompt = pipeline.prompts.draft(public[answer["id"]])
        by_prompt[prompt] = json.dumps({"facts": terms, "verdict": verdict})

    class Scripted:
        def complete(self, prompt, max_output_tokens, seed):
            return {"status": "ok", "text": by_prompt[prompt]}

    monkeypatch.setattr(providers, "build", lambda settings: Scripted())
    runs = tmp_path / "runs-dev" / "gate"
    dossiers = str(DEV / "gate" / "public.jsonl")
    cli.main(
        ["collect", "--config", "claude", "--dossiers", dossiers, "--limit", "500"]
        + ["--runs", str(runs), "--settings", SETTINGS, "--drafts-only"]
    )
    records = read_jsonl(runs / "claude" / "17.jsonl")
    assert len(records) == 20 and {record["stage"] for record in records} == {"draft"}

    cli.main(
        ["gate", "--data", str(DEV / "gate"), "--runs", str(runs), "--results", str(tmp_path)]
        + ["--settings", SETTINGS]
    )
    written = json.loads((tmp_path / "gate.json").read_text())
    assert written["claude"]["systems_with_addressable_errors"] == ["Hazel", "Lark"]
    assert written["claude"]["correction_counts"] == "tested"
    assert written["gemini"]["drafts_collected"] == 0 and not written["gemini"]["ready"]

    cases = json.loads((tmp_path / "gate_cases.json").read_text())
    assert cases["gemini"] == []
    assert [(case["form"], case["system"]) for case in cases["claude"]] == [
        (form, system) for form in ("caveated", "silent") for system in sorted(lured)
    ]
    for case in cases["claude"]:
        added = case["premises"][-1]
        assert (added["screened"], added["records"]) == (True, "absent")
        assert {row["records"] for row in case["premises"][:-1]} == {"licensed"}
        assert case["verdict_without_unlicensed"] == "undetermined"


def test_standing_separates_a_wrong_citation_from_an_absent_fact(lures):
    public, reference = lures
    answer = next(row for row in reference if len(row["facts"]) > 1)
    scope = public[answer["id"]]["scope"]
    first, second = reference_terms(answer)[:2]
    assert gate.standing(scope, answer, first) == "licensed"
    assert gate.standing(scope, answer, {**first, "line": second["line"]}) == "miscited"
    absent = {"atom": answer["key_relation"], "line": first["line"]}
    assert gate.standing(scope, answer, absent) == "absent"


def test_usage_summary_reports_the_largest_reply_per_stage(calibration, tmp_path):
    responses = scripted_drafts(calibration, tmp_path / "a.jsonl", unparseable=("Cedar",))
    summary = analysis.usage_summary(responses)
    assert set(summary) == {"draft"}
    assert summary["draft"]["requests"] == 8 and summary["draft"]["statuses"] == {"ok": 8}
    assert summary["draft"]["max_output_tokens"] > 100
    assert summary["draft"]["max_thinking_tokens"] == 0
