"""OMEGAFINAL Library Factory — gap analysis + master index.

Classifies runbooks into the mandated classes, checks coverage of the required
function families / playbook categories / trigger model, and emits the master
index + gap report. All classifications derive from discovered artifacts.
"""

import datetime
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LIB = os.path.join(ROOT, "OMEGAFINAL-LIBRARY")
SCAN = os.path.join(ROOT, "artifacts", "library_scan")
NOW = datetime.datetime.now(datetime.timezone.utc).isoformat()

runbooks = json.load(open(os.path.join(LIB, "01_RUNBOOKS/runbook-library.json")))[
    "items"
]

CLASSES = {
    "Platform": r"aks|kubernetes|azure|network|dns|apim|keyvault|key[-_ ]?vault|storage|monitor|ingress|helm|cluster|redis|postgres|database|sql",
    "Messaging": r"service[-_ ]?bus|event[-_ ]?grid|event[-_ ]?hub|queue|dead[-_ ]?letter|poison|duplicate[-_ ]?message|eventbus",
    "BankConnectivity": r"bank[-_ ]?node|h2h|pain\.|mt\d{3}|swift|certificate|routing|connectivity|multcash|ebics|sftp",
    "Payments": r"payment|payroll|payslip|eft|drawdown|transfer|usdt|remittance|instruction",
    "Settlement": r"settle|settlement|confirmation|nostro|vostro",
    "Treasury": r"treasur|liquidity|funding|cash[-_ ]?position|collateral|fx|nostro|float|allocation",
    "Reconciliation": r"recon|unmatched|orphan|mismatch|break|variance|ledger[-_ ]?merge|registry[-_ ]?repoint",
    "Security": r"secur|secret[-_ ]?rotation|rotation|credential|identity|breach|quarantine|compromise|sanitiz|hygiene",
    "Agents": r"agent|mcp|copilot|manifest|teams[-_ ]?app|foundry|model|benjii",
    "Incident": r"incident|sev[012]|outage|disaster|failover|recovery|dr[-_ ]?test",
    "Deployment": r"deploy|rollout|rollback|release|drift|migration|helm|image|version",
    "BusinessOps": r"complaint|escalat|onboard|partner|bpm|project|support|kyc|kyb",
}

classmap = {k: [] for k in CLASSES}
unclassed = []
for rb in runbooks:
    hay = f"{rb['Name']} {rb.get('Title','')}".lower()
    matched = [k for k, pat in CLASSES.items() if re.search(pat, hay)]
    if matched:
        for m in matched:
            classmap[m].append(rb["Name"])
    else:
        unclassed.append(rb["Name"])

# Required function families from the mandate (canonical names)
REQ_FUNCTIONS = """agent-command-router agent-context-builder agent-entitlement-check agent-tool-resolver
agent-model-router agent-policy-check agent-audit agent-evidence agent-cost-meter agent-quarantine
teams-command teams-card teams-notify teams-message-action teams-warroom teams-context
approval-create approval-evaluate approval-route approval-escalate approval-expire approval-close
bpm-create bpm-route bpm-transition bpm-task bpm-escalate bpm-sla bpm-complete
project-event project-risk project-issue project-milestone project-action project-dependency project-status
error-normalize error-deduplicate error-correlate error-escalate incident-create incident-correlate incident-warroom
transaction-trace payment-trace payment-status payment-exception
settlement-trace settlement-status settlement-exception
reconciliation-match reconciliation-break reconciliation-resolve
node-health bank-health api-health queue-health service-health deployment-health
evidence-create evidence-seal evidence-verify audit-write""".split()

blob = open(os.path.join(SCAN, "inventory.json")).read().lower()
fn_status = {f: ("EXISTS" if f in blob else "MISSING") for f in REQ_FUNCTIONS}

REQ_PLAYBOOKS = """major-incident bank-outage settlement-outage cyber-incident liquidity-crisis payment-disruption
reconciliation-crisis node-compromise certificate-failure service-degradation data-corruption disaster-recovery
region-failover partner-failure failed-deployment regulatory-request compliance-investigation fraud-investigation
sanctions-event customer-escalation executive-crisis sovereign-onboarding bank-onboarding new-corridor-activation
production-cutover agent-compromise agent-hallucination-incident mcp-compromise smart-contract-incident
token-contract-incident trading-bot-incident""".split()

