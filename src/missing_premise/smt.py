"""Independent Z3 encoding of the evidence model in logic.py."""

import z3

from missing_premise.logic import GROUPS, VERDICTS, unique


def queries(scope, facts):
    primary = scope["axis"]
    other = scope["other_axis"]
    hubs = scope["hubs"]
    channels = scope["channels"]
    lines = []

    def declare(name, size):
        lines.append(f"(declare-const {name} Int)")
        lines.append(f"(assert (and (<= 0 {name}) (< {name} {size})))")

    for node in (hubs or channels) + scope["aux_nodes"]:
        declare(f"{primary}_{node}", len(scope["domains"]))
    if hubs:
        for channel in channels:
            declare(f"ptr_{channel}", len(hubs))
    if other:
        for node in ("A", "B"):
            declare(f"{other}_{node}", 2)

    def term(axis, entity):
        if entity in GROUPS:
            return str(GROUPS.index(entity))
        if axis == primary and hubs and entity in channels:
            expr = f"{primary}_{hubs[-1]}"
            for index in reversed(range(len(hubs) - 1)):
                expr = f"(ite (= ptr_{entity} {index}) {primary}_{hubs[index]} {expr})"
            return expr
        return f"{axis}_{entity}"

    for op, axis, left, right in unique(facts):
        if op == "DEP":
            lines.append(f"(assert (= ptr_{left} {hubs.index(right)}))")
        else:
            relation = "=" if op == "EQ" else "distinct"
            lines.append(f"(assert ({relation} {term(axis, left)} {term(axis, right)}))")

    if scope["property"] == "availability":
        limit = len(channels) - scope["threshold"]
        bounds = []
        for lost in range(len(scope["domains"])):
            hit = " ".join(f"(ite (= {term(primary, c)} {lost}) 1 0)" for c in channels)
            bounds.append(f"(<= (+ {hit}) {limit})")
        claim = "(and " + " ".join(bounds) + ")"
    else:
        claim = f"(distinct {term(primary, 'A')} {term(primary, 'B')})"
        if other:
            claim = f"(and {claim} (distinct {term(other, 'A')} {term(other, 'B')}))"
    return ["\n".join([*lines, f"(assert {side})"]) for side in (claim, f"(not {claim})")]


def satisfiable(script):
    solver = z3.Solver()
    solver.from_string(script)
    result = str(solver.check())
    if result not in ("sat", "unsat"):
        raise ValueError(f"unexpected solver status: {result}")
    return result == "sat"


def verdict(scope, facts):
    return VERDICTS[tuple(satisfiable(query) for query in queries(scope, facts))]
