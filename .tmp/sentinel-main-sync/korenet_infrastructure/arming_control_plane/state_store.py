"""LICK-anchored state store for the KoreNet arming control plane.

The store keeps the canonical Sentinel / GBCC / KORS / GlobalAutonomy state in
process memory and persists every transition (with a LICK-signed envelope) to
Azure PostgreSQL.  Memory is the source of truth for `/state` reads; PG is the
durable audit log.

Fail-closed semantics:
- Missing PG connection string aborts at construction.
- Persistence failures are NOT swallowed — every transition raises if the row
  cannot be written.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import uuid
from collections.abc import Mapping as MappingABC
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional, Tuple

import psycopg
from psycopg.types.json import Jsonb

from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    SentinelGbccArmingConfigError,
)
from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    resolve_lick_hmac_key as _resolve_lick_hmac_key_canonical,
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass
class ComponentState:
    """In-memory state for a single governance component."""

    name: str
    state: str = "DISARMED"
    mode: Optional[str] = None
    armed_at: Optional[str] = None
    last_payload_sha256: Optional[str] = None
    history_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "component": self.name,
            "state": self.state,
            "mode": self.mode,
            "armed_at": self.armed_at,
            "last_payload_sha256": self.last_payload_sha256,
            "history_id": self.history_id,
            "metadata": dict(self.metadata),
        }


EMERGENCY_PAYROLL_READINESS = "READINESS"
EMERGENCY_PAYROLL_ARMED_NON_EXECUTING = "ARMED – NON-EXECUTING"
EMERGENCY_PAYROLL_COMPONENT = "emergency_payroll"
EMERGENCY_PAYROLL_MODE = "KORS.GoLive Emergency Payroll"
PAY_PACK_V777 = "7.7.7"


@dataclass(frozen=True)
class EmergencyPayrollRunbookRegistration:
    runbook_id: str
    title: str
    registered: bool = True
    disabled_for_execution: bool = True
    eligible_only_after_arming: bool = True
    execution_intent_required: bool = True

    def snapshot(self) -> Dict[str, Any]:
        return {
            "runbook_id": self.runbook_id,
            "title": self.title,
            "registered": self.registered,
            "disabled_for_execution": self.disabled_for_execution,
            "eligible_only_after_arming": self.eligible_only_after_arming,
            "execution_intent_required": self.execution_intent_required,
        }


@dataclass(frozen=True)
class EmergencyPayrollEnvelope:
    envelope_id: str
    envelope_type: str
    intent_id: str
    runbook_id: str
    single_use: bool
    non_executing: bool
    human_ops_authority: str
    cfo_approval: str
    ceo_approval: str
    signed_arming_resolution_ref: str
    evidence_hash: str
    pay_pack_version: str
    created_at: str

    def snapshot(self) -> Dict[str, Any]:
        return {
            "envelope_id": self.envelope_id,
            "envelope_type": self.envelope_type,
            "intent_id": self.intent_id,
            "runbook_id": self.runbook_id,
            "single_use": self.single_use,
            "non_executing": self.non_executing,
            "human_ops_authority": self.human_ops_authority,
            "cfo_approval": self.cfo_approval,
            "ceo_approval": self.ceo_approval,
            "signed_arming_resolution_ref": self.signed_arming_resolution_ref,
            "evidence_hash": self.evidence_hash,
            "pay_pack_version": self.pay_pack_version,
            "created_at": self.created_at,
        }


EMERGENCY_PAYROLL_RUNBOOKS: Tuple[EmergencyPayrollRunbookRegistration, ...] = (
    EmergencyPayrollRunbookRegistration(
        runbook_id="RB-EMERGENCY-PAYROLL-NEW-RUN-T0",
        title="Emergency Payroll - New Run (T+0)",
    ),
    EmergencyPayrollRunbookRegistration(
        runbook_id="RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH",
        title="Emergency Payroll - Override Existing Batch",
    ),
)

EMERGENCY_PAYROLL_ENVELOPE_TYPES = {
    "RB-EMERGENCY-PAYROLL-NEW-RUN-T0": "Emergency Payroll - Execution Envelope",
    "RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH": "Emergency Payroll - Override Envelope",
}

_FORBIDDEN_EXECUTION_KEYS = {
    "execute",
    "execution_job",
    "payroll_execution",
    "payment_instruction",
    "bank_instruction",
    "fund_movement",
    "move_funds",
    "schedule_payroll",
    "cron",
    "retry_policy",
    "payment_rail",
    "rail_instruction",
}


def _mapping_or_empty(value: object) -> Mapping[str, object]:
    if isinstance(value, MappingABC):
        return value
    return {}


def _string_value(payload: Mapping[str, object], key: str) -> str:
    value = payload.get(key)
    if isinstance(value, str):
        return value.strip()
    return ""


def _approval_reference(entry: object) -> str:
    if entry is True:
        return "APPROVED"
    details = _mapping_or_empty(entry)
    approved = details.get("approved") is True or details.get("present") is True
    reference = details.get("reference") or details.get("approval_ref")
    if approved and isinstance(reference, str) and reference.strip():
        return reference.strip()
    if approved:
        return "APPROVED"
    return ""


def _role_approval_reference(approvals: object, role: str) -> str:
    role_key = role.lower().replace(" ", "_")
    if isinstance(approvals, MappingABC):
        for key in (role, role.upper(), role.lower(), role_key):
            reference = _approval_reference(approvals.get(key))
            if reference:
                return reference
    if isinstance(approvals, list):
        for entry in approvals:
            details = _mapping_or_empty(entry)
            entry_role = details.get("role")
            if (
                isinstance(entry_role, str)
                and entry_role.strip().lower() == role.lower()
            ):
                return _approval_reference(entry)
    return ""


def _contains_forbidden_execution_key(value: object) -> Optional[str]:
    if isinstance(value, MappingABC):
        for key, nested in value.items():
            key_text = str(key).strip().lower()
            if key_text in _FORBIDDEN_EXECUTION_KEYS:
                return key_text
            found = _contains_forbidden_execution_key(nested)
            if found:
                return found
    if isinstance(value, list):
        for nested in value:
            found = _contains_forbidden_execution_key(nested)
            if found:
                return found
    return None


def _evidence_hash(payload: Mapping[str, object]) -> str:
    evidence = _mapping_or_empty(payload.get("evidence"))
    explicit = payload.get("evidence_hash") or evidence.get("evidence_hash")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    return hashlib.sha256(_canonical_bytes({"evidence": dict(evidence)})).hexdigest()


class ArmingStateStore:
    """Thread-safe LICK-anchored state store with PG persistence."""

    _SCHEMA_DDL = """
    CREATE TABLE IF NOT EXISTS arming_state (
        component TEXT PRIMARY KEY,
        state TEXT NOT NULL,
        mode TEXT,
        armed_at TIMESTAMPTZ,
        last_payload_sha256 TEXT,
        history_id TEXT,
        metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS arming_history (
        history_id TEXT PRIMARY KEY,
        component TEXT NOT NULL,
        action TEXT NOT NULL,
        previous_state TEXT,
        new_state TEXT NOT NULL,
        mode TEXT,
        payload_sha256 TEXT,
        envelope JSONB NOT NULL,
        envelope_sha256 TEXT NOT NULL,
        envelope_signature TEXT NOT NULL,
        signature_algo TEXT NOT NULL DEFAULT 'HMAC-SHA256',
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE INDEX IF NOT EXISTS idx_arming_history_component_created
        ON arming_history (component, created_at DESC);
    """

    _COMPONENTS = ("sentinel", "gbcc", "kors", EMERGENCY_PAYROLL_COMPONENT)

    def __init__(self, *, dsn: str, hmac_key: bytes) -> None:
        if not dsn:
            raise RuntimeError("ArmingStateStore: PG DSN is required (fail-closed)")
        if not hmac_key:
            raise RuntimeError("ArmingStateStore: hmac_key is required (fail-closed)")
        self._dsn = dsn
        self._hmac_key = bytes(hmac_key)
        # ``_lock`` guards in-memory ``_components`` reads/writes; it is held
        # only for brief snapshot operations so `/readyz` and read endpoints
        # are never blocked by PG latency.
        self._lock = threading.RLock()
        # ``_write_locks`` serializes concurrent ARM calls per-component so
        # that the DB row and the in-memory snapshot stay consistent even
        # while the main ``_lock`` is released during PG persist.
        self._write_locks: Dict[str, threading.Lock] = {
            name: threading.Lock() for name in self._COMPONENTS
        }
        self._components: Dict[str, ComponentState] = {
            name: ComponentState(name=name) for name in self._COMPONENTS
        }
        self._components[EMERGENCY_PAYROLL_COMPONENT].state = (
            EMERGENCY_PAYROLL_READINESS
        )
        self._init_schema()
        self._reload_from_pg()

    # ---- schema / load -----------------------------------------------

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._dsn, autocommit=False)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(self._SCHEMA_DDL)
            conn.commit()

    def _reload_from_pg(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT component, state, mode, armed_at, last_payload_sha256, "
                "history_id, metadata FROM arming_state"
            )
            for row in cur.fetchall():
                component, state, mode, armed_at, sha, hist_id, metadata = row
                if component not in self._components:
                    continue
                comp = self._components[component]
                comp.state = state
                comp.mode = mode
                comp.armed_at = armed_at.isoformat() if armed_at else None
                comp.last_payload_sha256 = sha
                comp.history_id = hist_id
                comp.metadata = dict(metadata or {})

    # ---- public API ---------------------------------------------------

    def get_state(self, component: str) -> Dict[str, Any]:
        with self._lock:
            comp = self._components.get(component)
            if comp is None:
                raise KeyError(f"unknown component: {component}")
            return comp.snapshot()

    def all_states(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {name: comp.snapshot() for name, comp in self._components.items()}

    def emergency_payroll_runbooks(self) -> Dict[str, Any]:
        return {
            "runbooks": [runbook.snapshot() for runbook in EMERGENCY_PAYROLL_RUNBOOKS],
            "count": len(EMERGENCY_PAYROLL_RUNBOOKS),
            "execution_disabled": True,
        }

    def arm_emergency_payroll(
        self,
        *,
        payload: Mapping[str, object],
        request_signature: str,
        actor: Optional[str] = None,
    ) -> Dict[str, Any]:
        component = EMERGENCY_PAYROLL_COMPONENT
        with self._write_locks[component]:
            with self._lock:
                comp = self._components[component]
                previous_state = comp.state
                existing_metadata = dict(comp.metadata)

            evidence_hash = _evidence_hash(payload)
            failures = self._emergency_payroll_failures(payload, existing_metadata)
            history_id = str(uuid.uuid4()).lower()
            decided_at = _utcnow_iso()
            payload_sha = hashlib.sha256(_canonical_bytes(payload)).hexdigest()
            used_envelopes = set(existing_metadata.get("used_envelope_ids") or [])
            envelope_id = _string_value(payload, "envelope_id")
            accepted = not failures
            new_state = (
                EMERGENCY_PAYROLL_ARMED_NON_EXECUTING
                if accepted
                else EMERGENCY_PAYROLL_READINESS
            )
            decision_type = "ARMED_NON_EXECUTING" if accepted else "ARMING_REJECTED"
            envelope_payload: Dict[str, Any] = {
                "history_id": history_id,
                "component": component,
                "action": decision_type,
                "previous_state": previous_state,
                "new_state": new_state,
                "timestamp": decided_at,
                "actor": actor,
                "decision_type": decision_type,
                "evidence_hash": evidence_hash,
                "payload_sha256": payload_sha,
                "request_signature": request_signature,
                "failures": failures,
            }
            metadata: Dict[str, Any] = {
                "actor": actor,
                "decision_type": decision_type,
                "evidence_hash": evidence_hash,
                "request_signature": request_signature,
                "failures": failures,
                "used_envelope_ids": sorted(used_envelopes),
            }
            if accepted:
                used_envelopes.add(envelope_id)
                runbook_id = _string_value(payload, "runbook_id")
                emergency_envelope = EmergencyPayrollEnvelope(
                    envelope_id=envelope_id,
                    envelope_type=EMERGENCY_PAYROLL_ENVELOPE_TYPES[runbook_id],
                    intent_id=_string_value(payload, "intent_id"),
                    runbook_id=runbook_id,
                    single_use=True,
                    non_executing=True,
                    human_ops_authority=_approval_reference(
                        payload.get("human_ops_authority")
                    ),
                    cfo_approval=_role_approval_reference(
                        payload.get("approvals"), "CFO"
                    ),
                    ceo_approval=_role_approval_reference(
                        payload.get("approvals"), "CEO"
                    ),
                    signed_arming_resolution_ref=_string_value(
                        payload, "signed_arming_resolution_ref"
                    ),
                    evidence_hash=evidence_hash,
                    pay_pack_version=PAY_PACK_V777,
                    created_at=decided_at,
                ).snapshot()
                envelope_payload["governance_envelope"] = emergency_envelope
                metadata.update(
                    {
                        "current_envelope": emergency_envelope,
                        "runbooks": [
                            runbook.snapshot() for runbook in EMERGENCY_PAYROLL_RUNBOOKS
                        ],
                        "used_envelope_ids": sorted(used_envelopes),
                    }
                )

            envelope_canonical = _canonical_bytes(envelope_payload)
            envelope_sha = hashlib.sha256(envelope_canonical).hexdigest()
            envelope_sig = hmac.new(
                self._hmac_key, envelope_canonical, hashlib.sha256
            ).hexdigest()
            self._persist_transition(
                component=component,
                action=decision_type,
                previous_state=previous_state,
                new_state=new_state,
                mode=EMERGENCY_PAYROLL_MODE,
                payload_sha256=evidence_hash,
                history_id=history_id,
                envelope=envelope_payload,
                envelope_sha=envelope_sha,
                envelope_sig=envelope_sig,
                armed_at=decided_at if accepted else None,
                metadata=metadata,
            )
            with self._lock:
                comp = self._components[component]
                comp.state = new_state
                comp.mode = EMERGENCY_PAYROLL_MODE
                comp.armed_at = decided_at if accepted else None
                comp.last_payload_sha256 = evidence_hash
                comp.history_id = history_id
                comp.metadata = metadata
                snapshot = comp.snapshot()
            return {
                "component": component,
                "state": snapshot["state"],
                "accepted": accepted,
                "failures": failures,
                "history_id": history_id,
                "evidence_hash": evidence_hash,
                "envelope_sha256": envelope_sha,
                "envelope_signature": envelope_sig,
                "signature_algo": "HMAC-SHA256",
                "runbooks": [
                    runbook.snapshot() for runbook in EMERGENCY_PAYROLL_RUNBOOKS
                ],
            }

    def revoke_emergency_payroll(
        self,
        *,
        payload: Mapping[str, object],
        request_signature: str,
        actor: Optional[str] = None,
    ) -> Dict[str, Any]:
        component = EMERGENCY_PAYROLL_COMPONENT
        reason = _string_value(payload, "revocation_reason")
        if not reason:
            raise ValueError("revocation_reason is required")
        with self._write_locks[component]:
            with self._lock:
                comp = self._components[component]
                previous_state = comp.state
                existing_metadata = dict(comp.metadata)
            evidence_hash = _evidence_hash(payload)
            history_id = str(uuid.uuid4()).lower()
            decided_at = _utcnow_iso()
            payload_sha = hashlib.sha256(_canonical_bytes(payload)).hexdigest()
            envelope_payload = {
                "history_id": history_id,
                "component": component,
                "action": "REVOKE_ARMING",
                "previous_state": previous_state,
                "new_state": EMERGENCY_PAYROLL_READINESS,
                "timestamp": decided_at,
                "actor": actor,
                "decision_type": "REVOCATION",
                "evidence_hash": evidence_hash,
                "payload_sha256": payload_sha,
                "request_signature": request_signature,
                "revocation_reason": reason,
            }
            envelope_canonical = _canonical_bytes(envelope_payload)
            envelope_sha = hashlib.sha256(envelope_canonical).hexdigest()
            envelope_sig = hmac.new(
                self._hmac_key, envelope_canonical, hashlib.sha256
            ).hexdigest()
            metadata = {
                "actor": actor,
                "decision_type": "REVOCATION",
                "evidence_hash": evidence_hash,
                "request_signature": request_signature,
                "revocation_reason": reason,
                "used_envelope_ids": list(
                    existing_metadata.get("used_envelope_ids") or []
                ),
            }
            self._persist_transition(
                component=component,
                action="REVOKE_ARMING",
                previous_state=previous_state,
                new_state=EMERGENCY_PAYROLL_READINESS,
                mode=EMERGENCY_PAYROLL_MODE,
                payload_sha256=evidence_hash,
                history_id=history_id,
                envelope=envelope_payload,
                envelope_sha=envelope_sha,
                envelope_sig=envelope_sig,
                armed_at=None,
                metadata=metadata,
            )
            with self._lock:
                comp = self._components[component]
                comp.state = EMERGENCY_PAYROLL_READINESS
                comp.mode = EMERGENCY_PAYROLL_MODE
                comp.armed_at = None
                comp.last_payload_sha256 = evidence_hash
                comp.history_id = history_id
                comp.metadata = metadata
                snapshot = comp.snapshot()
            return {
                "component": component,
                "state": snapshot["state"],
                "history_id": history_id,
                "evidence_hash": evidence_hash,
                "envelope_sha256": envelope_sha,
                "envelope_signature": envelope_sig,
                "signature_algo": "HMAC-SHA256",
            }

    def _emergency_payroll_failures(
        self, payload: Mapping[str, object], existing_metadata: Mapping[str, object]
    ) -> list[str]:
        failures: list[str] = []
        runbook_id = _string_value(payload, "runbook_id")
        registered_runbooks = {
            runbook.runbook_id for runbook in EMERGENCY_PAYROLL_RUNBOOKS
        }
        if runbook_id not in registered_runbooks:
            failures.append(
                "runbook_id must be one of the registered emergency payroll runbooks"
            )
        envelope_type = _string_value(payload, "envelope_type")
        expected_envelope_type = EMERGENCY_PAYROLL_ENVELOPE_TYPES.get(runbook_id)
        if not expected_envelope_type or envelope_type != expected_envelope_type:
            failures.append(
                "envelope_type must match the selected emergency payroll runbook"
            )
        intent_id = _string_value(payload, "intent_id")
        if not intent_id:
            failures.append("intent_id is required")
        envelope_id = _string_value(payload, "envelope_id")
        if not envelope_id:
            failures.append("envelope_id is required")
        used_envelopes = set(existing_metadata.get("used_envelope_ids") or [])
        if envelope_id and envelope_id in used_envelopes:
            failures.append("envelope_id is single-use and has already been consumed")
        if not _string_value(payload, "signed_arming_resolution_ref"):
            failures.append("signed_arming_resolution_ref is required")
        human_ops_ref = _approval_reference(payload.get("human_ops_authority"))
        if not human_ops_ref:
            failures.append("Human Ops authority is required")
        approvals = payload.get("approvals")
        if not _role_approval_reference(approvals, "CFO"):
            failures.append("CFO approval is required")
        if not _role_approval_reference(approvals, "CEO"):
            failures.append("CEO approval is required")
        evidence = _mapping_or_empty(payload.get("evidence"))
        pay_pack_version = evidence.get("pay_pack_version") or evidence.get("version")
        if pay_pack_version != PAY_PACK_V777:
            failures.append("Pay Pack v7.7.7 presence is required")
        pay_pack_ref = evidence.get("pay_pack_reference") or evidence.get(
            "pay_pack_sha256"
        )
        if not isinstance(pay_pack_ref, str) or not pay_pack_ref.strip():
            failures.append("Pay Pack v7.7.7 reference or hash is required")
        if (
            evidence.get("complete") is not True
            and payload.get("evidence_complete") is not True
        ):
            failures.append("evidence completeness check must pass")
        if (
            evidence.get("framework_intact") is not True
            and payload.get("evidence_framework_intact") is not True
        ):
            failures.append("evidence framework must be intact")
        if payload.get("execution_flag") is True:
            if not isinstance(payload.get("execution_intent_object"), MappingABC):
                failures.append(
                    "execution_flag requires a separate execution_intent_object"
                )
            failures.append("execution flags are outside READINESS to ARMING scope")
        forbidden_key = _contains_forbidden_execution_key(payload)
        if forbidden_key:
            failures.append(f"executable instruction key is forbidden: {forbidden_key}")
        return failures

    def arm_component(
        self,
        component: str,
        *,
        mode: str,
        payload: Mapping[str, Any],
        request_signature: str,
        actor: Optional[str] = None,
    ) -> Dict[str, Any]:
        if component not in self._components:
            raise KeyError(f"unknown component: {component}")

        # Concurrent ARM calls for the same component are serialized by the
        # per-component write lock.  Reads (and ARMs for OTHER components)
        # proceed independently.  The shared ``_lock`` is only held for the
        # brief in-memory snapshot / update windows — NEVER across PG I/O —
        # so a slow or unreachable DB cannot block `/readyz`, `/state`, or
        # `/governance/state`.
        with self._write_locks[component]:
            with self._lock:
                comp = self._components[component]
                previous_state = comp.state

            payload_sha = hashlib.sha256(_canonical_bytes(payload)).hexdigest()
            history_id = str(uuid.uuid4()).lower()
            armed_at = _utcnow_iso()
            envelope = {
                "history_id": history_id,
                "component": component,
                "action": "ARM",
                "previous_state": previous_state,
                "new_state": "ARMED",
                "mode": mode,
                "payload_sha256": payload_sha,
                "request_signature": request_signature,
                "actor": actor,
                "created_at": armed_at,
            }
            envelope_canonical = _canonical_bytes(envelope)
            envelope_sha = hashlib.sha256(envelope_canonical).hexdigest()
            envelope_sig = hmac.new(
                self._hmac_key, envelope_canonical, hashlib.sha256
            ).hexdigest()

            # PG persist happens OUTSIDE ``_lock`` — readers are not blocked.
            self._persist_transition(
                component=component,
                action="ARM",
                previous_state=previous_state,
                new_state="ARMED",
                mode=mode,
                payload_sha256=payload_sha,
                history_id=history_id,
                envelope=envelope,
                envelope_sha=envelope_sha,
                envelope_sig=envelope_sig,
                armed_at=armed_at,
                metadata={
                    "request_signature": request_signature,
                    "actor": actor,
                },
            )

            # Re-acquire ``_lock`` briefly to publish the new in-memory
            # snapshot atomically.  Because the per-component write lock is
            # still held, no other ARM for this component can have raced
            # ahead of us in PG either.
            with self._lock:
                comp = self._components[component]
                comp.state = "ARMED"
                comp.mode = mode
                comp.armed_at = armed_at
                comp.last_payload_sha256 = payload_sha
                comp.history_id = history_id
                comp.metadata = {
                    "request_signature": request_signature,
                    "actor": actor,
                }
                snapshot = comp.snapshot()

            return {
                "component": component,
                "state": snapshot["state"],
                "mode": snapshot["mode"],
                "armed_at": snapshot["armed_at"],
                "history_id": history_id,
                "envelope_sha256": envelope_sha,
                "envelope_signature": envelope_sig,
                "signature_algo": "HMAC-SHA256",
            }

    def composite_governance_state(self) -> Dict[str, Any]:
        """Return the response shape expected by `/governance/state`."""
        with self._lock:
            sentinel = self._components["sentinel"]
            gbcc = self._components["gbcc"]
            kors = self._components["kors"]
            emergency_payroll = self._components[EMERGENCY_PAYROLL_COMPONENT]

            sentinel_active = sentinel.state == "ARMED"
            gbcc_active = gbcc.state == "ARMED"
            # KORS is derived: ACTIVE iff both sentinel + gbcc are ARMED.
            kors_active = sentinel_active and gbcc_active

            global_active = sentinel_active and gbcc_active and kors_active

            payload = {
                "sentinel": "ACTIVE" if sentinel_active else sentinel.state,
                "gbcc": "ACTIVE" if gbcc_active else gbcc.state,
                "kors": "ACTIVE" if kors_active else "INACTIVE",
                "emergency_payroll": emergency_payroll.state,
                "global_autonomy_state": "ACTIVE" if global_active else "INACTIVE",
                "components": {
                    "sentinel": sentinel.snapshot(),
                    "gbcc": gbcc.snapshot(),
                    "kors": kors.snapshot(),
                    "emergency_payroll": emergency_payroll.snapshot(),
                },
                "as_of": _utcnow_iso(),
            }
            return payload

    # ---- persistence --------------------------------------------------

    def _persist_transition(
        self,
        *,
        component: str,
        action: str,
        previous_state: str,
        new_state: str,
        mode: str,
        payload_sha256: str,
        history_id: str,
        envelope: Mapping[str, Any],
        envelope_sha: str,
        envelope_sig: str,
        armed_at: Optional[str],
        metadata: Mapping[str, Any],
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO arming_history (history_id, component, action, "
                    "previous_state, new_state, mode, payload_sha256, envelope, "
                    "envelope_sha256, envelope_signature) VALUES "
                    "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        history_id,
                        component,
                        action,
                        previous_state,
                        new_state,
                        mode,
                        payload_sha256,
                        Jsonb(dict(envelope)),
                        envelope_sha,
                        envelope_sig,
                    ),
                )
                cur.execute(
                    "INSERT INTO arming_state (component, state, mode, armed_at, "
                    "last_payload_sha256, history_id, metadata, updated_at) VALUES "
                    "(%s, %s, %s, %s, %s, %s, %s, NOW()) "
                    "ON CONFLICT (component) DO UPDATE SET "
                    "state = EXCLUDED.state, mode = EXCLUDED.mode, "
                    "armed_at = EXCLUDED.armed_at, "
                    "last_payload_sha256 = EXCLUDED.last_payload_sha256, "
                    "history_id = EXCLUDED.history_id, "
                    "metadata = EXCLUDED.metadata, updated_at = NOW()",
                    (
                        component,
                        new_state,
                        mode,
                        armed_at,
                        payload_sha256,
                        history_id,
                        Jsonb(dict(metadata)),
                    ),
                )
            conn.commit()


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Resolve a LICK HMAC key string into raw bytes.

    Delegates to the canonical implementation in
    :mod:`korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator`
    so that the client (orchestrator) and server (control plane) produce
    byte-identical HMAC keys for the same input — including edge cases
    like a ``0X`` (capital X) prefix or an odd-length non-hex string.

    Any :class:`SentinelGbccArmingConfigError` from the canonical resolver
    is re-raised as :class:`RuntimeError` so callers outside the arming
    package don't need to import the more specific exception type.
    """

    try:
        return _resolve_lick_hmac_key_canonical(raw)
    except SentinelGbccArmingConfigError as exc:
        raise RuntimeError(str(exc)) from exc


def build_pg_dsn_from_env(env: Optional[Mapping[str, str]] = None) -> str:
    env = env if env is not None else os.environ
    explicit = (env.get("ARMING_PG_DSN") or "").strip()
    if explicit:
        return explicit
    from korenet_infrastructure.persistence.sync_ledger_schema import normalize_pg_host

    host = normalize_pg_host((env.get("ARMING_PG_HOST") or "").strip())
    db = (env.get("ARMING_PG_DATABASE") or "").strip()
    user = (env.get("ARMING_PG_USER") or "").strip()
    password = (env.get("ARMING_PG_PASSWORD") or "").strip()
    if not (host and db and user and password):
        raise RuntimeError(
            "ARMING_PG_DSN or ARMING_PG_{HOST,DATABASE,USER,PASSWORD} is required"
        )
    sslmode = (env.get("ARMING_PG_SSLMODE") or "require").strip()
    port = (env.get("ARMING_PG_PORT") or "5432").strip()
    return (
        f"host={host} port={port} dbname={db} user={user} "
        f"password={password} sslmode={sslmode}"
    )
