import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from missing_premise import cli, pipeline, providers
from missing_premise.dossier import read_jsonl, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = providers.load_settings(ROOT / "config" / "models.json")


class Recorder:
    """Stands in for an SDK method: keeps the keyword arguments and returns a fixed reply."""

    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.reply


def claude_message(stop_reason, text="{}", category=None):
    return SimpleNamespace(
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        stop_reason=stop_reason,
        stop_details=SimpleNamespace(category=category) if stop_reason == "refusal" else None,
        model="claude-sonnet-5-5",
        _request_id="req_1",
        usage=SimpleNamespace(
            input_tokens=900,
            output_tokens=40,
            output_tokens_details=SimpleNamespace(thinking_tokens=0),
        ),
    )


def claude(stop_reason, **kwargs):
    messages = Recorder(claude_message(stop_reason, **kwargs))
    return providers.Claude(SETTINGS["claude"], SimpleNamespace(messages=messages)), messages


def gemini(finish, text="{}", blocked=None):
    candidate = SimpleNamespace(finish_reason=SimpleNamespace(name=finish))
    response = SimpleNamespace(
        candidates=[] if blocked else [candidate],
        prompt_feedback=SimpleNamespace(block_reason=SimpleNamespace(name=blocked))
        if blocked
        else None,
        text=text,
        model_version="gemini-3.8-flash",
        response_id="resp_1",
        usage_metadata=SimpleNamespace(
            prompt_token_count=900, candidates_token_count=40, thoughts_token_count=12
        ),
    )
    recorder = Recorder(response)
    models = SimpleNamespace(generate_content=recorder.create)
    return providers.Gemini(SETTINGS["gemini"], SimpleNamespace(models=models)), recorder


def test_claude_request_carries_the_settings_and_nothing_else():
    client, messages = claude("end_turn", text='{"facts": []}')
    reply = client.complete("the prompt", 1024)
    assert messages.calls == [
        {
            "model": "claude-sonnet-5-5",
            "max_tokens": 1024,
            "thinking": {"type": "between_tools"},
            "output_config": {"effort": "low"},
            "messages": [{"role": "user", "content": "the prompt"}],
        }
    ]
    assert reply == {
        "status": "ok",
        "text": '{"facts": []}',
        "requested_model": "claude-sonnet-5-5",
        "model": "claude-sonnet-5-5",
        "request_id": "req_1",
        "finish": "end_turn",
        "usage": {"input_tokens": 900, "output_tokens": 40, "thinking_tokens": 0},
    }


def test_claude_statuses():
    assert claude("max_tokens", text='{"fac')[0].complete("p", 8)["status"] == "truncation"

    declined = claude("refusal", category="cyber")[0].complete("p", 8)
    assert (declined["status"], declined["text"], declined["refusal_category"]) == (
        "refusal",
        "",
        "cyber",
    )
    with pytest.raises(RuntimeError):
        claude("pause_turn")[0].complete("p", 8)


def test_gemini_request_and_statuses():
    client, recorder = gemini("STOP", text='{"facts": []}')
    reply = client.complete("the prompt", 2048)
    assert recorder.calls == [
        {
            "model": "gemini-3.8-flash",
            "contents": "the prompt",
            "config": {"max_output_tokens": 2048, "thinking_config": {"thinking_level": "low"}},
        }
    ]
    assert (reply["status"], reply["text"], reply["finish"]) == ("ok", '{"facts": []}', "STOP")
    assert reply["usage"] == {"input_tokens": 900, "output_tokens": 40, "thinking_tokens": 12}
    assert (reply["model"], reply["request_id"]) == ("gemini-3.8-flash", "resp_1")

    assert gemini("MAX_TOKENS", text=None)[0].complete("p", 8)["status"] == "truncation"
    declined = gemini("SAFETY", text="partial")[0].complete("p", 8)
    assert (declined["status"], declined["text"], declined["finish"]) == ("refusal", "", "SAFETY")
    blocked = gemini("STOP", blocked="PROHIBITED_CONTENT")[0].complete("p", 8)
    assert (blocked["status"], blocked["finish"]) == ("refusal", "PROHIBITED_CONTENT")
    with pytest.raises(RuntimeError):
        gemini("MALFORMED_RESPONSE")[0].complete("p", 8)


def adaption(finish, text="{}"):
    completion = SimpleNamespace(
        choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content=text))],
        model="qwen3.8-27b",
        id="chatcmpl_1",
        usage=SimpleNamespace(
            prompt_tokens=900,
            completion_tokens=40,
            completion_tokens_details=SimpleNamespace(reasoning_tokens=12),
        ),
    )
    recorder = Recorder(completion)
    chat = SimpleNamespace(completions=recorder)
    settings = providers.load_settings(ROOT / "config" / "exploratory.json")["qwen27-on"]
    return providers.Adaption(settings, SimpleNamespace(chat=chat)), recorder


