"""End-to-end test: SentinelGbccArmingOrchestrator → arming control plane.

Wires the live orchestrator HTTP caller against a FastAPI TestClient backed by
an in-memory state store, ensures the full ARM → STATE → VERIFY chain produces
``GlobalAutonomyState=ACTIVE`` and ``is_fully_active=True``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

import pytest
from fastapi.testclient import TestClient

from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    ARMING_PHASE_GBCC,
    ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY,
    ARMING_PHASE_SENTINEL,
    SentinelGbccArmingOrchestrator,
)
from korenet_infrastructure.arming_control_plane.app import create_app
from korenet_infrastructure.arming_control_plane.state_store import (
    EMERGENCY_PAYROLL_COMPONENT,
    EMERGENCY_PAYROLL_READINESS,
    ArmingStateStore,
)

HMAC_KEY = b"deadbeef" * 4
TOKEN = "arming-test-token-001"


class _MemoryStateStore(ArmingStateStore):
    """In-memory variant that skips PG persistence — for test wiring only."""

    def __init__(self, *, hmac_key: bytes) -> None:
        self._hmac_key = bytes(hmac_key)
        import threading

        from korenet_infrastructure.arming_control_plane.state_store import (
            ComponentState,
        )

        self._lock = threading.RLock()
        self._components = {
            name: ComponentState(name=name) for name in self._COMPONENTS
        }
        self.persisted_transitions: list[Dict[str, Any]] = []
        self._components[EMERGENCY_PAYROLL_COMPONENT].state = (
            EMERGENCY_PAYROLL_READINESS
        )
        # Mirror the per-component write locks added to ``ArmingStateStore``
        # in PR #4562 so :meth:`arm_component` — which acquires them via
        # ``with self._write_locks[component]:`` — does not raise
        # ``AttributeError`` when the test subclass bypasses ``super().__init__``.
        self._write_locks = {name: threading.Lock() for name in self._COMPONENTS}

    def _persist_transition(self, **kwargs: Any) -> None:  # type: ignore[override]
        self.persisted_transitions.append(dict(kwargs))


@pytest.fixture
def app_and_store():
    store = _MemoryStateStore(hmac_key=HMAC_KEY)
    app = create_app(bearer_token=TOKEN, hmac_key=HMAC_KEY, state_store=store)
    return app, store


def _signed_headers(
    payload: Optional[Mapping[str, Any]] = None,
    *,
    actor: str = "human.ops@korenet.cloud",
) -> Dict[str, str]:
    body = (
        b""
        if payload is None
        else json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    return {
        "Authorization": f"Bearer {TOKEN}",
        "X-LICK-Signature": hmac.new(HMAC_KEY, body, hashlib.sha256).hexdigest(),
        "X-LICK-Signature-Algo": "HMAC-SHA256",
        "X-KoreNet-Actor": actor,
        "Content-Type": "application/json",
    }


def _valid_emergency_payroll_payload(
    *, envelope_id: str = "EP-ENV-001"
) -> Dict[str, Any]:
    return {
        "intent_id": "EP-INTENT-001",
        "runbook_id": "RB-EMERGENCY-PAYROLL-NEW-RUN-T0",
        "envelope_id": envelope_id,
        "envelope_type": "Emergency Payroll - Execution Envelope",
        "signed_arming_resolution_ref": "LICK-RESOLUTION-SIGNED-001",
        "human_ops_authority": {"present": True, "reference": "HUMAN-OPS-ACK-001"},
        "approvals": {
            "CFO": {"approved": True, "reference": "CFO-APPROVAL-001"},
            "CEO": {"approved": True, "reference": "CEO-APPROVAL-001"},
        },
        "evidence": {
            "pay_pack_version": "7.7.7",
            "pay_pack_reference": "PAY-PACK-V777-SHA256-001",
            "evidence_hash": "evidence-sha256-001",
            "complete": True,
            "framework_intact": True,
        },
    }


def _wire_http_caller(client: TestClient):
    """Adapt a fastapi TestClient to the orchestrator's HttpCaller signature."""

    def caller(
        url: str,
        method: str,
        headers: Optional[Mapping[str, str]],
        body: Optional[bytes],
        timeout_seconds: float,
    ) -> Dict[str, Any]:
        # Strip protocol/host so TestClient receives the path only.
        from urllib.parse import urlparse

        parsed = urlparse(url)
        path = parsed.path or "/"
        request = client.request(
            method=method,
            url=path,
            headers=dict(headers or {}),
            content=body,
            timeout=timeout_seconds,
        )
        return {
            "status_code": request.status_code,
            "headers": dict(request.headers),
            "body": request.content,
        }

    return caller


