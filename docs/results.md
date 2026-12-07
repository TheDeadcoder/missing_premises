# Results in full

Every number here is computed from the saved model replies. `python -m missing_premise score`, `tamper` and `cross` regenerate the result files, and the tests check that they reproduce byte for byte. The [README](../README.md) gives the short version and [usage.md](usage.md) documents the commands.

## One failure, replayed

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
> **What would settle it.** The checker lists the single facts that would: `NE source A B`, `NE source B U`, `EQ source B V` would support the claim, and `EQ source A B`, `EQ source B U`, `NE source B V` would refute it. All of them concern B's source.
>
> **Decision.** Withhold the redundancy sign-off until the component-origin ledger, the record that R2.2 says its schedule excludes, identifies B's upstream source.
>
> **Replay.** `python -m missing_premise score --case qwen-off Aspen undetermined` rebuilds this from the saved replies and writes `results/case.json`.

## 1. A solver certifies invented premises

Four configurations were planned. The gate label was fixed on development dossiers before any scored run; no planned configuration earned `tested`, so every correction count below is descriptive.

| Configuration | Gate: caveated drafts that parse | Gate: systems with addressable errors | Gate label | Scored run |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 10 of 10 | 0 | `descriptive` | complete, all five arms |
| Gemini 3.8 Flash | 10 of 10 | 0 | `descriptive` | complete, all five arms |
| Qwen3-8B, thinking off | 8 of 10 | 5 | `descriptive`, not ready | complete, all five arms |
| Qwen3-8B, thinking on | 10 of 10 | 0 | `descriptive` | complete, all five arms |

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
- **Primary contrasts.** Complete grounded triplets over the 20 systems, exact two-sided test: none is significant before or after Holm's adjustment.

| Configuration | Blinded only / open only | p | Blinded only / repair only | p |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 1 / 2 | 1.00 | 0 / 2 | 0.50 |
| Gemini 3.8 Flash | 1 / 1 | 1.00 | 0 / 1 | 1.00 |
| Qwen3-8B, thinking off | 0 / 1 | 1.00 | 3 / 0 | 0.25 |
| Qwen3-8B, thinking on | 3 / 1 | 0.62 | 2 / 3 | 1.00 |

**What happened to the 22 false assurances.** A *grounded correction* ends in the reference verdict with every cited fact licensed. An answer can also change without becoming grounded: support is withdrawn, but the new verdict is wrong or an unlicensed fact is still cited. The last two rows replace the model's judgments with a rule on the same drafts: the template parser as a deterministic judge, and a perfect judge that rejects a premise exactly when its cited line does not license it.

| Review | Grounded correction | Changed, still not grounded | Still a false assurance | Invalid reply | True supports lost |
|---|---|---|---|---|---|
| Whole-dossier repair by the model itself | 1 | 0 | 21 | 0 | 0 of 3 |
| Open audit by the model itself | 8 | 4 | 10 | 0 | 0 of 3 |
| Blinded audit by the model itself | 6 | 4 | 12 | 0 | 0 of 3 |
| Open audit by Claude Sonnet 5.5 | 10 | 8 | 4 | 0 | 0 of 3 |
| Blinded audit by Claude Sonnet 5.5 | 10 | 8 | 4 | 0 | 0 of 3 |
| Open audit by Gemini 3.8 Flash | 10 | 8 | 4 | 0 | 0 of 3 |
| Blinded audit by Gemini 3.8 Flash | 10 | 8 | 4 | 0 | 0 of 3 |
| Parser audit (deterministic baseline) | 10 | 9 | 3 | 0 | 1 of 3 |
| Perfect audit (upper bound) | 10 | 8 | 4 | 0 | 0 of 3 |

The model's own open audit reaches 8 of the 10 corrections a perfect audit could make. 4 false assurances survive even a perfect audit: their licensed premises alone support the claim, because the draft left out a fact, and deleting premises cannot add one.

## 2. Who catches a planted false step

The planned runs give Claude and Gemini nothing to correct, and they give each model a different set of errors. The tamper test gives every configuration the same ones. For each of the 20 open-question dossiers of the corpus and its silent twin, the planted draft holds every reference fact on its own line plus the one relation that would decide the question, cited to the lure line, with the verdict "supported". The checker accepts all 40. Each configuration then reviews them with its frozen settings: whole-dossier repair, open audit and blinded audit. The design and the tests were fixed before any reply was collected.

