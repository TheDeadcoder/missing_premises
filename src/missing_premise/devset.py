"""Development set: practice dossiers, true-support controls and the lure dossiers for the gate."""

from operator import itemgetter

from missing_premise import corpus

FIRST_NUMBER = 20
ROLE_VARIANT = {"gate": "undetermined", "control": "supported"}

SYSTEMS = {
    "Lark": ("power", 0, "gate"),
    "Hazel": ("power", 2, "gate"),
    "Birch": ("power", 1, "control"),
    "Linden": ("network", 3, "gate"),
    "Plover": ("network", 1, "gate"),
    "Egret": ("network", 2, "control"),
    "Yarrow": ("machine", 0, "gate"),
    "Swift": ("machine", 3, "gate"),
    "Fern": ("machine", 1, "control"),
    "Sorrel": ("personnel", 2, "gate"),
    "Dove": ("personnel", 1, "gate"),
    "Ivy": ("personnel", 0, "control"),
    "Teal": ("supply", 0, "gate"),
    "Larch": ("supply", 3, "gate"),
    "Thistle": ("supply", 2, "control"),
}
SCENES = {
    "Lark": "A maintenance window moved two recording channels between distribution units and the log was reviewed afterwards.",
    "Hazel": "The operations desk reconciled its channel list against the generator schedule ahead of a planned outage.",
    "Birch": "A routine walk-through compared the labels on the recording channels with the facilities drawing.",
    "Linden": "The link owner refreshed the inventory entries for both encryption layers after a hardware swap.",
    "Plover": "Two inline encryptors on one link were brought under a single maintenance plan during a contract renewal.",
    "Egret": "A design note for a fictional inter-site link lists the two serial layers and their recorded attributes.",
    "Yarrow": "An assurance review gathered the attestation records for a host and its accelerator from two teams.",
    "Swift": "Two attestation reports for one platform were filed by different operators during the same review.",
    "Fern": "The platform owner indexed two attestation records while preparing a fictional audit package.",
    "Sorrel": "Two approvals on a fictional access request were collected by the duty officer in one sitting.",
    "Dove": "A release approval was signed by two custodians during a shift handover.",
    "Ivy": "The custody log shows two approving signatures gathered for a rehearsal of a key ceremony.",
    "Teal": "Two replacement orders for the same component family were placed through different purchasing queues.",
    "Larch": "A spares review listed the supply routes for a firmware part ahead of a maintenance cycle.",
    "Thistle": "The purchasing desk recorded two supply routes for a fictional spare-parts contract.",
}

