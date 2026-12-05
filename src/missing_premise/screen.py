"""Selecting the premises whose audit can change a verdict."""

from missing_premise import logic


def _submasks(mask):
    part = mask
    while True:
        yield part
        if part == 0:
            return
        part = (part - 1) & mask


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _pick(atoms, mask):
    return [atom for index, atom in enumerate(atoms) if mask >> index & 1]


def minimal_proofs(scope, facts):
    """Smallest premise sets that still rule out a side the full draft rules out."""
    atoms = logic.unique(facts)
    full = (1 << len(atoms)) - 1
    open_sides = {
        mask: [count > 0 for count in logic.check(scope, _pick(atoms, mask))["counts"]]
        for mask in _submasks(full)
    }
    proofs = set()
    for side in (0, 1):
        if open_sides[full][side]:
            continue
        for part in _submasks(full):
            closed = not open_sides[part][side]
            if closed and all(open_sides[part ^ bit][side] for bit in _bits(part)):
                proofs.add(part)
    return [_pick(atoms, mask) for mask in sorted(proofs)]


def minimal_proof_union(scope, facts):
    selected = {atom for proof in minimal_proofs(scope, facts) for atom in proof}
    return [atom for atom in logic.unique(facts) if atom in selected]


def singleton(scope, facts):
    atoms = logic.unique(facts)
    before = logic.check(scope, atoms)["verdict"]
    return [
        atom
        for index, atom in enumerate(atoms)
        if logic.check(scope, atoms[:index] + atoms[index + 1 :])["verdict"] != before
    ]
