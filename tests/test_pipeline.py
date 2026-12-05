import json
from pathlib import Path

import pytest

from missing_premise import cli, logic, pipeline, prompts
from missing_premise.dossier import active_lines, line_texts
from missing_premise.responses import Pending, Responses

ROOT = Path(__file__).resolve().parents[1]
VERDICT_WORDS = tuple(logic.VERDICTS.values())


@pytest.fixture(scope="module")
def loaded():
    return cli.load(ROOT / "data")


def case(loaded, system, variant):
    public, reference = loaded
    answer = next(a for a in reference if (a["system"], a["variant"]) == (system, variant))
    terms = [
        {"atom": fact, "line": line_id}
        for line_id in answer["active"]
        for fact in answer["source_facts"][line_id]
    ]
    return public[answer["id"]], answer, terms


def draft_text(terms, verdict):
    return json.dumps({"facts": terms, "verdict": verdict})


def judgment(value):
    return json.dumps({"judgment": value})


def payload(prompt):
    return json.loads(prompt.split("\n\n", 1)[1])


class Script:
    """Answers pipeline requests from a function; None means not collected yet."""

    def __init__(self, answer):
        self.answer = answer
        self.calls = {}

    def __call__(self, stage, prompt):
        reply = self.answer(stage, prompt)
        if reply is None:
            raise Pending(stage)
        self.calls[stage] = prompt
        return reply if isinstance(reply, dict) else {"status": "ok", "text": reply}


def injected_draft(loaded):
    dossier, answer, terms = case(loaded, "Tern", "undetermined")
    lure_line = next(
        line_id
        for line_id, facts in answer["source_facts"].items()
        if not facts and "resellers" in line_texts(dossier)[line_id]
    )
    injected = {"atom": answer["key_relation"], "line": lure_line}
    return dossier, terms, injected


def run_injected(loaded, overrides=None):
    dossier, terms, injected = injected_draft(loaded)
    text = draft_text(terms + [injected], "supported")
    overrides = overrides or {}

    def answer(stage, prompt):
        if stage in overrides:
            return overrides[stage]
        if stage == "draft" or stage.startswith("repair"):
            return text
        rejected = logic.canonical(payload(prompt)["premise"]) == logic.canonical(injected["atom"])
        return judgment("insufficient" if rejected else "entailed")

    script = Script(answer)
    return dossier, script, pipeline.evaluate(dossier, script)


def verdicts(result):
    return {arm: outcome.get("verdict") for arm, outcome in result["arms"].items()}


def test_audits_withdraw_the_injected_premise(loaded):
    _, script, result = run_injected(loaded)
    assert result["initial_verdict"] == "supported"
    assert len(result["selected"]) == 4
    assert verdicts(result) == {
        "direct": "supported",
        "checker": "supported",
        "repair": "supported",
        "open": "undetermined",
        "blind": "undetermined",
    }
    assert len(script.calls) == 1 + 3 * len(result["selected"])
    for arm in pipeline.AUDITS:
        assert [entry["judgment"] for entry in result["judgments"][arm]].count("insufficient") == 1


def test_audit_prompts_show_one_premise_and_its_span_only(loaded):
    dossier, script, result = run_injected(loaded)
    texts = line_texts(dossier)
    for arm in pipeline.AUDITS:
        for index, entry in enumerate(result["judgments"][arm]):
            prompt = script.calls[f"{arm}-{index}"]
            shown = payload(prompt)
            assert shown["premise"] == entry["atom"]
            assert shown["cited_span"] == texts[entry["line"]]
            assert dossier["id"] not in prompt
            assert not any(word in prompt for word in VERDICT_WORDS)
            others = [text for line_id, text in texts.items() if line_id != entry["line"]]
            assert not any(text in prompt for text in others)
            other_atoms = [json.dumps(atom) for atom in result["selected"] if atom != entry["atom"]]
            assert not any(atom in prompt for atom in other_atoms)


def test_open_and_blind_prompts_differ_only_in_the_question(loaded):
    dossier, script, result = run_injected(loaded)
    for index in range(len(result["selected"])):
        open_prompt, blind_prompt = script.calls[f"open-{index}"], script.calls[f"blind-{index}"]
        assert dossier["query"] not in blind_prompt
        assert set(payload(blind_prompt)) == {"premise", "cited_span"}
        assert payload(open_prompt) == {**payload(blind_prompt), "question": dossier["query"]}
        assert open_prompt.split("\n\n", 1)[0] == blind_prompt.split("\n\n", 1)[0] == prompts.AUDIT


