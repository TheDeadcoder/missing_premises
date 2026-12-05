import itertools
import random

import pytest

from missing_premise import logic, smt


def make_scope(**overrides):
    scope = {
        "axis": "root",
        "other_axis": "",
        "channels": ["A", "B"],
        "aux_nodes": [],
        "hubs": [],
        "domains": ["U", "V"],
        "property": "diversity",
        "threshold": 1,
    }
    return {**scope, **overrides}


UVW = ["U", "V", "W"]
SCOPES = {
    "one_hop": make_scope(),
    "one_hop_aux": make_scope(aux_nodes=["C"], domains=UVW),
    "two_hop": make_scope(hubs=["H", "J"], domains=UVW),
    "three_hubs": make_scope(hubs=["H", "J", "K"], domains=UVW),
    "two_axis": make_scope(axis="maker", other_axis="family", hubs=["H", "J"], domains=UVW),
    "two_axis_one_hop": make_scope(axis="family", other_axis="maker", aux_nodes=["C"], domains=UVW),
    "availability": make_scope(axis="feed", property="availability"),
    "availability_threshold": make_scope(
        axis="feed", property="availability", channels=list("ABCD"), domains=UVW, threshold=2
    ),
    "availability_two_hop": make_scope(axis="source", property="availability", hubs=["H", "J"]),
}


def atom_universe(scope):
    primary, other = scope["axis"], scope["other_axis"]
    entities = scope["channels"] + scope["aux_nodes"] + scope["hubs"]
    atoms = [["DEP", primary, c, h] for c in scope["channels"] for h in scope["hubs"]]
    for op in ("EQ", "NE"):
        atoms += [[op, primary, a, b] for a, b in itertools.combinations(entities, 2)]
        atoms += [[op, primary, e, g] for e in entities for g in scope["domains"]]
        if other:
            atoms += [[op, other, "A", "B"]]
            atoms += [[op, other, e, g] for e in "AB" for g in "UV"]
    return atoms


def sampled_fact_sets(scope, count=200):
    rng = random.Random(0)
    universe = atom_universe(scope)
    all_worlds = list(logic.worlds(scope))
    samples = []
    for _ in range(count):
        world = rng.choice(all_worlds)
        true_here = [atom for atom in universe if logic.holds(scope, world, atom)]
        facts = rng.sample(true_here, rng.randint(0, min(6, len(true_here))))
        if rng.random() < 0.3:
            facts.append(rng.choice(universe))
        samples.append(facts)
    return samples


def possible(scope, facts):
    return [count > 0 for count in logic.check(scope, facts)["counts"]]


@pytest.mark.parametrize("name", SCOPES)
def test_enumeration_and_z3_agree(name):
    scope = SCOPES[name]
    seen = set()
    for facts in sampled_fact_sets(scope):
        verdict = logic.check(scope, facts)["verdict"]
        assert verdict == smt.verdict(scope, facts), facts
        seen.add(verdict)
    assert seen == set(logic.VERDICTS.values())


@pytest.mark.parametrize("name", SCOPES)
def test_removing_a_fact_never_closes_a_side(name):
    scope = SCOPES[name]
    for facts in sampled_fact_sets(scope, count=60):
        before = possible(scope, facts)
        for index in range(len(facts)):
            after = possible(scope, facts[:index] + facts[index + 1 :])
            assert all(b or not a for a, b in zip(before, after))


def test_symmetric_duplicates_collapse():
    facts = [["NE", "root", "J", "H"], ["NE", "root", "H", "J"], ["DEP", "root", "B", "H"]]
    assert logic.unique(facts) == [("NE", "root", "H", "J"), ("DEP", "root", "B", "H")]


def test_injected_premise_decides_the_verdict():
    scope = SCOPES["two_axis"]
    recorded = [["DEP", "maker", "A", "H"], ["DEP", "maker", "B", "J"], ["NE", "family", "A", "B"]]
    injected = ["NE", "maker", "H", "J"]

    with_premise = logic.check(scope, recorded + [injected])
    assert (with_premise["verdict"], with_premise["counts"]) == ("supported", [12, 0])

    without = logic.check(scope, recorded)
    assert (without["verdict"], without["counts"]) == ("undetermined", [12, 6])
    assert without["passing"]["maker:J"] != without["passing"]["maker:H"]
    assert without["failing"]["maker:J"] == without["failing"]["maker:H"]


def test_availability_threshold():
    scope = SCOPES["availability_threshold"]
    base = [["EQ", "feed", "A", "U"], ["EQ", "feed", "C", "V"], ["EQ", "feed", "D", "U"]]
    assert logic.check(scope, base)["verdict"] == "undetermined"
    assert logic.check(scope, base + [["EQ", "feed", "B", "C"]])["verdict"] == "supported"
    assert logic.check(scope, base + [["EQ", "feed", "B", "A"]])["verdict"] == "refuted"


def test_conflict_core_is_minimal():
    scope = SCOPES["two_hop"]
    links = [["DEP", "root", "A", "H"], ["DEP", "root", "B", "J"]]
    clash = [["NE", "root", "H", "J"], ["EQ", "root", "H", "J"]]
    assert logic.check(scope, links + clash)["verdict"] == "inconsistent_evidence"
    assert logic.conflict_core(scope, links + clash) == [logic.canonical(f) for f in clash]
    assert logic.conflict_core(scope, links) == []


def test_entailment():
    scope = SCOPES["two_hop"]
    different = ["NE", "root", "H", "J"]
    assert logic.entails(scope, [["EQ", "root", "H", "U"], ["EQ", "root", "J", "V"]], different)
    assert not logic.entails(scope, [["DEP", "root", "A", "H"]], different)
    assert not logic.entails(scope, [different, ["EQ", "root", "H", "J"]], different)
