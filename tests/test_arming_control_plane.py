"""End-to-end test: SentinelGbccArmingOrchestrator → arming control plane.

Wires the live orchestrator HTTP caller against a FastAPI TestClient backed by
an in-memory state store, ensures the full ARM → STATE → VERIFY chain produces
``GlobalAutonomyState=ACTIVE`` and ``is_fully_active=True``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

import pytest
from fastapi.testclient import TestClient

from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    SentinelGbccArmingOrchestrator,
)
from korenet_infrastructure.arming_control_plane.app import create_app
from korenet_infrastructure.arming_control_plane.state_store import ArmingStateStore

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
        # Mirror the per-component write locks added to ``ArmingStateStore``
        # in PR #4562 so :meth:`arm_component` — which acquires them via
        # ``with self._write_locks[component]:`` — does not raise
        # ``AttributeError`` when the test subclass bypasses ``super().__init__``.
        self._write_locks = {name: threading.Lock() for name in self._COMPONENTS}

    def _persist_transition(self, **_: Any) -> None:  # type: ignore[override]
        return None


@pytest.fixture
def app_and_store():
    store = _MemoryStateStore(hmac_key=HMAC_KEY)
    app = create_app(bearer_token=TOKEN, hmac_key=HMAC_KEY, state_store=store)
    return app, store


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
    assert statuses["SENTINEL_ARM"] == "OK"
    assert statuses["GBCC_ARM"] == "OK"
    assert statuses["GLOBAL_AUTONOMY_VERIFY"] == "OK"

    # Evidence written + LICK signature non-empty
    assert result.evidence_sha256
    assert result.evidence_signature
    assert result.evidence_path is not None
    assert os.path.exists(result.evidence_path)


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
