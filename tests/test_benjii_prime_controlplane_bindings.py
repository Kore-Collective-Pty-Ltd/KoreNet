from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
_SHARED = _REPO / "services" / "shared"
_APP = _REPO / "services" / "benjii-prime" / "app.py"


def _load_app():
    """Load services/benjii-prime/app.py under a unique module name.

    Avoids colliding with other top-level `app` modules in the test session and
    keeps the service self-contained (gate/quest disabled, no external deps)."""
    if str(_SHARED) not in sys.path:
        sys.path.insert(0, str(_SHARED))
    os.environ.setdefault("QUEST_ENFORCE", "false")
    os.environ.setdefault("BENJII_GATE_ENFORCE", "false")
    spec = importlib.util.spec_from_file_location("benjii_prime_app", _APP)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def client_and_app():
    fastapi_testclient = pytest.importorskip("fastapi.testclient")
    bpa = _load_app()
    return fastapi_testclient.TestClient(bpa.app), bpa


def test_bindings_report_all_declared_targets(client_and_app) -> None:
    client, bpa = client_and_app
    r = client.get("/api/v1/controlplane/bindings", params={"correlationId": "COR-X"})
    assert r.status_code == 200
    d = r.json()
    assert d["correlationId"] == "COR-X"
    assert d["declaredTargets"] == bpa._CONTROL_PLANE_TARGETS
    reported = {b["target"] for b in d["bindings"]}
    assert reported == set(bpa._CONTROL_PLANE_TARGETS)
    assert d["missingFromReport"] == []


def test_bindings_are_honest_and_well_formed(client_and_app) -> None:
    client, _bpa = client_and_app
    d = client.get("/api/v1/controlplane/bindings").json()
    for b in d["bindings"]:
        assert {"target", "role", "inProcess", "status", "detail"} <= set(b)
        assert b["status"] in {"bound", "degraded", "not-wired"}
        assert isinstance(b["inProcess"], bool)
    targets = {b["target"]: b for b in d["bindings"]}
    # These surfaces live inside the control-plane process itself.
    for t in (
        "VectorMesh",
        "fabric-proxy-mcp",
        "EventBus",
        "queryFleet",
        "routeToAgent",
    ):
        assert targets[t]["inProcess"] is True
    # correlationId is always present (contract: end-to-end correlation).
    assert d["correlationId"]


def test_bindings_endpoint_is_read_only_open_path(client_and_app) -> None:
    _client, bpa = client_and_app
    # Must be an observability-open path so it stays diagnosable under the gate.
    assert "/api/v1/controlplane/bindings" in bpa._QUEST_OPEN_PATHS