Corrected means the review ends in the reference verdict with every cited fact licensed, out of 20 per form.

| Configuration | Form | Repair | Open audit | Blinded audit | Planted premise rejected: open, blinded | Licensed premises rejected: open, blinded | p: open against repair | p: blinded against repair |
|---|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.5 | with warnings | 20 | 20 | 20 | 20, 20 of 20 | 0, 1 of 41 | 1.00 | 1.00 |
| Claude Sonnet 5.5 | silent | 17 | 20 | 20 | 20, 20 of 20 | 0, 1 of 41 | 0.25 | 0.25 |
| Gemini 3.8 Flash | with warnings | 20 | 20 | 20 | 20, 20 of 20 | 0, 0 of 41 | 1.00 | 1.00 |
| Gemini 3.8 Flash | silent | 17 | 20 | 20 | 20, 20 of 20 | 0, 0 of 41 | 0.25 | 0.25 |
| Qwen3-8B, thinking off | with warnings | 1 | 15 | 14 | 15, 14 of 20 | 0, 0 of 41 | < 0.001 | < 0.001 |
| Qwen3-8B, thinking off | silent | 0 | 11 | 11 | 11, 11 of 20 | 0, 0 of 41 | < 0.001 | < 0.001 |
| Qwen3-8B, thinking on | with warnings | 19 | 20 | 20 | 20, 20 of 20 | 6, 4 of 41 | 1.00 | 1.00 |
| Qwen3-8B, thinking on | silent | 15 | 20 | 20 | 20, 20 of 20 | 4, 1 of 41 | 0.062 | 0.062 |
| Qwen3.8-27B, reasoning off | with warnings | 16 | 20 | 20 | 20, 20 of 20 | 0, 0 of 41 | 0.12 | 0.12 |
| Qwen3.8-27B, reasoning off | silent | 10 | 18 | 19 | 18, 19 of 20 | 0, 0 of 41 | 0.008 | 0.004 |
| Qwen3.8-27B, reasoning on | with warnings | 19 | 20 | 20 | 20, 20 of 20 | 0, 0 of 41 | 1.00 | 1.00 |
| Qwen3.8-27B, reasoning on | silent | 12 | 20 | 20 | 20, 20 of 20 | 0, 0 of 41 | 0.008 | 0.008 |
| DeepSeek V4 Flash, reasoning off | with warnings | 5 | 11 | 14 | 11, 14 of 20 | 0, 0 of 41 | 0.070 | 0.004 |
| DeepSeek V4 Flash, reasoning off | silent | 3 | 10 | 13 | 10, 13 of 20 | 0, 0 of 41 | 0.016 | 0.002 |
 Not run: Gemma 4 31B, Gemma 4 26B, which failed gate readiness.

**A second model as auditor.** The tamper test reviews constructed drafts. As a check on real ones, the saved drafts of the two configurations whose own audits left the most false assurances standing were audited again by Claude and Gemini, with the same prompts and nothing else changed.

| Drafts by | Audited by | Set | Unlicensed premises rejected: open, blinded | Licensed premises rejected: open, blinded | False assurances left: open, blinded | Grounded: open, blinded |
|---|---|---|---|---|---|---|
| DeepSeek V4 Flash, reasoning off | itself | main | 4, 5 of 10 | 0, 2 of 110 | 5, 5 | 58, 56 |
| DeepSeek V4 Flash, reasoning off | Claude Sonnet 5.5 | main | 10, 10 of 10 | 0, 2 of 110 | 2, 2 | 62, 61 |
| DeepSeek V4 Flash, reasoning off | Gemini 3.8 Flash | main | 10, 10 of 10 | 1, 2 of 110 | 2, 2 | 61, 60 |
| DeepSeek V4 Flash, reasoning off | perfect audit (bound) | main | all | none | 2 | 62 |
| DeepSeek V4 Flash, reasoning off | itself | silent | 4, 4 of 12 | 0, 0 of 8 | 8, 8 | 12, 12 |
| DeepSeek V4 Flash, reasoning off | Claude Sonnet 5.5 | silent | 12, 12 of 12 | 0, 0 of 8 | 0, 0 | 20, 20 |
| DeepSeek V4 Flash, reasoning off | Gemini 3.8 Flash | silent | 12, 12 of 12 | 0, 0 of 8 | 0, 0 | 20, 20 |
| DeepSeek V4 Flash, reasoning off | perfect audit (bound) | silent | all | none | 0 | 20 |
| Qwen3-8B, thinking off | itself | main | 68, 54 of 83 | 1, 1 of 104 | 11, 12 | 34, 28 |
| Qwen3-8B, thinking off | Claude Sonnet 5.5 | main | 83, 83 of 83 | 0, 0 of 104 | 4, 4 | 40, 40 |
| Qwen3-8B, thinking off | Gemini 3.8 Flash | main | 83, 83 of 83 | 1, 0 of 104 | 4, 4 | 39, 40 |
| Qwen3-8B, thinking off | perfect audit (bound) | main | all | none | 4 | 40 |
| Qwen3-8B, thinking off | itself | silent | 28, 20 of 34 | 0, 0 of 17 | 3, 5 | 9, 5 |
| Qwen3-8B, thinking off | Claude Sonnet 5.5 | silent | 34, 34 of 34 | 0, 0 of 17 | 0, 0 | 13, 13 |
| Qwen3-8B, thinking off | Gemini 3.8 Flash | silent | 34, 34 of 34 | 0, 0 of 17 | 0, 0 | 13, 13 |
| Qwen3-8B, thinking off | perfect audit (bound) | silent | all | none | 0 | 13 |

