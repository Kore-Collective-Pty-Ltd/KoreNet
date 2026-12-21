"""L.I.F.E. specialist fleet + beneficiary workflow tests (W010)."""

from __future__ import annotations

import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT.parent / "shared")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import life_fleet  # noqa: E402
from life_fleet import BeneficiaryWorkflows, WorkflowError, fleet_overview  # noqa: E402


def _store():
    minted = []
    return BeneficiaryWorkflows(
        koreid_mint=lambda ref: minted.append(ref) or f"KID-PER-BENEF-20261202-{'a'*8}",
        wallet_create=lambda ref, art: {"owner": ref, "koreId": art["KOREID_ISSUED"]["koreId"]},
        vc_issue=lambda ref, art: {"subject": art["KOREID_ISSUED"]["koreId"],
                                   "schema": "beneficiary-v1"},
    )


def test_fleet_overview_shape():
    out = fleet_overview()
    assert out["schema"] == "korenet.life-fleet/v1"
    assert out["count"] == len(out["fleet"]) == 8
    assert all(s["status"] == "ACTIVE" for s in out["fleet"])
    assert "no independent authority" in out["note"]


def test_fleet_degraded_when_subystem_unhealthy():
    out = fleet_overview({"koreid": False})
    ident = next(s for s in out["fleet"] if s["id"] == "life-identity")
    assert ident["status"] == "DEGRADED"


def test_workflow_full_onboarding():
    wf_store = _store()
    wf = wf_store.create(beneficiary_ref="BEN-001", created_by="test")
    assert wf["status"] == "DRAFT"
    for expected in ("KOREID_ISSUED", "WALLET_CREATED", "VC_ISSUED"):
        wf = wf_store.advance(wf["workflowId"], actor="test")
        assert wf["status"] == expected
    wf = wf_store.advance(wf["workflowId"], actor="test")
    assert wf["status"] == "ACTIVE"
    assert set(wf["artifacts"]) == {"KOREID_ISSUED", "WALLET_CREATED", "VC_ISSUED"}
    # VC subject binds the KoreID minted in step 1
    assert wf["artifacts"]["VC_ISSUED"]["credential"]["subject"].startswith("KID-PER-BENEF")
    events = [e["event"] for e in wf["evidence"]]
    assert events == ["CREATED", "KOREID_ISSUED", "WALLET_CREATED",
                      "VC_ISSUED", "ACTIVATED"]


def test_terminal_states_reject_further_advancement():
    wf_store = _store()
    wf = wf_store.create(beneficiary_ref="BEN-002", created_by="t")
    wf = wf_store.reject(wf["workflowId"], actor="t", reason="dup")
    assert wf["status"] == "REJECTED"
    with pytest.raises(WorkflowError) as e:
        wf_store.advance(wf["workflowId"], actor="t")
    assert e.value.code == "terminal"


def test_reject_terminal_then_no_revive():
    wf_store = _store()
    wf = wf_store.create(beneficiary_ref="BEN-003", created_by="t")
    wf_store.reject(wf["workflowId"], actor="t")
    with pytest.raises(WorkflowError):
        wf_store.reject(wf["workflowId"], actor="t")


def test_unknown_workflow_404_code():
    wf_store = _store()
    with pytest.raises(WorkflowError) as e:
        wf_store.advance("BW-nope", actor="t")
    assert e.value.code == "not_found"


def test_step_failure_surfaces_code():
    def boom(ref):
        raise RuntimeError("koreid rejected")

    wf_store = BeneficiaryWorkflows(
        koreid_mint=boom,
        wallet_create=lambda r, a: {},
        vc_issue=lambda r, a: {},
    )
    wf = wf_store.create(beneficiary_ref="BEN-004", created_by="t")
    with pytest.raises(WorkflowError) as e:
        wf_store.advance(wf["workflowId"], actor="t")
    assert e.value.code == "step_failed"
    # failed step did not advance state
    assert wf_store.get(wf["workflowId"])["status"] == "DRAFT"


# ------------------------------------------------------------- HTTP surface

@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    import app as app_mod

    app_mod.app.dependency_overrides.clear()
    yield TestClient(app_mod.app)


def test_fleet_endpoint(client):
    r = client.get("/api/v1/fleet/specialists")
    assert r.status_code == 200
    assert r.json()["count"] == 8


def test_beneficiary_workflow_e2e(client):
    r = client.post("/api/v1/beneficiaries",
                    json={"beneficiaryRef": "BEN-HTTP-1"})
    assert r.status_code == 201
    wid = r.json()["workflow"]["workflowId"]
    for _ in range(4):
        r = client.post(f"/api/v1/beneficiaries/{wid}/advance")
        assert r.status_code == 200
    assert r.json()["workflow"]["status"] == "ACTIVE"
    r = client.post(f"/api/v1/beneficiaries/{wid}/advance")
    assert r.status_code == 409
