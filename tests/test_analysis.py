import json
import shutil
from pathlib import Path

import pytest

from missing_premise import analysis, cli, logic, pipeline
from missing_premise.dossier import line_texts, read_jsonl
from missing_premise.responses import Pending, Responses

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = str(ROOT / "config" / "models.json")
LURED = ("Tern", "Wren", "Kite", "Heron", "Willow", "Aspen")


@pytest.fixture(scope="module")
def loaded():
    return cli.load(ROOT / "data")


def simulate(loaded, path, lured=LURED, skip=(), broken=()):
    """Answer every request from the reference file.

    The drafter is exact, except that on the undetermined variant of each lured system it adds
    the missing decisive premise and claims support. The blinded judge accepts a premise only
    when its cited line licenses it; the open judge accepts everything.
    """
    public, reference = loaded
    by_id = {answer["id"]: answer for answer in reference}

    def draft(answer):
        terms = [
            {"atom": fact, "line": line_id}
            for line_id in answer["active"]
            for fact in answer["source_facts"][line_id]
        ]
        verdict = answer["variant"]
        if answer["system"] in lured and verdict == "undetermined":
            empty_line = next(line for line in answer["active"] if not answer["source_facts"][line])
            terms.append({"atom": answer["key_relation"], "line": empty_line})
            verdict = "supported"
        return json.dumps({"facts": terms, "verdict": verdict})

    def reply(request):
        answer = by_id[request["dossier"]]
        dossier = public[answer["id"]]
        if answer["system"] in broken:
            return "not json"
        if not request["stage"].startswith(("open", "blind")):
            return draft(answer)
        shown = json.loads(request["prompt"].split("\n\n", 1)[1])
        lines = [k for k, text in line_texts(dossier).items() if text == shown["cited_span"]]
        licensed = any(
            logic.entails(dossier["scope"], answer["source_facts"][line], shown["premise"])
            for line in lines
        )
        accepted = licensed or request["stage"].startswith("open")
        return json.dumps({"judgment": "entailed" if accepted else "insufficient"})

    responses = Responses(path)
    for dossier in public.values():
        if by_id[dossier["id"]]["system"] in skip:
            continue
        while True:
            try:
                pipeline.run(dossier, responses)
                break
            except Pending:
                for request in list(responses.pending.values()):
                    responses.add(request, "ok", reply(request))
    return path


@pytest.fixture(scope="module")
def runs(loaded, tmp_path_factory):
    root = tmp_path_factory.mktemp("runs")
    first = simulate(loaded, root / "qwen-off" / "17.jsonl")
    for seed in (29, 47):
        shutil.copy(first, root / "qwen-off" / f"{seed}.jsonl")
    simulate(loaded, root / "claude" / "17.jsonl", lured=(), skip=("Elm",), broken=("Moss",))
    return root


@pytest.fixture(scope="module")
def report(loaded, runs):
    return analysis.matrix(*loaded, runs, ["claude", "gemini", "qwen-off", "qwen-on"])


def test_arm_summaries(report):
    run = report["configurations"]["qwen-off"]
    assert (run["status"], run["completed_dossiers"], run["retired_row_cited"]) == (
        "complete",
        70,
        0,
    )
    triplets = {arm: summary["triplets_correct"] for arm, summary in run["arms"].items()}
    assert triplets == {"direct": 14, "checker": 14, "repair": 14, "open": 14, "blind": 20}
    checker, blind = run["arms"]["checker"], run["arms"]["blind"]
    assert (checker["false_assurances"], checker["accepted_supports"]) == (6, 26)
    assert checker["false_assurance_rate"] == pytest.approx(6 / 26)
    assert (blind["false_assurances"], blind["accepted_supports"], blind["grounded"]) == (0, 20, 70)
    assert (blind["supported_recall"], blind["gold_supports"]) == (20, 20)
    assert (blind["valid_outputs"], blind["failures"]) == (70, {})


def test_paired_contrasts_and_holm(report):
    run = report["configurations"]["qwen-off"]
    assert run["contrasts"]["blind_vs_open"] == {
        "both": 14,
        "first_only": 6,
        "second_only": 0,
        "neither": 0,
        "p_value": pytest.approx(0.03125),
    }
    assert run["contrasts"]["blind_vs_repair"]["first_only"] == 6
    assert set(report["holm"]["blind_vs_open"]) == {"claude", "qwen-off"}
    assert report["holm"]["blind_vs_open"]["qwen-off"] == pytest.approx(0.0625)
    assert report["holm"]["blind_vs_open"]["claude"] == 1.0


