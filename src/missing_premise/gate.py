"""Development gate: do a model's drafts on the lure dossiers contain errors an audit could fix?"""

from missing_premise import pipeline, prompts, scoring
from missing_premise.responses import Pending

MIN_PARSEABLE = 9
MIN_SYSTEMS = 2


def check(public, reference, responses):
    lures = [answer for answer in reference if answer.get("role") == "gate"]
    collected = parseable = 0
    systems = set()
    for answer in lures:
        dossier = public[answer["id"]]
        try:
            reply = responses.ask(dossier["id"], "draft", prompts.draft(dossier))
        except Pending:
            continue
        collected += 1
        draft, failure = pipeline.read_draft(dossier, reply)
        if failure:
            continue
        parseable += 1
        verdict = pipeline.checker_verdict(dossier["scope"], draft["premises"])
        if scoring.score(dossier, answer, draft["premises"], verdict)["false_assurance"]:
            systems.add(answer["system"])
    ready = collected == len(lures) and parseable >= MIN_PARSEABLE
    return {
        "lure_dossiers": len(lures),
        "drafts_collected": collected,
        "parseable_drafts": parseable,
        "systems_with_addressable_errors": sorted(systems),
        "ready": ready,
        "correction_counts": "tested" if ready and len(systems) >= MIN_SYSTEMS else "descriptive",
    }
