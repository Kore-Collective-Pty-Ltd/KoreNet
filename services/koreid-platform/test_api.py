"""KoreID platform — HTTP integration tests (FastAPI TestClient, real passkey flow).

Exercises the full API surface end-to-end including a real WebAuthn ES256
assertion ceremony (register passkey -> begin -> sign -> assert -> risk decision).

Run:
    cd services/koreid-platform
    PYTHONPATH="$PWD:$PWD/../shared" pytest test_api.py -v
"""

from __future__ import annotations

import base64
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared")))

from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["status"] == "ready"


def test_full_identity_lifecycle_and_passkey():
    # 1. register
    r = client.post("/api/v1/identities",
                    json={"subject_ref": "user-42", "subject_type": "person",
                          "display_name": "Alice Sovereign"})
    assert r.status_code == 200, r.text
    ident = r.json()["identity"]
    agg_id = ident["aggregateId"]
    assert ident["status"] == "provisional"
    assert ident["koreId"].startswith("KID-ACC-KOREID-")

    # 2. create DID
    r = client.post(f"/api/v1/identities/{agg_id}/dids",
                    json={"public_key_multibase": "zH3C2AVvL", "key_type": "Ed25519"})
    assert r.status_code == 200, r.text
    did = r.json()["did"]
    # resolve it
    r = client.get("/api/v1/dids/resolve", params={"did": did})
    assert r.status_code == 200
    assert r.json()["verificationMethod"][0]["id"] == did

    # 3. issue + verify a verifiable credential
    r = client.post(f"/api/v1/identities/{agg_id}/credentials",
                    json={"subject_did": did, "credential_type": "AMLCleared",
                          "claims": {"cleared": True}})
    assert r.status_code == 200, r.text
    vc = r.json()["credential"]
    r = client.post("/api/v1/credentials/verify", json=vc)
    assert r.json()["valid"] is True

    # 4. KYC verify -> active
    r = client.post(f"/api/v1/identities/{agg_id}/kyc",
                    json={"assurance_level": "IAL2", "document_type": "passport",
                          "document_country": "ZA"})
    assert r.status_code == 200, r.text
    assert r.json()["identity"]["status"] == "active"

    # 5. passkey registration (real ES256 key)
    sk = ec.generate_private_key(ec.SECP256R1())
    pub_point = sk.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    cred_id = _b64u(os.urandom(16))
    begin = client.post(f"/api/v1/identities/{agg_id}/passkeys/begin",
                        json={"kind": "registration"}).json()
    r = client.post(f"/api/v1/identities/{agg_id}/passkeys/register",
                    json={"challenge": begin["challenge"], "credential_id": cred_id,
                          "public_key_cose_b64": _b64u(pub_point), "algorithm": "ES256",
                          "sign_count": 0, "device_label": "iPhone 16"})
    assert r.status_code == 200, r.text
    assert r.json()["verified"] is True

    # 6. passkey assertion (sign real challenge)
    begin = client.post(f"/api/v1/identities/{agg_id}/passkeys/begin",
                        json={"kind": "authentication"}).json()
    authenticator_data = os.urandom(32) + b"\x01" + (5).to_bytes(4, "big")  # count 5 > 0
    client_data = ('{"type":"webauthn.get","challenge":"' + begin["challenge"]
                   + '","origin":"https://banking.korenet.cloud"}').encode()
    signed = authenticator_data + hashlib.sha256(client_data).digest()
    signature = sk.sign(signed, ec.ECDSA(hashes.SHA256()))
    r = client.post(f"/api/v1/identities/{agg_id}/passkeys/assert",
                    json={"challenge": begin["challenge"], "credential_id": cred_id,
                          "authenticator_data_b64": _b64u(authenticator_data),
                          "client_data_json_b64": _b64u(client_data),
                          "signature_b64": _b64u(signature), "device_id": "dev-1",
                          "ip_reputation": 0.9, "behavioral_vector": [0.5, 0.5, 0.5]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verified"] is True
    assert body["authOutcome"] in {"allow", "step_up"}
    assert body["newSignCount"] == 5

    # 7. audit trail is the full event stream
    trail = client.get(f"/api/v1/identities/{agg_id}/audit").json()["events"]
    types = [e["eventType"] for e in trail]
    assert "korenet.identity.identity_registered.v1" in types
    assert "korenet.identity.passkey_registered.v1" in types
    assert "korenet.identity.auth_attempted.v1" in types


def test_passkey_assertion_bad_signature_denied():
    r = client.post("/api/v1/identities",
                    json={"subject_ref": "bad-sig", "display_name": "Mallory"})
    agg_id = r.json()["identity"]["aggregateId"]
    sk = ec.generate_private_key(ec.SECP256R1())
    pub_point = sk.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    cred_id = _b64u(os.urandom(16))
    begin = client.post(f"/api/v1/identities/{agg_id}/passkeys/begin",
                        json={"kind": "registration"}).json()
    client.post(f"/api/v1/identities/{agg_id}/passkeys/register",
                json={"challenge": begin["challenge"], "credential_id": cred_id,
                      "public_key_cose_b64": _b64u(pub_point), "algorithm": "ES256",
                      "sign_count": 0, "device_label": "dev"})
    begin = client.post(f"/api/v1/identities/{agg_id}/passkeys/begin",
                        json={"kind": "authentication"}).json()
    authenticator_data = os.urandom(32) + b"\x01" + (1).to_bytes(4, "big")
    client_data = b'{"type":"webauthn.get"}'
    r = client.post(f"/api/v1/identities/{agg_id}/passkeys/assert",
                    json={"challenge": begin["challenge"], "credential_id": cred_id,
                          "authenticator_data_b64": _b64u(authenticator_data),
                          "client_data_json_b64": _b64u(client_data),
                          "signature_b64": _b64u(os.urandom(64))})  # garbage sig
    assert r.status_code == 401


def test_proofing_and_screening_endpoints():
    # passport (ICAO test vector — checksums pass, expired)
    r = client.post("/api/v1/proofing/passport",
                    json={"line1": "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
                          "line2": "L898902C36UTO7408122F1204159ZE184226B<<<<<10"})
    assert r.json()["checksumFailures"] == []

    # liveness
    r = client.post("/api/v1/proofing/liveness",
                    json={"texture_entropy": 0.9, "depth_consistency": 0.95,
                          "micro_motion": 0.8, "frequency_artifact": 0.05})
    assert r.json()["disposition"] == "live"

    # risk evaluate with impossible travel
    r = client.post("/api/v1/risk/evaluate",
                    json={"device_trust": 0.4, "behavioral": 0.5,
                          "geo": {"lat1": 51.5, "lon1": -0.12, "t1": "2026-07-17T10:00:00+00:00",
                                  "lat2": 40.71, "lon2": -74.0, "t2": "2026-07-17T10:30:00+00:00"}})
    assert "impossible_travel" in r.json()["reasons"]

    # fraud graph
    client.post("/api/v1/fraud/link", json={"identity_id": "a", "attributes": ["device:X"]})
    client.post("/api/v1/fraud/link", json={"identity_id": "b", "attributes": ["device:X"]})
    ring = client.get("/api/v1/fraud/ring/a").json()
    assert set(ring["members"]) == {"a", "b"}


def _issue_vc(subject_ref: str, credential_type: str = "AMLCleared"):
    """Register identity + DID + credential; return (agg_id, did, vc)."""
    agg_id = client.post(
        "/api/v1/identities", json={"subject_ref": subject_ref}
    ).json()["identity"]["aggregateId"]
    did = client.post(
        f"/api/v1/identities/{agg_id}/dids",
        json={"public_key_multibase": "zH3C2AVvL", "key_type": "Ed25519"},
    ).json()["did"]
    vc = client.post(
        f"/api/v1/identities/{agg_id}/credentials",
        json={"subject_did": did, "credential_type": credential_type, "claims": {"ok": True}},
    ).json()["credential"]
    return agg_id, did, vc


def test_credential_revocation_lifecycle():
    agg_id, _did, vc = _issue_vc("revoke-user")
    credential_id = vc["id"].rsplit(":", 1)[-1]

    # valid before revocation
    r = client.post("/api/v1/credentials/verify", json=vc)
    assert r.json()["valid"] is True
    assert r.json()["credentialStatus"] == "active"

    # status endpoint reflects active
    st = client.get(f"/api/v1/credentials/{credential_id}/status").json()
    assert st["revoked"] is False and st["status"] == "active"

    # revoke
    r = client.post(
        f"/api/v1/identities/{agg_id}/credentials/{credential_id}/revoke",
        json={"reason": "key_compromise"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["revoked"] is True

    # a cryptographically-valid but revoked credential MUST NOT verify
    r = client.post("/api/v1/credentials/verify", json=vc)
    body = r.json()
    assert body["valid"] is False
    assert "revoked" in body["reasons"]
    assert body["credentialStatus"] == "revoked"

    # status endpoint reflects revoked
    st = client.get(f"/api/v1/credentials/{credential_id}/status").json()
    assert st["revoked"] is True and st["status"] == "revoked"


def test_double_revoke_rejected():
    agg_id, _did, vc = _issue_vc("double-revoke")
    credential_id = vc["id"].rsplit(":", 1)[-1]
    assert client.post(
        f"/api/v1/identities/{agg_id}/credentials/{credential_id}/revoke", json={}
    ).status_code == 200
    # second revoke is fail-closed rejected
    r = client.post(
        f"/api/v1/identities/{agg_id}/credentials/{credential_id}/revoke", json={}
    )
    assert r.status_code == 400


def test_revoke_unknown_credential_rejected():
    agg_id = client.post(
        "/api/v1/identities", json={"subject_ref": "no-cred"}
    ).json()["identity"]["aggregateId"]
    r = client.post(
        f"/api/v1/identities/{agg_id}/credentials/unknown-credential-id/revoke", json={}
    )
    assert r.status_code == 400


def test_credential_status_not_found():
    assert client.get("/api/v1/credentials/does-not-exist/status").status_code == 404

