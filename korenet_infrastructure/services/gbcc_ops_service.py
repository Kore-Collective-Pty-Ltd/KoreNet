"""GBCC Ops dashboard - bank ACK aggregation, escalations, sentinel posture."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]

_STATUTORY_EXECUTION_PATHS = (
    _REPO_ROOT / "evidence" / "payroll-statutory-remittance" / "execution-fleet-25.json",
    _REPO_ROOT / "evidence" / "payroll-statutory-remittance" / "execution-fleet-250.json",
)

_BANK_ACK_EVIDENCE_DIRS = (
    _REPO_ROOT / "evidence" / "payroll-statutory-remittance",
    _REPO_ROOT / "deployments" / "sovereign_evidence" / "statutory_remittance_fleet_250_202606",
    _REPO_ROOT / "artifacts" / "emergency_payroll",
)

_data_path = os.environ.get("KORENET_DATA_PATH", "").strip()
_GBCC_AUDIT_DIR = (
    Path(_data_path) / "gbcc_audit" if _data_path else _REPO_ROOT / "gbcc_audit"
)

_SENTINEL_POSTURE_PATH = Path(
    os.environ.get(
        "SENTINEL_GBCC_POSTURE_PATH",
        str(_REPO_ROOT / "Sentinel.Core" / "Config" / "gbcc-final-handover-posture.json"),
    )
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_module_endpoint() -> Optional[str]:
    for key in (
        "GBCCOPSDASHBOARD_ENDPOINT",
        "GBCC_OPS_DASHBOARD_ENDPOINT",
        "GBCC_ENDPOINT",
        "GlobalBankLedgerSync__GbccEndpoint",
        "GlobalRestrictionRevocation__GbccEndpoint",
    ):
        value = os.environ.get(key, "").strip()
        if value:
            return value
    return None


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, OSError):
        return None


def _env_statutory_ack() -> Optional[Dict[str, Any]]:
    ack = (os.environ.get("PAYROLL_STATUTORY_BANK_ACK") or "").strip()
    if not ack:
        return None
    try:
        from korenet_infrastructure.sovereign.bank_channel_ack import is_valid_ack_reference

        if not is_valid_ack_reference(ack):
            return None
    except Exception:
        pass
    return {
        "reference": ack,
        "status": "ACK_CAPTURED",
        "source": "ENV:PAYROLL_STATUTORY_BANK_ACK",
        "acknowledgedBy": os.environ.get("PAYROLL_STATUTORY_BANK_ACK_BY", "OPERATOR"),
    }


def _scan_evidence_bank_acks() -> List[Dict[str, Any]]:
    captured: List[Dict[str, Any]] = []
    for base in _BANK_ACK_EVIDENCE_DIRS:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.json")):
            data = _read_json(path)
            if not data:
                continue
            ack_ref = (
                data.get("bankAck")
                or data.get("bank_ack")
                or data.get("ack_reference")
                or data.get("ackReference")
            )
            if ack_ref:
                captured.append(
                    {
                        "reference": str(ack_ref),
                        "status": str(data.get("status") or "ACK_CAPTURED"),
                        "source": f"EVIDENCE:{path.relative_to(_REPO_ROOT)}",
                        "amount": data.get("amount"),
                        "currency": data.get("currency"),
                    }
                )
    return captured


def _statutory_dispatch_pending() -> List[Dict[str, Any]]:
    pending: List[Dict[str, Any]] = []
    env_ack = _env_statutory_ack()
    if env_ack:
        return pending

    evidence_acks = _scan_evidence_bank_acks()
    if evidence_acks:
        return pending

    for path in _STATUTORY_EXECUTION_PATHS:
        data = _read_json(path)
        if not data:
            continue
        if str(data.get("status", "")).upper() != "EXECUTED_LIVE_DISPATCH":
            continue
        dispatch = data.get("dispatch") or {}
        correlation = data.get("correlationId") or data.get("correlation_id")
        emp201 = (data.get("aggregate") or {}).get("emp201Prn") or (
            (dispatch.get("sars") or {}).get("reference")
        )
        pending.append(
            {
                "reference": emp201 or correlation or path.stem,
                "status": "PENDING_BANK_ACK",
                "amount": (dispatch.get("sars") or {}).get("amount"),
                "currency": "ZAR",
                "correlationId": correlation,
                "executionEvidence": str(path.relative_to(_REPO_ROOT)),
                "channel": "STANDARD_BANK_STATUTORY_EFT",
            }
        )
    return pending


def _payment_monitor_pending() -> List[Dict[str, Any]]:
    pending: List[Dict[str, Any]] = []
    try:
        from korenet_infrastructure.services.payment_monitor import (
            AlertStatus,
            PaymentMonitor,
        )

        monitor = PaymentMonitor()
        for alert in monitor.get_alerts(status=AlertStatus.OPEN, limit=50):
            msg = (alert.message or "").lower()
            if "bank" in msg and "ack" in msg:
                pending.append(
                    {
                        "reference": alert.alert_id,
                        "status": "PENDING_BANK_ACK",
                        "severity": alert.severity.value,
                        "message": alert.message,
                        "source": "PaymentMonitor",
                    }
                )
    except Exception:
        pass
    return pending


def aggregate_pending_bank_acks() -> Dict[str, Any]:
    """Aggregate statutory / corridor bank ACK posture (read-only)."""
    env_ack = _env_statutory_ack()
    if env_ack:
        return {
            "success": True,
            "service": "GBCCOpsDashboard",
            "status": "BANK_ACK_CAPTURED",
            "pendingCount": 0,
            "pending": [],
            "captured": [env_ack],
            "moduleEndpoint": _resolve_module_endpoint() or "missing",
            "timestamp": _utcnow(),
        }

    evidence = _scan_evidence_bank_acks()
    if evidence:
        return {
            "success": True,
            "service": "GBCCOpsDashboard",
            "status": "BANK_ACK_CAPTURED",
            "pendingCount": 0,
            "pending": [],
            "captured": evidence[:25],
            "moduleEndpoint": _resolve_module_endpoint() or "missing",
            "timestamp": _utcnow(),
        }

    pending: List[Dict[str, Any]] = []
    pending.extend(_statutory_dispatch_pending())
    pending.extend(_payment_monitor_pending())

    return {
        "success": True,
        "service": "GBCCOpsDashboard",
        "status": "PENDING_BANK_ACK" if pending else "NO_PENDING_ACKS",
        "pendingCount": len(pending),
        "pending": pending[:25],
        "moduleEndpoint": _resolve_module_endpoint() or "missing",
        "timestamp": _utcnow(),
    }


def _load_escalation_files() -> List[Dict[str, Any]]:
    escalations: List[Dict[str, Any]] = []
    if not _GBCC_AUDIT_DIR.is_dir():
        return escalations

    patterns = ("gbcc_escalation_*.json", "escalation_*.json", "TRIGGER-*.json")
    paths: List[Path] = []
    for pattern in patterns:
        paths.extend(_GBCC_AUDIT_DIR.glob(pattern))

    for path in sorted(set(paths)):
        data = _read_json(path)
        if not data:
            continue
        status = str(data.get("status") or data.get("state") or "OPEN").upper()
        if status in ("RESOLVED", "CLOSED"):
            continue
        escalations.append(
            {
                "triggerId": data.get("triggerId") or data.get("trigger_id") or path.stem,
                "triggerType": data.get("triggerType") or data.get("trigger_type"),
                "severity": data.get("severity") or data.get("defaultSeverity"),
                "description": data.get("description") or data.get("message"),
                "affectedBank": data.get("affectedBank") or data.get("bank"),
                "status": status,
                "triggeredAt": data.get("triggeredAt") or data.get("created_at"),
                "source": f"gbcc_audit:{path.name}",
            }
        )
    return escalations


def _payment_monitor_escalations() -> List[Dict[str, Any]]:
    escalations: List[Dict[str, Any]] = []
    try:
        from korenet_infrastructure.services.payment_monitor import (
            AlertSeverity,
            AlertStatus,
            PaymentMonitor,
        )

        monitor = PaymentMonitor()
        for alert in monitor.get_alerts(status=AlertStatus.OPEN, limit=25):
            escalations.append(
                {
                    "triggerId": f"ALERT-{alert.alert_id}",
                    "triggerType": "PAYMENT_MONITOR_ALERT",
                    "severity": alert.severity.value,
                    "description": alert.message,
                    "affectedBank": alert.corridor or "GLOBAL",
                    "status": alert.status.value,
                    "triggeredAt": alert.created_at,
                    "source": "PaymentMonitor",
                }
            )
        critical = [
            e for e in escalations if e.get("severity") == AlertSeverity.CRITICAL.value
        ]
        if critical:
            return escalations
    except Exception:
        pass
    return escalations


def aggregate_active_escalations() -> Dict[str, Any]:
    escalations = _load_escalation_files()
    if not escalations:
        escalations = _payment_monitor_escalations()

    return {
        "success": True,
        "service": "GBCCOpsDashboard",
        "escalations": escalations,
        "activeCount": len(escalations),
        "escalationConfig": {
            "enabled": True,
            "rules": [
                {
                    "ruleId": "RULE-VISIBILITY-MISMATCH",
                    "ruleName": "Bank Visibility Mismatch Detection",
                    "triggerType": "BANK_VISIBILITY_MISMATCH",
                    "enabled": True,
                    "defaultSeverity": "CRITICAL",
                },
                {
                    "ruleId": "RULE-SETTLEMENT-SLA",
                    "ruleName": "Settlement Delay Beyond SLA",
                    "triggerType": "SETTLEMENT_DELAY_SLA_BREACH",
                    "enabled": True,
                    "defaultSeverity": "WARNING",
                },
                {
                    "ruleId": "RULE-STATUTORY-BANK-ACK",
                    "ruleName": "Statutory EFT Bank ACK Pending",
                    "triggerType": "PENDING_BANK_ACK",
                    "enabled": True,
                    "defaultSeverity": "WARNING",
                },
            ],
            "slaConfig": {
                "settlementSLA": "4 hours",
                "visibilityReconciliationSLA": "1 hour",
                "bankResponseSLA": "24 hours",
                "escalationAckSLA": "30 minutes",
            },
        },
        "timestamp": _utcnow(),
    }


def load_sentinel_posture() -> Dict[str, Any]:
    data = _read_json(_SENTINEL_POSTURE_PATH)
    mode = "EXECUTE_WITH_HUMAN_ACK"
    if data:
        mode = str(data.get("sentinel_mode") or data.get("mode") or mode)
    return {
        "status": "ARMED",
        "statusColor": "amber",
        "mode": mode,
        "posturePath": str(_SENTINEL_POSTURE_PATH),
        "postureLoaded": data is not None,
    }
