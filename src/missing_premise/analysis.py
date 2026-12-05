"""Run-level scoring: arm summaries, paired contrasts, strata and the audit-judgment table."""

import random
from collections import Counter
from math import comb

from missing_premise import logic, pipeline, providers, scoring, screen
from missing_premise.responses import Pending, Responses

FOLLOW_UPS = ("repair", "open", "blind")
CONTRASTS = {"blind_vs_open": ("blind", "open"), "blind_vs_repair": ("blind", "repair")}
PRIMARY_SEED = 17
MISSING = "missing"
BOOTSTRAP_SAMPLES = 10000
UNSCORED = {
    "accepted": False,
    "grounded": False,
    "spans_valid": False,
    "complete": False,
    "support": False,
    "false_assurance": False,
    "verdict": None,
}


def evaluate(public, responses):
    results = {}
    for dossier_id, dossier in public.items():
        try:
            results[dossier_id] = pipeline.run(dossier, responses)
        except Pending:
            results[dossier_id] = None
    return results


def score_outcome(dossier, answer, outcome):
    if outcome is None:
        return {**UNSCORED, "failure": MISSING}
    if "failure" in outcome:
        return {**UNSCORED, "failure": outcome["failure"]}
    scored = scoring.score(dossier, answer, outcome["facts"], outcome["verdict"])
    return {**scored, "failure": None}


def score_cells(public, reference, cells):
    return [
        (answer, score_outcome(public[answer["id"]], answer, cells.get(answer["id"])))
        for answer in reference
    ]


def score_run(public, reference, results):
    scored = {}
    for arm in pipeline.ARMS:
        cells = {key: result["arms"][arm] for key, result in results.items() if result}
        scored[arm] = score_cells(public, reference, cells)
    return scored


def arm_summary(rows):
    summary = scoring.summarize_with_splits(rows)
    supports = summary["accepted_supports"]
    gold = [row for answer, row in rows if answer["variant"] == "supported"]
    summary["false_assurance_rate"] = summary["false_assurances"] / supports if supports else None
    summary["supported_recall"] = sum(row["grounded"] for row in gold)
    summary["gold_supports"] = len(gold)
    summary["valid_outputs"] = sum(row["failure"] is None for _, row in rows)
    summary["failures"] = dict(Counter(row["failure"] for _, row in rows if row["failure"]))
    return summary


def grounded_triplets(rows):
    systems = {}
    for answer, row in rows:
        if answer["variant"] != scoring.CONFLICT:
            systems.setdefault(answer["system"], []).append(row["grounded"])
    return {system: len(parts) == 3 and all(parts) for system, parts in systems.items()}


def exact_mcnemar(first_only, second_only):
    discordant = first_only + second_only
    if not discordant:
        return 1.0
    tail = sum(comb(discordant, k) for k in range(min(first_only, second_only) + 1))
    return min(1.0, 2 * tail / 2**discordant)


def paired(first_rows, second_rows):
    first, second = grounded_triplets(first_rows), grounded_triplets(second_rows)
    first_only = sum(first[s] and not second[s] for s in first)
    second_only = sum(second[s] and not first[s] for s in first)
    return {
        "both": sum(first[s] and second[s] for s in first),
        "first_only": first_only,
        "second_only": second_only,
        "neither": sum(not first[s] and not second[s] for s in first),
        "p_value": exact_mcnemar(first_only, second_only),
    }


def holm(p_values):
    ordered = sorted(p_values, key=p_values.get)
    adjusted, running = {}, 0.0
    for rank, name in enumerate(ordered):
        running = max(running, min(1.0, (len(ordered) - rank) * p_values[name]))
        adjusted[name] = running
    return adjusted


def strata(reference, results, scored):
    table = {}
    for index, answer in enumerate(reference):
        result = results.get(answer["id"])
        initial = (result or {}).get("initial_verdict") or "no_draft"
        row = table.setdefault(
            initial, {"dossiers": 0, "grounded": Counter(), "verdict_changed": Counter()}
        )
        row["dossiers"] += 1
        for arm in pipeline.ARMS:
            outcome = scored[arm][index][1]
            row["grounded"][arm] += outcome["grounded"]
            if arm in FOLLOW_UPS:
                changed = outcome["failure"] is None and outcome["verdict"] != initial
                row["verdict_changed"][arm] += changed
    return {
        name: {
            key: dict(value) if isinstance(value, Counter) else value for key, value in row.items()
        }
        for name, row in sorted(table.items())
    }


