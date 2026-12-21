"""KoreOne chip HTTP API tests (FastAPI TestClient, software-dev signer)."""

import os
import sys

os.environ.setdefault("KORECHIP_REQUIRE_HSM", "false")
os.environ.setdefault("KORECHIP_REQUIRE_TOKENIZATION_KEY", "false")

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402

client = TestClient(app_module.app)

EID = "89049032000012345678901234567890"[:32]
KORE_ID = "KORE-ID-ABC123DEF456"


def _provision():
    r = client.post("/api/v1/chips", json={"eid": EID, "kore_id": KORE_ID,
                                            "manufacturer": "NXP", "hardware_profile": "JAVACARD_3_1"})
    assert r.status_code == 200, r.text
    return r.json()["chip"]["chipId"]


def _tok(value, domain):
    return client.post("/api/v1/util/tokenize", json={"value": value, "domain": domain}).json()["token"]


def _hash(*parts):
    return client.post("/api/v1/util/hash", json={"parts": list(parts)}).json()["hash"]


def test_healthz_readyz():
    assert client.get("/healthz").json()["status"] == "ok"
    ready = client.get("/readyz").json()
    assert ready["status"] == "ready"
    assert ready["attestationMode"] in ("hsm", "software-dev")


def test_full_provision_personalize_attest_verify_flow():
    chip_id = _provision()
    # security domains
    assert client.post(f"/api/v1/chips/{chip_id}/security-domains",
                       json={"sd_id": "ISD", "aid": "A000000151000000", "role": "issuer"}).status_code == 200
    assert client.post(f"/api/v1/chips/{chip_id}/security-domains",
                       json={"sd_id": "PAY_SD", "aid": "A000000003000000", "role": "payment"}).status_code == 200
    # derive HSM key references for the card
    refs = client.post("/api/v1/util/payment-key-references",
                       json={"card_id": "KORE-CRD-ABCD1234"}).json()["keys"]
    assert len(refs) == 5
    # install payment applet with HSM keys bound
    pay = {"cardId": "KORE-CRD-ABCD1234", "scheme": "KOREONE-BLACK-VIRTUAL", "network": "visa",
           "token": _tok("4111111111111111", "pan"), "bin": "412345", "last4": "1111",
           "currency": "ZAR", "hsm": {"keys": refs}}
    r = client.post(f"/api/v1/chips/{chip_id}/applets",
                    json={"applet_type": "payment", "aid": "A0000000031010",
                          "security_domain": "PAY_SD", "data": pay})
    assert r.status_code == 200, r.text
    # kore_id + passport + biometric applets
    assert client.post(f"/api/v1/chips/{chip_id}/applets",
                       json={"applet_type": "kore_id", "aid": "A0000005271001",
                             "security_domain": "ISD",
                             "data": {"koreId": KORE_ID, "assuranceLevel": "LOA3",
                                      "issuer": "KoreID", "identityHash": _hash("Jane", "1990")}}
                       ).status_code == 200
    assert client.post(f"/api/v1/chips/{chip_id}/applets",
                       json={"applet_type": "biometric", "aid": "A0000007271001",
                             "security_domain": "ISD",
                             "data": {"matchOnCard": True,
                                      "templates": [{"templateId": "face-1", "modality": "face",
                                                     "format": "ISO_19794_5",
                                                     "templateHash": _hash("faceblob")}]}}
                       ).status_code == 200
    # personalization script (chip bureau)
    script = client.get(f"/api/v1/chips/{chip_id}/personalization-script").json()
    assert script["stepCount"] > 0
    assert any(s["phase"] == "put-key" for s in script["steps"])
    # activate
    assert client.post(f"/api/v1/chips/{chip_id}/activate").status_code == 200
    # attest (HSM sign; software-dev in tests)
    att = client.post(f"/api/v1/chips/{chip_id}/attest", json={"lick_anchor": "LICK-123"})
    assert att.status_code == 200, att.text
    assert att.json()["attestation"]["signature"]
    # verify
    ver = client.post(f"/api/v1/chips/{chip_id}/verify", json={})
    assert ver.status_code == 200
    assert ver.json()["valid"] is True
    sync = client.get(f"/api/v1/chips/{chip_id}/sync")
    assert sync.status_code == 200
    assert sync.json()["deliveryState"] == "PENDING"
    assert sync.json()["consumerApplicationState"] == "UNKNOWN"
    audit = client.get(f"/api/v1/chips/{chip_id}/audit").json()["events"]
    assert any(event["eventType"] == "korenet.chip.chip_attested.v1" for event in audit)
    assert all(topic["pending"] == len(audit) for topic in sync.json()["topics"].values())


def test_terminate_is_gated():
    chip_id = _provision()
    client.post(f"/api/v1/chips/{chip_id}/security-domains",
                json={"sd_id": "ISD", "aid": "A000000151000000", "role": "issuer"})
    # propose (no phrase) -> gated, not terminated
    r = client.post(f"/api/v1/chips/{chip_id}/terminate", json={"reason": "eol"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "proposed"
    assert body["gate"]["runbookId"] == "RB-CHIP-TERMINATE-001"
    # confirm -> terminated
    r2 = client.post(f"/api/v1/chips/{chip_id}/terminate",
                     json={"reason": "eol", "confirmation_phrase": "CONFIRM RUNBOOK EXECUTION: RB-CHIP-TERMINATE-001"})
    assert r2.status_code == 200
    assert r2.json()["chip"]["status"] == "terminated"


def test_get_missing_chip_404():
    assert client.get("/api/v1/chips/KORE-CHIP-0000000000000000").status_code == 404
    assert client.get("/api/v1/chips/KORE-CHIP-0000000000000000/sync").status_code == 404


def test_sync_readiness_requires_durable_transport(monkeypatch):
    monkeypatch.setenv("KORECHIP_REQUIRE_SYNC", "true")
    assert client.get("/readyz").status_code == 503


def test_lifespan_replays_history_and_stops_worker(monkeypatch):
    import asyncio

    async def exercise():
        loop = asyncio.get_running_loop()
        flushed = asyncio.Event()
        closed = []
        monkeypatch.setattr(app_module._chips, "flush",
                            lambda: loop.call_soon_threadsafe(flushed.set))
        monkeypatch.setattr(app_module._publisher, "close", lambda: closed.append(True))
        async with app_module.lifespan(app_module.app):
            await asyncio.wait_for(flushed.wait(), timeout=2)
        assert closed == [True]

    asyncio.run(exercise())


def test_tokenize_and_hash_helpers():
    t = client.post("/api/v1/util/tokenize", json={"value": "MEM123", "domain": "membership"})
    assert t.status_code == 200 and t.json()["token"].startswith("membership_")
    h = client.post("/api/v1/util/hash", json={"parts": ["a", "b"]})
    assert h.status_code == 200 and len(h.json()["hash"]) == 64
