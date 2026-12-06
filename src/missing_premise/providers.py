"""Model adapters. Each answers one prompt and reports a status with the provider's details."""

import json
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path


def load_settings(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def stage_kind(stage):
    name = stage.split("-")[0]
    return "audit" if name in ("open", "blind") else name


def output_cap(settings, stage):
    return settings["max_output_tokens"][stage_kind(stage)]


def request_seed(seed, dossier_id, stage):
    round_name = stage if stage == "draft" else "followup-" + stage.split("-")[1]
    return int(sha256(f"{seed}/{dossier_id}/{round_name}".encode()).hexdigest()[:8], 16)


class Claude:
    def __init__(self, settings, client=None):
        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        self.settings, self.client = settings, client

    def complete(self, prompt, max_output_tokens, seed=None):
        message = self.client.messages.create(
            model=self.settings["model"],
            max_tokens=max_output_tokens,
            thinking={"type": self.settings["thinking"]},
            output_config={"effort": self.settings["effort"]},
            messages=[{"role": "user", "content": prompt}],
        )
        thinking = message.usage.output_tokens_details
        details = {
            "requested_model": self.settings["model"],
            "model": message.model,
            "request_id": message._request_id,
            "finish": message.stop_reason,
            "usage": {
                "input_tokens": message.usage.input_tokens,
                "output_tokens": message.usage.output_tokens,
                "thinking_tokens": thinking.thinking_tokens if thinking else None,
            },
        }
        if message.stop_reason == "refusal":
            category = message.stop_details.category if message.stop_details else None
            return {"status": "refusal", "text": "", "refusal_category": category, **details}
        statuses = {"end_turn": "ok", "max_tokens": "truncation"}
        if message.stop_reason not in statuses:
            raise RuntimeError(f"unexpected stop reason: {message.stop_reason}")
        text = "".join(block.text for block in message.content if block.type == "text")
        return {"status": statuses[message.stop_reason], "text": text, **details}


GEMINI_STATUSES = {
    "STOP": "ok",
    "MAX_TOKENS": "truncation",
    "SAFETY": "refusal",
    "BLOCKLIST": "refusal",
    "PROHIBITED_CONTENT": "refusal",
    "SPII": "refusal",
    "RECITATION": "refusal",
    "MODEL_ARMOR": "refusal",
}
GEMINI_HTTP = {"timeout": 120_000, "retry_options": {"attempts": 4}}


class Gemini:
    def __init__(self, settings, client=None):
        if client is None:
            from google import genai

            client = genai.Client(http_options=GEMINI_HTTP)
        self.settings, self.client = settings, client

    def complete(self, prompt, max_output_tokens, seed=None):
        response = self.client.models.generate_content(
            model=self.settings["model"],
            contents=prompt,
            config={
                "max_output_tokens": max_output_tokens,
                "thinking_config": {"thinking_level": self.settings["thinking_level"]},
            },
        )
        usage = response.usage_metadata
        details = {
            "requested_model": self.settings["model"],
            "model": response.model_version,
            "request_id": response.response_id,
            "usage": {
                "input_tokens": usage.prompt_token_count if usage else None,
                "output_tokens": usage.candidates_token_count if usage else None,
                "thinking_tokens": usage.thoughts_token_count if usage else None,
            },
        }
        if not response.candidates:
            blocked = response.prompt_feedback.block_reason if response.prompt_feedback else None
            if blocked is None:
                raise RuntimeError("the response has no candidate and no block reason")
            reason = getattr(blocked, "name", str(blocked))
            return {"status": "refusal", "text": "", "finish": reason, **details}
        finish = response.candidates[0].finish_reason
        finish = getattr(finish, "name", str(finish))
        if finish not in GEMINI_STATUSES:
            raise RuntimeError(f"unexpected finish reason: {finish}")
        text = response.text or "" if GEMINI_STATUSES[finish] != "refusal" else ""
        return {"status": GEMINI_STATUSES[finish], "text": text, "finish": finish, **details}


def split_output(output, stop_ids, end_of_thinking, thinking):
    """Return the status, the answer tokens and the number of thinking tokens."""
    finished = bool(output) and output[-1] in stop_ids
    if not thinking:
        return ("ok" if finished else "truncation"), output, 0
    if end_of_thinking not in output:
        return "truncation", [], len(output)
    cut = output.index(end_of_thinking) + 1
    return ("ok" if finished else "truncation"), output[cut:], cut


def pick_device(torch, requested="auto"):
    if requested != "auto":
        return requested
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


class Qwen:
    def __init__(self, settings):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        name, revision = settings["model"], settings["revision"]
        self.torch, self.settings = torch, settings
        self.device = pick_device(torch, settings.get("device", "auto"))
        self.tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
        model = AutoModelForCausalLM.from_pretrained(
            name, revision=revision, dtype=getattr(torch, settings["dtype"])
        )
        self.model = model.to(self.device).eval()
        stop = self.model.generation_config.eos_token_id
        self.stop_ids = set(stop if isinstance(stop, list) else [stop])
        self.end_of_thinking = self.tokenizer.convert_tokens_to_ids("</think>")
        self.software = {"torch": version("torch"), "transformers": version("transformers")}

    def complete(self, prompt, max_output_tokens, seed):
        chat = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=self.settings["thinking"],
        )
        inputs = self.tokenizer(chat, return_tensors="pt", add_special_tokens=False)
        inputs = inputs.to(self.device)
        self.torch.manual_seed(seed)
        with self.torch.inference_mode():
            generated = self.model.generate(
                **inputs,
                max_new_tokens=max_output_tokens,
                do_sample=True,
                **self.settings["sampler"],
            )
        prompt_length = inputs.input_ids.shape[1]
        output = generated[0, prompt_length:].tolist()
        status, answer, thinking_tokens = split_output(
            output, self.stop_ids, self.end_of_thinking, self.settings["thinking"]
        )
        return {
            "status": status,
            "text": self.tokenizer.decode(answer, skip_special_tokens=True).strip(),
            "requested_model": self.settings["model"],
            "model": f"{self.settings['model']}@{self.settings['revision']}",
            "seed": seed,
            "finish": "stop" if output and output[-1] in self.stop_ids else "length",
            "usage": {
                "input_tokens": prompt_length,
                "output_tokens": len(output),
                "thinking_tokens": thinking_tokens,
            },
            "software": self.software,
        }


