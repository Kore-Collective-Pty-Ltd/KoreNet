"""SARS eFiling connector tests — domain lifecycle, payload builders, gates."""

import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.dirname(__file__))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as appmod  # noqa: E402
from channels import ChannelNotConfigured, HttpsDataFlowChannel, resolve_channel  # noqa: E402
from emp201 import Emp201Contact, Emp201Declaration, Emp201Error  # noqa: E402
from money import Money  # noqa: E402

client = TestClient(appmod.app)

CONTACT = {"firstName": "Bryan", "surname": "Maiden", "position": "Director", "phone": "+27000000000"}

DECL = {
    "payeRef": "7777777777",
    "uifRef": "7777777/8",
    "sdlRef": "L7777777",
    "period": "202610",
    "paye": "47306573.11",
    "sdl": "1892262.91",
    "uif": "37726.56",
    "etiUtilised": "0",
    "etiClaimed": False,
    "penaltyInterest": "0",
    "prn": "PRN-202610-05805CD7",
    "contact": CONTACT,
}


def _mk(paye="100.00", sdl="1.00", uif="2.00", eti="0.00"):
    return Emp201Declaration(
        paye_ref="7777777777", uif_ref="7777777/8", sdl_ref="L7777777",
        period="202610",
        paye=Money(Decimal(paye), "ZAR"), sdl=Money(Decimal(sdl), "ZAR"),
        uif=Money(Decimal(uif), "ZAR"), eti_utilised=Money(Decimal(eti), "ZAR"),
        penalty_interest=Money(Decimal("0"), "ZAR"),
        contact=Emp201Contact("Bryan", "Maiden", "Director", "+27000000000"),
        prn="PRN-202610-05805CD7",
    )


class TestEmp201:
    def test_validate_ok(self):
        _mk().validate()

    def test_bad_period(self):
        d = _mk()
        object.__setattr__(d, "period", "2026-10")
        with pytest.raises(Emp201Error):
            d.validate()

    def test_total_liability(self):
        d = _mk(paye="100.00", sdl="1.00", uif="2.00", eti="3.00")
        assert d.total_liability.amount == Decimal("100.00")

    def test_eti_exceeds_raises(self):
        d = _mk(paye="10.00", sdl="1.00", uif="1.00", eti="99.00")
        with pytest.raises(Emp201Error):
            _ = d.total_liability

    def test_easyfile_rows(self):
        rows = _mk().to_easyfile_rows()
        assert rows[0][0] == "EMP201" and rows[0][4] == "202610"
        assert len(rows[0]) == len(Emp201Declaration.EASYFILE_HEADER)

    def test_https_envelope(self):
        body = _mk().to_https_envelope()
        assert b"<paye>100.00</paye>" in body
        assert b"PRN-202610-05805CD7" in body


class TestChannels:
    def test_https_not_configured_fails_closed(self):
        for k in ("SARS_CHANNEL_URL", "SARS_CLIENT_CERT_PEM", "SARS_EFILING_USER", "SARS_EFILING_PASSWORD"):
            os.environ.pop(k, None)
        with pytest.raises(ChannelNotConfigured):
            HttpsDataFlowChannel().submit(_mk(), correlation_id="t")

    def test_unknown_channel(self):
        with pytest.raises(ChannelNotConfigured):
            resolve_channel("CARRIER_PIGEON")


class TestApi:
    def test_create_validate_get(self):
        r = client.post("/api/v1/declarations", json=DECL)
        assert r.status_code == 201, r.text
        did = r.json()["id"]
        assert r.json()["state"] == "VALIDATED"
        g = client.get(f"/api/v1/declarations/{did}")
        assert g.status_code == 200 and g.json()["payload"]["payeRef"] == "7777777777"

    def test_submit_requires_phrase(self):
        did = client.post("/api/v1/declarations", json=DECL).json()["id"]
        client.post(f"/api/v1/declarations/{did}/package", json={"channel": "EASYFILE"})
        r = client.post(f"/api/v1/declarations/{did}/submit",
                        json={"channel": "EASYFILE", "confirmationPhrase": "WRONG"})
        assert r.status_code == 403

    def test_manual_submit_blocked_no_channel(self, monkeypatch):
        monkeypatch.setattr(appmod, "_pnr_preflight", lambda cid: {"allowed": True})
        did = client.post("/api/v1/declarations", json=DECL).json()["id"]
        client.post(f"/api/v1/declarations/{did}/package", json={"channel": "MANUAL"})
        r = client.post(f"/api/v1/declarations/{did}/submit",
                        json={"channel": "MANUAL", "confirmationPhrase": appmod.SUBMIT_CONFIRMATION})
        assert r.status_code == 422 and r.json()["status"] == "BLOCKED_NO_CHANNEL"

    def test_submit_blocked_by_pnr(self, monkeypatch):
        monkeypatch.setattr(appmod, "_pnr_preflight", lambda cid: {"allowed": False, "reason": "not armed"})
        did = client.post("/api/v1/declarations", json=DECL).json()["id"]
        client.post(f"/api/v1/declarations/{did}/package", json={"channel": "EASYFILE"})
        r = client.post(f"/api/v1/declarations/{did}/submit",
                        json={"channel": "EASYFILE", "confirmationPhrase": appmod.SUBMIT_CONFIRMATION})
        assert r.status_code == 423 and r.json()["status"] == "BLOCKED_PNR"

    def test_package_produces_easyfile_artefact(self, tmp_path, monkeypatch):
        monkeypatch.setenv("SARS_EFILING_ARTEFACT_DIR", str(tmp_path))
        did = client.post("/api/v1/declarations", json=DECL).json()["id"]
        r = client.post(f"/api/v1/declarations/{did}/package", json={"channel": "EASYFILE"})
        assert r.status_code == 200
        assert r.json()["channel"] == "EASYFILE"

    def test_audit_trail(self):
        did = client.post("/api/v1/declarations", json=DECL).json()["id"]
        a = client.get(f"/api/v1/declarations/{did}/audit").json()
        assert [e["eventType"] for e in a] == ["DeclarationCreated", "DeclarationValidated"]