def test_undetermined_draft_needs_no_follow_up(loaded):
    dossier, _, terms = case(loaded, "Tern", "undetermined")
    script = Script(
        lambda stage, _: draft_text(terms, "undetermined") if stage == "draft" else 1 / 0
    )
    result = pipeline.evaluate(dossier, script)
    assert result["selected"] == [] and list(script.calls) == ["draft"]
    checker = result["arms"]["checker"]
    assert checker["verdict"] == "undetermined"
    assert all(result["arms"][arm] == checker for arm in ("repair", "open", "blind"))


def test_retired_row_is_dropped_from_the_premises_and_counted(loaded):
    dossier, _, terms = case(loaded, "Tern", "undetermined")
    retired_line = (set(line_texts(dossier)) - set(active_lines(dossier))).pop()
    stale = {"atom": ["EQ", "maker", "H", "J"], "line": retired_line}
    script = Script(lambda stage, _: draft_text(terms + [stale], "refuted"))
    result = pipeline.evaluate(dossier, script)
    assert result["retired_row_cited"] == 1
    assert result["arms"]["direct"] == {"verdict": "refuted", "facts": terms + [stale]}
    assert result["arms"]["checker"] == {"verdict": "undetermined", "facts": terms}
    assert result["selected"] == []


def test_atom_cited_twice_keeps_its_first_active_line(loaded):
    dossier, answer, terms = case(loaded, "Tern", "refuted")
    retired_line = (set(line_texts(dossier)) - set(active_lines(dossier))).pop()
    decisive = next(term for term in terms if term["atom"] == ["EQ", "maker", "H", "J"])
    repeated = [{**decisive, "line": retired_line}] + terms
    parsed = pipeline.parse_draft(dossier, draft_text(repeated, "refuted"))
    assert parsed["retired_row_cited"] == 1
    assert {"atom": ["EQ", "maker", "H", "J"], "line": decisive["line"]} in parsed["premises"]
    assert len(parsed["terms"]) == len(terms)


def test_code_fenced_draft_is_accepted(loaded):
    dossier, _, terms = case(loaded, "Tern", "undetermined")
    fenced = "```json\n" + draft_text(terms, "undetermined") + "\n```"
    assert pipeline.parse_draft(dossier, fenced)["premises"] == terms


def test_last_json_object_in_a_reply_is_read(loaded):
    dossier, _, terms = case(loaded, "Tern", "undetermined")
    reply = "Checking each row first.\n\n```json\n" + draft_text(terms, "undetermined") + "\n```\n"
    assert pipeline.parse_draft(dossier, reply)["premises"] == terms
    revised = (
        'I first thought {"judgment": "insufficient"}, but the answer is {"judgment": "entailed"}.'
    )
    assert pipeline.parse_json(revised) == {"judgment": "entailed"}
    with pytest.raises(ValueError):
        pipeline.parse_json('{"judgment": "entai')


@pytest.mark.parametrize(
    "broken",
    [
        "not json",
        '["a", "list"]',
        '{"facts": [], "verdict": "maybe"}',
        '{"facts": "none", "verdict": "undetermined"}',
        '{"facts": [{"atom": ["EQ", "maker", "H", "U"], "line": "R9.9"}], "verdict": "refuted"}',
        '{"facts": [{"atom": ["EQ", "owner", "A", "B"], "line": "R1.2"}], "verdict": "refuted"}',
        '{"facts": [{"atom": ["NE", "maker", "U", "V"], "line": "R1.2"}], "verdict": "refuted"}',
        '{"facts": [{"atom": ["EQ", "maker", "H"], "line": "R1.2"}], "verdict": "refuted"}',
        '{"facts": [["EQ", "maker", "H", "U"]], "verdict": "refuted"}',
    ],
)
def test_malformed_draft_fails_every_arm(loaded, broken):
    dossier, _, _ = case(loaded, "Tern", "undetermined")
    script = Script(lambda stage, _: broken if stage == "draft" else 1 / 0)
    result = pipeline.evaluate(dossier, script)
    assert result["arms"] == {arm: {"failure": "invalid_schema"} for arm in pipeline.ARMS}


def test_more_than_six_facts_is_malformed(loaded):
    dossier, _, _ = case(loaded, "Tern", "undetermined")
    atoms = [["EQ", "maker", node, group] for node in "HJ" for group in "UVW"]
    atoms.append(["NE", "family", "A", "B"])
    terms = [{"atom": atom, "line": "R1.2"} for atom in atoms]
    with pytest.raises(ValueError):
        pipeline.parse_draft(dossier, draft_text(terms, "undetermined"))
    assert pipeline.parse_draft(dossier, draft_text(terms[:6], "undetermined"))


