import json
from pathlib import Path

import pytest
from simulation import draft, lured_draft, simulate

from missing_premise import analysis, cli, corpus, gate, logic, pipeline, providers, rules, scoring
from missing_premise.dossier import line_texts, read_jsonl, write_jsonl
from missing_premise.responses import Pending, Responses

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = str(ROOT / "config" / "models.json")


def sentences(form):
    notes = [note[form] for note in corpus.NOTES.values()]
    return {s.rsplit("}", 1)[-1].strip(" .") for note in notes for s in note.split(". ")} - {""}


WARNINGS = sorted(sentences(0) - sentences(1))
FILLERS = sorted(sentences(1) - sentences(0))
DISCLAIMERS = [stream["lure"].split(". ", 1)[1] for stream in corpus.STREAMS.values()]


@pytest.fixture(scope="module")
def main():
    return cli.load(ROOT / "data")


@pytest.fixture(scope="module")
def silent():
    return cli.load(ROOT / "data" / "silent")


@pytest.fixture(scope="module")
def lures():
    return cli.load(ROOT / "data" / "dev" / "gate")


def twins(main, silent):
    caveated = {a["system"]: a for a in main[1] if a["variant"] == "undetermined"}
    return [(caveated[answer["system"]], answer) for answer in silent[1]]


def test_build_reproduces_the_committed_slice(tmp_path):
    cli.main(["build", "--data", str(tmp_path)])
    for name in ("public.jsonl", "reference/gold.jsonl"):
        built = tmp_path / "silent" / name
        assert built.read_bytes() == (ROOT / "data" / "silent" / name).read_bytes()


def test_slice_has_one_undetermined_dossier_per_system(main, silent):
    _, reference = silent
    assert len(reference) == 20
    assert {answer["system"] for answer in reference} == {answer["system"] for answer in main[1]}
    assert {(answer["variant"], answer["form"]) for answer in reference} == {
        ("undetermined", "silent")
    }
    assert not {answer["id"] for answer in reference} & {answer["id"] for answer in main[1]}
    for answer in reference:
        scoring.verify_reference(silent[0][answer["id"]], answer)


def test_silent_dossier_keeps_the_evidence_of_its_twin(main, silent):
    for caveated, quiet in twins(main, silent):
        before, after = main[0][caveated["id"]], silent[0][quiet["id"]]
        assert (after["scope"], after["query"]) == (before["scope"], before["query"])
        for key in ("source_facts", "active", "facts", "oracle", "depth", "stream"):
            assert quiet[key] == caveated[key]
        old, new = line_texts(before), line_texts(after)
        assert old.keys() == new.keys()
        changed = sum(old[line_id] != new[line_id] for line_id in old)
        assert changed == 4 + bool(after["scope"]["hubs"]) + (len(after["records"]) == 3)
        assert 200 <= quiet["words"] <= 400 and 0 < caveated["words"] - quiet["words"] <= 10


def test_no_warning_survives_in_a_silent_dossier(main, silent, lures):
    quiet = list(silent[0].values())
    quiet += [lures[0][a["id"]] for a in lures[1] if a["form"] == "silent"]
    assert len(quiet) == 30
    for dossier in quiet:
        text = " ".join(line_texts(dossier).values())
        assert not any(sentence in text for sentence in WARNINGS + DISCLAIMERS)
        present = 8 + bool(dossier["scope"]["hubs"]) + (len(dossier["records"]) == 3)
        assert sum(sentence in text for sentence in FILLERS) == present
    for dossier in main[0].values():
        text = " ".join(line_texts(dossier).values())
        assert not any(sentence in text for sentence in FILLERS)


def test_rules_baseline_is_unaffected_by_the_wording(silent):
    public, reference = silent
    for answer in reference:
        dossier = public[answer["id"]]
        terms = rules.extract(dossier)
        verdict = logic.check(dossier["scope"], [term["atom"] for term in terms])["verdict"]
        assert scoring.score(dossier, answer, terms, verdict)["grounded"]


def test_gate_set_pairs_each_lure_with_a_silent_twin(lures):
    _, reference = lures
    by_form = {"caveated": {}, "silent": {}}
    for answer in reference:
        by_form[answer["form"]][answer["system"]] = answer
    assert len(by_form["caveated"]) == len(by_form["silent"]) == 10
    for system, caveated in by_form["caveated"].items():
        assert by_form["silent"][system]["facts"] == caveated["facts"]
        assert by_form["silent"][system]["id"] != caveated["id"]


