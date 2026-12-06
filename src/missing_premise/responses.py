"""Model responses for one run, kept as one JSON line per request."""

import json
from hashlib import sha256
from pathlib import Path

from missing_premise.dossier import read_jsonl

STATUSES = ("ok", "refusal", "truncation")


class Pending(Exception):
    """A response the pipeline needs has not been collected yet."""


def digest(prompt):
    return sha256(prompt.encode()).hexdigest()


class Responses:
    def __init__(self, path):
        self.path = Path(path)
        self.records = {}
        self.pending = {}
        if self.path.exists():
            for record in read_jsonl(self.path):
                self.records[record["dossier"], record["stage"]] = record

    def ask(self, dossier_id, stage, prompt):
        key = (dossier_id, stage)
        record = self.records.get(key)
        if record is None:
            self.pending[key] = {"dossier": dossier_id, "stage": stage, "prompt": prompt}
            raise Pending(f"{dossier_id}/{stage}")
        if record["prompt_sha256"] != digest(prompt):
            raise ValueError(f"{dossier_id}/{stage}: the prompt changed after this response")
        return record

    def add(self, request, status, text, **details):
        if status not in STATUSES:
            raise ValueError(f"unknown status: {status}")
        record = {
            "dossier": request["dossier"],
            "stage": request["stage"],
            "prompt_sha256": digest(request["prompt"]),
            "status": status,
            "text": text,
            **details,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        key = (record["dossier"], record["stage"])
        self.records[key] = record
        self.pending.pop(key, None)
        return record


class Crossed:
    """One run's drafts and repairs, with the audit replies of another model's run."""

    def __init__(self, drafts, audits):
        self.drafts, self.audits = drafts, audits
        self.pending = audits.pending

    def ask(self, dossier_id, stage, prompt):
        source = self.audits if stage.split("-")[0] in ("open", "blind") else self.drafts
        return source.ask(dossier_id, stage, prompt)

    def add(self, request, status, text, **details):
        return self.audits.add(request, status, text, **details)
