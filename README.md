# The Missing Premise

A solver can prove that a security claim follows from a set of premises. It cannot tell whether the records state those premises. This project measures that gap on short evidence dossiers and tests a cheap control for it: audit only the premises the proof depends on, each against the one line it cites.

Built during the Apart Research and Security Level 5 Threat Intelligence & Threat Modelling Hackathon. Nothing in this repository predates the sprint.

## The problem

Layered controls depend on independence claims: two encryptors from different makers, two approvers in different reporting chains, two supply routes with different upstream sources. A language model can read the records and a solver can check the reasoning, but the solver checks only what it is given.

One case from the main set (dossier Aspen, Qwen3-8B without thinking; all records are fictional):

| Step | What happened |
|---|---|
| Question | If any one upstream source is lost, does at least one of the two supply routes, A and B, remain available? |
| The records | R1.2: "Entry A carries source code U." No line states B's source. R2.2: "The two contracts carry different market names. This schedule covers purchasing terms and excludes the component-origin ledger." |
| The model's draft | A's source is U (citing R1.2). B's source is V (citing R2.2). Verdict: supported. |
| The solver | Accepts. With both premises only one assignment is possible, and the claim holds in it. |
| What is open | The records allow B = V (a route survives any loss) and B = U (losing U takes both). |
| Re-reading the whole dossier | The model returned the same answer twice. |
| Auditing the cited line | Asked only whether R2.2 states that B's source is V, the model said no. The premise was deleted and the solver returned undetermined, the correct verdict. |
| Decision | Withhold the sign-off and request B's entry in the component-origin ledger. |

A solver-accepted "supported" that the records do not justify is called a *false assurance* here.

## Method

- **Dossiers with solver-fixed answers.** 90 short fictional dossiers across the five SL5 security streams. Each of 20 systems appears in variants that differ in one line, so that the records support the claim, refute it or leave it undetermined; ten systems add a variant with conflicting records, and 20 silent twins remove every warning. Two independent checkers (exhaustive enumeration and Z3) fix each answer, and a key records what each line states.
- **Five arms from one draft.** A model returns premises, each citing one line, and a verdict.

  | Arm | Where the final verdict comes from |
  |---|---|
  | Direct | The model's own verdict |
  | Checker | The solver, run on the draft's cited premises |
  | Repair | The solver, after the model re-reads the whole dossier and revises its draft |
  | Open audit | The solver, after deleting each screened premise that the model judges unsupported by its cited line; the auditor also sees the question |
  | Blind audit | The same, without the question |

- **Which premises are audited.** Only those in some minimal proof. Auditing that set provably gives the same verdict as auditing every premise ([proof](docs/usage.md#which-premises-are-audited)).
- **Two follow-up tests.** A planted-error test gives every model the same 40 drafts, each with one unsupported premise that the solver accepts. A reviewer-substitution test has one model audit another model's saved drafts.

## Findings

Seven model configurations were scored: Claude Sonnet 5.5, Gemini 3.8 Flash and Qwen3-8B with thinking off and on (planned), then Qwen3.8-27B with reasoning off and on and DeepSeek V4 Flash (exploratory).

1. **A solver-checked claim can be a false assurance.** With Qwen3-8B (thinking off), 22 of the 28 claims the checker accepted as supported were false assurances; with thinking on, 6 of 20. Claude and Gemini made none on the main set. The planned comparisons between review methods were not significant.
2. **Checking the cited line removed false assurances that re-reading kept.** Of those 22, Repair grounded 1, the model's own open audit 8 and its blind audit 6. With Claude or Gemini as the auditor, 10 were grounded and 4 remained, which is exactly what a perfect audit achieves.

   ![What became of the 22 false assurances](docs/figures/fig_outcomes.png)

3. **Some false assurances are invisible to any line audit.** The 4 that remain are on dossiers with conflicting records. Every premise left in the proof is correctly cited; the error is an active record that the proof leaves out. That needs a different check: which active lines does the proof not use?
4. **On identical planted errors, line audits corrected more than re-reading.** Over seven configurations, Repair corrected 174 of 280 planted drafts, the open audit 245 and the blind audit 251. With the warnings removed, Blind beat Repair for four configurations after Holm's adjustment. For Claude and Gemini the gap was three dossiers each and not significant.

   ![Planted errors corrected by each review](docs/figures/fig_tamper.png)

5. **Hiding the question from the auditor did not help.** On Qwen3-8B's own drafts the blind audit rejected fewer unsupported premises than the open one (54 against 68 of 83).

Limits: the dossiers are synthetic, short and regular; 20 systems give the planned tests little power; Claude and Gemini ran once each; the follow-up tests were added after the planned runs. [docs/results.md](docs/results.md) has every table, including the exploratory runs and what did not work.

## Setup

Requires Python 3.10 or newer.

```shell
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Reproduce the results

Every model reply is stored in the repository, so the results regenerate offline with no API key and no GPU.

```shell
python -m missing_premise replay     # verify the reference answers; rules baseline and SC-29 example
python -m missing_premise score --case qwen-off Aspen undetermined    # main set, silent slice, the case above
python -m missing_premise score --settings config/exploratory.json --runs runs-exploratory --results results/exploratory
python -m missing_premise tamper     # planted-error test
python -m missing_premise cross      # one model auditing another's drafts
pytest                               # includes byte-for-byte checks of the committed results
```

| Path | Contents |
|---|---|
| `data/` | Dossiers and the reference key (main set, silent slice, development set, tamper set, SC-29 example) |
| `runs*/` | Saved model replies, one JSON line per request |
| `results/` | Scores computed from those replies |
| `src/missing_premise/` | Checkers, screen, pipeline, scoring and the command-line tool |
| `docs/` | [Full results](docs/results.md) and [usage and reference](docs/usage.md), including how to collect new replies |
