from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PORTAL_DIR = ROOT / "services" / "ncd-portal"
SERVICE_KEY = "test-ncd-service-key"
SERVICE_HEADERS = {"X-KoreNet-Service-Key": SERVICE_KEY}


@pytest.fixture(scope="module")
def portal_module():
    os.environ["AUTH_SESSION_SECRET"] = "test-session-secret-32-characters-minimum"
    os.environ["AUTH_BYPASS_PATHS"] = "/,/auth,/static,/health,/ready"
    os.environ["KORENET_SERVICE_SECRET"] = SERVICE_KEY
    os.environ["KORENET_NCD_PG_REGISTRY"] = "0"
    if str(PORTAL_DIR) not in sys.path:
        sys.path.insert(0, str(PORTAL_DIR))
    spec = importlib.util.spec_from_file_location(
        "ncd_rollback_app", PORTAL_DIR / "app.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _record(ncd_id: str, kore_id: str, notes: str) -> dict:
    return {
        "ncd_id": ncd_id,
        "instrument_kore_id": kore_id,
        "isin": "US0378331005" if ncd_id == "NCD-1" else "US5949181045",
        "cusip": "037833100" if ncd_id == "NCD-1" else "594918104",
        "cins": "",
        "include_euroclear": False,
        "status": "ACTIVE",
        "notes": notes,
    }


def test_rollback_route_restores_only_selected_record(
    portal_module, monkeypatch
) -> None:
    current = _record("NCD-1", "KORE-1", "current")
    unrelated = _record("NCD-2", "KORE-2", "untouched")
    prior = {**current, "notes": "prior"}
    captured = {}

    monkeypatch.setattr(portal_module, "_load_registry", lambda: [current, unrelated])
    monkeypatch.setattr(
        portal_module,
        "_get_instrument_revision",
        lambda ncd_id, revision_id: {
            "revision_id": revision_id,
            "ncd_id": ncd_id,
            "instrument": prior,
        },
    )
    monkeypatch.setattr(
        portal_module,
        "validate_instrument_registration",
        lambda *_args, **_kwargs: {"outcome": "ALLOW"},
    )

    def save(before, after, target_before, target_after, **kwargs):
        captured.update(
            before=before,
            after=after,
            target_before=target_before,
            target_after=target_after,
            kwargs=kwargs,
        )
        assert after[1] == unrelated
        return {"outcome": "ALLOW", "affectedRecordCount": 1}

    monkeypatch.setattr(portal_module, "_save_single_instrument_update", save)
    monkeypatch.setattr(portal_module, "_publish_event", lambda *_args, **_kwargs: None)

    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback",
        json={"revision_id": "REV-1"},
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 200
    assert response.get_json()["instrument"]["notes"] == "prior"
    assert captured["target_after"]["ncd_id"] == "NCD-1"
    assert captured["kwargs"]["allow_identifier_change"] is True


def test_rollback_route_rejects_client_snapshot(portal_module, monkeypatch) -> None:
    called = False

    def get_revision(*_args):
        nonlocal called
        called = True
        return None

    monkeypatch.setattr(portal_module, "_get_instrument_revision", get_revision)
    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback",
        json={"revision_id": "REV-1", "instrument": {"notes": "forged"}},
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 400
    assert response.get_json()["status"] == "BLOCKED"
    assert called is False


def test_rollback_route_blocks_unverified_registration(
    portal_module, monkeypatch
) -> None:
    from ncd_update_guard import ProtectedAssetBoundaryViolation

    prior = _record("NCD-1", "KORE-1", "prior")
    prior["include_euroclear"] = True
    monkeypatch.setattr(
        portal_module,
        "_get_instrument_revision",
        lambda *_args: {"revision_id": "REV-1", "instrument": prior},
    )
    monkeypatch.setattr(
        portal_module,
        "validate_instrument_registration",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            ProtectedAssetBoundaryViolation(
                {"euroclearVerification": False, "outcome": "BLOCKED"}
            )
        ),
    )

    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback",
        json={"revision_id": "REV-1"},
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 409
    assert response.get_json()["validationResults"]["euroclearVerification"] is False


def test_rollback_requires_authorized_role(portal_module) -> None:
    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback", json={"revision_id": "REV-1"}
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"amount": "not-a-number"},
        {"amount": 0},
        {"coupon_rate": 101},
        {"period_years": 0},
        {"currency": "US"},
    ],
)
def test_update_rejects_invalid_financial_terms(
    portal_module, monkeypatch, payload
) -> None:
    monkeypatch.setattr(
        portal_module,
        "_load_registry",
        lambda: [_record("NCD-1", "KORE-1", "current")],
    )

    response = portal_module.app.test_client().put(
        "/api/instruments/NCD-1", json=payload, headers=SERVICE_HEADERS
    )

    assert response.status_code == 400
