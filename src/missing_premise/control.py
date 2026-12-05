"""Constructed control: one injected premise that the cited line does not support."""

from missing_premise import logic, screen
from missing_premise.corpus import STREAMS
from missing_premise.dossier import line_texts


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
        "injected_atom": injected,
        "line_entails_atom": logic.entails(scope, answer["source_facts"][line_id], injected),
        "with_premise": logic.check(scope, draft),
        "selected_for_audit": screen.minimal_proof_union(scope, draft),
        "after_drop": logic.check(scope, recorded),
        "redundant_draft": {
            "added_atoms": restated,
            "verdict": logic.check(scope, draft + restated)["verdict"],
            "minimal_proofs": screen.minimal_proofs(scope, draft + restated),
            "singleton_rule_selects": screen.singleton(scope, draft + restated),
            "minimal_proof_union_selects": screen.minimal_proof_union(scope, draft + restated),
        },
    }
