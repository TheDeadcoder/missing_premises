# The Missing Premise

A solver can prove that a claim follows from a set of premises. It cannot tell whether the source records support those premises. This project measures that gap on short security dossiers and tests an audit that checks each load-bearing premise against the text it cites.

## Setup

Requires Python 3.10 or newer.

```shell
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Corpus

`data/public.jsonl` holds 70 dossiers, one per line. Every system, record and organization in them is fictional. A dossier has a scope, a question, and two or three dated records whose lines carry stable IDs.

The dossiers come from 20 base systems in five streams: physical/power, network, machine, personnel and supply chain. Each system appears in three variants that differ in a single line, so that the records support the claim, refute it, or leave it undetermined. Ten systems have a fourth variant in which two active lines conflict.

`data/reference/gold.jsonl` is the scoring key: the facts each line licenses, the active lines, and the reference verdict with its witnesses. It is used only for offline scoring.

Both files are generated, and the command below rewrites them identically:

```shell
python -m missing_premise build
```

## Tests

```shell
pytest
```
