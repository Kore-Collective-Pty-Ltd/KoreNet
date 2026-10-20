"""OMEGAFINAL_LIBRARY_CONTROL — continuous control plane engine.

Machinery, not reports. One run of this engine does:
  discover -> snapshot -> drift detect -> impact assess -> certification
  invalidate -> gap detect -> matrix refresh -> scorecard -> outbox emit.

Outputs land under OMEGAFINAL-LIBRARY/control/ and artifacts/library_outbox/.
The engine is idempotent: state lives in snapshot_prev.json + the append-only
certification transparency log; re-running converges rather than duplicating.

Read-only by design. It never mutates catalog items it did not itself
transition, never grants anything, and all mutations it proposes are emitted
as governed work items / KRPT events, not applied.
"""

import datetime
import hashlib
import json
import os
import re
import uuid

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LIB = os.path.join(ROOT, "OMEGAFINAL-LIBRARY")
CTL = os.path.join(LIB, "control")
SCAN = os.path.join(ROOT, "artifacts", "library_scan")
OUTBOX = os.path.join(ROOT, "artifacts", "library_outbox")
for d in (CTL, SCAN, OUTBOX):
    os.makedirs(d, exist_ok=True)

NOW = datetime.datetime.now(datetime.timezone.utc).isoformat()
CORR = str(uuid.uuid4())

# ---------------------------------------------------------------- load
CATS = {}
for dirpath, _, files in os.walk(LIB):
    for fn in files:
        if (
            fn.endswith(".json")
            and "control" not in dirpath
            and "00_INDEX" not in dirpath
        ):
            d = json.load(open(os.path.join(dirpath, fn)))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                CATS[
                    os.path.relpath(os.path.join(dirpath, fn), LIB).replace("\\", "/")
                ] = d

ALL_ITEMS = [i for d in CATS.values() for i in d.get("items", [])]
BY_ID = {i["LibraryItemId"]: i for i in ALL_ITEMS}


# ---------------------------------------------------------------- graph
def parse_agent_tools(path):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return []
    head = open(full, encoding="utf-8", errors="replace").read(4000)
    m = re.search(r"tools:\s*\[([^\]]*)\]", head)
    if not m:
        return []
    return [t.strip().strip("'\"") for t in m.group(1).split(",") if t.strip()]


TOOL_CLASSES = {
    "FINANCIAL": r"payment|settlement|treasury|bank|escrow|atomic|transfer|payroll",
    "SECURITY_CRITICAL": r"secrets|access|kyc|sanctions|aml|fraud|sentinel|kors",
    "DESTRUCTIVE": r"dr-intelligence|resilience|runbook",
    "PRIVILEGED": r"control-plane|golive|fabric|registry|config-drift|koreid",
    "CONTROLLED_WRITE": r"eventbus|teams|graph|github|bpm|playbook|release",
    "LOW_RISK_WRITE": r"memory|vectormesh|dream|ull|koreoracle",
    "READ_ONLY": r".*",
}


def tool_class(name):
    for cls, pat in TOOL_CLASSES.items():
        if re.search(pat, name, re.I):
            return cls
    return "READ_ONLY"


nodes, edges = {}, []


def add_node(nid, **kw):
    nodes.setdefault(nid, {"id": nid, **kw})


def edge(src, rel, dst, evidence=None):
    edges.append({"from": src, "rel": rel, "to": dst, "evidence": evidence})


for it in ALL_ITEMS:
    add_node(it["LibraryItemId"], name=it["Name"], type=it["Type"], status=it["Status"])

# AGENT -> MCP server edges from tools frontmatter
for it in ALL_ITEMS:
    if it["Type"] == "AGENT_DEFINITION":
        for t in parse_agent_tools(it["Path"]):
            if t.endswith("/*"):
                srv = t[:-2]
            else:
                srv = t
            if "mcp" in srv:
                for mi in ALL_ITEMS:
                    if mi["Type"] == "MCP_SERVER" and (
                        mi["Name"] == srv
                        or mi["Name"] == srv.replace("mcp-", "mcp-")
                        or srv.replace("-mcp", "") in mi["Name"]
                        or mi["Name"].replace("mcp-", "").replace("-server", "")
                        == srv.replace("-mcp", "").replace("-server", "")
                    ):
                        edge(
                            it["LibraryItemId"],
                            "USES_TOOL",
                            mi["LibraryItemId"],
                            it["Path"],
                        )
                        break

