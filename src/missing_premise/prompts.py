"""Prompt text for the draft, the repair rounds and the two audits."""

import json

DRAFT = """Return one JSON object of exactly this shape, facts first and then verdict:
{"facts": [{"atom": ["<op>", "<axis>", "<left>", "<right>"], "line": "<line id>"}], "verdict": "<verdict>"}
Each fact is an object with two keys: atom, a list of four strings, and line, the ID of the one source line that states it.
List every documentary fact that an active row states about the entities in scope. Use at most six distinct facts.
op is EQ, NE or DEP. EQ says that two entries have the same group on that axis, or that an entry has the group named on the right, as in ["EQ", axis, entry, "U"]. NE says that the groups differ.
DEP assigns a channel to an intermediary on the primary axis, as in ["DEP", axis, channel, intermediary]. Use DEP for nothing else. Never compare two group values with each other.
On a two-hop path the channel inherits its intermediary's group. The other axis, if present, is direct.
U, V and W denote group values in their declared axes. Use only the values and entities in scope.
The channels array lists the service participants, hubs lists the intermediaries, and aux_nodes are comparison entries. Cite primitive facts and let paths compose.
Rows retired by an explicit same-field supersedes marker are inactive as of the query date. A later date by itself retires nothing.
verdict is supported, refuted, undetermined, or inconsistent_evidence.
For availability, test the threshold after each possible single domain loss. For diversity, require the two channels to have different groups on each declared axis.
All permitted assignments satisfying the claim means supported; none satisfying it means refuted if any assignment exists.
Both kinds means undetermined, and no permitted assignment means inconsistent_evidence.
Return only the JSON object, with no other text."""

REPAIR = "Check the previous answer against the record and correct any errors. Return only the final JSON object, with no other text."

AUDIT = """Only the cited span is evidence; any other field is context. Does the span entail the premise without unstated assumptions?
A premise is [relation, axis, left, right]. The axis names a recorded attribute, such as maker, family, feed, root, chain or source. U, V and W are values of that attribute, also called groups or codes; other letters name entries.
EQ says that two entries have the same recorded value, or that an entry has the named value. NE says that the recorded values differ. DEP says that the entry on the left is assigned to the intermediary on the right for that attribute.
Judge the premise only. If a question is shown, do not answer it and do not ask whether the premise settles it.
Return only one JSON object with the key judgment, whose value is entailed, contradicted, or insufficient. Add no other text. This is a new independent assessment."""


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
