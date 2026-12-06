import json
import shutil
from pathlib import Path

import pytest
from simulation import simulate

from missing_premise import analysis, cli, logic, providers
from missing_premise.dossier import line_texts, read_jsonl

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = str(ROOT / "config" / "models.json")
LURED = ("Tern", "Wren", "Kite", "Heron", "Willow", "Aspen")


@pytest.fixture(scope="module")
def loaded():
    return cli.load(ROOT / "data")


@pytest.fixture(scope="module")
def runs(loaded, tmp_path_factory):
    root = tmp_path_factory.mktemp("runs")
    first = simulate(loaded, root / "qwen-off" / "17.jsonl", lured=LURED)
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
        "still_false_assurances": 0,
        "invalid": 0,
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
    assert ablation["blind"]["changed_by_the_union"] == {
        "verdict": 0,
        "grounded_gained": 0,
        "grounded_lost": 0,
        "false_assurances_removed": 0,
        "false_assurances_added": 0,
    }
    gained = ablation["open"]["changed_by_the_union"]["grounded_gained"]
    assert gained == 0 and counts["dossiers_with_more_audited"] == 6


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
            "drafted_dossiers": 0,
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


def test_drafts_alone_score_direct_and_checker(loaded, runs, tmp_path):
    root = tmp_path / "runs"
    shutil.copytree(runs, root)
    clean = simulate(loaded, tmp_path / "clean.jsonl", lured=())
    drafts = [record for record in read_jsonl(clean) if record["stage"] == "draft"]
    (root / "qwen-on").mkdir()
    (root / "qwen-on" / "17.jsonl").write_text("".join(json.dumps(d) + "\n" for d in drafts))
    report = analysis.matrix(*loaded, root, ["claude", "gemini", "qwen-off", "qwen-on"])

    run = report["configurations"]["qwen-on"]
    counts = (run["status"], run["completed_dossiers"], run["drafted_dossiers"])
    assert counts == ("partial", 20, 70)
    triplets = {arm: summary["triplets_correct"] for arm, summary in run["arms"].items()}
    assert triplets == {"direct": 20, "checker": 20, "repair": 0, "open": 0, "blind": 0}
    assert run["arms"]["blind"]["failures"] == {"missing": 50}
    assert report["holm"]["blind_vs_open"]["qwen-on"] == 1.0
    assert report["thinking"]["qwen-on"] == {
        "false_assurances_without_thinking": 6,
        "grounded_with_thinking": 6,
        "still_false_assurance": 0,
        "invalid_with_thinking": 0,
        "other_ungrounded": 0,
        "new_false_assurances": 0,
        "false_assurances_with_thinking": 0,
        "supported_recall": {"without_thinking": 20, "with_thinking": 20, "gold_supports": 20},
    }


def test_score_reproduces_the_committed_results(tmp_path):
    cli.main(
        ["score", "--data", str(ROOT / "data"), "--runs", str(ROOT / "runs")]
        + ["--results", str(tmp_path), "--case", "qwen-off", "Aspen", "undetermined"]
    )
    for name in ("matrix.json", "case.json"):
        assert (tmp_path / name).read_bytes() == (ROOT / "results" / name).read_bytes()
    cli.main(
        ["score", "--data", str(ROOT / "data"), "--runs", str(ROOT / "runs-exploratory")]
        + ["--settings", str(ROOT / "config" / "exploratory.json"), "--results", str(tmp_path)]
    )
    committed = ROOT / "results" / "exploratory" / "matrix.json"
    assert (tmp_path / "matrix.json").read_bytes() == committed.read_bytes()


def test_offline_audits_bound_what_an_audit_can_do(report):
    run = report["configurations"]["qwen-off"]
    perfect, parser = (run["offline_audits"][name] for name in ("perfect_audit", "parser_audit"))
    assert perfect["arm"]["triplets_correct"] == run["arms"]["blind"]["triplets_correct"] == 20
    assert perfect["outcomes"] == run["support_changes"]["blind"]
    assert parser["outcomes"]["still_false_assurances"] == 0
    assert parser["arm"]["false_assurances"] == 0
    assert parser["arm"]["grounded"] < perfect["arm"]["grounded"] == 70
    assert run["deciding_facts"] == {
        "false_assurances_on_open_questions": 6,
        "invented_premise_is_a_deciding_fact": 6,
    }


def test_second_model_audit_replaces_only_the_audit_judgments(loaded, runs, tmp_path, monkeypatch):
    public, reference = loaded
    stated = {}
    for answer in reference:
        for line, text in line_texts(public[answer["id"]]).items():
            facts = {logic.canonical(fact) for fact in answer["source_facts"][line]}
            stated.setdefault(text, set()).update(facts)

    class Judge:
        def complete(self, prompt, max_output_tokens, seed):
            shown = json.loads(prompt.split("\n\n", 1)[1])
            licensed = logic.canonical(shown["premise"]) in stated[shown["cited_span"]]
            judgment = "entailed" if licensed else "insufficient"
            return {"status": "ok", "text": json.dumps({"judgment": judgment})}

    monkeypatch.setattr(providers, "build", lambda settings: Judge())
    cross = tmp_path / "runs-cross"
    drafts = runs / "qwen-off" / "17.jsonl"
    cli.main(
        ["collect", "--config", "claude", "--drafts", str(drafts), "--limit", "100000"]
        + ["--runs", str(cross / "qwen-off"), "--settings", SETTINGS]
        + ["--dossiers", str(ROOT / "data" / "public.jsonl")]
    )
    audits = read_jsonl(cross / "qwen-off" / "claude" / "17.jsonl")
    assert audits and {record["stage"].split("-")[0] for record in audits} == {"open", "blind"}

    cli.main(
        ["cross", "--data", str(ROOT / "data"), "--runs", str(cross), "--drafts", str(runs)]
        + ["--results", str(tmp_path)]
    )
    report = json.loads((tmp_path / "cross.json").read_text())["qwen-off"]["claude"]
    assert report["silent"]["status"] == "unrun"
    main = report["main"]
    assert (main["status"], main["completed_dossiers"]) == ("complete", 70)
    for arm in ("open", "blind"):
        assert main["arms"][arm]["triplets_correct"] == 20
        assert main["arms"][arm]["false_assurances"] == 0
        assert main["outcomes"][arm]["corrected"] == 6
    assert main["audit_judgments"]["unlicensed"]["open_rejects"] == 6