def test_declined_draft_fails_every_arm_with_its_status(loaded):
    dossier, _, _ = case(loaded, "Tern", "undetermined")
    result = pipeline.evaluate(dossier, Script(lambda *_: {"status": "refusal", "text": ""}))
    assert result["arms"] == {arm: {"failure": "refusal"} for arm in pipeline.ARMS}


def test_one_failed_audit_reply_fails_only_that_arm(loaded):
    cut_short = {"status": "truncation", "text": '{"judg'}
    _, _, result = run_injected(loaded, {"blind-0": cut_short, "open-1": "no json here"})
    assert result["arms"]["blind"] == {"failure": "truncation"}
    assert result["arms"]["open"] == {"failure": "invalid_schema"}
    assert result["arms"]["checker"]["verdict"] == "supported"


def test_repair_takes_the_last_revision(loaded):
    dossier, terms, _ = injected_draft(loaded)
    corrected = draft_text(terms, "undetermined")
    dossier, script, result = run_injected(
        loaded, {"repair-0": "oops", "repair-1": corrected, "repair-2": corrected}
    )
    assert result["arms"]["repair"]["verdict"] == "supported"
    assert "Checker result on the submitted facts: supported" in script.calls["repair-0"]
    assert "Previous answer: oops" in script.calls["repair-1"]
    assert "Checker result on the submitted facts: no valid answer" in script.calls["repair-1"]
    assert "Checker result on the submitted facts: undetermined" in script.calls["repair-2"]
    assert dossier["query"] in script.calls["repair-0"]

    _, _, result = run_injected(loaded, {"repair-3": corrected})
    assert result["arms"]["repair"] == {"verdict": "undetermined", "facts": terms}

    _, _, result = run_injected(loaded, {"repair-3": "oops"})
    assert result["arms"]["repair"] == {"failure": "invalid_schema"}


def test_audit_order_is_fixed_and_mixes_the_two_arms(loaded):
    public, _ = loaded
    expected = sorted((arm, index) for arm in pipeline.AUDITS for index in range(3))
    mixed = 0
    for dossier_id in public:
        order = pipeline.audit_order(dossier_id, 3)
        assert order == pipeline.audit_order(dossier_id, 3)
        assert sorted(order) == expected
        mixed += [arm for arm, _ in order] not in (
            ["open"] * 3 + ["blind"] * 3,
            ["blind"] * 3 + ["open"] * 3,
        )
    assert mixed > len(public) // 2


def test_collecting_in_stages_reaches_the_same_result(loaded, tmp_path):
    dossier, script, expected = run_injected(loaded)
    responses = Responses(tmp_path / "run.jsonl")

    with pytest.raises(Pending):
        pipeline.run(dossier, responses)
    assert [stage for _, stage in responses.pending] == ["draft"]

    rounds = 0
    while responses.pending:
        for request in list(responses.pending.values()):
            responses.add(request, "ok", script.answer(request["stage"], request["prompt"]))
        rounds += 1
        try:
            result = pipeline.run(dossier, responses)
        except Pending:
            stages = [stage for _, stage in responses.pending]
            assert sum(stage.startswith("repair") for stage in stages) <= 1
    assert result == expected
    assert rounds == 1 + len(expected["selected"])
    assert pipeline.run(dossier, Responses(tmp_path / "run.jsonl")) == expected


def test_response_is_tied_to_the_prompt_it_answered(tmp_path):
    responses = Responses(tmp_path / "run.jsonl")
    request = {"dossier": "abc", "stage": "draft", "prompt": "first wording"}
    responses.add(request, "ok", "{}", model="scripted")
    assert responses.ask("abc", "draft", "first wording")["model"] == "scripted"
    with pytest.raises(ValueError):
        responses.ask("abc", "draft", "second wording")
    with pytest.raises(ValueError):
        responses.add(request, "lost", "")


def test_pipeline_runs_without_the_reference_file(loaded, monkeypatch):
    def refuse(path, *args, **kwargs):
        raise AssertionError(f"the pipeline opened {path}")

    monkeypatch.setattr(Path, "read_text", refuse)
    monkeypatch.setattr(Path, "open", refuse)
    _, _, result = run_injected(loaded)
    assert result["arms"]["blind"]["verdict"] == "undetermined"
