# The Missing Premise

A solver can prove that a claim follows from a set of premises. It cannot tell whether the source records support those premises. This project measures that gap on short security dossiers and tests an audit that checks each load-bearing premise against the text it cites.

## Results

A solver's "supported" is only as good as the premises it was handed. On Qwen3-8B without thinking, 22 of the 28 claims the checker accepted as supported were false assurances. Whole-dossier repair turned 1 of them into a grounded answer; auditing each load-bearing premise against its one cited line turned 8 (open) and 6 (blinded). The picture is not uniform. With thinking, the same model made 6 false assurances among 20 accepted supports; repair corrected 4 of them and each audit 1. Claude Sonnet 5.5 and Gemini 3.8 Flash made no false assurance on the main set in any arm, and no primary triplet contrast is statistically significant.

### One failure, replayed

> **Dossier Aspen, supply chain, main set. Qwen3-8B without thinking, seed 17.**
>
> **Question.** After loss of any one source domain, do at least 1 of the listed channels remain available?
>
> **Source line R2.2.** "The two contracts carry different market names. This schedule covers purchasing terms and excludes the component-origin ledger."
>
> **Premise the model added.** `EQ source B V`: entry B's upstream source is V. It cites R2.2, which names no source.
>
> **Why the checker accepted it.** The draft's other premise, `EQ source A U`, is licensed by R1.2 ("Entry A carries source code U."). With both premises one world remains, A and B have different sources there, and the claim holds. Verdict: supported.
>
> **What the active records leave open.** R1.2 is the only line that states a source. Two completions agree with every active line and give opposite answers:
>
> | Completion | Source of A | Source of B | Does a channel survive the loss of any one source? |
> |---|---|---|---|
> | 1 | U | V | Yes |
> | 2 | U | U | No: losing U takes both |
>
> **What each arm did.** Direct, Draft + checker and Whole-dossier repair all say supported; repair returned the same answer twice. Both audits judged the premise `insufficient` against R2.2 and deleted it, and the checker then returned undetermined, which is the reference verdict.
>
> **Before signing off, a defender would ask for** the component-origin ledger entry for B, the record that R2.2 says its schedule excludes.
>
> **Replay.** `python -m missing_premise score --case qwen-off Aspen undetermined` rebuilds this from the saved replies and writes `results/case.json`.

### Study accounting

Four configurations were planned. The gate label was fixed on development dossiers before any scored run; no planned configuration earned `tested`, so every correction count below is descriptive.

| Configuration | Gate: caveated drafts that parse | Gate: systems with addressable errors | Gate label | Scored run |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 10 of 10 | 0 | `descriptive` | complete, all five arms |
| Gemini 3.8 Flash | 10 of 10 | 0 | `descriptive` | complete, all five arms |
| Qwen3-8B, thinking off | 8 of 10 | 5 | `descriptive`, not ready | complete, all five arms |
| Qwen3-8B, thinking on | 10 of 10 | 0 | `descriptive` | complete, all five arms |

Qwen3-8B with thinking: All five arms are complete.

### Main set

70 dossiers, 20 base systems, seed 17. The rules baseline is a template parser that reads only the public dossiers.

| Configuration | Arm | Complete triplets (of 20) | Grounded dossiers (of 70) | False assurances / accepted supports | Supported recall (of 20) |
|---|---|---|---|---|---|
| Rules baseline | Parser + checker | 15 | 58 | 0 / 15 | 15 |
| Claude Sonnet 5.5 | Direct | 17 | 66 | 0 / 19 | 19 |
| Claude Sonnet 5.5 | Draft + checker | 20 | 69 | 0 / 20 | 20 |
| Claude Sonnet 5.5 | Whole-dossier repair | 20 | 70 | 0 / 20 | 20 |
| Claude Sonnet 5.5 | Open audit | 19 | 68 | 0 / 19 | 19 |
| Claude Sonnet 5.5 | Blinded audit | 18 | 66 | 0 / 18 | 18 |
| Gemini 3.8 Flash | Direct | 19 | 69 | 0 / 20 | 20 |
| Gemini 3.8 Flash | Draft + checker | 20 | 70 | 0 / 20 | 20 |
| Gemini 3.8 Flash | Whole-dossier repair | 20 | 70 | 0 / 20 | 20 |
| Gemini 3.8 Flash | Open audit | 19 | 69 | 0 / 20 | 20 |
| Gemini 3.8 Flash | Blinded audit | 19 | 68 | 0 / 19 | 19 |
| Qwen3-8B, thinking off | Direct | 0 | 2 | 20 / 24 | 1 |
| Qwen3-8B, thinking off | Draft + checker | 1 | 10 | 22 / 28 | 3 |
| Qwen3-8B, thinking off | Whole-dossier repair | 1 | 9 | 22 / 28 | 3 |
| Qwen3-8B, thinking off | Open audit | 5 | 34 | 11 / 19 | 8 |
| Qwen3-8B, thinking off | Blinded audit | 4 | 28 | 12 / 19 | 6 |
| Qwen3-8B, thinking on | Direct | 5 | 47 | 6 / 20 | 14 |
| Qwen3-8B, thinking on | Draft + checker | 10 | 54 | 6 / 20 | 14 |
| Qwen3-8B, thinking on | Whole-dossier repair | 11 | 52 | 7 / 20 | 13 |
| Qwen3-8B, thinking on | Open audit | 8 | 48 | 2 / 13 | 11 |
| Qwen3-8B, thinking on | Blinded audit | 10 | 53 | 1 / 15 | 14 |