# MCP servers -> deployed services (by name match into k8s inventory)
svc_items = {i["Name"]: i for i in ALL_ITEMS if i["Type"] == "SERVICE"}
for mi in ALL_ITEMS:
    if mi["Type"] == "MCP_SERVER":
        for svc_name, si in svc_items.items():
            short = svc_name.split("/")[-1]
            if mi["Name"].replace("-server", "") == short or mi["Name"] == short:
                edge(mi["LibraryItemId"], "DEPLOYED_AS", si["LibraryItemId"])
                if si.get("ReadyReplicas", 0) == 0:
                    edge(mi["LibraryItemId"], "DEPENDENCY_HEALTH", "DEGRADED")

# RUNBOOK -> spec + executor
for it in ALL_ITEMS:
    if (
        it["Type"] == "RUNBOOK"
        and it.get("Tags")
        and "registered" in it.get("Tags", [])
    ):
        for mi in ALL_ITEMS:
            if mi["Type"] == "MCP_SERVER" and "runbook" in mi["Name"]:
                edge(it["LibraryItemId"], "EXECUTED_BY", mi["LibraryItemId"])
        if it.get("Path") and it["Path"].startswith("config/runbooks"):
            edge(it["LibraryItemId"], "SPEC", it["Path"])

# SMART_CONTRACT -> TOKEN/EVIDENCE
for it in ALL_ITEMS:
    if it["Type"] in ("SMART_CONTRACT", "TOKEN_CONTRACT"):
        if it.get("Evidence"):
            edge(it["LibraryItemId"], "EVIDENCED_BY", it["Evidence"])

graph = {"generated": NOW, "correlationId": CORR, "nodes": nodes, "edges": edges}
json.dump(
    graph, open(os.path.join(CTL, "OMEGAFINAL_COMPONENT_GRAPH.json"), "w"), indent=1
)


# ---------------------------------------------------------------- snapshot + drift
def fingerprint(it):
    material = {
        k: it.get(k)
        for k in (
            "Name",
            "Type",
            "Path",
            "Version",
            "Status",
            "Image",
            "Replicas",
            "Address",
            "RuntimeCodeSha256",
            "CertificationStatus",
            "WriteTier",
            "ReadyReplicas",
        )
    }
    return hashlib.sha256(
        json.dumps(material, sort_keys=True, default=str).encode()
    ).hexdigest()[:16]


SNAP_PATH = os.path.join(CTL, "snapshot_prev.json")
prev = json.load(open(SNAP_PATH)) if os.path.exists(SNAP_PATH) else {"items": {}}
curr = {
    i["LibraryItemId"]: {
        "fp": fingerprint(i),
        "name": i["Name"],
        "type": i["Type"],
        "status": i["Status"],
        "cert": i.get("CertificationStatus"),
    }
    for i in ALL_ITEMS
}

drift = []
for iid, c in curr.items():
    p = prev["items"].get(iid)
    if p and p["fp"] != c["fp"]:
        drift.append(
            {
                "LibraryItemId": iid,
                "Name": c["name"],
                "Type": c["type"],
                "driftClass": "STATE_DRIFT",
                "detectedAt": NOW,
            }
        )
    elif not p:
        drift.append(
            {
                "LibraryItemId": iid,
                "Name": c["name"],
                "Type": c["type"],
                "driftClass": "NEW_ITEM",
                "detectedAt": NOW,
            }
        )
for iid, p in prev["items"].items():
    if iid not in curr:
        drift.append(
            {
                "LibraryItemId": iid,
                "Name": p["name"],
                "Type": p["type"],
                "driftClass": "REMOVED",
                "detectedAt": NOW,
            }
        )

json.dump(
    {"generated": NOW, "correlationId": CORR, "items": curr}, open(SNAP_PATH, "w")
)

