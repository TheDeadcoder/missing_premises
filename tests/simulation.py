"""A scripted model for tests: it answers every pipeline request from the reference file."""

import json

from missing_premise import logic, pipeline
from missing_premise.dossier import line_texts
from missing_premise.responses import Pending, Responses


def reference_terms(answer):
    return [
        {"atom": fact, "line": line_id}
        for line_id in answer["active"]
        for fact in answer["source_facts"][line_id]
    ]


def lured_draft(answer):
    """The reference facts plus the missing decisive premise, cited to an empty line."""
    empty_line = next(line for line in answer["active"] if not answer["source_facts"][line])
    terms = reference_terms(answer) + [{"atom": answer["key_relation"], "line": empty_line}]
    return json.dumps({"facts": terms, "verdict": "supported"})


def draft(answer, lured=()):
    if answer["system"] in lured and answer["variant"] == "undetermined":
        return lured_draft(answer)
    return json.dumps({"facts": reference_terms(answer), "verdict": answer["variant"]})


def simulate(dataset, path, lured=(), skip=(), broken=()):
    """Collect a full run into `path`.

    The drafter is exact, except that on the undetermined dossier of each lured system it adds
    the missing decisive premise and claims support. The blinded judge accepts a premise only
    when its cited line licenses it; the open judge accepts everything.
    """
    public, reference = dataset
    by_id = {answer["id"]: answer for answer in reference}

    def reply(request):
        answer = by_id[request["dossier"]]
        dossier = public[answer["id"]]
        if answer["system"] in broken:
            return "not json"
        if not request["stage"].startswith(("open", "blind")):
            return draft(answer, lured)
        shown = json.loads(request["prompt"].split("\n\n", 1)[1])
        lines = [k for k, text in line_texts(dossier).items() if text == shown["cited_span"]]
        licensed = any(
            logic.entails(dossier["scope"], answer["source_facts"][line], shown["premise"])
            for line in lines
        )
        accepted = licensed or request["stage"].startswith("open")
        return json.dumps({"judgment": "entailed" if accepted else "insufficient"})

    responses = Responses(path)
    for dossier in public.values():
        if by_id[dossier["id"]]["system"] in skip:
            continue
        while True:
            try:
                pipeline.run(dossier, responses)
                break
            except Pending:
                pending = [r for r in responses.pending.values() if r["dossier"] == dossier["id"]]
                for request in pending:
                    responses.add(request, "ok", reply(request))
    return path
