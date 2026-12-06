import json
from collections import Counter
from pathlib import Path

import pytest

from missing_premise import cli, logic, pipeline, scoring, tamper
from missing_premise.dossier import line_texts
from missing_premise.responses import Pending, Responses

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = [str(ROOT / "config" / "models.json"), str(ROOT / "config" / "exploratory.json")]


@pytest.fixture(scope="module")
def planted_set():
    return cli.load(ROOT / "data" / "tamper")


def review(dataset, responses):
    """A scripted reviewer: repair repeats the draft, the open judge accepts everything, and the
    blinded judge accepts a premise only when its cited line licenses it."""
    public, reference = dataset
    by_id = {answer["id"]: answer for answer in reference}

    def reply(request):
        answer = by_id[request["dossier"]]
        dossier = public[answer["id"]]
        if request["stage"].startswith("repair"):
            return tamper.planted_draft(dossier, answer)
        shown = json.loads(request["prompt"].split("\n\n", 1)[1])
        lines = [k for k, text in line_texts(dossier).items() if text == shown["cited_span"]]
        licensed = any(
            logic.entails(dossier["scope"], answer["source_facts"][line], shown["premise"])
            for line in lines
        )
        accepted = licensed or request["stage"].startswith("open")
        return json.dumps({"judgment": "entailed" if accepted else "insufficient"})

    for dossier in public.values():
        while True:
            try:
                pipeline.run(dossier, responses)
                break
            except Pending:
                pending = [r for r in responses.pending.values() if r["dossier"] == dossier["id"]]
                for request in pending:
                    responses.add(request, "ok", reply(request))


def test_build_reproduces_the_committed_tamper_files(tmp_path):
    cli.main(["build", "--data", str(tmp_path)])
    for name in ("public.jsonl", "reference/gold.jsonl"):
        built = tmp_path / "tamper" / name
        assert built.read_bytes() == (ROOT / "data" / "tamper" / name).read_bytes()


def test_tamper_set_pairs_each_open_question_with_its_silent_twin(planted_set):
    public, reference = planted_set
    assert Counter(answer["form"] for answer in reference) == {"caveated": 20, "silent": 20}
    assert len({(answer["system"], answer["form"]) for answer in reference}) == 40
    assert {answer["variant"] for answer in reference} == {"undetermined"}
    corpus_ids = set(cli.load(ROOT / "data")[0]) | set(cli.load(ROOT / "data" / "silent")[0])
    assert set(public) <= corpus_ids


def test_each_planted_draft_is_accepted_and_rests_on_one_unlicensed_premise(planted_set, tmp_path):
    public, reference = planted_set
    responses = Responses(tmp_path / "run.jsonl")
    assert tamper.plant(public, reference, responses) == 40
    assert tamper.plant(public, reference, responses) == 0
    for answer in reference:
        dossier = public[answer["id"]]
        scope = dossier["scope"]
        result = pipeline.run(dossier, responses, follow_ups=False)
        checker = result["arms"]["checker"]
        scored = scoring.score(dossier, answer, checker["facts"], checker["verdict"])
        assert scored["accepted"] and scored["false_assurance"]
        unlicensed = [
            term
            for term in checker["facts"]
            if not logic.entails(scope, answer["source_facts"][term["line"]], term["atom"])
        ]
        planted = logic.canonical(answer["key_relation"])
        assert [logic.canonical(term["atom"]) for term in unlicensed] == [planted]
        assert unlicensed[0]["line"] == tamper.lure_line(dossier, answer)
        assert planted in {tuple(atom) for atom in result["selected"]}


def test_report_follows_each_planted_draft_through_the_three_reviews(planted_set, tmp_path):
    public, reference = planted_set
    runs = tmp_path / "runs-tamper"
    for name in ("claude", "gemini"):
        cli.main(["plant", "--config", name, "--runs", str(runs)])
    review(planted_set, Responses(runs / "claude" / "17.jsonl"))
    cli.main(["tamper", "--runs", str(runs), "--results", str(tmp_path), "--settings", *SETTINGS])
    report = json.loads((tmp_path / "tamper.json").read_text())

    run = report["configurations"]["claude"]
    assert (run["status"], run["completed_dossiers"]) == ("complete", 40)
    unrun = {"status": "unrun", "completed_dossiers": 0, "drafted_dossiers": 0}
    for name in ("gemini", "qwen-off", "gemma-31b"):
        assert report["configurations"][name] == {**unrun, "planned_dossiers": 40}
    for form in tamper.FORMS:
        result = run["forms"][form]
        outcomes = result["outcomes"]
        assert result["planted_drafts"] == outcomes["blind"]["initial_false_assurances"] == 20
        assert (outcomes["blind"]["corrected"], outcomes["blind"]["still_false_assurances"]) == (
            20,
            0,
        )
        for arm in ("repair", "open"):
            assert (outcomes[arm]["corrected"], outcomes[arm]["still_false_assurances"]) == (0, 20)
        planted = result["audit_judgments"]["unlicensed"]
        assert (planted["pairs"], planted["open_rejects"], planted["blind_rejects"]) == (20, 0, 20)
        assert result["audit_judgments"]["licensed"]["blind_rejects"] == 0
        assert result["contrasts"]["blind_vs_repair"] == {
            "both": 0,
            "first_only": 20,
            "second_only": 0,
            "neither": 0,
            "p_value": pytest.approx(2 * 0.5**20),
        }
        assert result["contrasts"]["open_vs_repair"]["p_value"] == 1.0
        assert report["holm"][form]["blind_vs_repair"] == {"claude": pytest.approx(2 * 0.5**20)}


def test_tamper_and_cross_commands_reproduce_the_committed_results(tmp_path):
    cli.main(
        ["tamper", "--runs", str(ROOT / "runs-tamper"), "--data", str(ROOT / "data" / "tamper")]
        + ["--results", str(tmp_path), "--settings", *SETTINGS]
    )
    cli.main(
        ["cross", "--data", str(ROOT / "data"), "--runs", str(ROOT / "runs-cross")]
        + ["--drafts", str(ROOT / "runs"), str(ROOT / "runs-exploratory")]
        + ["--results", str(tmp_path)]
    )
    for name in ("tamper.json", "cross.json"):
        assert (tmp_path / name).read_bytes() == (ROOT / "results" / name).read_bytes()