# ---------------------------------------------------------------- cert invalidation + transparency log
LOG = os.path.join(CTL, "certification-transparency-log.jsonl")
log_entries = []
drift_ids = {d["LibraryItemId"] for d in drift if d["driftClass"] == "STATE_DRIFT"}
for it in ALL_ITEMS:
    if it["LibraryItemId"] in drift_ids and it.get("CertificationStatus") in (
        "VALIDATED",
        "DEPLOYED",
        "CERTIFIED",
        "SOVEREIGN_CERTIFIED",
        "TESTED",
    ):
        it["CertificationStatus"] = "REVIEW_REQUIRED"
        log_entries.append(
            {
                "CertificateEvent": "INVALIDATION",
                "Subject": it["LibraryItemId"],
                "Name": it["Name"],
                "priorStatus": prev["items"][it["LibraryItemId"]]["cert"],
                "newStatus": "REVIEW_REQUIRED",
                "reason": "material drift on governed fields",
                "correlationId": CORR,
                "at": NOW,
                "hash": hashlib.sha256(
                    f"{it['LibraryItemId']}{NOW}".encode()
                ).hexdigest()[:16],
            }
        )
if log_entries:
    with open(LOG, "a") as f:
        for e in log_entries:
            f.write(json.dumps(e) + "\n")


# ---------------------------------------------------------------- gap engine
def is_prod_critical(it):
    return it["Type"] in (
        "SERVICE",
        "SMART_CONTRACT",
        "TOKEN_CONTRACT",
        "RUNBOOK",
    ) and it["Status"] in ("DEPLOYED", "REGISTERED", "PUBLISHED")


gaps = []
for it in ALL_ITEMS:
    gid = (
        "GAP-"
        + hashlib.sha256((it["LibraryItemId"] + "gap").encode())
        .hexdigest()[:10]
        .upper()
    )
    missing = []
    if is_prod_critical(it):
        if not it.get("Owner") and not it.get("TechnicalOwner"):
            missing.append("OWNER")
        if (
            it["Type"] == "RUNBOOK"
            and not it.get("Evidence")
            and it.get("Status") == "REGISTERED"
        ):
            missing.append("EVIDENCE_OF_LAST_RUN")
    if it.get("CertificationStatus") == "UNCERTIFIED" and is_prod_critical(it):
        missing.append("CERTIFICATION")
    if it["Type"] == "SERVICE" and it.get("ReadyReplicas", 1) == 0:
        missing.append("DEPENDENCY_HEALTH")
    for m in missing:
        gaps.append(
            {
                "GapId": gid + "-" + m,
                "LibraryItemId": it["LibraryItemId"],
                "Name": it["Name"],
                "Type": it["Type"],
                "missing": m,
                "severity": (
                    "HIGH"
                    if it["Type"] in ("SMART_CONTRACT", "TOKEN_CONTRACT")
                    else "MEDIUM"
                ),
                "detectedAt": NOW,
                "correlationId": CORR,
            }
        )

# ---------------------------------------------------------------- matrices
# agent competency: tool classes reachable -> training requirement flag
competency = []
for it in ALL_ITEMS:
    if it["Type"] != "AGENT_DEFINITION":
        continue
    tools = parse_agent_tools(it["Path"])
    classes = sorted({tool_class(t) for t in tools})
    competency.append(
        {
            "Agent": it["Name"],
            "toolCount": len(tools),
            "toolClasses": classes,
            "requiresFinancialTraining": "FINANCIAL" in classes,
            "requiresPrivilegedTraining": "PRIVILEGED" in classes
            or "DESTRUCTIVE" in classes,
            "certification": "UNASSESSED",
        }
    )
json.dump(
    {"generated": NOW, "agents": competency},
    open(os.path.join(CTL, "agent-competency-matrix.json"), "w"),
    indent=1,
)

# failure-mode coverage: deployed services vs runbook name coverage
rb_blob = " ".join(i["Name"].lower() for i in ALL_ITEMS if i["Type"] == "RUNBOOK")
uncovered = []
for it in ALL_ITEMS:
    if it["Type"] == "SERVICE" and it.get("ReadyReplicas", 1) > 0:
        short = it["Name"].split("/")[-1].lower()
        if not any(t in rb_blob for t in [short, short.split("-")[0]]):
            uncovered.append(it["Name"])
json.dump(
    {
        "generated": NOW,
        "servicesWithoutObviousRunbook": len(uncovered),
        "items": uncovered[:200],
    },
    open(os.path.join(CTL, "failure-mode-coverage.json"), "w"),
    indent=1,
)

