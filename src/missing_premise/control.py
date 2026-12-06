"""Worked cases: one premise that the cited line does not support, added to the recorded facts."""

import json
from pathlib import Path

from missing_premise import logic, screen
from missing_premise.corpus import STREAMS
from missing_premise.dossier import active_lines, line_texts


def inject(scope, recorded, injected, line_facts):
    draft = recorded + [injected]
    return {
        "injected_atom": injected,
        "line_entails_atom": logic.entails(scope, line_facts, injected),
        "with_premise": logic.check(scope, draft),
        "selected_for_audit": screen.minimal_proof_union(scope, draft),
        "after_drop": logic.check(scope, recorded),
    }


def tern_control(public, reference):
    answer = next(
        row for row in reference if row["system"] == "Tern" and row["variant"] == "undetermined"
    )
    dossier = public[answer["id"]]
    scope = dossier["scope"]
    lure = STREAMS["network"]["lure"]
    line_id, text = next(
        (line_id, text) for line_id, text in line_texts(dossier).items() if text.startswith(lure)
    )
    injected = answer["key_relation"]
    recorded = answer["facts"]
    draft = recorded + [injected]
    restated = [["EQ", scope["axis"], "H", "U"], ["EQ", scope["axis"], "J", "V"]]
    return {
        "kind": "constructed control",
        "id": dossier["id"],
        "system": answer["system"],
        "cited_line": line_id,
        "exact_text": text,
        **inject(scope, recorded, injected, answer["source_facts"][line_id]),
        "redundant_draft": {
            "added_atoms": restated,
            "verdict": logic.check(scope, draft + restated)["verdict"],
            "minimal_proofs": screen.minimal_proofs(scope, draft + restated),
            "singleton_rule_selects": screen.singleton(scope, draft + restated),
            "minimal_proof_union_selects": screen.minimal_proof_union(scope, draft + restated),
        },
    }


def exhibit(path):
    """A requirement from a published standard, with a fictional record written against it."""
    case = json.loads(Path(path).read_text(encoding="utf8"))
    dossier, premise, line_facts = case["dossier"], case["draft_premise"], case["line_facts"]
    recorded = [fact for line_id in active_lines(dossier) for fact in line_facts[line_id]]
    return {
        "kind": "worked example",
        "source": case["source"],
        "id": dossier["id"],
        "cited_line": premise["line"],
        "exact_text": line_texts(dossier)[premise["line"]],
        **inject(dossier["scope"], recorded, premise["atom"], line_facts[premise["line"]]),
    }
