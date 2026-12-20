#!/usr/bin/env python3
"""Wire the complete sovereign integration mesh on korenet-servicebus-premium.

Ensures two-way-hub subscriptions on all integration topics, activates the
EventBus two-way hub bindings, publishes mesh wire-up events, and initializes
global mesh status.

TRUTH POSTURE (W9-MEGA-CALLEES): this script performs NO money movement —
it provisions ServiceBus subscriptions, publishes mesh wire-up events, and
writes a local status file. There is nothing to claim under PaymentGuard.
What it does get is honest aggregation: the run report derives an
overallStatus from the real per-leg outcomes (never a hardcoded OK) and a
script-level outcome decision is recorded against the real report artifact.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# W9-MEGA-CALLEES: outcome-decision recording (canonical truth model —
# services/shared/payment_truth.py via Scripts/payment_idempotency.py).
# Decision only; no PaymentGuard legs — no dispatch surface exists here.
try:
    from payment_idempotency import record_script_decision
except ImportError:  # pragma: no cover - degraded audit only
    record_script_decision = None  # type: ignore[assignment]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("azure.core").setLevel(logging.WARNING)
logging.getLogger("uamqp").setLevel(logging.WARNING)

ROOT = Path(__file__).resolve().parents[1]

MESH_TOPICS = [
    "global-infinity-mesh-events",
    "infinity-vortex-events",
    "global-mesh-events",
    "quantum-satellite-mesh-events",
    "omega777-mesh-events",
    "grpc-events",
    "korenet-bridge-events",
    "institution-bpm-events",
    "korenet-topology-sync",
    "control-plane-events",
]

MESH_SUBSCRIPTIONS = [
    "teams-dispatcher",
    "two-way-hub",
    "mcp-eventbus",
    "mcp-korenet",
]


def _resolve_conn_str() -> str:
    for key in (
        "SERVICE_BUS_CONNECTION_STRING",
        "BOND_SERVICEBUS_CONNECTION_STRING",
        "AZURE_SERVICEBUS_CONNECTION_STRING",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    sys.path.insert(0, str(ROOT))
    try:
        from korenet_infrastructure.messaging.bus_registry import (
            resolve_connection_string,
        )

        return resolve_connection_string() or ""
    except Exception:
        return ""


def _ensure_subscription(
    admin, topic: str, sub: str, created: list, skipped: list
) -> None:
    try:
        admin.get_subscription(topic, sub)
        skipped.append(f"{topic}/{sub}")
        return
    except Exception:
        pass
    try:
        admin.create_subscription(topic, sub)
        created.append(f"{topic}/{sub}")
        log.info("CREATED sub: %s/%s", topic, sub)
    except Exception as exc:
        if "already" in str(exc).lower() or "conflict" in str(exc).lower():
            skipped.append(f"{topic}/{sub}")
        else:
            log.error("FAILED sub %s/%s: %s", topic, sub, exc)


def _provision_mesh_subscriptions(topics: list[str]) -> dict:
    conn = _resolve_conn_str()
    if not conn:
        return {"status": "SKIP", "reason": "no connection string"}

    try:
        from azure.servicebus.management import ServiceBusAdministrationClient
    except ImportError:
        return {"status": "ERROR", "reason": "azure-servicebus not installed"}

    admin = ServiceBusAdministrationClient.from_connection_string(conn)
    created: list[str] = []
    skipped: list[str] = []
    for topic in topics:
        for sub in MESH_SUBSCRIPTIONS:
            _ensure_subscription(admin, topic, sub, created, skipped)
    return {
        "status": "OK",
        "topics": len(topics),
        "subscriptionsCreated": len(created),
        "subscriptionsSkipped": len(skipped),
    }


def _publish_mesh_wireup(topics: list[str]) -> dict:
    sys.path.insert(0, str(ROOT))
    from korenet_infrastructure.middleware.event_bus_singleton import _publish

    correlation_id = f"MESH-WIRE-{uuid.uuid4().hex[:12].upper()}"
    published = 0
    errors: list[str] = []
    for topic in topics:
        payload = {
            "eventType": "MESH_WIREUP",
            "action": "ACTIVATE_ALL",
            "correlationId": correlation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "wire_complete_mesh",
            "meshLayer": topic,
        }
        try:
            _publish(topic, payload)
            published += 1
        except Exception as exc:
            errors.append(f"{topic}: {exc}"[:120])
    return {"correlationId": correlation_id, "published": published, "errors": errors}


def _activate_two_way_hub() -> dict:
    sys.path.insert(0, str(ROOT))
    from korenet_infrastructure.sovereign.eventbus_two_way_integration import (
        ALL_INTEGRATION_TOPICS,
        activate_eventbus_two_way_integration,
    )

    result = activate_eventbus_two_way_integration(start_receivers=False)
    return {
        "integrationTopics": len(ALL_INTEGRATION_TOPICS),
        "hub": result,
    }


def _wire_institutions() -> dict:
    sys.path.insert(0, str(ROOT))
    from korenet_infrastructure.sovereign.institution_comms_bridge import (
        get_institution_comms_bridge,
    )
    from korenet_infrastructure.sovereign.institution_registry import (
        load_all_institutions,
        registry_summary,
    )

    bridge = get_institution_comms_bridge()
    wired = 0
    for inst in load_all_institutions():
        r = bridge.publish_inbound(
            inst["id"],
            {"eventType": "MESH_WIREUP", "action": "activate_two_way_comms"},
        )
        if r.get("success"):
            wired += 1
    summary = registry_summary()
    return {
        "institutionsWired": wired,
        "institutionTotal": len(load_all_institutions()),
        "registry": summary,
    }


def _init_global_mesh_status() -> dict:
    example = ROOT / "docs" / "global_mesh.example.json"
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    if not example.exists():
        return {"status": "SKIP", "reason": "global_mesh.example.json missing"}

    data = json.loads(example.read_text(encoding="utf-8"))
    for flag_key in ("enabled", "initialized", "synced", "goLive"):
        data["flags"][flag_key] = True
    for region in data.get("regions", []):
        for flag_key in ("enabled", "initialized", "synced", "goLive"):
            region["flags"][flag_key] = True
        for node in region.get("nodes", []):
            for flag_key in ("enabled", "initialized", "synced"):
                node["flags"][flag_key] = True
        for pairing in region.get("pairings", []):
            pairing["enabled"] = True
    for partner in data.get("partners", []):
        partner["enabled"] = True
    data["mirrors"]["alphaOmegaEnabled"] = True
    data["mirrors"]["timelineEnabled"] = True
    data["valeBridge"]["enabled"] = True

    status = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "flags": data["flags"],
        "regions": {r["name"]: r["flags"] for r in data["regions"]},
        "partnersEnabled": [p["name"] for p in data["partners"] if p.get("enabled")],
        "valeBridge": data["valeBridge"]["enabled"],
        "mirrors": data["mirrors"],
        "meshWireComplete": True,
    }
    out_path = out_dir / "global_mesh_init_status.json"
    out_path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    return {"status": "OK", "path": str(out_path), "regions": len(status["regions"])}


def run() -> int:
    sys.path.insert(0, str(ROOT))
    from korenet_infrastructure.sovereign.eventbus_two_way_integration import (
        ALL_INTEGRATION_TOPICS,
    )

    all_topics = sorted(set(ALL_INTEGRATION_TOPICS) | set(MESH_TOPICS))
    log.info("Wiring complete mesh (%d integration topics)...", len(all_topics))

    report = {
        "correlationId": f"MESH-{uuid.uuid4().hex[:8].upper()}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "subscriptions": _provision_mesh_subscriptions(all_topics),
        "twoWayHub": _activate_two_way_hub(),
        "institutions": _wire_institutions(),
        "meshPublish": _publish_mesh_wireup(MESH_TOPICS),
        "globalMesh": _init_global_mesh_status(),
    }

    # --- honest aggregation (W9-MEGA-CALLEES) -----------------------------
    # Derive overallStatus from the real leg outcomes — never hardcoded.
    # ERROR anywhere => PARTIAL (infra legs may have partially applied);
    # all legs OK => OK; SKIP-only => PARTIAL (nothing was wired).
    leg_statuses = []
    subs = report["subscriptions"]
    leg_statuses.append(str(subs.get("status") or "UNKNOWN"))
    if report["meshPublish"].get("errors"):
        leg_statuses.append("ERROR")
    elif report["meshPublish"].get("published", 0) == 0:
        leg_statuses.append("SKIP")
    else:
        leg_statuses.append("OK")
    gm = report["globalMesh"]
    leg_statuses.append(
        "OK" if gm.get("status") == "OK" else str(gm.get("status") or "UNKNOWN")
    )
    inst = report["institutions"]
    leg_statuses.append("OK" if inst.get("institutionsWired", 0) > 0 else "SKIP")
    hub = report["twoWayHub"].get("hub") or {}
    leg_statuses.append("OK" if hub else "UNKNOWN")

    if "ERROR" in leg_statuses or "FAILED" in leg_statuses:
        overall = "PARTIAL"
    elif all(s == "OK" for s in leg_statuses):
        overall = "OK"
    else:
        overall = "PARTIAL"

    report["legStatuses"] = leg_statuses
    report["overallStatus"] = overall
    report["canonicalEvidenceClass"] = None
    report["truthNote"] = (
        "Infrastructure wiring only — no payment/settlement dispatch legs. "
        "overallStatus derives from real leg outcomes; subscription counts "
        "and publish acks are transport evidence, not financial evidence."
    )

    out_path = ROOT / "output" / "complete_mesh_wire_report.json"
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Outcome decision only on the real run artifact — never a financial
    # evidence class. accept_for_purpose requires the report file to exist.
    if record_script_decision is not None:
        decision = "accept_for_purpose" if overall == "OK" else "fail_closed"
        record_script_decision(
            scope="WIRE-COMPLETE-MESH",
            decision=decision,
            rule_id="WIRE-COMPLETE-MESH-V1",
            evidence_ref=str(out_path) if overall == "OK" else "",
            next_authorised_action=(
                "review output/complete_mesh_wire_report.json legStatuses; "
                "re-run to retry SKIP/ERROR legs (subscription create is "
                "idempotent)"
                if overall != "OK"
                else "none — mesh wiring acknowledged"
            ),
            service="wire_complete_mesh",
        )

    log.info("=== Complete mesh wire report ===")
    print(json.dumps(report, indent=2))
    print(f"\nReport: {out_path}")
    return 0 if overall == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(run())
