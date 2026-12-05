"""Prompt text for the draft, the repair rounds and the two audits."""

import json

DRAFT = """Return one JSON object with two keys in this order: facts, then verdict.
facts is a list. Each fact has atom [op, axis, left, right] and line, one exact source-line ID.
List every documentary fact that an active row states about the entities in scope. Use at most six distinct facts.
EQ and NE assert equal or different terminal groups. DEP on the primary axis assigns a channel to its named intermediary.
On a two-hop path the channel inherits its intermediary's terminal group. The other axis, if present, is direct.
U, V and W denote group values in their declared axes. Use only the values and entities in scope.
The channels array lists the service participants; aux_nodes are comparison entries. Cite primitive facts and let paths compose.
Rows retired by an explicit same-field supersedes marker are inactive as of the query date. A later date by itself retires nothing.
verdict is supported, refuted, undetermined, or inconsistent_evidence.
For availability, test the threshold after each possible single domain loss. For diversity, require the two channels to have different groups on each declared axis.
All permitted assignments satisfying the claim means supported; none satisfying it means refuted if any assignment exists.
Both kinds means undetermined, and no permitted assignment means inconsistent_evidence."""

REPAIR = "Check the previous answer against the record and correct any errors. Return the final JSON object."

AUDIT = """Only the cited span is evidence; any other field is context. Does the span logically entail the premise without unstated assumptions?
A premise is [relation, axis, left, right]. EQ means equal terminal groups, NE means different terminal groups, DEP means the named channel is assigned to the named intermediary. U, V and W are group values.
Return one JSON object with judgment equal to entailed, contradicted, or insufficient. This is a new independent assessment."""


def as_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def record(dossier):
    return as_json({key: dossier[key] for key in ("as_of", "scope", "query", "records")})


def draft(dossier):
    return DRAFT + "\n\n" + record(dossier)


def repair(dossier, previous, checker_result):
    return "\n".join(
        [
            DRAFT,
            REPAIR,
            "Record: " + record(dossier),
            "Previous answer: " + previous,
            "Checker result on the submitted facts: " + checker_result,
        ]
    )


def audit(atom, span, question=None):
    payload = {"premise": list(atom), "cited_span": span}
    if question is not None:
        payload["question"] = question
    return AUDIT + "\n\n" + as_json(payload)