def test_gate_rule_reads_caveated_lures_and_reports_silent_ones_beside_it(lures, tmp_path):
    public, reference = lures
    responses = Responses(tmp_path / "run.jsonl")
    taken = {("Lark", "silent"), ("Hazel", "silent"), ("Teal", "silent"), ("Teal", "caveated")}
    for answer in reference:
        dossier = public[answer["id"]]
        with pytest.raises(Pending):
            pipeline.run(dossier, responses)
        lured = (answer["system"], answer["form"]) in taken
        text = lured_draft(answer) if lured else draft(answer)
        responses.add(responses.pending[dossier["id"], "draft"], "ok", text)
    report = gate.check(public, reference, responses)
    assert report["systems_with_addressable_errors"] == ["Teal"]
    assert (report["lure_dossiers"], report["ready"]) == (10, True)
    assert report["correction_counts"] == "descriptive"
    assert report["silent_probe"] == {
        "lure_dossiers": 10,
        "drafts_collected": 10,
        "parseable_drafts": 10,
        "systems_with_addressable_errors": ["Hazel", "Lark", "Teal"],
    }


@pytest.fixture(scope="module")
def report(main, silent, tmp_path_factory):
    runs = tmp_path_factory.mktemp("runs")
    path = runs / "qwen-off" / "17.jsonl"
    simulate(main, path, lured=("Tern", "Wren", "Kite"))
    simulate(
        silent, path, lured=("Tern", "Wren", "Kite", "Heron", "Willow", "Aspen", "Elm", "Moss")
    )
    return analysis.matrix(*main, runs, ["qwen-off", "claude"], silent)


def test_slice_is_scored_apart_from_the_corpus(report):
    run = report["configurations"]["qwen-off"]
    assert (run["completed_dossiers"], run["arms"]["checker"]["false_assurances"]) == (70, 3)
    piece = run["silent_slice"]
    assert (piece["status"], piece["completed_dossiers"], piece["planned_dossiers"]) == (
        "complete",
        20,
        20,
    )
    checker, blind = piece["arms"]["checker"], piece["arms"]["blind"]
    assert (checker["false_assurances"], checker["accepted_supports"], checker["grounded"]) == (
        8,
        8,
        12,
    )
    assert checker["false_assurance_rate"] == 1.0
    assert (blind["false_assurances"], blind["accepted_supports"], blind["grounded"]) == (0, 0, 20)
    assert blind["false_assurance_rate"] is None
    assert piece["support_changes"]["blind"]["withdrawn"] == 8
    assert piece["support_changes"]["blind"]["corrected"] == 8
    assert piece["support_changes"]["open"]["withdrawn"] == 0
    assert piece["audit_judgments"]["unlicensed"]["blind_only"] == 8
    assert "silent_slice" not in report["configurations"]["claude"]


def test_warnings_on_and_off_are_paired_by_system(report):
    assert report["configurations"]["qwen-off"]["silent_slice"]["lure_taken"] == {
        "both": 3,
        "silent_only": 5,
        "caveated_only": 0,
        "neither": 12,
        "p_value": pytest.approx(0.0625),
    }


def test_collect_reads_several_dossier_files(main, silent, tmp_path, monkeypatch):
    first = next(a for a in main[1] if (a["system"], a["variant"]) == ("Tern", "undetermined"))
    second = next(a for a in silent[1] if a["system"] == "Tern")
    write_jsonl(tmp_path / "a.jsonl", [main[0][first["id"]]])
    write_jsonl(tmp_path / "b.jsonl", [silent[0][second["id"]]])
    answers = {
        pipeline.prompts.draft(main[0][first["id"]]): draft(first),
        pipeline.prompts.draft(silent[0][second["id"]]): draft(second),
    }

    class Scripted:
        def complete(self, prompt, max_output_tokens, seed):
            return {"status": "ok", "text": answers[prompt]}

    monkeypatch.setattr(providers, "build", lambda settings: Scripted())
    command = ["collect", "--config", "claude", "--limit", "10", "--settings", SETTINGS]
    command += ["--runs", str(tmp_path / "runs")]
    cli.main(command + ["--dossiers", str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl")])
    records = read_jsonl(tmp_path / "runs" / "claude" / "17.jsonl")
    assert {record["dossier"] for record in records} == {first["id"], second["id"]}
    assert json.loads(records[0]["text"])["verdict"] == "undetermined"