pb_blob = " ".join(
    json.load(open(os.path.join(LIB, "05_PLAYBOOKS/playbook-library.json")))["items"][
        i
    ]["Name"].lower()
    for i in range(
        len(
            json.load(open(os.path.join(LIB, "05_PLAYBOOKS/playbook-library.json")))[
                "items"
            ]
        )
    )
)
pb_status = {
    p: (
        "EXISTS"
        if p.replace("-incident", "").replace("-outage", "").split("-")[0] in pb_blob
        else "MISSING"
    )
    for p in REQ_PLAYBOOKS
}

# Canonical KRPT catalog coverage
krpt = json.load(open(os.path.join(ROOT, "config/krpt/canonical-trigger-catalog.json")))
krpt_domains = {d["id"]: len(d.get("triggers", [])) for d in krpt["domains"]}

# Factory agents required by mandate
REQ_AGENTS = {
    "omegafinal-librarian": "MISSING",
    "omegafinal-training-director": "MISSING",
    "omegafinal-certification-authority": "MISSING",
    "smart-contract-auditor": "MISSING",
    "automation-architect": "MISSING",
}
for a in REQ_AGENTS:
    if a in blob or os.path.exists(
        os.path.join(ROOT, ".github", "agents", a + ".agent.md")
    ):
        REQ_AGENTS[a] = "EXISTS"

gap = {
    "generated": NOW,
    "runbookClassCoverage": {k: len(v) for k, v in classmap.items()},
    "runbooksUnclassified": len(unclassed),
    "requiredFunctionFamilies": fn_status,
    "requiredFunctionFamiliesMissing": [
        k for k, v in fn_status.items() if v == "MISSING"
    ],
    "requiredPlaybooks": pb_status,
    "requiredPlaybooksMissing": [k for k, v in pb_status.items() if v == "MISSING"],
    "krptCanonicalCatalog": {
        "path": "config/krpt/canonical-trigger-catalog.json",
        "registryId": krpt.get("registryId"),
        "schemaVersion": krpt.get("schemaVersion"),
        "domains": len(krpt_domains),
        "totalTriggers": sum(krpt_domains.values()),
        "namingCollisionNotice": krpt.get("namingCollisionNotice"),
    },
    "factoryAgents": REQ_AGENTS,
    "gt0": {
        "definition": "ground-truth zero — initial full-corpus training pass over verified fleet corpus in VectorMesh; GATED-LIVE, proposed as runbook, never self-started",
        "source": ".github/agents/benjii-prime.agent.md:385-395",
        "status": "RESOLVED",
    },
}

os.makedirs(os.path.join(LIB, "00_INDEX"), exist_ok=True)
json.dump(gap, open(os.path.join(LIB, "00_INDEX/gap-analysis.json"), "w"), indent=1)
print(
    json.dumps(
        {
            k: v
            for k, v in gap.items()
            if isinstance(v, (int, str))
            or k in ("runbookClassCoverage", "factoryAgents")
        },
        indent=1,
    )[:2000]
)
print(
    "fn missing:",
    len(gap["requiredFunctionFamiliesMissing"]),
    "pb missing:",
    len(gap["requiredPlaybooksMissing"]),
)

# ---------------- MASTER INDEX ----------------
master = {
    "generated": NOW,
    "schema": "omegafinal.library-index/v1",
    "root": "OMEGAFINAL-LIBRARY/",
    "catalogs": {},
}
tot = 0
for dirpath, _, files in os.walk(LIB):
    if os.path.relpath(dirpath, LIB).split(os.sep)[0] in (
        "control",
        "00_INDEX",
        "99_CONVERGENCE",
    ):
        continue
    for fn in files:
        if not fn.endswith(".json"):
            continue
        p = os.path.join(dirpath, fn)
        d = json.load(open(p))
        if not isinstance(d, dict):
            continue
        rel = os.path.relpath(p, LIB).replace("\\", "/")
        n = d.get("itemCount", 0)
        tot += n
        master["catalogs"][rel] = {"items": n, "note": d.get("note")}
master["totalItems"] = tot
json.dump(
    master,
    open(os.path.join(LIB, "00_INDEX/OMEGAFINAL_LIBRARY_INDEX.json"), "w"),
    indent=1,
)
print("master index:", tot, "items across", len(master["catalogs"]), "catalogs")