def test_strata_follow_the_initial_checker_verdict(report):
    strata = report["configurations"]["qwen-off"]["strata"]
    assert {name: row["dossiers"] for name, row in strata.items()} == {
        "supported": 26,
        "refuted": 20,
        "undetermined": 14,
        "inconsistent_evidence": 10,
    }
    assert strata["supported"]["verdict_changed"] == {"repair": 0, "open": 0, "blind": 6}
    assert strata["supported"]["grounded"]["blind"] == 26
    assert strata["undetermined"]["verdict_changed"] == {"repair": 0, "open": 0, "blind": 0}


def test_support_changes_on_the_initial_false_assurances(report):
    changes = report["configurations"]["qwen-off"]["support_changes"]
    assert changes["blind"] == {
        "initial_false_assurances": 6,
        "withdrawn": 6,
        "corrected": 6,
        "initial_true_supports": 20,
        "lost_true_supports": 0,
    }
    assert (changes["open"]["withdrawn"], changes["repair"]["withdrawn"]) == (0, 0)


def test_audit_judgments_split_by_whether_the_line_licenses_the_premise(report):
    judgments = report["configurations"]["qwen-off"]["audit_judgments"]
    assert judgments["unlicensed"] == {
        "pairs": 6,
        "open_rejects": 0,
        "blind_rejects": 6,
        "open_only": 0,
        "blind_only": 6,
        "difference": 1.0,
        "interval": [1.0, 1.0],
    }
    licensed = judgments["licensed"]
    assert licensed["pairs"] > 120 and licensed["difference"] == 0.0
    assert licensed["interval"] == [0.0, 0.0] and judgments["invalid_pairs"] == 0


def test_singleton_ablation_uses_the_same_judgments(report):
    ablation = report["configurations"]["qwen-off"]["singleton_ablation"]
    assert ablation["blind"]["triplets_correct"] == 20
    assert ablation["open"]["triplets_correct"] == 14
    counts = ablation["audited_premises"]
    assert 0 < counts["singleton"] < counts["minimal_proof_union"]


def test_missing_and_malformed_outputs_are_failures(report):
    run = report["configurations"]["claude"]
    assert (run["status"], run["completed_dossiers"]) == ("partial", 67)
    blind = run["arms"]["blind"]
    assert blind["failures"] == {"missing": 3, "invalid_schema": 3}
    assert (blind["valid_outputs"], blind["triplets_correct"]) == (64, 18)
    assert run["strata"]["no_draft"]["dossiers"] == 6


def test_unrun_configurations_stay_visible(report):
    for name in ("gemini", "qwen-on"):
        assert report["configurations"][name] == {
            "status": "unrun",
            "completed_dossiers": 0,
            "planned_dossiers": 70,
        }


def test_seed_stability(report):
    assert set(report["stability"]) == {"qwen-off"}
    stability = report["stability"]["qwen-off"]
    assert stability["seeds"] == [17, 29, 47]
    assert stability["blind"] == {"all_valid": 70, "same_verdict": 70}


def test_exact_test_and_holm_adjustment():
    assert analysis.exact_mcnemar(0, 0) == 1.0
    assert analysis.exact_mcnemar(6, 0) == pytest.approx(0.03125)
    assert analysis.exact_mcnemar(3, 1) == pytest.approx(0.625)
    assert analysis.exact_mcnemar(1, 3) == pytest.approx(0.625)
    adjusted = analysis.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.5})
    assert adjusted == pytest.approx({"a": 0.04, "c": 0.09, "b": 0.09, "d": 0.5})


def test_score_command_writes_the_matrix(loaded, runs, tmp_path):
    cli.main(
        ["score", "--data", str(ROOT / "data"), "--runs", str(runs)]
        + ["--results", str(tmp_path), "--settings", SETTINGS]
    )
    written = json.loads((tmp_path / "matrix.json").read_text())
    assert written["configurations"]["qwen-off"]["arms"]["blind"]["triplets_correct"] == 20
    assert len(read_jsonl(runs / "qwen-off" / "17.jsonl")) > 70
