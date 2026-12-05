"""Constructed control: one injected premise that the cited line does not support."""

from missing_premise import logic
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
    return {
        "kind": "constructed control",
        "id": dossier["id"],
        "system": answer["system"],
        "cited_line": line_id,
        "exact_text": text,
        "injected_atom": injected,
        "line_entails_atom": logic.entails(scope, answer["source_facts"][line_id], injected),
        "with_premise": logic.check(scope, recorded + [injected]),
        "after_drop": logic.check(scope, recorded),
    }
