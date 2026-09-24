"""Repairing identifiers on a locked, already-inconsistent record."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PORTAL_DIR = ROOT / "services" / "ncd-portal"
SERVICE_KEY = "test-ncd-repair-key"
SERVICE_HEADERS = {"X-KoreNet-Service-Key": SERVICE_KEY}

NCD_ID = "CHAS-TREA-USD-20260830-31A9B003"
CONFIRM = f"REPAIR IDENTIFIERS {NCD_ID}"
ROUTE = f"/api/instruments/{NCD_ID}/repair-locked-identifiers"


@pytest.fixture(scope="module")
def portal_module(tmp_path_factory):
    os.environ["AUTH_SESSION_SECRET"] = "test-session-secret-32-characters-minimum"
    os.environ["AUTH_BYPASS_PATHS"] = "/,/auth,/static,/health,/ready"
    os.environ["KORENET_SERVICE_SECRET"] = SERVICE_KEY
    os.environ["KORENET_NCD_PG_REGISTRY"] = "0"
    if str(PORTAL_DIR) not in sys.path:
        sys.path.insert(0, str(PORTAL_DIR))
    spec = importlib.util.spec_from_file_location(
        "ncd_repair_app", PORTAL_DIR / "app.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATA_DIR", str(tmp_path_factory.mktemp("ncd-repair")))
        spec.loader.exec_module(module)
        yield module


def _instrument(**overrides):
    record = {
        "ncd_id": NCD_ID,
        "instrument_kore_id": "KORE-TREA-CHAS-EB5EAB13-12F1",
        "isin": "US8610685161",
        "cusip": "CHASUS681",
        "cins": "CC429BE88",
        "amount": "50000000000",
        "currency": "USD",
        "status": "CERTIFIED",
        "include_euroclear": True,
        "pof_euroclear_ref": "",
        "pof_custody_ref": "",
        "pof_account_ref": "",
        "identifiers_locked": True,
        "isin_immutable": True,
        "cusip_immutable": True,
        "cins_immutable": True,
    }
    record.update(overrides)
    return record


def _unrelated():
    return {
        "ncd_id": "OTHER-0001",
        "instrument_kore_id": "KORE-OTHER-0001",
        "isin": "US5949181045",
        "cusip": "594918104",
        "include_euroclear": False,
    }


def _wire(portal_module, monkeypatch, instruments):
    captured = {}

    def save(before, after, target_before, target_after, **kwargs):
        captured["before"] = before
        captured["after"] = after
        captured["target_before"] = target_before
        captured["target_after"] = target_after
        captured["kwargs"] = kwargs
        return {"outcome": "ALLOW"}

    monkeypatch.setattr(portal_module, "_load_registry", lambda: instruments)
    monkeypatch.setattr(portal_module, "_save_single_instrument_update", save)
    monkeypatch.setattr(portal_module, "_publish_event", lambda *a, **k: None)
    return captured


def test_repair_derives_isin_from_cusip_and_unlocks(portal_module, monkeypatch):
    captured = _wire(portal_module, monkeypatch, [_instrument(), _unrelated()])
    response = portal_module.app.test_client().post(
        ROUTE,
        json={
            "reason": "ISIN does not embed the CUSIP",
            "confirm": CONFIRM,
            "withdraw_unevidenced_euroclear": True,
        },
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    assert payload["isin"] == "USCHASUS6814"
    assert payload["isinPreRepair"] == "US8610685161"
    assert payload["cinsCleared"] is True
    assert payload["euroclearClaimWithdrawn"] is True

    target = captured["target_after"]
    assert target["isin"][2:11] == target["cusip"]
    assert target["cins"] == ""
    assert target["include_euroclear"] is False
    assert target["identifiers_locked"] is False
    assert target["isin_immutable"] is False
    assert captured["kwargs"]["allow_identifier_change"] is True
    assert captured["kwargs"]["operation"] == "REPAIR_LOCKED_IDENTIFIERS"


def test_repair_leaves_other_records_untouched(portal_module, monkeypatch):
    captured = _wire(portal_module, monkeypatch, [_instrument(), _unrelated()])
    response = portal_module.app.test_client().post(
        ROUTE,
        json={
            "reason": "ISIN does not embed the CUSIP",
            "confirm": CONFIRM,
            "withdraw_unevidenced_euroclear": True,
        },
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 200, response.get_json()
    survivor = [r for r in captured["after"] if r["ncd_id"] == "OTHER-0001"][0]
    assert survivor == _unrelated()


def test_repair_refuses_without_confirmation_phrase(portal_module, monkeypatch):
    _wire(portal_module, monkeypatch, [_instrument()])
    response = portal_module.app.test_client().post(
        ROUTE,
        json={
            "reason": "ISIN does not embed the CUSIP",
            "confirm": "REPAIR IDENTIFIERS wrong",
            "withdraw_unevidenced_euroclear": True,
        },
        headers=SERVICE_HEADERS,
    )
    assert response.status_code == 400
    assert response.get_json()["status"] == "BLOCKED"


def test_repair_refuses_to_silently_drop_a_euroclear_claim(portal_module, monkeypatch):
    _wire(portal_module, monkeypatch, [_instrument()])
    response = portal_module.app.test_client().post(
        ROUTE,
        json={"reason": "ISIN does not embed the CUSIP", "confirm": CONFIRM},
        headers=SERVICE_HEADERS,
    )
    assert response.status_code == 409
    assert "Euroclear" in response.get_json()["reason"]


def test_repair_refuses_record_holding_depository_reference(portal_module, monkeypatch):
    _wire(portal_module, monkeypatch, [_instrument(pof_euroclear_ref="EOC-REAL-001")])
    response = portal_module.app.test_client().post(
        ROUTE,
        json={
            "reason": "ISIN does not embed the CUSIP",
            "confirm": CONFIRM,
            "withdraw_unevidenced_euroclear": True,
        },
        headers=SERVICE_HEADERS,
    )
    assert response.status_code == 409
    assert "depository" in response.get_json()["reason"].lower()


def test_repair_is_a_noop_when_identifiers_are_already_consistent(
    portal_module, monkeypatch
):
    consistent = _instrument(isin="USCHASUS6814", cins="", include_euroclear=False)
    _wire(portal_module, monkeypatch, [consistent])
    response = portal_module.app.test_client().post(
        ROUTE,
        json={"reason": "ISIN does not embed the CUSIP", "confirm": CONFIRM},
        headers=SERVICE_HEADERS,
    )
    assert response.status_code == 409
    assert response.get_json()["status"] == "NOOP"


def test_repair_requires_authorized_role(portal_module):
    response = portal_module.app.test_client().post(
        ROUTE,
        json={"reason": "ISIN does not embed the CUSIP", "confirm": CONFIRM},
    )
    assert response.status_code in (401, 403)