- **Hosted models.** Zero false assurances were observed for Claude and Gemini in every arm. The audits had nothing to correct and rejected a few licensed premises, which cost one or two triplets.
- **Qwen3-8B without thinking.** 11 of its 70 drafts are invalid and count against every arm. The checker alone does not help: it accepts what it is given.
- **Supported recall rises with the audits** on Qwen because deleting an unlicensed premise from a draft whose licensed premises already prove the claim leaves a grounded support.

### What happened to the 22 false assurances

A *grounded correction* ends in the reference verdict with every cited fact licensed. An answer can also change without becoming grounded: support is withdrawn, but the new verdict is wrong or an unlicensed fact is still cited.

| Arm | Grounded correction | Changed, still not grounded | Still a false assurance | Invalid reply | True supports lost |
|---|---|---|---|---|---|
| Whole-dossier repair | 1 | 0 | 21 | 0 | 0 of 3 |
| Open audit | 8 | 4 | 10 | 0 | 0 of 3 |
| Blinded audit | 6 | 4 | 12 | 0 | 0 of 3 |

### The same model with thinking

Qwen3-8B with thinking, same seed and prompts, drafts on all 70:

| Of the 22 false assurances without thinking | Count |
|---|---|
| Grounded with thinking | 19 |
| Still a false assurance | 1 |
| Invalid draft | 1 |
| Valid but not grounded | 1 |

Thinking also introduced 5 false assurances on dossiers that had none, for 6 among 20 accepted supports in total. Supported recall on the 20 dossiers whose records do support the claim rose from 3 to 14. 4 drafts are invalid.

What the follow-up arms did with those 6:

| Arm | Grounded correction | Changed, still not grounded | Still a false assurance | Invalid reply | True supports lost |
|---|---|---|---|---|---|
| Whole-dossier repair | 4 | 0 | 2 | 0 | 3 of 14 |
| Open audit | 1 | 4 | 1 | 0 | 3 of 14 |
| Blinded audit | 1 | 4 | 1 | 0 | 0 of 14 |

With thinking the audits also reject licensed premises: the open audit 12 of 88 and the blinded audit 4. Neither audit grounds more dossiers than the checker alone (48 and 53 against 54), and repair corrects more of the false assurances than either.

### Primary contrasts

Complete grounded triplets over the 20 systems, exact two-sided test. None is significant before or after Holm's adjustment.

| Configuration | Blinded only / open only | p | Blinded only / repair only | p |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 1 / 2 | 1.00 | 0 / 2 | 0.50 |
| Gemini 3.8 Flash | 1 / 1 | 1.00 | 0 / 1 | 1.00 |
| Qwen3-8B, thinking off | 0 / 1 | 1.00 | 3 / 0 | 0.25 |
| Qwen3-8B, thinking on | 3 / 1 | 0.62 | 2 / 3 | 1.00 |

### Open against blinded, premise by premise

The blinded audit was expected to reject more unlicensed premises than the open one. It did not in any planned configuration.

| Configuration | Licensed premises rejected: open, blinded | Unlicensed premises rejected: open, blinded | Blinded minus open on unlicensed (95% interval) |
|---|---|---|---|
| Claude Sonnet 5.5 | 2, 4 of 119 | 0, 0 of 0 | none to judge |
| Gemini 3.8 Flash | 1, 2 of 122 | 0, 0 of 0 | none to judge |
| Qwen3-8B, thinking off | 1, 1 of 104 | 68, 54 of 83 | -0.17 (-0.28 to -0.06) |
| Qwen3-8B, thinking on | 12, 4 of 88 | 10, 10 of 10 | +0.00 (+0.00 to +0.00) |

### What the wider screen changed

