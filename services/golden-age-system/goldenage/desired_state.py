"""Desired-state manifest and observed-state drift reconciliation.

The desired manifest is declarative config-as-data. Observed state is
computed from live probes. The drift report diffs the two — automatic
reconciliation is limited to reporting; any change requiring authorization
enters the approval path rather than being self-applied.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from .evidence import canonical_json

DESIRED_STATE_MANIFEST = {
    "manifestId": "GAS_DESIRED_STATE_MANIFEST",
    "version": "1.0.0",
    "system": "golden-age-system",
    "namespace": "korenet-prod",
    "services": {
        "golden-age-system": {
            "image": "korenetregistry.azurecr.io/golden-age-system",
            "replicas": 2,
            "port": 8080,
            "healthPath": "/healthz",
            "readinessPath": "/readyz",
        }
    },
    "infrastructure": {
        "sqlServer": {"required": True, "platform": "Microsoft SQL Server / Azure SQL",
                      "schema": "gas", "env": "GAS_SQL_CONNECTION_STRING"},
        "serviceBus": {"required": True, "env": "SERVICE_BUS_NAMESPACE_FQDN",
                       "topics": ["korenet-gas-events", "korenet-infrastructure-errors"]},
        "korechainRpc": {"required": True, "env": "KORECHAIN_RPC_URL"},
        "evidenceDir": {"required": True, "env": "KORENET_SOVEREIGN_EVIDENCE_DIR"},
    },
    "security": {
        "receiptSigningKey": {"required": True, "env": "GAS_RECEIPT_LICK_KEY"},
        "certSigningKey": {"required": True, "env": "GAS_SIGNING_LICK_KEY"},
        "fleetAuth": {"required": True, "env": "GAS_AUTH_ENFORCE=true"},
        "jwtKey": {"required": True, "env": "GAS_JWT_PUBLIC_KEY"},
        "mtls": {"required": True, "enforcement": "ingress"},
    },
    "policies": {
        "failClosed": True,
        "executionAuthorized": False,
        "postgresRejected": True,
        "selfCertificationProhibited": True,
    },
    "recovery": {"outboxResumable": True, "restartPolicy": "Always",
                 "rpo": "outbox+ledger durability", "rto": "pod reschedule"},
    "compliance": {"auditTrail": "gas.audit_event", "correlationIds": "required",
                   "retentionClass": "sovereign"},
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def desired_manifest() -> dict:
    manifest = dict(DESIRED_STATE_MANIFEST)
    manifest["generatedAtUtc"] = _now()
    manifest["sha256"] = hashlib.sha256(
        canonical_json(DESIRED_STATE_MANIFEST).encode("utf-8")
    ).hexdigest()
    return manifest


def observed_state(config, store, dispatcher) -> dict:
    surface = config.surface()
    try:
        store_ok = bool(store.ping())
    except Exception:
        store_ok = False
    observed = {
        "manifestId": "GAS_OBSERVED_STATE_MANIFEST",
        "observedAtUtc": _now(),
        "persistence": {
            "configured": surface["sqlConfigured"],
            "durable": getattr(store, "durable", False),
            "reachable": store_ok,
            "backend": getattr(store, "backend", "unknown"),
        },
        "eventing": {
            "configured": surface["serviceBusConfigured"],
            "dispatcherRunning": dispatcher.running,
            "pendingOutbox": _safe(store.pending_outbox_count),
            "lastDispatchAt": dispatcher.last_dispatch_at,
            "lastError": dispatcher.last_error,
        },
        "security": {
            "receiptSigningKey": surface["receiptSigningKeyProvisioned"],
            "certSigningKey": surface["certificateSigningKeyProvisioned"],
            "authEnforced": surface["authEnforced"],
            "jwtKeyProvisioned": surface["jwtKeyProvisioned"],
        },
        "integrations": {
            "korechainRpc": surface["korechainRpcConfigured"],
            "evidenceDirConfigured": bool(config.evidence_dir),
        },
        "genesis": store.genesis_current()["current_state"],
        "auditEvents": _safe(store.audit_count),
    }
    observed["sha256"] = hashlib.sha256(
        canonical_json({k: v for k, v in observed.items() if k != "sha256"}).encode("utf-8")
    ).hexdigest()
    return observed


def drift_report(config, store, dispatcher) -> dict:
    surface = config.surface()
    durable = getattr(store, "durable", False)
    try:
        store_ok = bool(store.ping())
    except Exception:
        store_ok = False

    drifts = []

    def check(path: str, desired, observed) -> None:
        if observed != desired:
            drifts.append({
                "path": path, "desired": desired, "observed": observed,
                "severity": "HIGH" if desired is True and not observed else "MEDIUM",
                "reconciliation": "requires authorized change — reported, not self-applied",
            })

    check("infrastructure.sqlServer.configured", True, surface["sqlConfigured"])
    check("infrastructure.sqlServer.reachable", True, durable and store_ok)
    check("infrastructure.sqlServer.durable", True, durable)
    check("infrastructure.serviceBus.configured", True, surface["serviceBusConfigured"])
    check("infrastructure.korechainRpc.configured", True, surface["korechainRpcConfigured"])
    check("security.receiptSigningKey.provisioned", True, surface["receiptSigningKeyProvisioned"])
    check("security.certSigningKey.provisioned", True, surface["certificateSigningKeyProvisioned"])
    check("security.fleetAuth.enforced", True, surface["authEnforced"])
    check("security.jwtKey.provisioned", True, surface["jwtKeyProvisioned"])

    return {
        "reportId": "GAS_GAS_DRIFT_REPORT",
        "generatedAtUtc": _now(),
        "driftCount": len(drifts),
        "converged": not drifts,
        "drifts": drifts,
        "note": "drift is reported for authorized reconciliation — never auto-remediated on gated surfaces",
    }


def _safe(fn) -> int | None:
    try:
        return fn()
    except Exception:
        return None