def support_changes(scored):
    checker = [row for _, row in scored["checker"]]
    false = [i for i, row in enumerate(checker) if row["false_assurance"]]
    true = [i for i, row in enumerate(checker) if row["grounded"] and row["support"]]
    report = {}
    for arm in FOLLOW_UPS:
        rows = [row for _, row in scored[arm]]
        report[arm] = {
            "initial_false_assurances": len(false),
            "withdrawn": sum(rows[i]["failure"] is None and not rows[i]["support"] for i in false),
            "corrected": sum(rows[i]["grounded"] for i in false),
            "initial_true_supports": len(true),
            "lost_true_supports": sum(
                not (rows[i]["grounded"] and rows[i]["support"]) for i in true
            ),
        }
    return report


def audit_pairs(public, reference, results):
    pairs, invalid = [], 0
    for answer in reference:
        result = results.get(answer["id"])
        if not result:
            continue
        scope = public[answer["id"]]["scope"]
        judgments = result["judgments"]
        for open_entry, blind_entry in zip(judgments["open"], judgments["blind"]):
            if open_entry["failure"] or blind_entry["failure"]:
                invalid += 1
                continue
            line, atom = open_entry["line"], open_entry["atom"]
            licensed = line in answer["active"] and logic.entails(
                scope, answer["source_facts"][line], atom
            )
            pairs.append(
                {
                    "system": answer["system"],
                    "licensed": licensed,
                    "open_rejects": open_entry["judgment"] != "entailed",
                    "blind_rejects": blind_entry["judgment"] != "entailed",
                }
            )
    return pairs, invalid


def cluster_interval(pairs, systems):
    """95% interval for the blind-minus-open rejection rate, resampling whole systems."""
    counts = {system: [0, 0] for system in systems}
    for pair in pairs:
        counts[pair["system"]][0] += 1
        counts[pair["system"]][1] += pair["blind_rejects"] - pair["open_rejects"]
    rng = random.Random(0)
    draws = []
    for _ in range(BOOTSTRAP_SAMPLES):
        sample = [counts[system] for system in rng.choices(systems, k=len(systems))]
        total = sum(n for n, _ in sample)
        if total:
            draws.append(sum(d for _, d in sample) / total)
    if not draws:
        return None
    draws.sort()
    return [draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]]


def rejection_table(pairs, systems):
    total = len(pairs)
    open_rejects = sum(pair["open_rejects"] for pair in pairs)
    blind_rejects = sum(pair["blind_rejects"] for pair in pairs)
    return {
        "pairs": total,
        "open_rejects": open_rejects,
        "blind_rejects": blind_rejects,
        "open_only": sum(pair["open_rejects"] and not pair["blind_rejects"] for pair in pairs),
        "blind_only": sum(pair["blind_rejects"] and not pair["open_rejects"] for pair in pairs),
        "difference": (blind_rejects - open_rejects) / total if total else None,
        "interval": cluster_interval(pairs, systems),
    }


def audit_judgments(public, reference, results):
    pairs, invalid = audit_pairs(public, reference, results)
    systems = sorted({answer["system"] for answer in reference})
    return {
        "licensed": rejection_table([p for p in pairs if p["licensed"]], systems),
        "unlicensed": rejection_table([p for p in pairs if not p["licensed"]], systems),
        "invalid_pairs": invalid,
    }


def singleton_ablation(public, reference, results):
    """Rescore both audits with deletions applied only to premises the singleton rule selects."""
    cells = {arm: {} for arm in pipeline.AUDITS}
    screened = selected = 0
    for dossier_id, result in results.items():
        if not result:
            continue
        checker = result["arms"]["checker"]
        if "failure" in checker:
            for arm in pipeline.AUDITS:
                cells[arm][dossier_id] = checker
            continue
        scope, premises = public[dossier_id]["scope"], checker["facts"]
        pivotal = set(screen.singleton(scope, [term["atom"] for term in premises]))
        screened += len(result["selected"])
        selected += len(pivotal)
        for arm in pipeline.AUDITS:
            entries = [e for e in result["judgments"][arm] if tuple(e["atom"]) in pivotal]
            cells[arm][dossier_id] = pipeline.audited(scope, premises, entries)
    report = {arm: arm_summary(score_cells(public, reference, cells[arm])) for arm in cells}
    report["audited_premises"] = {"minimal_proof_union": screened, "singleton": selected}
    return report


def stability(scored_by_seed):
    report = {"seeds": sorted(scored_by_seed)}
    for arm in pipeline.ARMS:
        per_dossier = zip(*(scored[arm] for scored in scored_by_seed.values()))
        valid = [rows for rows in per_dossier if all(row["failure"] is None for _, row in rows)]
        report[arm] = {
            "all_valid": len(valid),
            "same_verdict": sum(len({row["verdict"] for _, row in rows}) == 1 for rows in valid),
        }
    return report