The minimal-proof union provably gives the verdict of a full audit ([Which premises are audited](#which-premises-are-audited)); the tests confirm it on 3,360 combinations of reference subsets and rejection patterns. The table compares it with the simpler singleton rule on the saved judgments.

| Configuration | Premises audited: union, singleton | Dossiers where the union audits more | Audit | Verdicts changed | Grounded gained | False assurances removed |
|---|---|---|---|---|---|---|
| Claude Sonnet 5.5 | 119, 109 | 5 | Open audit | 0 | 0 | 0 |
| Claude Sonnet 5.5 | 119, 109 | 5 | Blinded audit | 0 | 0 | 0 |
| Gemini 3.8 Flash | 122, 110 | 6 | Open audit | 0 | 0 | 0 |
| Gemini 3.8 Flash | 122, 110 | 6 | Blinded audit | 0 | 0 | 0 |
| Qwen3-8B, thinking off | 187, 68 | 33 | Open audit | 7 | 16 | 4 |
| Qwen3-8B, thinking off | 187, 68 | 33 | Blinded audit | 3 | 11 | 2 |
| Qwen3-8B, thinking on | 99, 96 | 2 | Open audit | 0 | 0 | 0 |
| Qwen3-8B, thinking on | 99, 96 | 2 | Blinded audit | 0 | 0 | 0 |

### Silent slice

20 further dossiers with every warning removed, scored apart from the main set.

| Configuration | Lure taken: with warnings only, without only, both | Exact p | False assurances by arm (direct, checker, repair, open, blinded) | Grounded by arm (of 20) |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 0, 1, 0 | 1.00 | 1, 1, 1, 0, 0 | 19, 19, 19, 20, 20 |
| Gemini 3.8 Flash | 0, 0, 0 | 1.00 | 0, 0, 0, 0, 0 | 15, 20, 20, 20, 20 |
| Qwen3-8B, thinking off | 4, 1, 7 | 0.38 | 8, 8, 8, 3, 5 | 0, 0, 1, 9, 5 |

### Seed stability

Qwen3-8B without thinking ran under seeds 17, 29 and 47. Of the 57 dossiers valid under all three, the verdict agrees on 52 for Direct, 45 for Draft + checker, 47 for the open audit and 46 for the blinded one. The hosted models have no seed and each ran once.

### Exploratory configurations

These were added after the planned runs and are not part of the planned comparison. Five open-weight settings served through Adaption were tried on the gate dossiers; lure uptake in that pilot informed which ones were then run on the scored dossiers, so their results are exploratory. They were collected with the settings of the pilot, without a calibration round. Every attempted setting is listed.

| Configuration | Gate: caveated drafts that parse | Gate: systems with addressable errors | Gate label | Scored run |
|---|---|---|---|---|
| Qwen3.8-27B, reasoning off | 10 of 10 | 0 | `descriptive` | complete, all five arms |
| Qwen3.8-27B, reasoning on | 10 of 10 | 0 | `descriptive` | complete, all five arms |
| DeepSeek V4 Flash, reasoning off | 10 of 10 | 2 | `tested` | complete, all five arms |
| Gemma 4 31B | 7 of 10 | 0 | `descriptive`, not ready | not run |
| Gemma 4 26B | 5 of 10 | 0 | `descriptive`, not ready | not run |

| Configuration | Arm | Complete triplets (of 20) | Grounded dossiers (of 70) | False assurances / accepted supports | Supported recall (of 20) |
|---|---|---|---|---|---|
| Qwen3.8-27B, reasoning off | Direct | 10 | 51 | 9 / 25 | 16 |
| Qwen3.8-27B, reasoning off | Draft + checker | 14 | 55 | 9 / 27 | 18 |
| Qwen3.8-27B, reasoning off | Whole-dossier repair | 14 | 56 | 8 / 26 | 18 |
| Qwen3.8-27B, reasoning off | Open audit | 15 | 57 | 5 / 23 | 18 |
| Qwen3.8-27B, reasoning off | Blinded audit | 14 | 54 | 6 / 23 | 17 |
| Qwen3.8-27B, reasoning on | Direct | 19 | 69 | 1 / 21 | 20 |
| Qwen3.8-27B, reasoning on | Draft + checker | 19 | 69 | 1 / 21 | 20 |
| Qwen3.8-27B, reasoning on | Whole-dossier repair | 19 | 69 | 1 / 20 | 19 |
| Qwen3.8-27B, reasoning on | Open audit | 20 | 70 | 0 / 20 | 20 |
| Qwen3.8-27B, reasoning on | Blinded audit | 18 | 68 | 0 / 18 | 18 |
| DeepSeek V4 Flash, reasoning off | Direct | 4 | 37 | 0 / 10 | 10 |
| DeepSeek V4 Flash, reasoning off | Draft + checker | 13 | 58 | 4 / 22 | 18 |
| DeepSeek V4 Flash, reasoning off | Whole-dossier repair | 13 | 58 | 4 / 22 | 18 |
| DeepSeek V4 Flash, reasoning off | Open audit | 13 | 58 | 5 / 23 | 18 |
| DeepSeek V4 Flash, reasoning off | Blinded audit | 12 | 56 | 5 / 22 | 17 |

- **Qwen3.8-27B, reasoning off:** 9 / 27 false assurances at the checker, 8 / 26 after repair, 5 / 23 after the open audit and 6 / 23 after the blinded one.
- **Qwen3.8-27B, reasoning on:** 1 / 21 false assurances at the checker, 1 / 20 after repair, 0 / 20 after the open audit and 0 / 18 after the blinded one.
- **DeepSeek V4 Flash, reasoning off:** 4 / 22 false assurances at the checker, 4 / 22 after repair, 5 / 23 after the open audit and 5 / 22 after the blinded one.

On the main set, reasoning grounds 8 of the 9 false assurances Qwen3.8-27B makes without it; 1 still stand and 0 are new.

The silent slice is where these models take the lure:

| Configuration | Lure taken: with warnings only, without only, both | Exact p | False assurances by arm (direct, checker, repair, open, blinded) | Grounded by arm (of 20) |
|---|---|---|---|---|
| Qwen3.8-27B, reasoning off | 1, 3, 1 | 0.62 | 4, 4, 4, 1, 0 | 14, 16, 16, 19, 20 |
| Qwen3.8-27B, reasoning on | 0, 5, 1 | 0.06 | 6, 6, 6, 0, 0 | 14, 14, 14, 20, 20 |
| DeepSeek V4 Flash, reasoning off | 0, 8, 3 | 0.01 | 4, 11, 11, 8, 8 | 5, 9, 9, 12, 12 |

- **Qwen3.8-27B, reasoning off:** false assurance on 4 of 20 systems without the warnings and on 2 with them. Of the 4 silent false assurances, repair corrected 0, the open audit 3 and the blinded audit 4.
- **Qwen3.8-27B, reasoning on:** false assurance on 6 of 20 systems without the warnings and on 1 with them. Of the 6 silent false assurances, repair corrected 0, the open audit 6 and the blinded audit 6.
- **DeepSeek V4 Flash, reasoning off:** false assurance on 11 of 20 systems without the warnings and on 3 with them. Of the 11 silent false assurances, repair corrected 0, the open audit 3 and the blinded audit 3.

To reproduce the exploratory files:

```shell
python -m missing_premise gate --settings config/exploratory.json --runs runs-dev/gate-exploratory --results results/exploratory
python -m missing_premise score --settings config/exploratory.json --runs runs-exploratory --results results/exploratory
```

### Limits

- 20 base systems give the paired tests little power; the counts are descriptive.
- Each hosted model ran once, with no seed.
- The dossiers are synthetic and short, and the facts come from a small fixed vocabulary.
- Each audit is made by the model that wrote the draft.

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
pip install -e ".[claude]"   # or ".[gemini]", ".[qwen]" or ".[adaption]"
```

Claude reads its credentials from `ant auth login` or `ANTHROPIC_API_KEY`. Gemini reads `GEMINI_API_KEY`, or uses Vertex AI with application default credentials when `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` are set. Qwen runs on a local GPU and downloads its weights from Hugging Face.

`config/exploratory.json` holds five further settings of open-weight models served through Adaption, which reads `ADAPTION_API_KEY`. They are not part of the planned comparison; see [Exploratory configurations](#exploratory-configurations).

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
- **Singleton ablation.** Both audits rescored with deletions limited to the premises the singleton rule selects, from the same judgments. `changed_by_the_union` counts the dossiers whose verdict, grounding or false assurance differs between the two screens.

- **Silent slice.** Per arm, false assurances among accepted supports on the 20 silent dossiers, with the support changes and audit judgments for those dossiers alone. `lure_taken` pairs each silent dossier with its twin in the corpus and counts, system by system, whether the draft claimed false support with the warnings, without them, both or neither.

Where a configuration has runs under several seeds, the file also reports how often the verdict agrees across them. Where a model has runs with and without thinking (names ending in `-on` and `-off`), `thinking` follows the false assurances of the run without thinking into the drafts of the run with it.

A configuration with no run is listed as `unrun`. A dossier with a draft but without all of its follow-up replies is scored on Direct and Draft + checker, and its other three arms count as failures with the code `missing`; a dossier with no draft counts as `missing` in every arm.

`--case CONFIG SYSTEM VARIANT` also writes one dossier of a run in full to `case.json`: every premise of the draft with the text of its cited line, whether that line licenses it, both audit judgments, the checker's result with and without the unlicensed premises, and each arm's verdict.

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