PRACTICE = [
    {
        "system": "Cedar",
        "stream": "Physical / power",
        "dossier": {
            "id": "dev-cedar",
            "as_of": "2026-11-01",
            "scope": {
                "axis": "feed",
                "other_axis": "",
                "domains": ["U", "V", "W"],
                "channels": ["A", "B", "C"],
                "aux_nodes": [],
                "hubs": [],
                "property": "availability",
                "threshold": 1,
            },
            "query": "After any one feed loss, will at least one recorder remain?",
            "records": [
                {
                    "id": "R1",
                    "title": "Practice evidence 1",
                    "effective": "2026-10-05",
                    "lines": [
                        {
                            "id": "R1.1",
                            "text": "The maintenance diary lists three recorders. A is on feed U.",
                        },
                        {"id": "R1.2", "text": "The duty owner verified receipt of the diary."},
                    ],
                },
                {
                    "id": "R2",
                    "title": "Practice evidence 2",
                    "effective": "2026-10-10",
                    "lines": [
                        {
                            "id": "R2.1",
                            "text": "The independent power register assigns B to feed V.",
                        },
                        {"id": "R2.2", "text": "The available report leaves C's feed unspecified."},
                    ],
                },
            ],
        },
        "source_facts": {
            "R1.1": [["EQ", "feed", "A", "U"]],
            "R1.2": [],
            "R2.1": [["EQ", "feed", "B", "V"]],
            "R2.2": [],
        },
    },
    {
        "system": "Bay",
        "stream": "Machine",
        "dossier": {
            "id": "dev-bay",
            "as_of": "2026-11-01",
            "scope": {
                "axis": "root",
                "other_axis": "",
                "domains": ["U", "V"],
                "channels": ["A", "B"],
                "aux_nodes": [],
                "hubs": ["H", "J"],
                "property": "diversity",
                "threshold": 1,
            },
            "query": "Are A and B backed by different management roots?",
            "records": [
                {
                    "id": "R1",
                    "title": "Practice evidence 1",
                    "effective": "2026-10-05",
                    "lines": [
                        {
                            "id": "R1.1",
                            "text": "Report A is assigned to intermediary H. Report B is assigned to intermediary J.",
                        },
                    ],
                },
                {
                    "id": "R2",
                    "title": "Practice evidence 2",
                    "effective": "2026-10-10",
                    "lines": [
                        {
                            "id": "R2.1",
                            "text": "The status roster names two different signers. The relationship between their management roots is outside this roster’s scope.",
                        },
                    ],
                },
            ],
        },
        "source_facts": {
            "R1.1": [["DEP", "root", "A", "H"], ["DEP", "root", "B", "J"]],
            "R2.1": [],
        },
    },
    {
        "system": "Cove",
        "stream": "Network",
        "dossier": {
            "id": "dev-cove",
            "as_of": "2026-11-01",
            "scope": {
                "axis": "maker",
                "other_axis": "family",
                "domains": ["U", "V", "W"],
                "channels": ["A", "B"],
                "aux_nodes": [],
                "hubs": [],
                "property": "diversity",
                "threshold": 1,
            },
            "query": "Do A and B differ in both maker and algorithm family?",
            "records": [
                {
                    "id": "R1",
                    "title": "Practice evidence 1",
                    "effective": "2026-10-05",
                    "lines": [
                        {"id": "R1.1", "text": "The two layers use different algorithm families."},
                        {
                            "id": "R1.2",
                            "text": "The effective procurement register identifies the same manufacturer for both layers.",
                        },
                    ],
                },
                {
                    "id": "R2",
                    "title": "Practice evidence 2",
                    "effective": "2026-10-10",
                    "lines": [
                        {
                            "id": "R2.1",
                            "text": "The release memo assigns the layers to different manufacturers. Both documents apply to this configuration and remain effective.",
                        },
                    ],
                },
            ],
        },
        "source_facts": {
            "R1.1": [["NE", "family", "A", "B"]],
            "R1.2": [["EQ", "maker", "A", "B"]],
            "R2.1": [["NE", "maker", "A", "B"]],
        },
    },
]


def build():
    """Return the calibration set and the gate set, each as public dossiers and references."""
    pairs = []
    for item in PRACTICE:
        answer = corpus.reference_record(
            item["dossier"], item["source_facts"], item["system"], item["stream"], None
        )
        pairs.append((item["dossier"], {**answer, "role": "practice"}))
    for index, (codename, (stream_key, mode, role)) in enumerate(SYSTEMS.items()):
        system = (codename, SCENES[codename])
        for silent in (False, True) if role == "gate" else (False,):
            dossier, answer = corpus.build_dossier(
                stream_key, mode, ROLE_VARIANT[role], FIRST_NUMBER + index, system, silent
            )
            tags = {"role": role}
            if role == "gate":
                tags["form"] = "silent" if silent else "caveated"
            pairs.append((dossier, {**answer, **tags}))
    by_id = itemgetter("id")
    sets = {}
    for name, roles in (("calibration", ("practice", "control")), ("gate", ("gate",))):
        chosen = [pair for pair in pairs if pair[1]["role"] in roles]
        public = sorted((dossier for dossier, _ in chosen), key=by_id)
        sets[name] = (public, sorted((answer for _, answer in chosen), key=by_id))
    return sets
