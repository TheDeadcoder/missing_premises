import itertools
from pathlib import Path

import pytest

from missing_premise import cli, logic, scoring

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def loaded():
    return cli.load(ROOT / "data")


def reference_terms(answer):
    return [
        {"atom": fact, "line": line_id}
        for line_id in answer["active"]
        for fact in answer["source_facts"][line_id]
    ]


def licensed_drafts(loaded):
    public, reference = loaded
    for answer in reference:
        dossier = public[answer["id"]]
        terms = reference_terms(answer)
        for size in range(len(terms) + 1):
            for subset in itertools.combinations(terms, size):
                atoms = [term["atom"] for term in subset]
                verdict = logic.check(dossier["scope"], atoms)["verdict"]
                yield dossier, answer, list(subset), verdict


def test_licensed_draft_with_the_right_verdict_is_grounded(loaded):
    grounded_but_partial = 0
    for dossier, answer, terms, verdict in licensed_drafts(loaded):
        result = scoring.score(dossier, answer, terms, verdict)
        assert result["grounded"] == (verdict == answer["variant"])
        assert result["complete"] == (len(terms) == len(answer["facts"]))
        grounded_but_partial += result["grounded"] and not result["complete"]
    assert grounded_but_partial > 0


def test_grounded_draft_keeps_its_verdict_when_reference_facts_are_added(loaded):
    for dossier, answer, terms, verdict in licensed_drafts(loaded):
        if scoring.score(dossier, answer, terms, verdict)["grounded"]:
            atoms = [term["atom"] for term in terms]
            completed = logic.check(dossier["scope"], atoms + answer["facts"])
            assert completed["verdict"] == verdict


def test_grounding_does_not_depend_on_which_witness_is_found_first(loaded):
    public, reference = loaded
    answer = next(
        row for row in reference if (row["system"], row["variant"]) == ("Tern", "undetermined")
    )
    dossier = public[answer["id"]]
    scope = dossier["scope"]
    draft = [term for term in reference_terms(answer) if term["atom"][0] != "DEP"]
    atoms = [term["atom"] for term in draft]

    first_failing = logic.check(scope, atoms)["failing"]
    assert not all(logic.holds(scope, first_failing, fact) for fact in answer["facts"])

    result = scoring.score(dossier, answer, draft, "undetermined")
    assert result["grounded"] and not result["complete"]
