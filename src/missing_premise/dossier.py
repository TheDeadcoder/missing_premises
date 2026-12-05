"""Dossier storage and the documentary activation rule."""

import json
from pathlib import Path


def read_jsonl(path):
    text = Path(path).read_text(encoding="utf8")
    return [json.loads(line) for line in text.splitlines() if line]


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf8")


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


def line_texts(dossier):
    return {line["id"]: line["text"] for record in dossier["records"] for line in record["lines"]}


def active_lines(dossier):
    eligible = [
        line
        for record in dossier["records"]
        if record["effective"] <= dossier["as_of"]
        for line in record["lines"]
    ]
    retired = {target for line in eligible for target in line.get("supersedes", [])}
    return [line["id"] for line in eligible if line["id"] not in retired]
