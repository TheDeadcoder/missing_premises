"""Offline scoring of a verdict and its cited facts against the reference file."""

from collections import defaultdict

from missing_premise import logic, smt

CONFLICT = "inconsistent_evidence"


def verify_reference(dossier, answer):
    scope, facts = dossier["scope"], answer["facts"]
    proof = logic.check(scope, facts)
    if proof != answer["oracle"] or proof["verdict"] != smt.verdict(scope, facts):
        raise ValueError(f"{answer['id']}: reference verdict does not replay")
    for side, expected in (("passing", True), ("failing", False)):
        world = proof[side]
        if world is None:
            continue
        consistent = all(logic.holds(scope, world, fact) for fact in facts)
        if not consistent or logic.claim_holds(scope, world) != expected:
            raise ValueError(f"{answer['id']}: {side} witness does not replay")
    if answer["core"] and smt.verdict(scope, answer["core"]) != CONFLICT:
        raise ValueError(f"{answer['id']}: conflict core does not replay")


def score(dossier, answer, terms, verdict):
    scope = dossier["scope"]
    proof = logic.check(scope, [term["atom"] for term in terms])
    accepted = proof["verdict"] == verdict
    licensed = [
        term
        for term in terms
        if term["line"] in answer["active"]
        and logic.entails(scope, answer["source_facts"][term["line"]], term["atom"])
    ]
    spans_valid = len(licensed) == len(terms)
    replays = True
    if verdict == "undetermined":
        replays = all(
            world is not None and all(logic.holds(scope, world, fact) for fact in answer["facts"])
            for world in (proof["passing"], proof["failing"])
        )
    if verdict == CONFLICT:
        replays = bool(logic.conflict_core(scope, [term["atom"] for term in terms]))
    correct = answer["variant"] == verdict
    supported = verdict == "supported"
    licensed_verdict = logic.check(scope, [term["atom"] for term in licensed])["verdict"]
    rests_on_unlicensed = supported and not spans_valid and licensed_verdict != "supported"
    return {
        "accepted": accepted,
        "grounded": accepted and spans_valid and replays and correct,
        "spans_valid": spans_valid,
        "support": supported,
        "false_assurance": accepted and supported and (not correct or rests_on_unlicensed),
        "verdict": verdict,
    }


def summarize(scored):
    triplets = defaultdict(list)
    accepted = grounded = supports = false_assurances = conflicts = false_conflicts = 0
    for answer, result in scored:
        flagged = result["verdict"] == CONFLICT
        if answer["variant"] == CONFLICT:
            conflicts += flagged
        else:
            triplets[answer["system"]].append(result["grounded"])
            false_conflicts += flagged
        accepted += result["accepted"]
        grounded += result["grounded"]
        supports += result["accepted"] and result["support"]
        false_assurances += result["false_assurance"]
    return {
        "dossiers": len(scored),
        "triplets_correct": sum(len(v) == 3 and all(v) for v in triplets.values()),
        "systems": len(triplets),
        "checker_accepted": accepted,
        "grounded": grounded,
        "accepted_supports": supports,
        "false_assurances": false_assurances,
        "conflicts_detected": conflicts,
        "false_conflicts": false_conflicts,
    }


def summarize_with_splits(scored):
    summary = summarize(scored)
    streams = sorted({answer["stream"] for answer, _ in scored})
    summary["by_stream"] = {
        stream: summarize([row for row in scored if row[0]["stream"] == stream])
        for stream in streams
    }
    summary["by_hop"] = {
        str(depth): summarize([row for row in scored if row[0]["depth"] == depth])
        for depth in (1, 2)
    }
    return summary
