"""OMEGA-777-V1.4 — GET /api/v1/payments/{uetr} contract tests.

Covers the structured response matrix (400/401/403/404/409/429/503),
the masked success view, tenant isolation, and the UETR validity policy
on initiation. These tests run the in-process FastAPI app; no external
systems are touched.
"""
import os
import sys
import uuid
import time
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SVC = os.path.dirname(HERE)
SHARED = os.path.join(os.path.dirname(os.path.dirname(SVC)), "services", "shared")
sys.path.insert(0, SVC)
sys.path.insert(0, SHARED)

from fastapi.testclient import TestClient  # noqa: E402

import app as koresettle_app  # noqa: E402
import koreid  # noqa: E402


UETR = "3bf41782-623a-4e11-a4f2-a4e0a58de10b"
DEBTOR = koreid.mint("TEST", "CUST", {"party": "debtor"})
CREDITOR = koreid.mint("TEST", "CUST", {"party": "creditor"})
TEST_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PUBLIC_KEY = TEST_KEY.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def _headers(scope="payments:read:uetr", tenant="tenant-a"):
    claims = {"sub": "test-operator", "scp": scope, "tid": tenant,
              "iss": "https://auth.korenet.cloud", "aud": "korenet-fleet",
              "iat": int(time.time()), "exp": int(time.time()) + 300}
    return {"Authorization": "Bearer " + jwt.encode(claims, TEST_KEY, algorithm="RS256")}


GOOD_HEADERS = _headers()
NO_PERM_HEADERS = _headers("ledger:read")


@pytest.fixture(autouse=True)
def clean_engine_and_rl(monkeypatch):
    monkeypatch.setenv("KORENET_JWT_ALGORITHM", "RS256")
    monkeypatch.delenv("KORENET_JWT_SECRET", raising=False)
    monkeypatch.setenv("KORENET_JWT_PUBLIC_KEY", TEST_PUBLIC_KEY)
    monkeypatch.delenv("KORENET_JWKS_URL", raising=False)
    monkeypatch.setattr(koresettle_app._UETR_RL, "_per_minute", 60)
    koresettle_app.ENGINE.machine._store.clear()
    koresettle_app._UETR_RL._hits.clear()
    yield


@pytest.fixture
def client():
    return TestClient(koresettle_app.app)


def _seed(uetr=UETR, metadata=None):
    return koresettle_app.ENGINE.initiate(
        debtor=DEBTOR,
        creditor=CREDITOR,
        amount="100.00",
        currency="ZAR",
        corridor="ZA-ZA",
        rail="usettl",
        uetr=uetr,
        metadata={"tenantId": "tenant-a"} if metadata is None else metadata,
    )


# --------------------------------------------------------------- 400 format
def test_rejects_non_uuid(client):
    r = client.get("/api/v1/payments/not-a-uuid", headers=GOOD_HEADERS)
    assert r.status_code == 400
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["title"] == "invalid_uetr"


def test_rejects_uuid_v1_shape(client):
    r = client.get(
        "/api/v1/payments/6f4b729f-9868-127c-84a6-6e822077abbc",
        headers=GOOD_HEADERS,
    )
    assert r.status_code == 400


# ------------------------------------------------------------------ 401/403
def test_unauthenticated_no_principal(client):
    r = client.get(f"/api/v1/payments/{UETR}")
    assert r.status_code == 401
    assert r.json()["title"] == "unauthenticated"


def test_forbidden_without_scope(client):
    r = client.get(f"/api/v1/payments/{UETR}", headers=NO_PERM_HEADERS)
    assert r.status_code == 403
    assert r.json()["title"] == "forbidden"


def test_arbitrary_service_key_is_rejected(client):
    r = client.get(
        f"/api/v1/payments/{UETR}",
        headers={
            "X-KoreNet-Service-Key": "svc-secret",
            "X-KoreNet-Permissions": "payments:read:uetr",
        },
    )
    assert r.status_code == 401


# --------------------------------------------------------------------- 404
def test_spoofed_identity_headers_are_rejected(client):
    r = client.get(f"/payments/{UETR}", headers={
        "X-KoreNet-Principal": "forged",
        "X-KoreNet-Permissions": "payments:read:uetr",
        "X-Tenant-Id": "tenant-a",
    })
    assert r.status_code == 401


def test_invalid_bearer_is_rejected(client):
    r = client.get(f"/payments/{UETR}", headers={"Authorization": "Bearer invalid"})
    assert r.status_code == 401


