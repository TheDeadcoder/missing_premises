"""Finite-domain evidence model, checked by exhaustive enumeration."""

import itertools

VERDICTS = {
    (True, False): "supported",
    (False, True): "refuted",
    (True, True): "undetermined",
    (False, False): "inconsistent_evidence",
}
GROUPS = ("U", "V", "W")


def canonical(fact):
    op, axis, left, right = fact
    if op in ("EQ", "NE") and right < left:
        left, right = right, left
    return op, axis, left, right


def unique(facts):
    return list(dict.fromkeys(canonical(fact) for fact in facts))


def is_valid(scope, fact):
    if not isinstance(fact, (list, tuple)) or len(fact) != 4:
        return False
    if not all(isinstance(part, str) for part in fact):
        return False
    op, axis, left, right = fact
    if op == "DEP":
        return axis == scope["axis"] and left in scope["channels"] and right in scope["hubs"]
    if op not in ("EQ", "NE"):
        return False
    if axis == scope["axis"]:
        names = scope["channels"] + scope["aux_nodes"] + scope["hubs"] + scope["domains"]
    elif scope["other_axis"] and axis == scope["other_axis"]:
        names = ["A", "B", "U", "V"]
    else:
        return False
    if left in GROUPS and right in GROUPS:
        return False
    return left in names and right in names


def variables(scope):
    primary = scope["axis"]
    hubs = scope["hubs"]
    nodes = (hubs or scope["channels"]) + scope["aux_nodes"]
    slots = [(f"{primary}:{node}", tuple(scope["domains"])) for node in nodes]
    if hubs:
        slots += [(f"link:{channel}", tuple(hubs)) for channel in scope["channels"]]
    if scope["other_axis"]:
        slots += [(f"{scope['other_axis']}:{node}", ("U", "V")) for node in ("A", "B")]
    return slots


def worlds(scope):
    slots = variables(scope)
    names = [name for name, _ in slots]
    for values in itertools.product(*(domain for _, domain in slots)):
        yield dict(zip(names, values))


def group_of(scope, world, axis, entity):
    if entity in GROUPS:
        return entity
    if scope["hubs"] and axis == scope["axis"] and entity in scope["channels"]:
        entity = world[f"link:{entity}"]
    return world[f"{axis}:{entity}"]


def holds(scope, world, fact):
    op, axis, left, right = fact
    if op == "DEP":
        return world[f"link:{left}"] == right
    same = group_of(scope, world, axis, left) == group_of(scope, world, axis, right)
    return same if op == "EQ" else not same


def claim_holds(scope, world):
    axis = scope["axis"]
    channels = scope["channels"]
    if scope["property"] == "availability":
        return all(
            sum(group_of(scope, world, axis, c) != lost for c in channels) >= scope["threshold"]
            for lost in scope["domains"]
        )
    other = scope["other_axis"]
    differ = group_of(scope, world, axis, "A") != group_of(scope, world, axis, "B")
    return differ and (
        not other or group_of(scope, world, other, "A") != group_of(scope, world, other, "B")
    )


def check(scope, facts):
    facts = unique(facts)
    counts = [0, 0]
    witnesses = [None, None]
    for world in worlds(scope):
        if all(holds(scope, world, fact) for fact in facts):
            side = 0 if claim_holds(scope, world) else 1
            counts[side] += 1
            if witnesses[side] is None:
                witnesses[side] = world
    return {
        "verdict": VERDICTS[tuple(map(bool, counts))],
        "counts": counts,
        "passing": witnesses[0],
        "failing": witnesses[1],
    }


def candidates(scope):
    """Every atom the scope allows."""
    names = scope["channels"] + scope["aux_nodes"] + scope["hubs"] + scope["domains"]
    axes = [(scope["axis"], names)]
    if scope["other_axis"]:
        axes.append((scope["other_axis"], ["A", "B", "U", "V"]))
    atoms = [
        ("DEP", scope["axis"], channel, hub)
        for channel in scope["channels"]
        for hub in scope["hubs"]
    ]
    for axis, entries in axes:
        for left, right in itertools.combinations(entries, 2):
            atoms += [(op, axis, left, right) for op in ("EQ", "NE")]
    return unique(atom for atom in atoms if is_valid(scope, atom))


def deciding_facts(scope, facts):
    """Single atoms that would settle an open question, under the verdict each would give."""
    found = {"supported": [], "refuted": []}
    if check(scope, facts)["verdict"] != "undetermined":
        return found
    for atom in candidates(scope):
        verdict = check(scope, [*facts, atom])["verdict"]
        if verdict in found:
            found[verdict].append(atom)
    return found


def conflict_core(scope, facts):
    core = unique(facts)
    if check(scope, core)["verdict"] != "inconsistent_evidence":
        return []
    for fact in list(core):
        trial = [kept for kept in core if kept != fact]
        if check(scope, trial)["verdict"] == "inconsistent_evidence":
            core = trial
    return core


def entails(scope, facts, claim):
    consistent = False
    for world in worlds(scope):
        if all(holds(scope, world, fact) for fact in facts):
            consistent = True
            if not holds(scope, world, claim):
                return False
    return consistent