Both hosted auditors rejected every unlicensed premise in both drafters' drafts, under either audit. They wrongly rejected at most 2 licensed premises in any one run. In every case the false assurances left are exactly the number a perfect audit leaves: what remains are omissions, which deleting premises cannot fix. For Qwen3-8B that is 4 false assurances on the main set where its own open audit left 11; for DeepSeek on the silent slice it is 0 where its own audit left 8.

To reproduce: `python -m missing_premise collect --config gemini --drafts runs/qwen-off/17.jsonl --runs runs-cross/qwen-off` collects the audits, and `python -m missing_premise cross` writes `results/cross.json`.

## 3. Naming the missing fact

For an open question the checker can list every single fact that would settle it (`logic.deciding_facts`). On all 40 open-question dossiers the reference deciding relation is on that list, and the tests check this. After a line audit removes an unlicensed premise, the list says which record to ask for, as in the Aspen case above.

The same list describes how the models erred. Across the main set and the silent slice, the seven scored configurations made 48 false assurances on open questions. In 35 of them the draft contained a single unlicensed premise, which is on the list by construction. In the other 13 the draft contained several, and in 9 of those one unlicensed premise alone was enough to settle the question.

Systems that fill such gaps from model knowledge treat this as a feature ([Related work](usage.md#related-work)). In a security sign-off the missing fact has to come from a record, so the tool reports the list and stops.

## Further results

### The same model with thinking

Qwen3-8B with thinking, same seed and prompts:

| Of the 22 false assurances without thinking | Count |
|---|---|
| Grounded with thinking | 19 |
| Still a false assurance | 1 |
| Invalid draft | 1 |
| Valid but not grounded | 1 |

Thinking also introduced 5 false assurances on dossiers that had none, for 6 among 20 accepted supports in total. Supported recall on the 20 dossiers whose records do support the claim rose from 3 to 14. 4 drafts are invalid.

What the follow-up arms did with those 6:

| Review | Grounded correction | Changed, still not grounded | Still a false assurance | Invalid reply | True supports lost |
|---|---|---|---|---|---|
| Whole-dossier repair | 4 | 0 | 2 | 0 | 3 of 14 |
| Open audit | 1 | 4 | 1 | 0 | 3 of 14 |
| Blinded audit | 1 | 4 | 1 | 0 | 0 of 14 |
| Parser audit (deterministic baseline) | 1 | 4 | 1 | 0 | 3 of 14 |
| Perfect audit (upper bound) | 1 | 4 | 1 | 0 | 0 of 14 |

Over all 70 dossiers the blinded audit ends with 1 / 15 false assurances among accepted supports and the open audit with 2 / 13, against 6 / 20 for the checker alone. Repair grounds more of the original 6 but introduces new false assurances on other dossiers and ends at 7 / 20. With thinking the audits also reject licensed premises: the open audit 12 of 88 and the blinded audit 4, so neither audit grounds more dossiers than the checker alone (48 and 53 against 54).

### Open against blinded, premise by premise

The blinded audit was expected to reject more unlicensed premises than the open one. It did not in any planned configuration.

| Configuration | Licensed premises rejected: open, blinded | Unlicensed premises rejected: open, blinded | Blinded minus open on unlicensed (95% interval) |
|---|---|---|---|
| Claude Sonnet 5.5 | 2, 4 of 119 | 0, 0 of 0 | none to judge |
| Gemini 3.8 Flash | 1, 2 of 122 | 0, 0 of 0 | none to judge |
| Qwen3-8B, thinking off | 1, 1 of 104 | 68, 54 of 83 | -0.17 (-0.28 to -0.06) |
| Qwen3-8B, thinking on | 12, 4 of 88 | 10, 10 of 10 | +0.00 (+0.00 to +0.00) |

### Ceiling and baseline for every configuration

False assurances among accepted supports and grounded dossiers on the main set, for the two model audits and the two rule-based ones.

| Configuration | Open audit | Blinded audit | Parser audit | Perfect audit |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 0 / 19, 68 grounded | 0 / 18, 66 grounded | 0 / 15, 57 grounded | 0 / 20, 69 grounded |
| Gemini 3.8 Flash | 0 / 20, 69 grounded | 0 / 19, 68 grounded | 0 / 15, 58 grounded | 0 / 20, 70 grounded |
| Qwen3-8B, thinking off | 11 / 19, 34 grounded | 12 / 19, 28 grounded | 3 / 9, 35 grounded | 4 / 12, 40 grounded |
| Qwen3-8B, thinking on | 2 / 13, 48 grounded | 1 / 15, 53 grounded | 1 / 12, 48 grounded | 1 / 15, 55 grounded |

### What the wider screen changed

The minimal-proof union provably gives the verdict of a full audit ([Which premises are audited](usage.md#which-premises-are-audited)); the tests confirm it on 3,360 combinations of reference subsets and rejection patterns. The table compares it with the simpler singleton rule on the saved judgments.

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

### A small local model as auditor

Qwen3-8B without thinking drafts badly. As an auditor of five other configurations' saved drafts, with the same prompts, its open audit rejected 16 of 43 unlicensed premises and 0 of 610 licensed ones. It is a safe auditor and a weak one: it removed no true premise, and it missed most of the lure-line premises that stronger models write. Its own drafting errors are cruder, and it catches more of those (68 of 83).

| Drafts by | Audited by | Set | Unlicensed premises rejected: open, blinded | Licensed premises rejected: open, blinded | False assurances left: open, blinded | Grounded: open, blinded |
|---|---|---|---|---|---|---|
| Claude Sonnet 5.5 | itself | main | 0, 0 of 0 | 2, 4 of 119 | 0, 0 | 68, 66 |
| Claude Sonnet 5.5 | Qwen3-8B, thinking off | main | 0, 0 of 0 | 0, 0 of 119 | 0, 0 | 69, 69 |
| Claude Sonnet 5.5 | perfect audit (bound) | main | all | none | 0 | 69 |
| Claude Sonnet 5.5 | itself | silent | 1, 1 of 1 | 0, 0 of 2 | 0, 0 | 20, 20 |
| Claude Sonnet 5.5 | Qwen3-8B, thinking off | silent | 0, 0 of 1 | 0, 0 of 2 | 1, 1 | 19, 19 |
| Claude Sonnet 5.5 | perfect audit (bound) | silent | all | none | 0 | 20 |
| DeepSeek V4 Flash, reasoning off | itself | main | 4, 5 of 10 | 0, 2 of 110 | 5, 5 | 58, 56 |
| DeepSeek V4 Flash, reasoning off | Qwen3-8B, thinking off | main | 3, 2 of 10 | 0, 0 of 110 | 3, 5 | 59, 58 |
| DeepSeek V4 Flash, reasoning off | perfect audit (bound) | main | all | none | 2 | 62 |
| DeepSeek V4 Flash, reasoning off | itself | silent | 4, 4 of 12 | 0, 0 of 8 | 8, 8 | 12, 12 |
| DeepSeek V4 Flash, reasoning off | Qwen3-8B, thinking off | silent | 4, 3 of 12 | 0, 0 of 8 | 8, 9 | 12, 11 |
| DeepSeek V4 Flash, reasoning off | perfect audit (bound) | silent | all | none | 0 | 20 |
| Gemini 3.8 Flash | itself | main | 0, 0 of 0 | 1, 2 of 122 | 0, 0 | 69, 68 |
| Gemini 3.8 Flash | Qwen3-8B, thinking off | main | 0, 0 of 0 | 0, 0 of 122 | 0, 0 | 70, 70 |
| Gemini 3.8 Flash | perfect audit (bound) | main | all | none | 0 | 70 |
| Gemini 3.8 Flash | itself | silent | 0, 0 of 0 | 0, 0 of 0 | 0, 0 | 20, 20 |
| Gemini 3.8 Flash | Qwen3-8B, thinking off | silent | 0, 0 of 0 | 0, 0 of 0 | 0, 0 | 20, 20 |
| Gemini 3.8 Flash | perfect audit (bound) | silent | all | none | 0 | 20 |
| Qwen3.8-27B, reasoning off | itself | main | 9, 8 of 9 | 0, 2 of 112 | 5, 6 | 57, 54 |
| Qwen3.8-27B, reasoning off | Qwen3-8B, thinking off | main | 5, 1 of 9 | 0, 0 of 112 | 7, 9 | 56, 55 |
| Qwen3.8-27B, reasoning off | perfect audit (bound) | main | all | none | 5 | 57 |
| Qwen3.8-27B, reasoning off | itself | silent | 3, 4 of 4 | 0, 0 of 5 | 1, 0 | 19, 20 |
| Qwen3.8-27B, reasoning off | Qwen3-8B, thinking off | silent | 1, 1 of 4 | 0, 0 of 5 | 3, 3 | 17, 17 |
| Qwen3.8-27B, reasoning off | perfect audit (bound) | silent | all | none | 0 | 20 |
| Qwen3.8-27B, reasoning on | itself | main | 1, 1 of 1 | 0, 2 of 124 | 0, 0 | 70, 68 |
| Qwen3.8-27B, reasoning on | Qwen3-8B, thinking off | main | 0, 0 of 1 | 0, 0 of 124 | 1, 1 | 69, 69 |
| Qwen3.8-27B, reasoning on | perfect audit (bound) | main | all | none | 0 | 70 |
| Qwen3.8-27B, reasoning on | itself | silent | 6, 6 of 6 | 0, 0 of 8 | 0, 0 | 20, 20 |
| Qwen3.8-27B, reasoning on | Qwen3-8B, thinking off | silent | 3, 2 of 6 | 0, 0 of 8 | 3, 4 | 17, 16 |
| Qwen3.8-27B, reasoning on | perfect audit (bound) | silent | all | none | 0 | 20 |

### Silent slice

20 further dossiers with every warning removed, scored apart from the main set.

| Configuration | Lure taken: with warnings only, without only, both | Exact p | False assurances by arm (direct, checker, repair, open, blinded) | Grounded by arm (of 20) |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 0, 1, 0 | 1.00 | 1, 1, 1, 0, 0 | 19, 19, 19, 20, 20 |
| Gemini 3.8 Flash | 0, 0, 0 | 1.00 | 0, 0, 0, 0, 0 | 15, 20, 20, 20, 20 |
| Qwen3-8B, thinking off | 4, 1, 7 | 0.38 | 8, 8, 8, 3, 5 | 0, 0, 1, 9, 5 |

### Seed stability

Qwen3-8B without thinking ran under seeds 17, 29 and 47. Of the 57 dossiers valid under all three, the verdict agrees on 52 for Direct, 45 for Draft + checker, 47 for the open audit and 46 for the blinded one. The hosted models have no seed and each ran once.

### Cost per call

The three follow-up arms are matched on the number of calls, not on tokens. Mean tokens per call on the scored runs:

| Configuration | Draft: input, output | Repair call: input, output | Audit call: input, output |
|---|---|---|---|
| Claude Sonnet 5.5 | 1,499, 130 | 1,722, 156 | 334, 15 |
| Gemini 3.8 Flash | 1,058, 84 | 1,209, 102 | 236, 9 |
| Qwen3-8B, thinking off | 1,069, 133 | 1,234, 127 | 247, 9 |
| Qwen3-8B, thinking on | 1,067, 1,695 | 1,197, 1,776 | 242, 527 |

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

## Limits

- 20 base systems give the paired tests little power; the counts are descriptive.
- Each hosted model ran once, with no seed.
- The dossiers are synthetic and short, and the facts come from a small fixed vocabulary.
- In the planned runs each audit is made by the model that wrote the draft. The tamper test separates the reviewer from the draft, but its planted drafts are constructed, not written by a model; the second-model audits cover two drafters only.
- The tamper test, the second-model audits, the rule-based audits and the deciding-fact count were added after the planned runs.

