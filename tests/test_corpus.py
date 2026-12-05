from collections import Counter, defaultdict
from pathlib import Path

import pytest

from missing_premise import cli, logic, smt
from missing_premise.dossier import active_lines, read_jsonl

DATA = Path(__file__).resolve().parents[1] / "data"
CONFLICT = "inconsistent_evidence"


@pytest.fixture(scope="module")
def corpus():
    public = {dossier["id"]: dossier for dossier in read_jsonl(DATA / "public.jsonl")}
    reference = read_jsonl(DATA / "reference" / "gold.jsonl")
    return public, reference


def line_texts(dossier):
    return {line["id"]: line["text"] for record in dossier["records"] for line in record["lines"]}


def test_build_reproduces_the_committed_files(tmp_path):
    cli.main(["build", "--data", str(tmp_path)])
    for name in ("public.jsonl", "reference/gold.jsonl"):
        assert (tmp_path / name).read_bytes() == (DATA / name).read_bytes()


def test_corpus_shape(corpus):
    public, reference = corpus
    assert len(public) == len(reference) == 70
    assert Counter(answer["variant"] for answer in reference) == {
        "supported": 20,
        "refuted": 20,
        "undetermined": 20,
        CONFLICT: 10,
    }
    assert len({answer["system"] for answer in reference}) == 20
    assert set(Counter(answer["stream"] for answer in reference).values()) == {14}
    assert Counter(answer["depth"] for answer in reference) == {1: 35, 2: 35}
    conflicts = Counter(
        (answer["stream"], answer["depth"]) for answer in reference if answer["variant"] == CONFLICT
    )
    assert len(conflicts) == 10 and set(conflicts.values()) == {1}


def test_public_dossiers_carry_no_reference_fields(corpus):
    public, reference = corpus
    for answer in reference:
        dossier = public[answer["id"]]
        assert set(dossier) == {"id", "as_of", "scope", "query", "records"}
        assert len(dossier["records"]) in (2, 3)
        assert 200 <= answer["words"] <= 400


def test_reference_verdicts_hold_under_both_checkers(corpus):
    public, reference = corpus
    for answer in reference:
        scope = public[answer["id"]]["scope"]
        result = logic.check(scope, answer["facts"])
        assert result == answer["oracle"]
        assert result["verdict"] == smt.verdict(scope, answer["facts"]) == answer["variant"]
        core = logic.conflict_core(scope, answer["facts"])
        assert [list(fact) for fact in core] == answer["core"]


def test_reference_facts_come_from_active_lines(corpus):
    public, reference = corpus
    for answer in reference:
        dossier = public[answer["id"]]
        retired = {
            target
            for record in dossier["records"]
            for line in record["lines"]
            for target in line.get("supersedes", [])
        }
        assert answer["active"] == active_lines(dossier)
        assert retired.isdisjoint(answer["active"])
        assert set(answer["source_facts"]) == set(line_texts(dossier))
        assert answer["facts"] == [
            fact for line_id in answer["active"] for fact in answer["source_facts"][line_id]
        ]


def test_variants_of_a_system_differ_in_one_line(corpus):
    public, reference = corpus
    systems = defaultdict(dict)
    for answer in reference:
        systems[answer["system"]][answer["variant"]] = public[answer["id"]]
    for variants in systems.values():
        base = variants["supported"]
        for name in ("refuted", "undetermined", CONFLICT):
            if name not in variants:
                continue
            other = variants[name]
            assert (other["scope"], other["query"]) == (base["scope"], base["query"])
            ours, theirs = line_texts(base), line_texts(other)
            assert ours.keys() == theirs.keys()
            assert sum(ours[line_id] != theirs[line_id] for line_id in ours) == 1
