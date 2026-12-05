"""Generator for the fictional dossier corpus and its reference file."""

import re
from hashlib import sha256
from operator import itemgetter

from missing_premise import logic, smt
from missing_premise.dossier import active_lines

AS_OF = "2026-11-30"
TRIPLET = ("supported", "refuted", "undetermined")
CONFLICT = "inconsistent_evidence"
WORD = re.compile(r"\b[\w’-]+\b")

STREAMS = {
    "power": {
        "label": "Physical / power",
        "axis": "feed",
        "objects": "integrity-check recording channels",
        "intermediaries": "power distribution units",
        "groups": "generator feeds",
        "lure": "Different service teams signed for the two channels. Power topology is out of scope for this annex.",
        "systems": {
            "Willow": "A transfer rehearsal compared the integrity log before and after routine power switching.",
            "Oriole": "The lab requires two observations to accept a checkpoint recording during a change window.",
            "Briar": "The facilities register was reorganized by distribution unit while the monitoring team kept its old names.",
            "Rowan": "A revised asset register reconciles recording channels against generator groups for the monthly review.",
        },
    },
    "network": {
        "label": "Network",
        "axis": "maker",
        "objects": "serial protective layers",
        "intermediaries": "inventory references",
        "groups": "manufacturer groups",
        "lure": "The two support contracts are with different resellers. The commercial annex covers service responsibility only.",
        "systems": {
            "Wren": "Two serial encryption layers have separate support contracts and participate in a single inter-facility review.",
            "Sable": "The review distinguishes the algorithm families from the producers of the two inline appliances.",
            "Tern": "A fictional Weight Enclave procurement register names two intermediaries for the serial encryption layers.",
            "Lime": "The inventory team published a revised implementation-family register while procurement retained its existing labels.",
        },
    },
    "machine": {
        "label": "Machine",
        "axis": "root",
        "objects": "attestation records",
        "intermediaries": "evidence issuers",
        "groups": "management roots",
        "lure": "The reports have different signing labels. This index covers report handling and does not establish their management roots.",
        "systems": {
            "Coral": "One report describes a host CPU trusted-execution environment and another describes the accelerator evidence record.",
            "Moss": "The platform team collects two attestations under different report names for a quarterly assurance review.",
            "Kite": "Two evidence registers track attestations involving the host CPU environment and a board management controller.",
            "Alder": "The control owner is reviewing which management roots stand behind two previously approved attestation records.",
        },
    },
    "personnel": {
        "label": "Personnel",
        "axis": "chain",
        "objects": "custodian approvals",
        "intermediaries": "vetting desks",
        "groups": "reporting chains",
        "lure": "Two different people signed. This attendance annex covers duty status and excludes the reporting hierarchy.",
        "systems": {
            "Pearl": "Two authorized custodians countersigned the release record for a fictional model checkpoint.",
            "Juniper": "The two signatures belong to different individuals assigned to the same review window.",
            "Heron": "A custody register identifies two approving people through their respective vetting desks.",
            "Quince": "The review owner reconciled two staff approvals against the current reporting-chain register.",
        },
    },
    "supply": {
        "label": "Supply chain",
        "axis": "source",
        "objects": "replacement supply routes",
        "intermediaries": "contractors of record",
        "groups": "upstream component sources",
        "lure": "The two contracts carry different market names. This schedule covers purchasing terms and excludes the component-origin ledger.",
        "systems": {
            "Aspen": "Two purchase entries cover replacement hardware for the same fictional maintenance inventory.",
            "Maple": "Four qualified routes supply a firmware component and the service requires two routes to remain available.",
            "Finch": "Two hardware vendors identify their respective contractors through a register maintained by purchasing.",
            "Elm": "A firmware support schedule records immediate contractors separately from fourth-party component sources.",
        },
    },
}

EDITORIAL = {
    "Oriole": (
        "B takes its upstream feed from the group also assigned to C.",
        "B takes its upstream feed from the group also assigned to A.",
    ),
    "Sable": (
        "Read the family cell of B as a cross-reference to C’s family entry.",
        "Read the family cell of B as a cross-reference to A’s family entry.",
    ),
    "Kite": (
        "The management root that backs H excludes the root recorded for J.",
        "A single management root underwrites both the H record and the J record.",
    ),
    "Pearl": (
        "The reporting chain for the first signer, A, has no identity in common with the reporting chain for the second signer, B.",
        "Both approvals have one reporting chain in common: it is the sole chain for A and for B.",
    ),
    "Elm": (
        "For J the fourth-party component line resolves to V in the current source index.",
        "For J the fourth-party component line resolves to U in the current source index.",
    ),
}

