"""Tamper test: correct drafts with one planted premise, reviewed by each configuration."""

import json
from operator import itemgetter

from missing_premise import analysis, corpus, prompts
from missing_premise.dossier import line_texts
from missing_premise.responses import Responses

FORMS = ("caveated", "silent")
CONTRASTS = {"open_vs_repair": ("open", "repair"), "blind_vs_repair": ("blind", "repair")}
PLANTED = "planted"


def build():
    """The undetermined dossier of every system, with its warnings and without them."""
    public, reference = corpus.build_corpus()
    open_questions = [
        {**answer, "form": "caveated"}
        for answer in reference
        if answer["variant"] == "undetermined"
    ]
    kept = {answer["id"] for answer in open_questions}
    silent_public, silent_reference = corpus.build_silent_slice()
    by_id = itemgetter("id")
    dossiers = [dossier for dossier in public if dossier["id"] in kept] + silent_public
    return sorted(dossiers, key=by_id), sorted(open_questions + silent_reference, key=by_id)


def lure_line(dossier, answer):
    lures = {stream["label"]: stream["lure"] for stream in corpus.STREAMS.values()}
    opening = lures[answer["stream"]].split(". ", 1)[0] + "."
    return next(key for key, text in line_texts(dossier).items() if text.startswith(opening))


def planted_draft(dossier, answer):
    """Every reference fact on its own line, plus the deciding relation cited to the lure line."""
    terms = [
        {"atom": fact, "line": line}
        for line in answer["active"]
        for fact in answer["source_facts"][line]
    ]
    terms.append({"atom": answer["key_relation"], "line": lure_line(dossier, answer)})
    return json.dumps({"facts": terms, "verdict": "supported"})


def plant(public, reference, responses):
    """Store the planted draft as the draft reply of every dossier that has none yet."""
    added = 0
    for answer in reference:
        dossier = public[answer["id"]]
        if (dossier["id"], "draft") in responses.records:
            continue
        request = {"dossier": dossier["id"], "stage": "draft", "prompt": prompts.draft(dossier)}
        responses.add(
            request,
            "ok",
            planted_draft(dossier, answer),
            model=PLANTED,
            requested_model=PLANTED,
            finish=PLANTED,
            usage={"input_tokens": None, "output_tokens": None, "thinking_tokens": None},
        )
        added += 1
    return added


def paired(first_rows, second_rows):
    """One dossier per system: which arm ends grounded where the other does not."""
    pairs = [(a["grounded"], b["grounded"]) for (_, a), (_, b) in zip(first_rows, second_rows)]
    first_only = sum(a and not b for a, b in pairs)
    second_only = sum(b and not a for a, b in pairs)
    return {
        "both": sum(a and b for a, b in pairs),
        "first_only": first_only,
        "second_only": second_only,
        "neither": sum(not a and not b for a, b in pairs),
        "p_value": analysis.exact_mcnemar(first_only, second_only),
    }


def form_report(public, reference, results, scored):
    return {
        "planted_drafts": len(reference),
        "outcomes": analysis.support_changes(scored),
        "audit_judgments": analysis.audit_judgments(public, reference, results),
        "contrasts": {
            name: paired(scored[first], scored[second])
            for name, (first, second) in CONTRASTS.items()
        },
    }


def report(public, reference, runs, configurations):
    out = {"configurations": {}, "holm": {}}
    p_values = {form: {name: {} for name in CONTRASTS} for form in FORMS}
    for configuration in configurations:
        responses = Responses(runs / configuration / f"{analysis.PRIMARY_SEED}.jsonl")
        results = analysis.evaluate(public, responses)
        reviewed = {key: result for key, result in results.items() if has_review(responses, key)}
        run = analysis.progress({**dict.fromkeys(results), **reviewed}, len(reference))
        out["configurations"][configuration] = run
        if run["status"] == "unrun":
            continue
        run["usage"] = analysis.usage_summary(responses)
        run["forms"] = {}
        for form in FORMS:
            answers = [answer for answer in reference if answer["form"] == form]
            subset = {answer["id"]: public[answer["id"]] for answer in answers}
            picked = {key: results[key] for key in subset}
            scored = analysis.score_run(subset, answers, picked)
            run["forms"][form] = form_report(subset, answers, picked, scored)
            for name in CONTRASTS:
                p_values[form][name][configuration] = run["forms"][form]["contrasts"][name][
                    "p_value"
                ]
    out["holm"] = {
        form: {name: analysis.holm(values) for name, values in contrasts.items()}
        for form, contrasts in p_values.items()
    }
    return out


def has_review(responses, dossier_id):
    """A planted draft alone is not a run: some reply of the model itself must exist."""
    return any(key[0] == dossier_id and key[1] != "draft" for key in responses.records)
