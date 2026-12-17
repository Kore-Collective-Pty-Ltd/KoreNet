"""Event classification and remediation-intent resolution.

This module is the authority boundary made executable. The KoreOps grant
(orchestration-agents.option3.yaml: authorisedAuthorities.ops.autoRemediate)
is armed for support and operational remediation — workload restarts, queue
observation, alert triage — and deliberately nothing else.

THE FINANCIAL FAIL-CLOSED BOUNDARY
----------------------------------
An event classified FINANCIAL can never produce a remediation action. It
produces an audit record and an escalation. There is no configuration flag,
no payload field, and no severity level that overrides this — a bus message
must never be sufficient authority to affect money movement, settlement,
ledger, vault, bank-instruction or escrow state. That is the same property
the FNB worker's vault binding encodes: autonomy stops at the book.

TARGET GUARD
------------
Even within an allowed namespace, workload names matching the financial
denylist (pnr, settlement, ledger, vault, treasury, escrow, executor,
bank-*) are denied: restarting a settlement or gating component is a
state-surface action, not workload hygiene. Denied intents become
proposals — auditable, visible to humans, never executed.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------
CLASS_FINANCIAL = "financial"
CLASS_OPS = "ops"
CLASS_SENTINEL = "sentinel-escalation"
CLASS_GBCC = "gbcc-handover"
CLASS_UNKNOWN = "unknown"

FINANCIAL_TOPICS = {
    "korenet-payment-errors",
    "korenet-settlement-errors",
}

# Any of these in eventType / error code / subject is treated as a financial
# or gating surface — fail closed, escalate, never touch.
_FINANCIAL_RE = re.compile(
    r"payment|settlement|ledger|vault|treasury|escrow|nostro|pacs\.|pain\.|"
    r"camt\.|mt\d{3}|runbook|pnr|kill.?switch|posting|bank.?instruction|"
    r"clearing|swift|liquidity.?transfer",
    re.IGNORECASE,
)

_SENTINEL_RE = re.compile(r"sentinel|krpt|tier.?[0-5]", re.IGNORECASE)
_GBCC_RE = re.compile(r"gbcc|handover", re.IGNORECASE)

# Workload names that may never be restarted/deleted by automation, even
# inside an allowed namespace. Financial and gating surfaces.
_TARGET_DENY_RE = re.compile(
    r"pnr|settlement|ledger|vault|treasury|escrow|executor|payment|"
    r"clearing|ingestor|bank-|rail|korebridge",
    re.IGNORECASE,
)

# Signals that a workload restart is the right class of fix.
_RESTART_HINT_RE = re.compile(
    r"crashloopbackoff|imagepullbackoff|errimagepull|oomkilled|unhealthy|"
    r"notready|restart|stuck|hang|deadlock",
    re.IGNORECASE,
)

# Signals that mean "look, don't touch" — queue/dlq work on foreign traffic
# needs identification and owner authorisation first.
_PROPOSE_ONLY_RE = re.compile(r"dead.?letter|dlq|backlog|queue.?depth", re.IGNORECASE)

ALLOWED_ACTIONS = {"restart-deployment", "restart-pod"}


def _text_of(event: Mapping[str, Any]) -> str:
    parts: List[str] = [
        str(event.get("eventType") or ""),
        str(event.get("subject") or ""),
        str(event.get("errorCode") or ""),
        str((event.get("error") or {}).get("code") or "")
        if isinstance(event.get("error"), Mapping)
        else "",
    ]
    payload = event.get("payload")
    if isinstance(payload, Mapping):
        parts.append(str(payload.get("kind") or ""))
        parts.append(str(payload.get("category") or ""))
        parts.append(str(payload.get("code") or ""))
    return " ".join(p for p in parts if p)


def classify(event: Mapping[str, Any], topic: str) -> str:
    """Assign the governance class for an inbound event."""
    if topic in FINANCIAL_TOPICS:
        return CLASS_FINANCIAL
    text = _text_of(event)
    if _FINANCIAL_RE.search(text):
        return CLASS_FINANCIAL
    if _SENTINEL_RE.search(text) or "sentinel" in topic:
        return CLASS_SENTINEL
    if _GBCC_RE.search(text) or "gbcc" in topic:
        return CLASS_GBCC
    if text:
        return CLASS_OPS
    return CLASS_UNKNOWN


def _target_denied(name: str) -> bool:
    return bool(_TARGET_DENY_RE.search(name))


def resolve_intent(
    event: Mapping[str, Any], cls: str
) -> Dict[str, Any]:
    """Map a classified event to a remediation intent.

    Returns a dict with ``kind``:
      - ``action``   — an allowed, executable remediation (restart-*, in-ns,
                       not denylisted, not propose-only)
      - ``propose``  — a remediation would help but is not auto-executable
                       (denylisted target, queue work, missing target)
      - ``escalate`` — financial / sentinel / handover classes: human or
                       gated-authority decision required
      - ``observe``  — nothing actionable; audit only
    """
    payload = event.get("payload") if isinstance(event.get("payload"), Mapping) else {}
    remediation = (
        payload.get("remediation") if isinstance(payload.get("remediation"), Mapping)
        else {}
    )

    if cls == CLASS_FINANCIAL:
        return {
            "kind": "escalate",
            "reason": "financial-surface",
            "detail": "financial/gating events are never auto-remediated; "
            "routed to audit + escalation only",
        }
    if cls in (CLASS_SENTINEL, CLASS_GBCC):
        return {
            "kind": "escalate",
            "reason": f"{cls}-authority",
            "detail": "acknowledged and escalated; containment or handover "
            "steps touching state remain behind the commit gate",
        }

    requested = str(remediation.get("requestedAction") or "").strip()
    target = remediation.get("target") if isinstance(remediation.get("target"), Mapping) else {}
    kind = str(target.get("kind") or ("deployment" if requested else "")).strip()
    namespace = str(target.get("namespace") or "").strip()
    name = str(target.get("name") or "").strip()

    # Heuristic: a pod/deployment named anywhere in the payload can fill an
    # implicit restart intent for crash-style events.
    if not name:
        name = str(
            payload.get("deployment")
            or payload.get("workload")
            or payload.get("pod")
            or ""
        ).strip()
    if not kind and name:
        kind = "pod" if payload.get("pod") else "deployment"

    text = _text_of(event)
    if not requested:
        if _RESTART_HINT_RE.search(text) and name:
            requested = "restart-pod" if kind == "pod" else "restart-deployment"
        elif _PROPOSE_ONLY_RE.search(text):
            return {
                "kind": "propose",
                "reason": "queue-work-requires-authorisation",
                "detail": "dead-letter/backlog work is identified and "
                "proposed, never auto-executed on foreign traffic",
            }
        else:
            return {"kind": "observe", "reason": "no-actionable-intent"}

    if requested not in ALLOWED_ACTIONS:
        return {
            "kind": "propose",
            "reason": "action-not-in-grant",
            "detail": f"requested action '{requested}' is outside the armed "
            f"set {sorted(ALLOWED_ACTIONS)}",
            "requestedAction": requested,
        }
    if not name:
        return {
            "kind": "propose",
            "reason": "target-unspecified",
            "requestedAction": requested,
        }
    return {
        "kind": "action",
        "action": requested,
        # Empty namespace means "resolve across the allowlist at execute
        # time" — events rarely carry one. The actuator finds the workload
        # in exactly one allowed namespace or the intent is denied.
        "namespace": namespace,
        "name": name,
        "denylisted": _target_denied(name),
    }
