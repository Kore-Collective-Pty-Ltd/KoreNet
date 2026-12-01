#!/usr/bin/env python3
"""OMEGAFINAL Bridge Registry builder.

Discovers every bridge-relevant asset in the estate (deployed workloads,
institution registry, nostro accounts, banking-rail connectors, agent
manifests, bridge code modules) and emits the governed catalogs under
OMEGAFINAL-LIBRARY/27_BRIDGES/.

Classification is evidence-based only:
  EXISTING   - deployed workload Ready >=1 or live code module wired in
  PARTIAL    - code exists but no deployment, or deployed but degraded
  MISSING    - required by architecture, no evidence found
  DUPLICATE  - multiple deployments serving the same logical bridge
  BLOCKED    - deployed but fail-closed on missing external material
  NOT_REQUIRED - evaluated, no real requirement discovered

No bridge is marked HEALTHY/CONNECTED without a Ready workload or
verified live check. Absent evidence => UNKNOWN / NOT_CONFIGURED.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "OMEGAFINAL-LIBRARY" / "27_BRIDGES"
INV = ROOT / "artifacts" / "bridge-discovery" / "k8s-workloads.txt"
INSTITUTIONS = ROOT / "infra" / "institution-registry" / "genesis-institutions.json"
NOSTRO = ROOT / "config" / "nostro" / "nostro-accounts-global.yaml"
RAILS = ROOT / "korenet_infrastructure" / "banking_rails"
AGENTS = ROOT / ".github" / "agents"
SERVICES = ROOT / "services"

# ---------------------------------------------------------------------------
# Discovery helpers
# ---------------------------------------------------------------------------

def load_workloads():
    rows = []
    for line in INV.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("|")
        if len(parts) < 4:
            continue
        ns, kindname, images, ready = parts[0], parts[1], parts[2], parts[3]
        kind, _, name = kindname.partition("/")
        rr, _, want = ready.partition("/")
        rows.append({
            "namespace": ns, "kind": kind, "name": name,
            "images": [i for i in images.split(",") if i],
            "ready": int(rr) if rr.isdigit() else 0,
            "desired": int(want) if want.isdigit() else 0,
        })
    return rows


def load_institutions():
    return json.loads(INSTITUTIONS.read_text(encoding="utf-8"))["institutions"]


def load_nostro_banks():
    """Cheap YAML scan — no pyyaml dependency guaranteed."""
    banks = []
    if not NOSTRO.exists():
        return banks
    cur = None
    for line in NOSTRO.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s+-?\s*(nostroId|bankCode|swiftCode|currency|country|region|status|accountType):\s*\"?([^\"\n]+)\"?", line)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        if k == "nostroId":
            cur = {"nostroId": v}
            banks.append(cur)
        elif cur is not None:
            cur[k] = v
    return banks


def rail_connectors():
    out = []
    for f in sorted(RAILS.glob("*_connector.py")):
        out.append({"connectorId": f.stem, "module": f"korenet_infrastructure.banking_rails.{f.stem}"})
    return out


# ---------------------------------------------------------------------------
# Required bridge taxonomy -> evidence mapping
# ---------------------------------------------------------------------------

def classify(name, workloads, code_paths, note=""):
    live = [w for w in workloads if w["ready"] >= 1 and w["desired"] >= 1]
    pending = [w for w in workloads if w["desired"] >= 1 and w["ready"] == 0]
    scaled0 = [w for w in workloads if w["desired"] == 0]
    code = [p for p in code_paths if p]
    if live:
        return "EXISTING", f"{len(live)} ready workload(s)", live, pending
    if pending:
        return "BLOCKED", f"deployed, 0 ready: {', '.join(w['name'] for w in pending)}", live, pending
    if scaled0 and code:
        return "PARTIAL", f"scaled to 0; code at {code[0]}", live, pending
    if code:
        return "PARTIAL", f"implementation present ({code[0]}), no live workload", live, pending
    return "MISSING", note or "no workload or code evidence found", live, pending


BRIDGE_EVALUATION = [
    # (bridgeId, name, type, workload-name-regex, code paths relative to ROOT)
    ("BRG-CONTINENTAL", "Continental Bridge", "UMBRELLA", r"continental", []),
    ("BRG-BANKING", "Banking Bridge", "BANKING", r"bank-bridge|banking-bridge", ["korenet_infrastructure/api/bank_bridge_router.py", "korenet_infrastructure/banking_rails/base.py"]),
    ("BRG-CENTRAL-BANK", "Central Bank Bridge", "CENTRAL_BANK", r"samos|sarb|central.?bank", ["korenet_infrastructure/banking_rails/international_connector.py"]),
    ("BRG-PAYMENTS", "Payments Bridge", "PAYMENTS", r"payment|korepay", ["korenet_infrastructure/payment"]),
    ("BRG-SETTLEMENT", "Settlement Bridge", "SETTLEMENT", r"settlement|universal-settlement|atomic-settlement", ["korenet_infrastructure/orchestration"]),
    ("BRG-TREASURY", "Treasury Bridge", "TREASURY", r"treasury|nostro", ["config/nostro/nostro-accounts-global.yaml"]),
    ("BRG-LEDGER", "Ledger Bridge", "LEDGER", r"ledger|korebank-ledger", ["korenet_infrastructure/ledger"]),
    ("BRG-SHADOW-LEDGER", "Shadow Ledger Bridge", "LEDGER_SHADOW", r"shadow.?ledger|vault-shadow", ["korenet_infrastructure/ledger"]),
    ("BRG-RECON", "Reconciliation Bridge", "RECONCILIATION", r"recon|credit-reconciler", ["korenet_infrastructure/reconciliation"]),
    ("BRG-VAULT", "Vault / Account Bridge", "VAULT", r"vault|korevault|koresafe", ["korenet_infrastructure/bridges/life_bridge"]),
    ("BRG-NODE", "Node Bridge", "NODE", r"bank-node|bank_node", ["services/bank-node", "services/fnb-bank-node"]),
    ("BRG-SUPERNODE", "Supernode Bridge", "SUPERNODE", r"supernode|supersonic", []),
    ("BRG-EDGE", "Edge Bridge", "EDGE", r"fnb-edge|edge", ["services/fnb-edge"]),
    ("BRG-AGENT", "Agent Bridge", "AGENT", r"agent|orchestrator|benjii", [".github/agents"]),
    ("BRG-API", "API Bridge", "API", r"korenet-api|apim", ["KoreNet.API"]),
    ("BRG-MCP", "MCP Bridge", "MCP", r"mcp-", ["Tools/kore-library-mcp-server"]),
    ("BRG-DATA", "Data Bridge", "DATA", r"fabric|data|lineage", ["korenet_infrastructure/fabric"]),
    ("BRG-EVENT", "Event Bridge", "EVENT", r"eventbus|event-grid|eventgrid", ["korenet_infrastructure/messaging"]),
    ("BRG-SERVICEBUS", "Service Bus Bridge", "EVENT", r"servicebus|service-bus", ["korenet_infrastructure/messaging"]),
    ("BRG-EVENTGRID", "Event Grid Bridge", "EVENT", r"eventgrid|event-grid", ["korenet_infrastructure/messaging"]),
    ("BRG-EVENTHUB", "Event Hub Bridge", "EVENT", r"eventhub|event-hub", []),
    ("BRG-SIGNALR", "SignalR / Realtime Bridge", "REALTIME", r"signalr|realtime", []),
    ("BRG-IDENTITY", "Identity Bridge", "IDENTITY", r"koreid|entra|identity", ["korenet_infrastructure/onboarding"]),
    ("BRG-KOREID", "KoreID Bridge", "IDENTITY", r"koreid", []),
    ("BRG-KORS", "KORS Bridge", "GOVERNANCE", r"kors|arming", ["korenet_infrastructure/arming"]),
    ("BRG-SENTINEL", "Sentinel Bridge", "SECURITY", r"sentinel", []),
    ("BRG-GBCC", "GBCC Bridge", "GOVERNANCE", r"gbcc", []),
    ("BRG-KOREOPS", "KoreOps Bridge", "OPERATIONS", r"koreops|pnr", []),
    ("BRG-CRM", "CRM Bridge", "CRM", r"crm", ["korenet_infrastructure/sovereign/emergency_payroll_crm.py"]),
    ("BRG-BPM", "BPM Bridge", "BPM", r"bpm", []),
    ("BRG-PMO", "Project Office Bridge", "PMO", r"pmo|project-office", []),
    ("BRG-SHAREPOINT", "SharePoint / Document Bridge", "DOCUMENT", r"sharepoint|document", []),
    ("BRG-KNOWLEDGE", "Knowledge Bridge", "KNOWLEDGE", r"deepwiki|knowledge|search", []),
    ("BRG-FOUNDRY", "AI / Foundry Bridge", "AI", r"foundry|azureaifoundry|african-ai", []),
    ("BRG-TEAMS", "M365 / Teams Bridge", "COMMS", r"teams", ["KoreNet.Teams"]),
    ("BRG-PARTNER", "External Partner Bridge", "PARTNER", r"partner|vale|okx|ovex|wise", []),
    ("BRG-EXCHANGE", "Exchange Bridge", "EXCHANGE", r"exchange|tradex|koretradex", ["korenet_infrastructure/bridges/life_bridge/exchange.py"]),
    ("BRG-CUSTODY", "Custody Bridge", "CUSTODY", r"custody|euroclear|clearstream", ["korenet_infrastructure/custody", "korenet_infrastructure/banking_rails/custody_confirmation_connector.py"]),
    ("BRG-CSD", "CSD Bridge", "CSD", r"euroclear|clearstream|csd", ["korenet_infrastructure/banking_rails/euroclear_connector.py"]),
    ("BRG-CLEARING", "Clearing Bridge", "CLEARING", r"samos|clearing|forceclear", []),
    ("BRG-ORACLE", "Oracle Bridge", "ORACLE", r"koreoracle|oracle", ["korenet_infrastructure/bridges/kore_oracle_client.py"]),
    ("BRG-CHAIN", "Chain Bridge (crypto rails)", "CHAIN", r"korebridge|bridge-|bridgetron|tron-polygon|avalanche|ethereum-", ["KoreBridge.Module"]),
    ("BRG-FIAT", "Fiat Bridge", "FIAT", r"fiatbridge", []),
    ("BRG-OMNI", "Omni / Sovereign Bridge", "UMBRELLA", r"omnibridge|sovereignbridge|universal-bridges", ["services/sovereignbridge"]),
    ("BRG-LIFE", "LifeBridge", "LIFE", r"life-os|life.?bridge", ["korenet_infrastructure/bridges/life_bridge"]),
    ("BRG-SWIFT", "SWIFT / Messaging Bridge", "MESSAGING", r"swift|blockchainswiftbridge|koreswiftnet", []),
]

REQ = ["EXTERNAL_EVIDENCE_REQUIRED"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    workloads = load_workloads()
    institutions = load_institutions()
    nostro = load_nostro_banks()
    connectors = rail_connectors()
    agent_files = sorted(p.name for p in AGENTS.glob("*.agent.md"))
    svc_dirs = sorted(p.name for p in SERVICES.iterdir() if p.is_dir()) if SERVICES.exists() else []

    # ---------------- bridge registry + gap analysis ----------------
    registry, gaps = [], []
    for bid, name, btype, rx, code in BRIDGE_EVALUATION:
        wl = [w for w in workloads if re.search(rx, w["name"], re.I) or
              any(re.search(rx, i, re.I) for i in w["images"])]
        paths = [str(ROOT / p) for p in code if (ROOT / p).exists()]
        status, evidence, live, pending = classify(name, wl, paths)
        dup = len(live) > 3 and btype in ("UMBRELLA", "BANKING", "CHAIN")
        if dup:
            status = "DUPLICATE"
            evidence += f"; {len(live)} workloads claim this bridge — dedupe required"
        entry = {
            "bridgeId": bid, "name": name, "bridgeType": btype,
            "status": status, "evidence": evidence,
            "workloads": [{"namespace": w["namespace"], "name": w["name"],
                           "ready": f"{w['ready']}/{w['desired']}",
                           "images": w["images"]} for w in wl],
            "codePaths": [p.replace(str(ROOT) + "\\", "").replace(str(ROOT) + "/", "") for p in paths],
            "health": "HEALTHY" if live else ("BLOCKED" if pending else "NOT_CONFIGURED"),
            "owner": "Benjii Prime (orchestration authority)",
            "certification": "UNVERIFIED",
            "version": "77.7.7",
        }
        registry.append(entry)
        if status in ("MISSING", "PARTIAL", "BLOCKED", "DUPLICATE"):
            gaps.append({"bridgeId": bid, "name": name, "status": status, "evidence": evidence})

    # ---------------- catalogs ----------------
    bank_cat = [
        {"bankId": i["id"], "bankName": i.get("name"), "type": i["type"],
         "country": i.get("country"), "region": i.get("region"),
         "baseUrl": i.get("base_url"), "capabilities": i.get("capabilities", "UNKNOWN"),
         "credentialState": "UNKNOWN", "connectivityState": "UNKNOWN",
         "operationalState": "UNVERIFIED", "owner": i.get("owner", "unassigned")}
        for i in institutions if i["type"] in ("bank", "correspondent", "central_bank", "clearing", "messaging_network")
    ]

    nostro_cat = nostro

    node_workloads = [w for w in workloads if re.search(r"node|edge|validator|bank-node|fnb", w["name"], re.I)]
    node_cat = [
        {"nodeId": f"{w['namespace']}/{w['name']}", "nodeType":
         "EDGE_NODE" if "edge" in w["name"].lower() else
         "BANK_NODE" if "bank-node" in w["name"].lower() or "fnb" in w["name"].lower() else
         "VALIDATOR_NODE" if "validator" in w["name"].lower() or "bitcoin" in w["name"].lower() else
         "OBSERVABILITY_NODE" if re.search(r"dashboard|monitor|explorer", w["name"], re.I) else "CORE_NODE",
         "namespace": w["namespace"], "deployment": w["name"],
         "health": "HEALTHY" if w["ready"] >= 1 else ("OFFLINE" if w["desired"] == 0 else "DEGRADED"),
         "lastHeartbeat": None, "owner": "unassigned"}
        for w in node_workloads
    ]

    agent_cat = [
        {"agentId": f[:-9], "source": f".github/agents/{f}",
         "role": "BANK_AGENT" if re.search(r"bank|csob", f, re.I) else
                 "EDGE_AGENT" if "edge" in f.lower() else
                 "NODE_AGENT" if re.search(r"node|topology", f, re.I) else
                 "OPERATIONS_AGENT",
         "health": "UNKNOWN", "version": "77.7.7"}
        for f in agent_files
    ]

    route_cat = [
        {"routeId": f"ROUTE-{n['nostroId']}", "source": "KORENET",
         "destination": n.get("bankCode"), "region": n.get("region"),
         "currency": n.get("currency"), "rail": n.get("settlementWindow", "UNKNOWN"),
         "swift": n.get("swiftCode"), "status": n.get("status", "UNKNOWN")}
        for n in nostro
    ]

    connector_cat = [
        {"connectorId": c["connectorId"], "module": c["module"],
         "protocol": "BANK_API", "authentication": "KEY_VAULT_REFERENCE",
         "health": "UNKNOWN", "owner": "unassigned"}
        for c in connectors
    ]

    event_cat = [
        "bridge.node.registered", "bridge.node.online", "bridge.node.degraded", "bridge.node.offline",
        "bridge.bank.connected", "bridge.bank.degraded", "bridge.bank.disconnected",
        "bridge.route.available", "bridge.route.unavailable",
        "bridge.message.received", "bridge.message.validated", "bridge.message.routed", "bridge.message.failed",
        "bridge.settlement.requested", "bridge.settlement.status_changed",
        "bridge.reconciliation.break", "bridge.reconciliation.resolved",
        "krpt.bridge.node_offline", "krpt.bridge.bank_degraded", "krpt.bridge.route_failed",
        "krpt.bridge.message_rejected", "krpt.bridge.settlement_exception", "krpt.bridge.reconciliation_break",
    ]

    ledger_map = {
        "internal": ["KoreNet ledger", "treasury ledger", "audit ledger"],
        "shadow": ["bank shadow ledger", "settlement shadow ledger"],
        "states": ["INTERNAL_SHADOW_STATE", "BANK_CONFIRMED_STATE",
                   "SETTLEMENT_CONFIRMED_STATE", "RECONCILED_STATE"],
        "rule": "A shadow-ledger entry alone is not proof of external posting.",
    }

    # ---------------- topology ----------------
    regions = {}
    for i in institutions:
        r = i.get("region") or "GLOBAL"
        regions.setdefault(r, {"region": r, "countries": set(), "institutions": []})
        regions[r]["institutions"].append(i["id"])
        if i.get("country"):
            regions[r]["countries"].add(i["country"])
    topology = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "controlPlane": "OMEGAFINAL / Benjii Prime",
        "umbrella": "CONTINENTAL_BRIDGE",
        "regions": [
            {"region": r, "countries": sorted(v["countries"]), "institutions": v["institutions"]}
            for r, v in sorted(regions.items())
        ],
        "deployedBridgeWorkloads": [
            {"namespace": w["namespace"], "name": w["name"], "ready": f"{w['ready']}/{w['desired']}"}
            for w in workloads if "bridge" in w["name"].lower()
        ],
    }

    readiness = [
        {"bridgeId": e["bridgeId"], "name": e["name"], "registered": True,
         "connected": e["status"] == "EXISTING", "routable": e["status"] == "EXISTING",
         "observable": e["status"] in ("EXISTING", "PARTIAL", "BLOCKED"),
         "tested": False, "certified": False,
         "productionReady": e["status"] == "EXISTING" and not e["workloads"] == []}
        for e in registry
    ]

    # Banking-bridge specific registries (mandate deliverable names)
    capability_registry = [
        {**b, "paymentCapabilities": "UNKNOWN",
         "settlementCapabilities": "UNKNOWN",
         "statementCapabilities": "UNKNOWN",
         "balanceCapabilities": "UNKNOWN",
         "reconciliationCapabilities": "UNKNOWN",
         "realtimeCapabilities": "UNKNOWN",
         "lastSuccess": None, "lastFailure": None}
        for b in bank_cat
    ]
    adapter_registry = [
        {"adapterId": c["connectorId"].replace("_connector", ""),
         "domain": "BANKING", "provider": c["connectorId"],
         "module": c["module"],
         "supportedOperations": [
             "GetCapabilities", "HealthCheck", "SubmitInstruction",
             "GetInstructionStatus", "GetTransactionStatus", "GetStatement",
             "GetAccountInformation", "GetSettlementStatus",
             "GetAcknowledgement", "GetReconciliationData",
         ],
         "unsupportedSemantics": "adapter methods not implemented return UNSUPPORTED — never fabricated",
         "health": "UNKNOWN", "version": "77.7.7", "owner": "unassigned"}
        for c in connectors
    ]
    health_dashboard = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "overall": "DEGRADED" if gaps else "HEALTHY",
        "byStatus": {s: [e["bridgeId"] for e in registry if e["status"] == s]
                     for s in {e["status"] for e in registry}},
        "byRegion": topology["regions"],
    }

    def dump(name, obj):
        (OUT / name).write_text(json.dumps(obj, indent=1), encoding="utf-8")

    dump("BANKING_BRIDGE_CAPABILITY_REGISTRY.json", capability_registry)
    dump("BANKING_BRIDGE_CONNECTOR_REGISTRY.json", connector_cat)
    dump("BANKING_BRIDGE_ADAPTER_REGISTRY.json", adapter_registry)
    dump("BRIDGE_HEALTH_DASHBOARD.json", health_dashboard)

    dump("OMEGAFINAL_BRIDGE_REGISTRY.json", {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "workloadEvidenceSource": "artifacts/bridge-discovery/k8s-workloads.txt",
        "bridges": registry})
    dump("CONTINENTAL_BRIDGE_MASTER_TOPOLOGY.json", topology)
    dump("CONTINENTAL_BRIDGE_BANK_CATALOG.json", bank_cat)
    dump("CONTINENTAL_BRIDGE_NODE_CATALOG.json", node_cat)
    dump("CONTINENTAL_BRIDGE_AGENT_CATALOG.json", agent_cat)
    dump("CONTINENTAL_BRIDGE_ROUTE_CATALOG.json", route_cat)
    dump("CONTINENTAL_BRIDGE_CONNECTOR_CATALOG.json", connector_cat)
    dump("CONTINENTAL_BRIDGE_EVENT_CATALOG.json", event_cat)
    dump("CONTINENTAL_BRIDGE_LEDGER_MAP.json", ledger_map)
    dump("BRIDGE_GAP_ANALYSIS.json", {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "EXISTING_BRIDGES": [g["bridgeId"] for g in registry if g["status"] == "EXISTING"],
        "PARTIAL_BRIDGES": [g["bridgeId"] for g in registry if g["status"] == "PARTIAL"],
        "MISSING_REQUIRED_BRIDGES": [g["bridgeId"] for g in registry if g["status"] == "MISSING"],
        "DUPLICATE_BRIDGES": [g["bridgeId"] for g in registry if g["status"] == "DUPLICATE"],
        "BRIDGES_BLOCKED": [g["bridgeId"] for g in registry if g["status"] == "BLOCKED"],
        "detail": gaps})
    dump("BRIDGE_READINESS_MATRIX.json", readiness)

    counts = {}
    for e in registry:
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    print(json.dumps({"bridgesEvaluated": len(registry), "statusCounts": counts,
                      "banks": len(bank_cat), "nodes": len(node_cat),
                      "agents": len(agent_cat), "routes": len(route_cat),
                      "connectors": len(connector_cat)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