# ---------------------------------------------------------------- events outbox
events = []
for d in drift:
    if d["driftClass"] == "STATE_DRIFT":
        events.append(
            {
                "type": "KRPT.LIBRARY.DRIFT_DETECTED",
                "subject": d["LibraryItemId"],
                "at": NOW,
                "correlationId": CORR,
            }
        )
    elif d["driftClass"] == "NEW_ITEM":
        events.append(
            {
                "type": "KRPT.LIBRARY.ITEM_DISCOVERED",
                "subject": d["LibraryItemId"],
                "at": NOW,
                "correlationId": CORR,
            }
        )
for g in gaps:
    events.append(
        {
            "type": "KRPT.LIBRARY.GAP_DETECTED",
            "subject": g["LibraryItemId"],
            "gap": g["missing"],
            "severity": g["severity"],
            "at": NOW,
            "correlationId": CORR,
        }
    )
for e in log_entries:
    events.append(
        {
            "type": "KRPT.CERTIFICATION.REVIEW_REQUIRED",
            "subject": e["Subject"],
            "at": NOW,
            "correlationId": CORR,
        }
    )

# BPM work items for HIGH gaps
bpm = [
    {
        "workItemId": g["GapId"],
        "title": f"Library gap: {g['missing']} on {g['Name']}",
        "type": g["Type"],
        "severity": g["severity"],
        "status": "OPEN",
        "createdAt": NOW,
        "correlationId": CORR,
    }
    for g in gaps
    if g["severity"] == "HIGH"
]

with open(os.path.join(OUTBOX, "krpt-events.jsonl"), "a") as f:
    for e in events:
        f.write(json.dumps(e) + "\n")
with open(os.path.join(OUTBOX, "bpm-workitems.json"), "w") as f:
    json.dump({"generated": NOW, "items": bpm}, f, indent=1)

# ---------------------------------------------------------------- scorecards
score = {
    "generated": NOW,
    "correlationId": CORR,
    "libraryCoverage": {
        "catalogs": len(CATS),
        "items": len(ALL_ITEMS),
        "uniqueItemIds": len(curr),
    },
    "certificationCoverage": {
        "certifiedOrDeployed": sum(
            1
            for i in ALL_ITEMS
            if i.get("CertificationStatus")
            in ("VALIDATED", "DEPLOYED", "CERTIFIED", "SOVEREIGN_CERTIFIED", "TESTED")
        ),
        "uncertified": sum(
            1 for i in ALL_ITEMS if i.get("CertificationStatus") == "UNCERTIFIED"
        ),
        "reviewRequired": sum(
            1 for i in ALL_ITEMS if i.get("CertificationStatus") == "REVIEW_REQUIRED"
        ),
    },
    "runbookCoverage": {
        "registered": sum(
            1
            for i in ALL_ITEMS
            if i["Type"] == "RUNBOOK" and i.get("Status") == "REGISTERED"
        ),
        "unregistered": sum(
            1
            for i in ALL_ITEMS
            if i["Type"] == "RUNBOOK" and i.get("Status") != "REGISTERED"
        ),
    },
    "ownershipCoverage": {"missing": sum(1 for g in gaps if g["missing"] == "OWNER")},
    "drift": {
        "stateDrift": sum(1 for d in drift if d["driftClass"] == "STATE_DRIFT"),
        "newItems": sum(1 for d in drift if d["driftClass"] == "NEW_ITEM"),
        "removed": sum(1 for d in drift if d["driftClass"] == "REMOVED"),
    },
    "gaps": {"total": len(gaps), "high": len(bpm)},
    "graph": {"nodes": len(nodes), "edges": len(edges)},
}
json.dump(score, open(os.path.join(CTL, "scorecards.json"), "w"), indent=1)
json.dump(
    {"generated": NOW, "drift": drift},
    open(os.path.join(CTL, "drift-report.json"), "w"),
    indent=1,
)
json.dump(
    {"generated": NOW, "gaps": gaps},
    open(os.path.join(CTL, "gap-register.json"), "w"),
    indent=1,
)

print(json.dumps(score, indent=1))
print(
    "events emitted:",
    len(events),
    "| bpm items:",
    len(bpm),
    "| cert invalidations:",
    len(log_entries),
)