def test_other_tenant_duplicate_does_not_leak_existence(client):
    _seed(metadata={"tenantId": "tenant-a"})
    _seed(metadata={"tenantId": "tenant-b"})
    r = client.get(f"/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 200


def test_unscoped_record_is_hidden_from_authenticated_tenant(client):
    _seed(metadata={})
    r = client.get(f"/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 404


def test_verification_not_provisioned_fails_closed(client, monkeypatch):
    monkeypatch.delenv("KORENET_JWT_PUBLIC_KEY")
    r = client.get(f"/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 503


def test_not_found(client):
    r = client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 404
    assert r.json()["title"] == "not_found"
    assert r.json()["correlationId"]


# --------------------------------------------------------------------- 200
def test_masked_success(client):
    inst = _seed(metadata={"tenantId": "tenant-a"})
    r = client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["uetr"] == UETR
    assert body["settlementId"] == inst.id
    assert body["debtor"].startswith("KID-") and "***" in body["debtor"]
    assert DEBTOR not in r.text
    assert "metadata" not in body and "history" not in body
    assert body["correlationId"]


def test_unscoped_record_is_not_disclosed(client):
    _seed(metadata={})  # no tenantId on record
    r = client.get(
        f"/api/v1/payments/{UETR}",
        headers={
            "X-KoreNet-Principal": "svc",
            "X-KoreNet-Permissions": "payments:read:uetr",
        },
    )
    assert r.status_code == 401


# -------------------------------------------------------- tenant isolation
def test_tenant_isolation_wrong_tenant(client):
    _seed(metadata={"tenantId": "tenant-b"})
    r = client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 404
    assert r.json()["title"] == "not_found"


def test_tenant_isolation_missing_tenant_claim(client):
    _seed(metadata={"tenantId": "tenant-b"})
    r = client.get(
        f"/api/v1/payments/{UETR}",
        headers={
            "X-KoreNet-Principal": "ops@korenet.cloud",
            "X-KoreNet-Permissions": "payments:read:uetr",
        },
    )
    assert r.status_code == 401


# --------------------------------------------------------------------- 409
def test_ambiguous_match(client):
    _seed()
    _seed()
    r = client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 409
    assert r.json()["title"] == "ambiguous_match"


# --------------------------------------------------------------------- 429
def test_rate_limited(client):
    koresettle_app._UETR_RL._per_minute = 3
    for _ in range(3):
        client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    r = client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 429
    assert r.json()["title"] == "rate_limited"


# --------------------------------------------------------------------- 503
def test_store_unavailable(client, monkeypatch):
    def boom():
        raise RuntimeError("store down")

    monkeypatch.setattr(koresettle_app.ENGINE.machine, "all", boom)
    r = client.get(f"/api/v1/payments/{UETR}", headers=GOOD_HEADERS)
    assert r.status_code == 503
    assert r.json()["title"] == "upstream_unavailable"


# ------------------------------------------------- UETR validity on initiate
def _init_body(uetr):
    return {
        "debtor": DEBTOR,
        "creditor": CREDITOR,
        "amount": "10.00",
        "currency": "ZAR",
        "corridor": "ZA-ZA",
        "rail": "usettl",
        "uetr": uetr,
    }


def test_initiate_rejects_malformed_uetr(client):
    r = client.post("/api/v1/settlements", json=_init_body("xyz"))
    assert r.status_code == 400
    assert r.json()["title"] == "invalid_uetr"


def test_initiate_accepts_uuidv4_uetr(client):
    r = client.post("/api/v1/settlements", json=_init_body(str(uuid.uuid4())))
    assert r.status_code == 201
    assert r.json()["uetr"]


def test_initiate_allows_absent_uetr(client):
    body = _init_body(None)
    del body["uetr"]
    r = client.post("/api/v1/settlements", json=body)
    assert r.status_code == 201


def test_gated_initiate_rejects_malformed_uetr(client):
    r = client.post(
        "/api/v1/settlements/gated",
        json={
            "object": {
                "debtor": DEBTOR,
                "creditor": CREDITOR,
                "amount": "10.00",
                "currency": "ZAR",
            },
            "corridor": "ZA-ZA",
            "rail": "usettl",
            "uetr": "not-valid",
        },
    )
    assert r.status_code == 400
    assert r.json()["title"] == "invalid_uetr"


def test_uuid_with_surrounding_whitespace_rejected(client):
    r = client.get(f"/payments/%20{UETR}%20", headers=GOOD_HEADERS)
    assert r.status_code == 400


def test_missing_signed_tenant_claim_is_forbidden(client):
    r = client.get(f"/payments/{UETR}", headers=_headers(tenant=""))
    assert r.status_code == 403


def test_rate_limiter_evicts_stale_principals(monkeypatch):
    limiter = koresettle_app._RateLimiter(2)
    limiter._hits["expired"] = [0.0]
    monkeypatch.setattr(koresettle_app.time, "monotonic", lambda: 120.0)
    assert limiter.allow("current")
    assert "expired" not in limiter._hits


@pytest.mark.parametrize("override", [
    {"exp": 1}, {"aud": "wrong-audience"}, {"iss": "wrong-issuer"},
    {"sub": None},
])
def test_invalid_signed_identity_is_rejected(client, override):
    claims = {"sub": "test-operator", "scp": "payments:read:uetr", "tid": "tenant-a",
              "iss": "https://auth.korenet.cloud", "aud": "korenet-fleet",
              "iat": int(time.time()), "exp": int(time.time()) + 300, **override}
    token = jwt.encode(claims, TEST_KEY, algorithm="RS256")
    r = client.get(f"/payments/{UETR}", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401


def test_bad_signature_is_rejected(client):
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims = {"sub": "test-operator", "scp": "payments:read:uetr", "tid": "tenant-a",
              "iss": "https://auth.korenet.cloud", "aud": "korenet-fleet",
              "iat": int(time.time()), "exp": int(time.time()) + 300}
    token = jwt.encode(claims, other_key, algorithm="RS256")
    r = client.get(f"/payments/{UETR}", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401
