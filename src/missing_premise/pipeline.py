"""The five arms, computed from one shared draft. Reads public dossiers only."""

import json
from hashlib import sha256

from missing_premise import logic, prompts, screen, smt
from missing_premise.dossier import active_lines, line_texts
from missing_premise.responses import Pending

ARMS = ("direct", "checker", "repair", "open", "blind")
AUDITS = ("open", "blind")
JUDGMENTS = ("entailed", "contradicted", "insufficient")
MAX_FACTS = 6
INVALID = "invalid_schema"
MISSING = "missing"


def parse_json(text):
    """Return the last JSON object in a reply, so prose or a code fence around it is tolerated."""
    decoder = json.JSONDecoder()
    found, index = None, text.find("{")
    while index != -1:
        try:
            value, end = decoder.raw_decode(text, index)
        except ValueError:
            index = text.find("{", index + 1)
            continue
        if isinstance(value, dict):
            found = value
        index = text.find("{", end)
    if found is None:
        raise ValueError("no JSON object in the reply")
    return found


def parse_draft(dossier, text):
    reply = parse_json(text)
    verdict, facts = reply.get("verdict"), reply.get("facts")
    if verdict not in logic.VERDICTS.values() or not isinstance(facts, list):
        raise ValueError("invalid verdict or facts")
    known = line_texts(dossier)
    active = set(active_lines(dossier))
    bound = {}
    retired_row_cited = 0
    for fact in facts:
        if not isinstance(fact, dict) or not logic.is_valid(dossier["scope"], fact.get("atom")):
            raise ValueError("invalid atom")
        atom, line = logic.canonical(fact["atom"]), fact.get("line")
        if line not in known:
            raise ValueError("unknown line")
        retired_row_cited += line not in active
        if atom not in bound or (bound[atom] not in active and line in active):
            bound[atom] = line
    if len(bound) > MAX_FACTS:
        raise ValueError("too many facts")
    terms = [{"atom": list(atom), "line": line} for atom, line in bound.items()]
    return {
        "verdict": verdict,
        "terms": terms,
        "premises": [term for term in terms if term["line"] in active],
        "retired_row_cited": retired_row_cited,
    }


def read_draft(dossier, reply):
    if reply["status"] != "ok":
        return None, reply["status"]
    try:
        return parse_draft(dossier, reply["text"]), None
    except (ValueError, KeyError, TypeError):
        return None, INVALID


def read_judgment(reply):
    if reply["status"] != "ok":
        return None, reply["status"]
    try:
        judgment = parse_json(reply["text"])["judgment"]
    except (ValueError, KeyError, TypeError):
        return None, INVALID
    return (judgment, None) if judgment in JUDGMENTS else (None, INVALID)


def checker_verdict(scope, terms):
    atoms = [term["atom"] for term in terms]
    verdict = logic.check(scope, atoms)["verdict"]
    if verdict != smt.verdict(scope, atoms):
        raise RuntimeError("the two checkers disagree")
    return verdict


def cell(verdict, terms):
    return {"verdict": verdict, "facts": terms}


def failed(code):
    return {"failure": code}


def audit_order(dossier_id, count):
    stages = [(arm, index) for arm in AUDITS for index in range(count)]
    return sorted(stages, key=lambda s: sha256(f"{dossier_id}/{s[0]}-{s[1]}".encode()).hexdigest())


def audited(scope, premises, judgments):
    failures = [entry["failure"] for entry in judgments if entry["failure"]]
    if failures:
        return failed(failures[0])
    rejected = {tuple(entry["atom"]) for entry in judgments if entry["judgment"] != "entailed"}
    kept = [term for term in premises if logic.canonical(term["atom"]) not in rejected]
    return cell(checker_verdict(scope, kept), kept)


def evaluate(dossier, ask, follow_ups=True):
    """Return the arm results for one dossier, or raise Pending while replies are missing.

    `ask(stage, prompt)` returns a response record with `status` and `text`. Without `follow_ups`
    only the draft is read, and the three arms that need further replies are marked missing.
    """
    scope = dossier["scope"]
    first = ask("draft", prompts.draft(dossier))
    draft, failure = read_draft(dossier, first)
    if failure:
        return {
            "initial_verdict": None,
            "selected": [],
            "retired_row_cited": 0,
            "arms": {arm: failed(failure) for arm in ARMS},
            "judgments": {arm: [] for arm in AUDITS},
        }

    premises = draft["premises"]
    initial = checker_verdict(scope, premises)
    selected = screen.minimal_proof_union(scope, [term["atom"] for term in premises])
    if not follow_ups:
        arms = {arm: failed(MISSING) for arm in ARMS}
        arms.update(direct=cell(draft["verdict"], draft["terms"]), checker=cell(initial, premises))
        return {
            "initial_verdict": initial,
            "selected": [list(atom) for atom in selected],
            "retired_row_cited": draft["retired_row_cited"],
            "arms": arms,
            "judgments": {arm: [] for arm in AUDITS},
            "drafts_only": True,
        }
    cited = {logic.canonical(term["atom"]): term["line"] for term in premises}
    texts = line_texts(dossier)
    waiting = False

    judgments = {arm: [None] * len(selected) for arm in AUDITS}
    for arm, index in audit_order(dossier["id"], len(selected)):
        atom = selected[index]
        question = dossier["query"] if arm == "open" else None
        try:
            reply = ask(f"{arm}-{index}", prompts.audit(atom, texts[cited[atom]], question))
        except Pending:
            waiting = True
            continue
        judgment, failure = read_judgment(reply)
        judgments[arm][index] = {
            "atom": list(atom),
            "line": cited[atom],
            "judgment": judgment,
            "failure": failure,
        }

    repair = cell(initial, premises)
    previous, checker_result = first["text"], initial
    for index in range(len(selected)):
        try:
            reply = ask(f"repair-{index}", prompts.repair(dossier, previous, checker_result))
        except Pending:
            waiting = True
            break
        revision, failure = read_draft(dossier, reply)
        previous = reply["text"]
        if failure:
            repair, checker_result = failed(failure), "no valid answer"
        else:
            checker_result = checker_verdict(scope, revision["premises"])
            repair = cell(checker_result, revision["premises"])

    if waiting:
        raise Pending(dossier["id"])
    arms = {
        "direct": cell(draft["verdict"], draft["terms"]),
        "checker": cell(initial, premises),
        "repair": repair,
    }
    for arm in AUDITS:
        arms[arm] = audited(scope, premises, judgments[arm])
    return {
        "initial_verdict": initial,
        "selected": [list(atom) for atom in selected],
        "retired_row_cited": draft["retired_row_cited"],
        "arms": arms,
        "judgments": judgments,
    }


def run(dossier, responses, follow_ups=True):
    def ask(stage, prompt):
        return responses.ask(dossier["id"], stage, prompt)

    return evaluate(dossier, ask, follow_ups)