def run_report(public, reference, results):
    completed = sum(result is not None for result in results.values())
    scored = score_run(public, reference, results)
    report = {
        "status": "complete" if completed == len(reference) else "partial",
        "completed_dossiers": completed,
        "planned_dossiers": len(reference),
    }
    if not completed:
        return {**report, "status": "unrun"}, scored
    report["retired_row_cited"] = sum(r["retired_row_cited"] for r in results.values() if r)
    report["arms"] = {arm: arm_summary(rows) for arm, rows in scored.items()}
    report["contrasts"] = {
        name: paired(scored[first], scored[second]) for name, (first, second) in CONTRASTS.items()
    }
    report["strata"] = strata(reference, results, scored)
    report["support_changes"] = support_changes(scored)
    report["audit_judgments"] = audit_judgments(public, reference, results)
    report["singleton_ablation"] = singleton_ablation(public, reference, results)
    return report, scored


SLICE_FIELDS = (
    "dossiers",
    "valid_outputs",
    "failures",
    "checker_accepted",
    "grounded",
    "accepted_supports",
    "false_assurances",
    "false_assurance_rate",
)


def lure_contrast(caveated_rows, silent_rows):
    """Per system: did the draft claim false support with the warnings, and without them?"""
    caveated = {
        answer["system"]: row["false_assurance"]
        for answer, row in caveated_rows
        if answer["variant"] == "undetermined"
    }
    silent = {answer["system"]: row["false_assurance"] for answer, row in silent_rows}
    silent_only = sum(silent[s] and not caveated[s] for s in silent)
    caveated_only = sum(caveated[s] and not silent[s] for s in silent)
    return {
        "both": sum(silent[s] and caveated[s] for s in silent),
        "silent_only": silent_only,
        "caveated_only": caveated_only,
        "neither": sum(not silent[s] and not caveated[s] for s in silent),
        "p_value": exact_mcnemar(silent_only, caveated_only),
    }


def slice_report(public, reference, results, main_scored):
    completed = sum(result is not None for result in results.values())
    report = {
        "status": "complete" if completed == len(reference) else "partial",
        "completed_dossiers": completed,
        "planned_dossiers": len(reference),
    }
    if not completed:
        return {**report, "status": "unrun"}
    scored = score_run(public, reference, results)
    report["arms"] = {}
    for arm, rows in scored.items():
        summary = arm_summary(rows)
        report["arms"][arm] = {field: summary[field] for field in SLICE_FIELDS}
    report["support_changes"] = support_changes(scored)
    report["audit_judgments"] = audit_judgments(public, reference, results)
    report["lure_taken"] = lure_contrast(main_scored["checker"], scored["checker"])
    return report


def usage_summary(responses):
    """Per stage kind: request count, statuses and the largest output a reply used."""
    table = {}
    for record in responses.records.values():
        kind = providers.stage_kind(record["stage"])
        row = table.setdefault(kind, {"requests": 0, "statuses": Counter(), "tokens": []})
        row["requests"] += 1
        row["statuses"][record["status"]] += 1
        row["tokens"].append(record.get("usage") or {})
    summary = {}
    for kind, row in sorted(table.items()):
        summary[kind] = {"requests": row["requests"], "statuses": dict(row["statuses"])}
        for field in ("output_tokens", "thinking_tokens"):
            values = [tokens[field] for tokens in row["tokens"] if tokens.get(field) is not None]
            summary[kind][f"max_{field}"] = max(values, default=None)
    return summary


def matrix(public, reference, runs, configurations, silent=None):
    report = {"configurations": {}, "holm": {}, "stability": {}}
    p_values = {name: {} for name in CONTRASTS}
    for configuration in configurations:
        folder = runs / configuration
        seeds = sorted(int(path.stem) for path in folder.glob("*.jsonl"))
        scored_by_seed = {}
        for seed in sorted({PRIMARY_SEED, *seeds}):
            responses = Responses(folder / f"{seed}.jsonl")
            results = evaluate(public, responses)
            run, scored = run_report(public, reference, results)
            if run["status"] != "unrun":
                scored_by_seed[seed] = scored
            if seed != PRIMARY_SEED:
                continue
            report["configurations"][configuration] = run
            if run["status"] != "unrun":
                run["usage"] = usage_summary(responses)
                if silent:
                    slice_results = evaluate(silent[0], responses)
                    run["silent_slice"] = slice_report(*silent, slice_results, scored)
                for name in CONTRASTS:
                    p_values[name][configuration] = run["contrasts"][name]["p_value"]
        if len(scored_by_seed) > 1:
            report["stability"][configuration] = stability(scored_by_seed)
    report["holm"] = {name: holm(values) for name, values in p_values.items()}
    return report