ADAPTION_STATUSES = {"stop": "ok", "length": "truncation", "content_filter": "refusal"}


class Adaption:
    def __init__(self, settings, client=None):
        if client is None:
            import adaption

            client = adaption.Adaption(timeout=300, max_retries=4)
        self.settings, self.client = settings, client

    def complete(self, prompt, max_output_tokens, seed=None):
        completion = self.client.chat.completions.create(
            model=self.settings["model"],
            messages=[{"role": "user", "content": prompt}],
            reasoning_effort=self.settings["reasoning_effort"],
            max_completion_tokens=max_output_tokens,
            seed=seed,
            **self.settings["sampler"],
        )
        choice, usage = completion.choices[0], completion.usage
        if choice.finish_reason not in ADAPTION_STATUSES:
            raise RuntimeError(f"unexpected finish reason: {choice.finish_reason}")
        status = ADAPTION_STATUSES[choice.finish_reason]
        thinking = usage.completion_tokens_details if usage else None
        return {
            "status": status,
            "text": (choice.message.content or "").strip() if status != "refusal" else "",
            "requested_model": self.settings["model"],
            "model": completion.model,
            "request_id": completion.id,
            "seed": seed,
            "finish": choice.finish_reason,
            "usage": {
                "input_tokens": usage.prompt_tokens if usage else None,
                "output_tokens": usage.completion_tokens if usage else None,
                "thinking_tokens": thinking.reasoning_tokens if thinking else None,
            },
        }


PROVIDERS = {"anthropic": Claude, "google": Gemini, "qwen": Qwen, "adaption": Adaption}


def build(settings):
    return PROVIDERS[settings["provider"]](settings)
