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


class Gemini:
    def __init__(self, settings, client=None):
        if client is None:
            from google import genai

            client = genai.Client()
        self.settings, self.client = settings, client

    def complete(self, prompt, max_output_tokens, seed=None):
        interaction = self.client.interactions.create(
            model=self.settings["model"],
            input=prompt,
            generation_config={
                "max_output_tokens": max_output_tokens,
                "thinking_level": self.settings["thinking_level"],
            },
        )
        statuses = {"completed": "ok", "incomplete": "truncation"}
        if interaction.status not in statuses:
            raise RuntimeError(f"interaction ended as {interaction.status}: {interaction.errors}")
        usage = interaction.usage
        return {
            "status": statuses[interaction.status],
            "text": interaction.output_text or "",
            "requested_model": self.settings["model"],
            "model": interaction.model,
            "request_id": interaction.id,
            "finish": interaction.status,
            "usage": {
                "input_tokens": usage.total_input_tokens if usage else None,
                "output_tokens": usage.total_output_tokens if usage else None,
                "thinking_tokens": usage.total_thought_tokens if usage else None,
            },
        }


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
            name, revision=revision, torch_dtype=getattr(torch, settings["dtype"])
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


PROVIDERS = {"anthropic": Claude, "google": Gemini, "qwen": Qwen}


def build(settings):
    return PROVIDERS[settings["provider"]](settings)
