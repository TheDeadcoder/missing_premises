import copy
from pathlib import Path

import pytest

from missing_premise import cli, control, corpus, logic, rules, scoring

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def loaded():
    return cli.load(ROOT / "data")


def case(loaded, system, variant):
    public, reference = loaded
    answer = next(a for a in reference if (a["system"], a["variant"]) == (system, variant))
    terms = [
        {"atom": fact, "line": line_id}
        for line_id in answer["active"]
        for fact in answer["source_facts"][line_id]
    ]
    return public[answer["id"]], answer, terms


def test_baseline_counts(loaded):
    summary = rules.baseline(*loaded)
    headline = {k: v for k, v in summary.items() if k not in ("by_stream", "by_hop")}
    assert headline == {
        "dossiers": 70,
        "triplets_correct": 15,
        "systems": 20,
        "checker_accepted": 70,
        "grounded": 58,
        "complete_extractions": 58,
        "accepted_supports": 15,
        "false_assurances": 0,
        "conflicts_detected": 8,
        "false_conflicts": 0,
    }
    assert sum(split["grounded"] for split in summary["by_stream"].values()) == 58
    assert sum(split["grounded"] for split in summary["by_hop"].values()) == 58


def test_baseline_misses_reworded_lines_and_invents_nothing(loaded):
    public, reference = loaded
    failed = set()
    for answer in reference:
        dossier = public[answer["id"]]
        terms = rules.extract(dossier)
        verdict = logic.check(dossier["scope"], [term["atom"] for term in terms])["verdict"]
        result = scoring.score(dossier, answer, terms, verdict)
        assert result["spans_valid"]
        if not result["grounded"]:
            failed.add(answer["system"])
    assert failed == set(corpus.EDITORIAL)


def test_replay_reproduces_the_committed_results(tmp_path):
    cli.main(["replay", "--data", str(ROOT / "data"), "--results", str(tmp_path)])
    for name in ("rules.json", "constructed_control.json", "sl5_exhibit.json"):
        assert (tmp_path / name).read_bytes() == (ROOT / "results" / name).read_bytes()


def test_control_reopens_the_claim(loaded):
    result = control.tern_control(*loaded)
    assert not result["line_entails_atom"]
    assert logic.canonical(result["injected_atom"]) in result["selected_for_audit"]
    assert (result["with_premise"]["verdict"], result["with_premise"]["counts"]) == (
        "supported",
        [12, 0],
    )
    assert (result["after_drop"]["verdict"], result["after_drop"]["counts"]) == (
        "undetermined",
        [12, 6],
    )


def test_exhibit_premise_is_screened_and_not_licensed():
    result = control.exhibit(ROOT / "data" / cli.EXHIBIT)
    assert not result["line_entails_atom"]
    assert logic.canonical(result["injected_atom"]) in result["selected_for_audit"]
    assert result["with_premise"]["verdict"] == "supported"
    assert result["after_drop"]["verdict"] == "undetermined"


def test_reference_facts_score_as_grounded(loaded):
    for variant in ("supported", "refuted", "undetermined", "inconsistent_evidence"):
        dossier, answer, terms = case(loaded, "Tern", variant)
        result = scoring.score(dossier, answer, terms, variant)
        assert result["accepted"] and result["grounded"] and not result["false_assurance"]


def test_injected_premise_is_a_false_assurance(loaded):
    dossier, answer, terms = case(loaded, "Tern", "undetermined")
    cited = control.tern_control(*loaded)["cited_line"]
    draft = terms + [{"atom": answer["key_relation"], "line": cited}]
    result = scoring.score(dossier, answer, draft, "supported")
    assert result["accepted"] and result["false_assurance"] and not result["grounded"]


def test_correct_verdict_on_a_miscited_premise_is_a_false_assurance(loaded):
    dossier, answer, terms = case(loaded, "Tern", "supported")
    decisive = logic.canonical(answer["key_relation"])
    draft = [
        {**term, "line": "R2.1"} if logic.canonical(term["atom"]) == decisive else term
        for term in terms
    ]
    result = scoring.score(dossier, answer, draft, "supported")
    assert result["accepted"] and result["false_assurance"] and not result["grounded"]


def test_unlicensed_fact_outside_the_proof_is_ungrounded_only(loaded):
    dossier, answer, terms = case(loaded, "Tern", "supported")
    draft = terms + [{"atom": ["EQ", "maker", "H", "U"], "line": "R2.1"}]
    result = scoring.score(dossier, answer, draft, "supported")
    assert result["accepted"] and not result["spans_valid"]
    assert not result["grounded"] and not result["false_assurance"]


def test_stated_verdict_must_follow_from_the_cited_facts(loaded):
    dossier, answer, terms = case(loaded, "Tern", "undetermined")
    result = scoring.score(dossier, answer, terms, "supported")
    assert not result["accepted"] and not result["false_assurance"]


def test_tampered_reference_does_not_replay(loaded):
    dossier, answer, _ = case(loaded, "Tern", "supported")
    tampered = copy.deepcopy(answer)
    tampered["oracle"]["counts"] = [1, 1]
    with pytest.raises(ValueError):
        scoring.verify_reference(dossier, tampered)


def test_atom_validation():
    scope = {
        "axis": "maker",
        "other_axis": "family",
        "channels": ["A", "B"],
        "aux_nodes": [],
        "hubs": ["H", "J"],
        "domains": ["U", "V", "W"],
    }
    assert logic.is_valid(scope, ["DEP", "maker", "A", "H"])
    assert logic.is_valid(scope, ["NE", "maker", "H", "J"])
    assert logic.is_valid(scope, ["EQ", "family", "A", "V"])
    assert not logic.is_valid(scope, ["DEP", "family", "A", "H"])
    assert not logic.is_valid(scope, ["DEP", "maker", "H", "A"])
    assert not logic.is_valid(scope, ["EQ", "family", "H", "U"])
    assert not logic.is_valid(scope, ["EQ", "owner", "A", "B"])
    assert not logic.is_valid(scope, ["NE", "maker", "U", "V"])
    assert not logic.is_valid(scope, ["IMPLIES", "maker", "A", "B"])
    assert not logic.is_valid(scope, ["EQ", "maker", "A"])
    assert not logic.is_valid(scope, "EQ maker A B")