def test_full_arm_chain_yields_active_autonomy(app_and_store, tmp_path: Path):
    app, _store = app_and_store
    client = TestClient(app)

    env = {
        "SENTINEL_ARM_ENDPOINT": "http://arming/sentinel/arm",
        "SENTINEL_STATE_ENDPOINT": "http://arming/sentinel/state",
        "GBCC_ARM_ENDPOINT": "http://arming/gbcc/arm",
        "GBCC_STATE_ENDPOINT": "http://arming/gbcc/state",
        "GOVERNANCE_STATE_ENDPOINT": "http://arming/governance/state",
        "ARMING_BEARER_TOKEN": TOKEN,
        "LICK_HMAC_KEY": HMAC_KEY.hex(),
    }

    orch = SentinelGbccArmingOrchestrator(
        env=env,
        http_caller=_wire_http_caller(client),
        evidence_dir=tmp_path / "evidence",
    )
    result = orch.run()

    assert result.summary["overall_status"] == "OK", result.summary
    assert result.autonomy is not None
    assert result.autonomy.sentinel_state == "ACTIVE"
    assert result.autonomy.gbcc_state == "ACTIVE"
    assert result.autonomy.kors_state == "ACTIVE"
    assert result.autonomy.global_autonomy_state == "ACTIVE"
    assert result.autonomy.is_fully_active is True

    # All 3 phases must be OK
    statuses = {p.phase: p.status for p in result.phase_results}
    assert statuses[ARMING_PHASE_SENTINEL] == "OK"
    assert statuses[ARMING_PHASE_GBCC] == "OK"
    assert statuses[ARMING_PHASE_GLOBAL_AUTONOMY_VERIFY] == "OK"

    # Evidence written + LICK signature non-empty
    assert result.evidence_sha256
    assert result.evidence_signature
    assert result.evidence_path is not None
    assert os.path.exists(result.evidence_path)


