# The Missing Premise

A solver can prove that a claim follows from a set of premises. It cannot tell whether the source records support those premises. This project measures that gap on short security dossiers and tests an audit that checks each load-bearing premise against the text it cites.

## Setup

Requires Python 3.10 or newer.

```shell
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Tests

```shell
pytest
```
