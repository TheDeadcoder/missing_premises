"""Template-aware parser used as a baseline. It reads public dossiers only."""

import re

from missing_premise import logic, scoring, smt
from missing_premise.dossier import active_lines

ENTITY, GROUP, CHANNEL, HUB = "([A-HJ])", "([UVW])", "([A-D])", "([HJ])"
TEMPLATES = [
    (rf"The AXIS group for {ENTITY} is {GROUP}\.", "EQ", False),
    (rf"Entry {ENTITY} carries AXIS code {GROUP}\.", "EQ", False),
    (rf"In the AXIS register, {GROUP} is the assigned group for {ENTITY}\.", "EQ", True),
    (rf"The AXIS groups for {ENTITY} and {ENTITY} are different\.", "NE", False),
    (rf"The AXIS groups for {ENTITY} and {ENTITY} are identical\.", "EQ", False),
    (rf"The AXIS register places {ENTITY} and {ENTITY} in separate groups\.", "NE", False),
    (rf"The AXIS register places {ENTITY} and {ENTITY} in a shared group\.", "EQ", False),
    (rf"The AXIS recorded for {ENTITY} differs from that recorded for {ENTITY}\.", "NE", False),
    (rf"The AXIS recorded for {ENTITY} matches that recorded for {ENTITY}\.", "EQ", False),
    (rf"The register assigns {CHANNEL} to intermediary {HUB} for its AXIS record\.", "DEP", False),
    (rf"For the AXIS field, {HUB} is the intermediary of record for {CHANNEL}\.", "DEP", True),
]


def extract(dossier):
    scope = dossier["scope"]
    active = set(active_lines(dossier))
    axes = [axis for axis in (scope["axis"], scope["other_axis"]) if axis]
    terms = []
    for record in dossier["records"]:
        for line in record["lines"]:
            if line["id"] not in active:
                continue
            text = line["text"].split(" This line supersedes")[0]
            for axis in axes:
                for template, op, swapped in TEMPLATES:
                    match = re.fullmatch(template.replace("AXIS", re.escape(axis)), text)
                    if not match:
                        continue
                    left, right = reversed(match.groups()) if swapped else match.groups()
                    atom = [op, axis, left, right]
                    if logic.is_valid(scope, atom):
                        terms.append({"atom": atom, "line": line["id"]})
                    break
    return terms


def baseline(public, reference):
    scored = []
    for answer in reference:
        dossier = public[answer["id"]]
        terms = extract(dossier)
        verdict = smt.verdict(dossier["scope"], [term["atom"] for term in terms])
        scored.append((answer, scoring.score(dossier, answer, terms, verdict)))
    return scoring.summarize_with_splits(scored)