def test_emergency_payroll_arms_without_execution_and_revokes(app_and_store):
    app, store = app_and_store
    client = TestClient(app)
    payload = _valid_emergency_payroll_payload()

    arm_resp = client.put(
        "/emergency-payroll/arm",
        headers=_signed_headers(payload),
        json=payload,
    )

    assert arm_resp.status_code == 200
    armed = arm_resp.json()
    assert armed["accepted"] is True
    assert armed["state"] == "ARMED – NON-EXECUTING"
    assert armed["evidence_hash"] == "evidence-sha256-001"
    assert len(armed["runbooks"]) == 2
    assert all(
        runbook["disabled_for_execution"] is True for runbook in armed["runbooks"]
    )
    assert (
        store.get_state("emergency_payroll")["metadata"]["current_envelope"][
            "single_use"
        ]
        is True
    )
    assert (
        store.get_state("emergency_payroll")["metadata"]["current_envelope"][
            "non_executing"
        ]
        is True
    )
    assert store.get_state("emergency_payroll")["metadata"]["actor"] == TOKEN

    state_resp = client.get("/emergency-payroll/state", headers=_signed_headers())
    assert state_resp.status_code == 200
    assert state_resp.json()["state"] == "ARMED – NON-EXECUTING"

    revoke_payload = {
        "revocation_reason": "operator requested return to readiness",
        "evidence": {"evidence_hash": "revocation-evidence-001"},
    }
    revoke_resp = client.put(
        "/emergency-payroll/revoke",
        headers=_signed_headers(revoke_payload),
        json=revoke_payload,
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["state"] == "READINESS"
    assert store.persisted_transitions[-1]["armed_at"] is None

    reused_resp = client.put(
        "/emergency-payroll/arm",
        headers=_signed_headers(payload),
        json=payload,
    )
    assert reused_resp.status_code == 409
    assert reused_resp.json()["state"] == "READINESS"
    assert "envelope_id is single-use" in " ".join(reused_resp.json()["failures"])


def test_emergency_payroll_missing_evidence_fails_closed(app_and_store):
    app, store = app_and_store
    client = TestClient(app)
    payload = _valid_emergency_payroll_payload(envelope_id="EP-ENV-MISSING-EVIDENCE")
    payload["evidence"] = {"pay_pack_version": "7.7.7"}

    resp = client.put(
        "/emergency-payroll/arm",
        headers=_signed_headers(payload),
        json=payload,
    )

    assert resp.status_code == 409
    body = resp.json()
    assert body["accepted"] is False
    assert body["state"] == "READINESS"
    assert "Pay Pack v7.7.7 reference or hash is required" in body["failures"]
    assert "evidence completeness check must pass" in body["failures"]
    assert store.get_state("emergency_payroll")["state"] == "READINESS"
    assert store.persisted_transitions[-1]["armed_at"] is None


def test_emergency_payroll_runbooks_are_registered_but_non_executing(app_and_store):
    app, _store = app_and_store
    client = TestClient(app)

    runbooks_resp = client.get("/emergency-payroll/runbooks", headers=_signed_headers())

    assert runbooks_resp.status_code == 200
    runbooks = runbooks_resp.json()["runbooks"]
    assert [runbook["title"] for runbook in runbooks] == [
        "Emergency Payroll - New Run (T+0)",
        "Emergency Payroll - Override Existing Batch",
    ]
    assert all(runbook["registered"] is True for runbook in runbooks)
    assert all(runbook["disabled_for_execution"] is True for runbook in runbooks)
    assert all(runbook["eligible_only_after_arming"] is True for runbook in runbooks)
    assert all(runbook["execution_intent_required"] is True for runbook in runbooks)
    assert "/emergency-payroll/execute" not in {route.path for route in app.routes}


def test_emergency_payroll_execution_flag_fails_closed(app_and_store):
    app, _store = app_and_store
    client = TestClient(app)
    payload = _valid_emergency_payroll_payload(envelope_id="EP-ENV-EXECUTION-FLAG")
    payload["execution_flag"] = True

    resp = client.put(
        "/emergency-payroll/arm",
        headers=_signed_headers(payload),
        json=payload,
    )

    assert resp.status_code == 409
    body = resp.json()
    assert body["state"] == "READINESS"
    failures = " ".join(body["failures"])
    assert "execution_flag requires a separate execution_intent_object" in failures
    assert "execution flags are outside READINESS to ARMING scope" in failures


def test_unauthenticated_arm_is_rejected(app_and_store):
    app, _ = app_and_store
    client = TestClient(app)
    resp = client.put(
        "/sentinel/arm",
        json={"mode": "LIVE", "tier_policy": [{}], "global_policies": {}},
    )
    assert resp.status_code == 401


def test_invalid_signature_is_rejected(app_and_store):
    app, _ = app_and_store
    client = TestClient(app)
    resp = client.put(
        "/sentinel/arm",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "X-LICK-Signature": "0" * 64,
            "X-LICK-Signature-Algo": "HMAC-SHA256",
            "Content-Type": "application/json",
        },
        json={"mode": "LIVE", "tier_policy": [{}], "global_policies": {}},
    )
    assert resp.status_code == 401
