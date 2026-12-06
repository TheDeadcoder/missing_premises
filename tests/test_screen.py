import itertools
from pathlib import Path

import pytest

from missing_premise import cli, logic, screen, smt

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def loaded():
    return cli.load(ROOT / "data")


def sublists(items):
    for size in range(len(items) + 1):
        yield from (list(chosen) for chosen in itertools.combinations(items, size))


def compare_with_full_audit(scope, facts):
    """Count draft and rejection pairs; each must end in the same open sides either way."""
    cache = {}

    def open_sides(atoms):
        key = frozenset(atoms)
        if key not in cache:
            cache[key] = [count > 0 for count in logic.check(scope, atoms)["counts"]]
        return cache[key]

    comparisons = 0
    for draft in sublists(logic.unique(facts)):
        selected = screen.minimal_proof_union(scope, draft)
        assert set(screen.singleton(scope, draft)) <= set(selected)
        for rejected in sublists(draft):
            after_full_audit = [atom for atom in draft if atom not in rejected]
            after_screened_audit = [
                atom for atom in draft if not (atom in rejected and atom in selected)
            ]
            assert open_sides(after_screened_audit) == open_sides(after_full_audit)
            comparisons += 1
    return comparisons


def tern_redundant_draft(loaded):
    public, reference = loaded
    answer = next(
        row for row in reference if (row["system"], row["variant"]) == ("Tern", "undetermined")
    )
    scope = public[answer["id"]]["scope"]
    vendor_atoms = [answer["key_relation"], ["EQ", "maker", "H", "U"], ["EQ", "maker", "J", "V"]]
    return scope, answer["facts"] + vendor_atoms, [logic.canonical(a) for a in vendor_atoms]


def test_screened_audit_matches_full_audit_on_reference_facts(loaded):
    public, reference = loaded
    comparisons = sum(
        compare_with_full_audit(public[answer["id"]]["scope"], answer["facts"])
        for answer in reference
    )
    assert comparisons == 3360


def test_every_subset_verdict_agrees_with_z3(loaded):
    public, reference = loaded
    for answer in reference:
        scope = public[answer["id"]]["scope"]
        for subset in sublists(answer["facts"]):
            assert logic.check(scope, subset)["verdict"] == smt.verdict(scope, subset)


def test_undetermined_draft_selects_nothing(loaded):
    public, reference = loaded
    for answer in reference:
        if answer["variant"] == "undetermined":
            scope = public[answer["id"]]["scope"]
            assert screen.minimal_proof_union(scope, answer["facts"]) == []
            assert screen.singleton(scope, answer["facts"]) == []


def test_redundant_proofs_escape_the_singleton_rule(loaded):
    scope, draft, vendor_atoms = tern_redundant_draft(loaded)
    assert logic.check(scope, draft)["verdict"] == "supported"
    assert not set(screen.singleton(scope, draft)) & set(vendor_atoms)
    assert set(vendor_atoms) <= set(screen.minimal_proof_union(scope, draft))
    assert len(screen.minimal_proofs(scope, draft)) == 2
    assert compare_with_full_audit(scope, draft) == 729


def test_conflict_with_an_independent_proof():
    scope = {
        "axis": "root",
        "other_axis": "",
        "channels": ["A", "B"],
        "aux_nodes": ["C"],
        "hubs": [],
        "domains": ["U", "V"],
        "property": "diversity",
        "threshold": 1,
    }
    stated, denied = ("EQ", "root", "C", "U"), ("EQ", "root", "C", "V")
    claim = ("NE", "root", "A", "B")
    draft = [stated, denied, claim]
    assert logic.check(scope, draft)["verdict"] == "inconsistent_evidence"
    assert logic.conflict_core(scope, draft) == [stated, denied]
    assert screen.minimal_proof_union(scope, draft) == draft

    assert logic.check(scope, [stated, claim])["verdict"] == "supported"
    assert logic.check(scope, [stated])["verdict"] == "undetermined"
    assert compare_with_full_audit(scope, draft) == 27


def test_deciding_facts_name_the_missing_relation(loaded):
    public, reference = loaded
    for answer in reference:
        scope, facts = public[answer["id"]]["scope"], answer["facts"]
        deciding = logic.deciding_facts(scope, facts)
        if answer["variant"] != "undetermined":
            assert deciding == {"supported": [], "refuted": []}
            continue
        assert logic.canonical(answer["key_relation"]) in deciding["supported"]
        assert deciding["refuted"] and not set(deciding["supported"]) & set(deciding["refuted"])
        for verdict, atoms in deciding.items():
            for atom in atoms:
                assert logic.is_valid(scope, list(atom))
                assert logic.check(scope, [*facts, atom])["verdict"] == verdict
