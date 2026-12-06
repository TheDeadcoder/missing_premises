"""Development gate: do a model's drafts on the lure dossiers contain errors an audit could fix?"""

from missing_premise import logic, pipeline, prompts, scoring, screen
from missing_premise.dossier import line_texts
from missing_premise.responses import Pending

MIN_PARSEABLE = 9
MIN_SYSTEMS = 2


def collected(public, lures, responses):
    for answer in lures:
        dossier = public[answer["id"]]
        try:
            reply = responses.ask(dossier["id"], "draft", prompts.draft(dossier))
        except Pending:
            continue
        yield answer, dossier, pipeline.read_draft(dossier, reply)[0]


def false_assurance(answer, dossier, draft):
    verdict = pipeline.checker_verdict(dossier["scope"], draft["premises"])
    return scoring.score(dossier, answer, draft["premises"], verdict)["false_assurance"]


def read_drafts(public, lures, responses):
    drafts = list(collected(public, lures, responses))
    parsed = [row for row in drafts if row[2]]
    systems = {row[0]["system"] for row in parsed if false_assurance(*row)}
    return {
        "lure_dossiers": len(lures),
        "drafts_collected": len(drafts),
        "parseable_drafts": len(parsed),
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


def standing(scope, answer, term):
    """Whether the cited line licenses a premise, another line does, or the records are silent."""
    atom = term["atom"]
    if logic.entails(scope, answer["source_facts"][term["line"]], atom):
        return "licensed"
    if logic.entails(scope, answer["facts"], atom):
        return "miscited"
    if not any(logic.check(scope, answer["facts"] + [atom])["counts"]):
        return "contradicted"
    return "absent"


def cases(public, reference, responses):
    """Every false assurance among the gate drafts, premise by premise."""
    lures = [answer for answer in reference if answer.get("role") == "gate"]
    found = []
    for answer, dossier, draft in collected(public, lures, responses):
        if not draft or not false_assurance(answer, dossier, draft):
            continue
        scope, texts, premises = dossier["scope"], line_texts(dossier), draft["premises"]
        screened = set(screen.minimal_proof_union(scope, [term["atom"] for term in premises]))
        rows = [
            {
                **term,
                "text": texts[term["line"]],
                "screened": tuple(term["atom"]) in screened,
                "records": standing(scope, answer, term),
            }
            for term in premises
        ]

        def verdict_keeping(*kept):
            terms = [term for term, row in zip(premises, rows) if row["records"] in kept]
            return pipeline.checker_verdict(scope, terms)

        found.append(
            {
                "system": answer["system"],
                "form": answer["form"],
                "id": dossier["id"],
                "premises": rows,
                "verdict_without_unlicensed": verdict_keeping("licensed"),
                "verdict_keeping_miscited": verdict_keeping("licensed", "miscited"),
            }
        )
    return sorted(found, key=lambda case: (case["form"], case["system"]))