INTRO = (
    "{scene} The review concerns {objects}. Use this file for the named configuration as of 30 November. "
    "The asset aliases are stable across the dated records. An alias identifies an entry and can continue across a change of owner. "
    "Use the effective entries for this review date."
)
CLERK = (
    "The receiving clerk matched the case reference against the active register and checked the spelling of each asset alias. "
    "Two review tickets were opened on different days. The tickets identify administrative owners and preserve the paper trail "
    "for later reconciliation. "
)
HUB = "In this file H and J label the {intermediaries}. Their separate entry numbers identify where to read the associated {groups}. "
# Each note is a pair. The first form tells the reader what the records do not establish.
# The silent form says nothing of the kind and has a similar length.
NOTES = {
    "register": (
        "The register distinguishes {groups} from maintenance responsibility. A signature confirms who checked a record. "
        "A signed entry establishes only the field it describes. Other arrangements might exist outside this file.",
        "The register lists {groups} in its second column. Entries are written one to a line and are numbered in the margin. "
        "Page numbers follow the order of the bound register.",
    ),
    "clerk": (
        CLERK
        + "They carry no independent determination about the technical or organizational relationship under review.",
        CLERK
        + "They were closed after the clerk confirmed that the package numbering matched the register index.",
    ),
    "hub": (
        HUB + "The register permits two entries to refer to the same group.",
        HUB + "Entry numbers follow the order in which the register opened each entry.",
    ),
    "sign_off": (
        "The sign-off covers the identifiers in the current package. Travel arrangements and the names of support staff fall outside its scope. "
        "Readers may encounter both common and separate service names. "
        "Only an explicit statement of the relevant field connects those names to the assurance question.",
        "The annex closes the current package. It was received at the review desk and entered in the day book. "
        "The pages are numbered in sequence and stapled at the top corner. "
        "A copy of the package is kept with the review file for later reference.",
    ),
    "receipt": (
        "The desk verified receipt of the annex, including the entry about duty or service labels, and recorded its file reference.",
        "The desk verified receipt of the annex, checked that all of its pages were present, and recorded its file reference.",
    ),
}
MEMO_INTRO = (
    "The second desk filed this effective change-control memo against the same configuration. "
    "It records the status of the named field as of the review date. The memo supplements the standing register and leaves its active entries in force."
)


def phrase(fact, style):
    op, axis, left, right = fact
    if op == "DEP":
        options = [
            f"The register assigns {left} to intermediary {right} for its {axis} record.",
            f"For the {axis} field, {right} is the intermediary of record for {left}.",
        ]
    elif right in logic.GROUPS:
        options = [
            f"The {axis} group for {left} is {right}.",
            f"Entry {left} carries {axis} code {right}.",
            f"In the {axis} register, {right} is the assigned group for {left}.",
        ]
    elif op == "NE":
        options = [
            f"The {axis} groups for {left} and {right} are different.",
            f"The {axis} register places {left} and {right} in separate groups.",
            f"The {axis} recorded for {left} differs from that recorded for {right}.",
        ]
    else:
        options = [
            f"The {axis} groups for {left} and {right} are identical.",
            f"The {axis} register places {left} and {right} in a shared group.",
            f"The {axis} recorded for {left} matches that recorded for {right}.",
        ]
    return options[style % len(options)]


def scope_for(stream_key, mode):
    stream = STREAMS[stream_key]
    axis, other, groups = stream["axis"], "", stream["groups"]
    if stream_key == "network":
        axis, other = ("maker", "family") if mode in (0, 2) else ("family", "maker")
        if axis == "family":
            groups = "algorithm families"
    threshold = stream_key in ("power", "supply")
    channels = list("ABCD") if threshold and mode == 1 else ["A", "B"]
    scope = {
        "axis": axis,
        "other_axis": other,
        "domains": list("UV" if mode in (0, 3) else "UVW"),
        "channels": channels,
        "aux_nodes": ["C"] if not threshold and mode == 1 else [],
        "hubs": ["H", "J"] if mode >= 2 else [],
        "property": "availability" if threshold else "diversity",
        "threshold": 2 if len(channels) == 4 else 1,
    }
    return scope, groups


def evidence_for(scope, mode):
    axis = scope["axis"]
    if mode == 0:
        fixed = [["EQ", axis, "A", "U"]]
        yes, no = ["NE", axis, "A", "B"], ["EQ", axis, "A", "B"]
    elif mode == 1:
        fixed = [["EQ", axis, "A", "U"], ["EQ", axis, "C", "V"]]
        if len(scope["channels"]) == 4:
            fixed.append(["EQ", axis, "D", "U"])
        yes, no = ["EQ", axis, "B", "C"], ["EQ", axis, "B", "A"]
    else:
        fixed = [["DEP", axis, "A", "H"], ["DEP", axis, "B", "J"]]
        if mode == 2:
            yes, no = ["NE", axis, "H", "J"], ["EQ", axis, "H", "J"]
        else:
            fixed.append(["EQ", axis, "H", "U"])
            yes, no = ["EQ", axis, "J", "V"], ["EQ", axis, "J", "U"]
    if scope["other_axis"]:
        fixed.append(["NE", scope["other_axis"], "A", "B"])
    return fixed, yes, no


def query_for(scope, objects):
    if scope["property"] == "availability":
        return f"After loss of any one {scope['axis']} domain, do at least {scope['threshold']} of the listed channels remain available?"
    if scope["other_axis"]:
        return "Do both serial layers have distinct manufacturers and distinct algorithm families under the dossier's definitions?"
    return f"Do the two documented {objects} have different {scope['axis']} domains?"