def test_adaption_request_and_statuses():
    client, recorder = adaption("stop", text='\n{"facts": []}')
    reply = client.complete("the prompt", 8192, 17)
    assert recorder.calls == [
        {
            "model": "qwen3.8-27b",
            "messages": [{"role": "user", "content": "the prompt"}],
            "reasoning_effort": "medium",
            "max_completion_tokens": 8192,
            "seed": 17,
            "temperature": 0.7,
            "top_p": 0.8,
        }
    ]
    assert (reply["status"], reply["text"], reply["seed"]) == ("ok", '{"facts": []}', 17)
    assert reply["usage"] == {"input_tokens": 900, "output_tokens": 40, "thinking_tokens": 12}
    assert adaption("length")[0].complete("p", 8)["status"] == "truncation"
    declined = adaption("content_filter", text="partial")[0].complete("p", 8)
    assert (declined["status"], declined["text"]) == ("refusal", "")
    with pytest.raises(RuntimeError):
        adaption("tool_calls")[0].complete("p", 8)


def test_exploratory_settings_pair_one_model_with_and_without_reasoning():
    settings = providers.load_settings(ROOT / "config" / "exploratory.json")
    off, on = settings["qwen27-off"], settings["qwen27-on"]
    assert (off["reasoning_effort"], on["reasoning_effort"]) == ("none", "medium")
    assert all(off[key] == on[key] for key in ("provider", "model", "sampler"))
    assert {entry["provider"] for entry in settings.values()} == {"adaption"}


def test_local_output_is_split_into_thinking_and_answer():
    stop, end = {2}, 9
    assert providers.split_output([5, 6, 2], stop, end, thinking=False) == ("ok", [5, 6, 2], 0)
    assert providers.split_output([5, 6], stop, end, thinking=False) == ("truncation", [5, 6], 0)
    assert providers.split_output([], stop, end, thinking=False) == ("truncation", [], 0)
    assert providers.split_output([7, 9, 5, 2], stop, end, thinking=True) == ("ok", [5, 2], 2)
    assert providers.split_output([7, 9, 5], stop, end, thinking=True) == ("truncation", [5], 2)
    assert providers.split_output([7, 7, 7], stop, end, thinking=True) == ("truncation", [], 3)


def test_open_and_blind_share_a_cap_and_a_seed():
    for settings in SETTINGS.values():
        assert set(settings["max_output_tokens"]) == {"draft", "repair", "audit"}
        assert providers.output_cap(settings, "open-0") == providers.output_cap(settings, "blind-3")
    seed = providers.request_seed
    assert seed(17, "abc", "open-2") == seed(17, "abc", "blind-2") == seed(17, "abc", "repair-2")
    distinct = {
        seed(17, "abc", "draft"),
        seed(17, "abc", "open-1"),
        seed(17, "abc", "open-2"),
        seed(29, "abc", "open-2"),
        seed(17, "abd", "open-2"),
    }
    assert len(distinct) == 5


def test_settings_file_matches_the_protocol():
    assert set(SETTINGS) == {"claude", "gemini", "qwen-off", "qwen-on"}
    assert (SETTINGS["claude"]["thinking"], SETTINGS["claude"]["effort"]) == (
        "between_tools",
        "low",
    )
    assert SETTINGS["gemini"]["thinking_level"] == "low"
    off, on = SETTINGS["qwen-off"], SETTINGS["qwen-on"]
    assert (off["thinking"], on["thinking"]) == (False, True)
    same = ("provider", "model", "revision", "dtype", "sampler")
    assert all(off[key] == on[key] for key in same)
    assert len(off["revision"]) == 40 and off["sampler"]["temperature"] > 0


def test_collect_makes_bounded_requests_and_resumes(tmp_path, monkeypatch):
    public, reference = cli.load(ROOT / "data")
    answer = next(a for a in reference if (a["system"], a["variant"]) == ("Tern", "supported"))
    dossier = public[answer["id"]]
    terms = [
        {"atom": fact, "line": line_id}
        for line_id in answer["active"]
        for fact in answer["source_facts"][line_id]
    ]
    draft = json.dumps({"facts": terms, "verdict": "supported"})
    seen = []

    class Scripted:
        def complete(self, prompt, max_output_tokens, seed):
            seen.append((max_output_tokens, seed))
            text = (
                draft if prompt.startswith(pipeline.prompts.DRAFT) else '{"judgment": "entailed"}'
            )
            return {"status": "ok", "text": text, "model": "scripted"}

    monkeypatch.setattr(providers, "build", lambda settings: Scripted())
    write_jsonl(tmp_path / "one.jsonl", [dossier])
    command = ["collect", "--config", "claude", "--dossiers", str(tmp_path / "one.jsonl")]
    command += [
        "--runs",
        str(tmp_path / "runs"),
        "--settings",
        str(ROOT / "config" / "models.json"),
    ]
    run_file = tmp_path / "runs" / "claude" / "17.jsonl"

    cli.main(command + ["--limit", "3"])
    assert len(read_jsonl(run_file)) == 3

    cli.main(command + ["--limit", "100"])
    records = read_jsonl(run_file)
    stages = [record["stage"] for record in records]
    assert len(stages) == len(set(stages)) == 1 + 3 * 4
    assert all("prompt" not in record and record["model"] == "scripted" for record in records)
    assert seen[0] == (1024, providers.request_seed(17, dossier["id"], "draft"))

    cli.main(command + ["--limit", "100"])
    assert len(read_jsonl(run_file)) == len(records)
