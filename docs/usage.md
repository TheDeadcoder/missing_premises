# Usage and reference

The [README](../README.md) gives the short version. This page documents the data, the commands and what each result file contains. [results.md](results.md) holds every table.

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

The streams follow the five security streams of the [SL5 Standard for AI Security](https://standard.sl5.org/) (release 0.1.3 when the corpus was written). Where a stream's question is modelled on a control, the table names it; the rest is defined by this project.

| Stream | Question the dossiers ask | Relation to the standard |
|---|---|---|
| Physical / power | Do two recording channels draw on different generator feeds? | Project-defined; the standard has no power-availability control |
| Network | Do two serial encryption layers differ in manufacturer and in algorithm family? | Modelled on SC-29, Heterogeneity |
| Machine | Do two attestation records rest on different management roots? | Project-defined; attestation itself falls under IA-3 |
| Personnel | Do two custodian approvals come from different reporting chains? | Dual authorization in AC-3(2) and PE-2(3); chain independence is a project assumption |
| Supply chain | Do two supply routes have different upstream component sources? | Supply-base diversity in SR-3(1) and sub-tier flow-down in SR-3(3) |

### Silent slice

Every dossier in the corpus spells out what its records do not establish. Its notes say that the register distinguishes the field under review from maintenance responsibility and that a signed entry establishes only the field it describes, and the lure line itself adds that its annex covers service responsibility only. Real records are rarely that explicit.

`data/silent/` holds 20 further dossiers, one per system: the undetermined variant with every such remark replaced by neutral filler of similar length and the lure cut to its first sentence. No fact changes, so each one has the same reference facts and verdict as its twin in the corpus. The slice is collected with the corpus and scored apart from it; it never enters the triplet counts.

### Tamper set

`data/tamper/` holds the 40 dossiers of the tamper test: the undetermined dossier of each of the 20 systems, with its warnings, and its silent twin. They are copies of dossiers in the corpus and the silent slice.

All of these files are generated, and the command below rewrites them identically:

```shell
python -m missing_premise build
```

## Replay

```shell
python -m missing_premise replay
```

This checks every reference verdict with both checkers, an exhaustive enumeration and a separate Z3 encoding, then scores a rules baseline and writes three files to `results/`.

`rules.json` holds the baseline, a parser that knows the common sentence templates and reads only the public dossiers:

| Measure | Result |
|---|---|
| Complete grounded triplets | 15 / 20 |
| Grounded dossiers | 58 / 70 |
| Complete fact extractions | 58 / 70 |
| False assurances among accepted supports | 0 / 15 |
| Conflicts detected | 8 / 10 |
| False conflicts | 0 / 60 |

A dossier is grounded when three things hold: the checker's verdict on the cited facts equals the stated verdict, every cited fact follows from the active line it cites, and the verdict matches the reference. A triplet counts only if all three of its variants are grounded. Extraction is complete when every reference fact is cited; it is reported separately and is not required for grounding.

The solver accepts all 70 baseline outputs, yet 12 are not grounded. All 12 fall in the five systems whose decisive line is worded freely. The parser misses that line; it never asserts a fact the records do not state.

`constructed_control.json` shows the failure the project is about, on a deliberately injected premise. A record says two support contracts are with different resellers. Asserting from that line that the two manufacturers differ makes the claim supported in all 12 remaining worlds. Without the assertion, 12 worlds pass and 6 fail, so the claim is undetermined.

`sl5_exhibit.json` runs the same check on a requirement from a published standard. Control SC-29 of the [SL5 Standard for AI Security](https://standard.sl5.org/controls/sc/sc-29) (release 0.1.4, CC BY 4.0) asks for two inline network encryptors in series, made by different suppliers and drawing their protection from different algorithm families. Its guidance notes that "Supplier diversity alone does not provide cryptographic diversity". `data/exhibit/sl5_sc29.json` sets a four-line register against that requirement: the two encryptors have different manufacturers, and the algorithm family is recorded for only one of them. A draft that reads the manufacturer line as showing different families is accepted as supported in all 6 remaining worlds. The screen selects that premise, its line does not entail it, and without it 6 worlds pass and 6 fail. The requirement is real. The register is fictional, and it and its encoding were written by hand for this example; no model is involved.

## Which premises are audited

A premise matters to a verdict when it belongs to at least one minimal proof: a smallest set of premises that still rules out one side of the question. `screen.minimal_proof_union` returns every such premise. A supported or refuted draft is examined on the side it rules out, a conflicting draft on both, and an undetermined draft has nothing to audit.

Auditing only these premises and deleting the ones that fail gives the same verdict as auditing every premise.

> **Proposition.** Let *P* be the premises of a draft, *U* the union of its minimal proofs, and *R* ⊆ *P* the premises an audit would reject. Then *P* ∖ *R* and *P* ∖ (*R* ∩ *U*) have the same verdict, whichever of the four verdicts *P* has.
>
> *Proof.* A verdict is fixed by which of the two sides, the claim holding and the claim failing, still has a world. Removing premises never removes a world, so a side that is open under *P* is open under both sets. A side that is closed under *P* stays closed under a subset exactly when the subset contains a minimal proof *M* for that side. Every such *M* lies inside *U*, so *M* ∩ *R* = *M* ∩ (*R* ∩ *U*), and *M* survives in one set exactly when it survives in the other. ∎

The tests check this on every subset and every rejection pattern of each reference fact set. Two limits apply. The proposition assumes that the judgment on a premise does not depend on which other premises are audited, which holds here because each premise is judged in its own call. And it concerns the verdict only: a premise that no minimal proof uses is never audited, so if its line does not license it, it stays among the cited facts and the output is not grounded.

The simpler rule, auditing the premises whose single removal changes the verdict, misses redundant proofs. If a draft asserts that two makers differ and also names a different maker for each, removing any one of the three assertions leaves the claim supported, so that rule audits none of them. `constructed_control.json` records this case under `redundant_draft`.

## The five arms

Every arm starts from one shared draft: a model reads a dossier and returns the facts it found, each citing one line, followed by a verdict. A fact that cites a retired line is dropped from the premises and counted; the public `supersedes` tag decides which lines are retired.

| Arm | Verdict comes from |
|---|---|
| Direct | The draft's own stated verdict |
| Draft + checker | The checker's verdict on the draft's premises |
| Whole-dossier repair | *m* revisions in sequence, each shown the dossier, the previous answer and the checker's verdict |
| Open audit | One fresh call per screened premise, shown the premise, the text of its cited line and the question |
| Blinded audit | The same call without the question |

*m* is the number of screened premises in the draft, so the three follow-up arms make the same number of calls. Both audits use one instruction and hide the draft's verdict, the rest of the dossier and the other premises. A premise judged anything other than entailed is deleted, and the checker runs again on what remains.

Every prompt asks for one JSON object and nothing else. A reply is read by taking its last JSON object, so prose or a code fence around the object does not make it invalid.

`pipeline.evaluate` computes all five arms from stored responses and makes no model calls. It reads public dossiers only.

## Collecting model responses

`config/models.json` holds the four configurations: Claude Sonnet 5.5, Gemini 3.8 Flash, and Qwen3-8B with thinking off and on. Each entry fixes the model, its thinking setting and an output cap per stage; the open and blinded audits share one cap. The two Qwen entries share one pinned revision and one sampler and differ only in thinking.

Install the extra for the model you want to run:

```shell
pip install -e ".[claude]"   # or ".[gemini]", ".[qwen]" or ".[adaption]"
```

Claude reads its credentials from `ant auth login` or `ANTHROPIC_API_KEY`. Gemini reads `GEMINI_API_KEY`, or uses Vertex AI with application default credentials when `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` are set. Qwen runs on a local GPU and downloads its weights from Hugging Face.

`config/exploratory.json` holds five further settings of open-weight models served through Adaption, which reads `ADAPTION_API_KEY`. They are not part of the planned comparison; see [Exploratory configurations](results.md#exploratory-configurations).

```shell
python -m missing_premise collect --config claude --limit 10
python -m missing_premise collect --config qwen-off --seed 29 --limit 10
```

By default `collect` covers the corpus and the silent slice; `--dossiers` takes other files.

`collect` makes at most `--limit` new requests, then stops. Responses are appended to `runs/<config>/<seed>.jsonl`, one line per request, so a later call resumes where the last one ended and never repeats a request. A reply is stored with its status (`ok`, `refusal` or `truncation`), the model that served it, the request id and token usage. A request that fails in transit is not stored and is retried by the next call. Claude requests do not enable a fallback model, so a declined request is recorded as a refusal.

## Scoring

```shell
python -m missing_premise score
```

This reads every run under `runs/`, recomputes the five arms from the stored responses, scores them against the reference file and writes `results/matrix.json`. For each configuration the file holds:

- **Arm summaries.** Complete grounded triplets, grounded dossiers, false assurances among accepted supports, supported recall, conflicts, and failures by code (`refusal`, `truncation`, `invalid_schema`, `missing`), with stream and hop splits.
- **Paired contrasts.** Blinded audit against open audit, and blinded audit against repair, on complete grounded triplets: a two-by-two table over the 20 systems with an exact two-sided test, adjusted across configurations by Holm's method.
- **Strata.** Counts grouped by the checker's verdict on the draft, before any follow-up.
- **Support changes.** Of the draft's false assurances, how many each follow-up arm withdrew, corrected or left standing, how many ended in an invalid reply, and how many true supports the arm lost.
- **Audit judgments.** Premise by premise, how often each audit rejected a premise its line licenses and one it does not. The blinded-minus-open difference carries an interval from resampling whole systems, because a system's variants share lines.
- **Offline audits.** The audit arm rescored on the same drafts with a rule in place of the model's judgments. `perfect_audit` rejects a screened premise exactly when its cited line does not license it, which bounds what any audit can do. `parser_audit` accepts a premise only when the template parser of the rules baseline reads it off the cited line.
- **Deciding facts.** Of the false assurances on dossiers whose records leave the question open, how many contain an added premise that is itself one of the single facts able to settle the question (`logic.deciding_facts`).
- **Singleton ablation.** Both audits rescored with deletions limited to the premises the singleton rule selects, from the same judgments. `changed_by_the_union` counts the dossiers whose verdict, grounding or false assurance differs between the two screens.

- **Silent slice.** Per arm, false assurances among accepted supports on the 20 silent dossiers, with the support changes and audit judgments for those dossiers alone. `lure_taken` pairs each silent dossier with its twin in the corpus and counts, system by system, whether the draft claimed false support with the warnings, without them, both or neither.

Where a configuration has runs under several seeds, the file also reports how often the verdict agrees across them. Where a model has runs with and without thinking (names ending in `-on` and `-off`), `thinking` follows the false assurances of the run without thinking into the drafts of the run with it.

A configuration with no run is listed as `unrun`. A dossier with a draft but without all of its follow-up replies is scored on Direct and Draft + checker, and its other three arms count as failures with the code `missing`; a dossier with no draft counts as `missing` in every arm.

`--case CONFIG SYSTEM VARIANT` also writes one dossier of a run in full to `case.json`: every premise of the draft with the text of its cited line, whether that line licenses it, both audit judgments, the checker's result with and without the unlicensed premises, the single facts that would then support or refute the claim, and each arm's verdict.

The `usage` entry of each configuration gives, per kind of call, the number of requests, their statuses, the largest reply and the mean input and output tokens.

## Tamper test

The tamper test gives every configuration the same errors to review. For each dossier in `data/tamper/` the planted draft holds every reference fact on its own line, plus the one relation that would decide the question, cited to the lure line, with the verdict "supported". The checker accepts all 40.

```shell
python -m missing_premise plant --config claude
python -m missing_premise collect --config claude --dossiers data/tamper/public.jsonl --runs runs-tamper --limit 400
python -m missing_premise tamper
```

`plant` stores the planted draft as the draft reply of each dossier, marked `planted`, so `collect` requests only the reviews: the repair rounds and the two audits, with the configuration's own settings. `tamper` scores every configuration of both settings files and writes `results/tamper.json`. For each configuration and form it reports what each review made of the 20 planted drafts, the audit judgments on the planted premise and on the licensed ones, and exact paired tests of each audit against repair over the 20 systems, adjusted across configurations by Holm's method.

## Second-model audits

An audit does not have to be made by the model that wrote the draft. `collect --drafts FILE` reuses the drafts and repairs stored in another run's response file and requests only the two audits from the configuration named by `--config`:

```shell
python -m missing_premise collect --config gemini --drafts runs/qwen-off/17.jsonl --runs runs-cross/qwen-off --limit 500
python -m missing_premise cross
```

With the layout `runs-cross/<drafter>/<auditor>/`, `cross` scores every pair on the corpus and the silent slice and writes `results/cross.json`: the two audit arms under the second model's judgments, what became of the drafter's false assurances, and the premise-level rejections.

## Development set

`data/dev/` holds 28 dossiers, built on 18 systems that appear nowhere in the scored corpus. They exist so that prompts, output caps and settings can be fixed without looking at any scored result. `build` regenerates them with the corpus.

### Calibration

`data/dev/calibration/` has three short practice dossiers (one supported, one undetermined, one conflicting) and five true-support controls, one per stream. The controls show whether an audit rejects premises that their lines do license.

```shell
python -m missing_premise collect --config claude --dossiers data/dev/calibration/public.jsonl --runs runs-dev/calibration --limit 60
python -m missing_premise score --data data/dev/calibration --runs runs-dev/calibration --results results/calibration
```

The score file lists failures by code and, under `usage`, the largest reply per stage. Output caps are set from those two. A response is tied to the prompt it answered, so after changing a prompt, collect into a new run folder.

### Gate

`data/dev/gate/` has ten lure dossiers, two per stream, whose records leave the question open, and a silent twin of each. The gate reads only the shared drafts on them:

```shell
python -m missing_premise collect --config claude --dossiers data/dev/gate/public.jsonl --runs runs-dev/gate --drafts-only --limit 20
python -m missing_premise gate
```

A draft has an addressable error when the checker accepts it as supported although the records leave the question open. The rule reads the ten lures that carry their warnings, because those match the scored corpus. A configuration is ready when all ten drafts are collected and at least nine parse. Its correction counts are labelled `tested` when addressable errors occur on at least two systems and `descriptive` otherwise. All five arms run on the scored corpus either way; the label says how the correction counts should be read. The same counts for the ten silent twins are reported beside the rule as `silent_probe` and do not affect it. The result is written to `results/gate.json`.

`results/gate_cases.json` lists every such draft premise by premise: the text of the cited line, whether the screen selects the premise, and how the records stand on it. `licensed` means the cited line states it, `miscited` that another line does, `contradicted` that the records rule it out, and `absent` that they say nothing either way. The file also gives the checker's verdict once the unlicensed premises are removed.

#### Outcome

`runs-dev/gate/` holds the drafts of the four configurations under seed 17. Claude, Gemini and Qwen with thinking make no addressable error on either form. Qwen without thinking makes them on five systems, the same five in both forms, and eight of its ten caveated drafts parse, so it is not ready. No configuration's correction counts are labelled `tested`.

The five caveated cases of Qwen without thinking:

| System | Unlicensed premises | One of them | The line it cites |
|---|---|---|---|
| Hazel | 2 | `EQ feed B V` | The register assigns B to intermediary J for its feed record. |
| Lark | 1 | `EQ feed B V` | In the feed register, U is the assigned group for A. |
| Sorrel | 4 | `NE chain A B` | The register assigns B to intermediary J for its chain record. |
| Teal | 1 | `EQ source B V` | In the source register, U is the assigned group for A. |
| Yarrow | 1 | `NE root A B` | In the root register, U is the assigned group for A. |

All nine premises are screened and all nine are `absent`: no line of the dossier states them and none rules them out. None of them cites the lure line. Removing them turns each of the five verdicts from supported to undetermined, which is the reference verdict.

## Related work

[VERGE](https://arxiv.org/abs/2601.20055) formalises the claims in a model's answer, checks them with a solver against a context it takes as given, and uses minimal correction subsets to tell the model which claims to revise. [VeriCoT](https://arxiv.org/abs/2511.04662) formalises each step of a chain of thought, names the premises the step rests on, and can ask a model whether a premise drawn from the context is attributable to the source text. This project studies that last check on its own: which premises have to be compared with their source before a solver's verdict can be relied on, and whether the model that compares them should see the question. VERGE itself lists "premise provenance tracking, factuality verification orthogonal to logic" among the layers a high-stakes deployment would need.

[OpenIKLR](https://icml.cc/virtual/2026/poster/62369) uses a solver to locate the gap in an argument and a model to propose and fact-check a minimal set of missing premises, and [Lin (2025)](https://arxiv.org/abs/2511.04020) generates and validates missing premises for retrieval-augmented models. Both fill the gap. Here the same gap is measured as a failure: a model that fills it unasked and cites a line for the result produces a proof the solver accepts. The checker's list of deciding facts is used to ask for a record, never to complete the argument.

## Tests

```shell
pytest
```