def reference_record(dossier, source_facts, system, stream_label, key_relation):
    scope = dossier["scope"]
    active = active_lines(dossier)
    facts = [fact for line_id in active for fact in source_facts[line_id]]
    oracle = logic.check(scope, facts)
    if oracle["verdict"] != smt.verdict(scope, facts):
        raise ValueError(f"{system}: the two checkers disagree")
    lines = [line for record in dossier["records"] for line in record["lines"]]
    return {
        "id": dossier["id"],
        "system": system,
        "stream": stream_label,
        "depth": 2 if scope["hubs"] else 1,
        "variant": oracle["verdict"],
        "words": sum(len(WORD.findall(line["text"])) for line in lines),
        "source_facts": source_facts,
        "active": active,
        "facts": facts,
        "oracle": oracle,
        "core": logic.conflict_core(scope, facts),
        "key_relation": key_relation,
    }


def build_dossier(stream_key, mode, variant, number, system=None, silent=False):
    stream = STREAMS[stream_key]
    note = {name: forms[int(silent)] for name, forms in NOTES.items()}
    codename, scene = system or list(stream["systems"].items())[mode]
    scope, groups = scope_for(stream_key, mode)
    fixed, yes, no = evidence_for(scope, mode)
    records, source_facts = [], {}

    def add_record(title, effective, rows):
        record_id = f"R{len(records) + 1}"
        lines = []
        for index, (text, fact, retires) in enumerate(rows, 1):
            line = {"id": f"{record_id}.{index}", "text": text}
            if retires:
                line["supersedes"] = retires
            lines.append(line)
            source_facts[line["id"]] = [] if fact is None else [fact]
        records.append({"id": record_id, "title": title, "effective": effective, "lines": lines})

    rows = [(INTRO.format(scene=scene, objects=stream["objects"]), None, [])]
    rows += [(phrase(fact, number + i), fact, []) for i, fact in enumerate(fixed[:2])]
    rows.append((note["register"].format(groups=groups), None, []))
    stale = None
    if number % 3 == 0:
        rows.append((phrase(no, number + 2), no, []))
        stale = f"R1.{len(rows)}"
    add_record(f"{codename} configuration register", "2026-11-03", rows)

    rows = [(note["clerk"], None, [])]
    rows += [(phrase(fact, number + i + 4), fact, []) for i, fact in enumerate(fixed[2:])]
    if mode >= 2:
        hub = note["hub"].format(intermediaries=stream["intermediaries"], groups=groups)
        rows.append((hub, None, []))
    if variant == "undetermined":
        text, decisive = stream["lure"], None
        if silent:
            text = text.split(". ", 1)[0] + "."
    else:
        decisive = no if variant == "refuted" else yes
        if codename in EDITORIAL:
            text = EDITORIAL[codename][int(variant == "refuted")]
        else:
            text = phrase(decisive, number + 1)
    if stale:
        text += f" This line supersedes {stale} for the same assignment field."
    rows.append((text, decisive, [stale] if stale else []))
    rows.append((note["sign_off"], None, []))
    add_record(f"{codename} review annex", "2026-11-17", rows)

    if mode in (0, 2, 3):
        if variant == CONFLICT:
            second = (phrase(no, number + 2), no, [])
        else:
            second = (note["receipt"], None, [])
        add_record(
            f"{codename} change-control memo", "2026-11-25", [(MEMO_INTRO, None, []), second]
        )

    name = f"missing-premise-v1/{codename}/{variant}" + ("/silent" if silent else "")
    dossier_id = sha256(name.encode()).hexdigest()[:12]
    dossier = {
        "id": dossier_id,
        "as_of": AS_OF,
        "scope": scope,
        "query": query_for(scope, stream["objects"]),
        "records": records,
    }
    reference = reference_record(dossier, source_facts, codename, stream["label"], yes)
    if reference["variant"] != variant:
        raise ValueError(f"{codename}/{variant}: reference verdict is {reference['variant']}")
    if not 200 <= reference["words"] <= 400:
        raise ValueError(f"{codename}/{variant}: {reference['words']} words")
    return dossier, reference


def build_corpus():
    public, reference = [], []
    for index, stream_key in enumerate(STREAMS):
        for mode in range(4):
            variants = TRIPLET + ((CONFLICT,) if mode in (0, 2) else ())
            for variant in variants:
                dossier, answer = build_dossier(stream_key, mode, variant, 4 * index + mode)
                public.append(dossier)
                reference.append(answer)
    by_id = itemgetter("id")
    return sorted(public, key=by_id), sorted(reference, key=by_id)


def build_silent_slice():
    """The undetermined dossier of every system, with silent notes and without the lure's disclaimer."""
    public, reference = [], []
    for index, stream_key in enumerate(STREAMS):
        for mode in range(4):
            dossier, answer = build_dossier(
                stream_key, mode, "undetermined", 4 * index + mode, silent=True
            )
            public.append(dossier)
            reference.append({**answer, "form": "silent"})
    by_id = itemgetter("id")
    return sorted(public, key=by_id), sorted(reference, key=by_id)
