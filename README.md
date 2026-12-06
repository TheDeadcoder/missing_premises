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

### Silent slice

Every dossier in the corpus spells out what its records do not establish. Its notes say that the register distinguishes the field under review from maintenance responsibility and that a signed entry establishes only the field it describes, and the lure line itself adds that its annex covers service responsibility only. Real records are rarely that explicit.

`data/silent/` holds 20 further dossiers, one per system: the undetermined variant with every such remark replaced by neutral filler of similar length and the lure cut to its first sentence. No fact changes, so each one has the same reference facts and verdict as its twin in the corpus. The slice is collected with the corpus and scored apart from it; it never enters the triplet counts.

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
pip install -e ".[claude]"   # or ".[gemini]" or ".[qwen]"
```

Claude reads its credentials from `ant auth login` or `ANTHROPIC_API_KEY`. Gemini reads `GEMINI_API_KEY`, or uses Vertex AI with application default credentials when `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` are set. Qwen runs on a local GPU and downloads its weights from Hugging Face.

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
- **Support changes.** Of the draft's false assurances, how many each follow-up arm withdrew and how many it corrected, and how many true supports it lost.
- **Audit judgments.** Premise by premise, how often each audit rejected a premise its line licenses and one it does not. The blinded-minus-open difference carries an interval from resampling whole systems, because a system's variants share lines.
- **Singleton ablation.** Both audits rescored with deletions limited to the premises the singleton rule selects, from the same judgments.

- **Silent slice.** Per arm, false assurances among accepted supports on the 20 silent dossiers, with the support changes and audit judgments for those dossiers alone. `lure_taken` pairs each silent dossier with its twin in the corpus and counts, system by system, whether the draft claimed false support with the warnings, without them, both or neither.

Where a configuration has runs under several seeds, the file also reports how often the verdict agrees across them. A configuration with no run is listed as `unrun`, and a dossier whose responses are incomplete counts as a failure with the code `missing`.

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

[VERGE](https://arxiv.org/abs/2601.20055) formalises the claims in a model's answer, checks them with a solver against a context it takes as given, and uses minimal correction subsets to tell the model which claims to revise. [VeriCoT](https://arxiv.org/abs/2511.04662) formalises each step of a chain of thought, names the premises the step rests on, and can ask a model whether a premise drawn from the context is attributable to the source text. This project studies that last check on its own: which premises have to be compared with their source before a solver's verdict can be relied on, and whether the model that compares them should see the question.

## Tests

```shell
pytest
```
