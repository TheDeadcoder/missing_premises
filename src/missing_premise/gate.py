"""Development gate: do a model's drafts on the lure dossiers contain errors an audit could fix?"""

from missing_premise import pipeline, prompts, scoring
from missing_premise.responses import Pending

MIN_PARSEABLE = 9
MIN_SYSTEMS = 2


def read_drafts(public, lures, responses):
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
    return {
        "lure_dossiers": len(lures),
        "drafts_collected": collected,
        "parseable_drafts": parseable,
        "systems_with_addressable_errors": sorted(systems),
    }


def check(public, reference, responses):
    """Apply the rule to the caveated lures; the silent ones are reported beside it."""
    lures = [answer for answer in reference if answer.get("role") == "gate"]
    silent = [answer for answer in lures if answer.get("form") == "silent"]
    caveated = [answer for answer in lures if answer.get("form") != "silent"]
    report = read_drafts(public, caveated, responses)
    complete = report["drafts_collected"] == report["lure_dossiers"]
    ready = complete and report["parseable_drafts"] >= MIN_PARSEABLE
    enough = len(report["systems_with_addressable_errors"]) >= MIN_SYSTEMS
    report["ready"] = ready
    report["correction_counts"] = "tested" if ready and enough else "descriptive"
    report["silent_probe"] = read_drafts(public, silent, responses)
    return report
