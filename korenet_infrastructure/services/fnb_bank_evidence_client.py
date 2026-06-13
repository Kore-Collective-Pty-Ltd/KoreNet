"""Shared HTTP client for FNB 29.9M bank documentation / connector API retrieval."""

from __future__ import annotations

import base64
import hashlib
import hmac as hmac_mod
import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional

import requests
from requests.exceptions import RequestException

try:
    import jwt as pyjwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

CANONICAL = {
    "runbookId": "RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601",
    "correlationId": "21e4bea6-f391-454e-9568-45d71166e397",
    "transactionId": "LBT-20260601-29900000",
    "instructionId": "INSTR-FNB-FNB-20260601-299M",
    "uetr": "0787cb5b-bd68-5964-a0cd-22959beeb41c",
    "koreId": "KORE-TXN-C017DBE2-E64C",
    "trn": "OD5Z3XWTW4P",
    "amount": 29_900_000.0,
    "currency": "ZAR",
    "sourceEntity": "KORE COLLECTIVE PTY LTD",
    "sourceAccount": "62792142095",
    "sourceBic": "FIRNZAJJ",
    "beneficiaryName": "ENLOPROX (PTY) LTD",
    "beneficiaryAccount": "62791811998",
    "beneficiaryBic": "FIRNZAJJ",
}


def _api_base() -> str:
    raw = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    return raw if raw.endswith("/api") else f"{raw}/api"


def _derive_key_id(secret: str) -> str:
    sha = hashlib.sha256(secret.encode("utf-8")).digest()
    kid = base64.b64encode(sha[:8]).decode()
    return kid.replace("+", "-").replace("/", "_").rstrip("=")


def _generate_superadmin_jwt(jwt_secret: str) -> str:
    if not JWT_AVAILABLE:
        raise RuntimeError("PyJWT not installed")
    kid = _derive_key_id(jwt_secret)
    payload = {
        "sub": "superadmin@korenet.cloud",
        "email": "superadmin@korenet.cloud",
        "name": "KoreNet Superadmin - FNB 29.9M Bank Evidence",
        "roles": (
            "superadmin,korevault.write,transfers.read,transfers.write,"
            "bank_documentation:generate,bank_documentation:read"
        ),
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400,
        "superadminOverride": True,
        "productionMode": True,
    }
    return pyjwt.encode(payload, jwt_secret, algorithm="HS256", headers={"kid": kid})


def sovereign_headers(*, payload_json: str = "", include_auth: bool = True) -> Dict[str, str]:
    headers = {
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-Sovereign-Mode": "true",
        "X-Quantum-Handshake-Complete": "true",
        "X-Bank-Connector": "FNB-ZA",
        "X-Bank-SWIFT": CANONICAL["sourceBic"],
        "x-krpt-route": "bank-documentation",
        "x-lick-variant": "universal-sovereign-omega",
        "x-uv-mode": "all",
        "x-sentinel-trace": uuid.uuid4().hex,
    }
    if not include_auth:
        return headers

    prod_jwt_secret = os.getenv("KORENET_JWT_SECRET", "") or os.getenv("JWT__SecretKey", "")
    jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    if not jwt_token and JWT_AVAILABLE and prod_jwt_secret:
        jwt_token = _generate_superadmin_jwt(prod_jwt_secret)
    lick_key = os.getenv("KORE_LICK_HMAC_KEY", "") or os.getenv("LICK_HMAC_SECRET", "")
    if not lick_key:
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

            raw_lick = _lick_shim()
            lick_key = raw_lick.decode("utf-8") if isinstance(raw_lick, bytes) else str(raw_lick)
        except Exception:
            lick_key = ""
    if not jwt_token:
        raise RuntimeError("KORENET_JWT_SECRET or KORENET_PROD_TOKEN required (fail-closed)")
    if not lick_key:
        raise RuntimeError("LICK HMAC key required (fail-closed)")

    lick_ts = str(int(time.time()))
    canonical = payload_json + "\n" + lick_ts
    lick_sig = hmac_mod.new(lick_key.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    headers.update(
        {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "x-lick-signature": lick_sig,
            "x-lick-ts": lick_ts,
        }
    )
    return headers


def _parse_response(response: requests.Response) -> Dict[str, Any]:
    try:
        data = response.json()
        if isinstance(data, dict):
            data.setdefault("_http_status", response.status_code)
            return data
    except ValueError:
        pass
    return {"status": response.status_code, "raw": response.text[:2000], "_http_status": response.status_code}


def call_bank_doc_api(endpoint: str, payload: Optional[Dict[str, Any]] = None, *, method: str = "POST") -> Dict[str, Any]:
    base = _api_base()
    url = f"{base}/bank-documentation/{endpoint}"
    payload = payload or {}
    payload_json = json.dumps(payload, separators=(",", ":"))
    public_get = method.upper() == "GET" and endpoint in {"health", "readiness", "banks"}
    headers = sovereign_headers(
        payload_json="" if public_get else payload_json,
        include_auth=not public_get,
    )
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=120)
        else:
            response = requests.post(url, data=payload_json, headers=headers, timeout=120)
        return _parse_response(response)
    except RequestException as exc:
        return {"error": str(exc), "status": "CONNECTION_FAILED"}


def call_payments_doc_api(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = _api_base()
    url = f"{base}/payments/v1/{endpoint}"
    payload_json = json.dumps(payload, separators=(",", ":"))
    headers = sovereign_headers(payload_json=payload_json)
    try:
        response = requests.post(url, data=payload_json, headers=headers, timeout=120)
        return _parse_response(response)
    except RequestException as exc:
        return {"error": str(exc), "status": "CONNECTION_FAILED"}


def call_bankconnector(endpoint: str, *, method: str = "GET") -> Dict[str, Any]:
    bridge = os.getenv(
        "FNB_BANKING_CONNECTOR_URL",
        f"{_api_base().replace('/api', '')}/api/bankconnector",
    ).rstrip("/")
    url = f"{bridge}{endpoint}"
    public_get = method.upper() == "GET" and endpoint.rstrip("/").endswith("/health")
    headers = sovereign_headers(payload_json="", include_auth=not public_get)
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=120)
        else:
            response = requests.post(url, headers=headers, timeout=120)
        data = _parse_response(response)
        data["_source_base"] = bridge
        return data
    except RequestException as exc:
        return {"error": str(exc), "status": "CONNECTION_FAILED", "_source_base": bridge}


def common_doc_payload() -> Dict[str, Any]:
    c = CANONICAL
    return {
        "bankBrand": "FNB",
        "transactionId": c["transactionId"],
        "koreId": c["koreId"],
        "uetr": c["uetr"],
        "amount": c["amount"],
        "currency": c["currency"],
        "beneficiaryName": c["beneficiaryName"],
        "beneficiaryAccount": c["beneficiaryAccount"],
        "sourceName": c["sourceEntity"],
        "sourceAccount": c["sourceAccount"],
        "sourceSwift": c["sourceBic"],
        "beneficiarySwift": c["beneficiaryBic"],
        "clearanceLevel": "SOVEREIGN_OMEGA",
        "priority": "IMMEDIATE",
    }


def is_failed(resp: Dict[str, Any]) -> bool:
    if resp.get("error"):
        return True
    if resp.get("status") == "CONNECTION_FAILED":
        return True
    http_status = resp.get("_http_status")
    if isinstance(http_status, int) and http_status >= 400:
        return True
    if resp.get("success") is False:
        return True
    return False


def call_payments_health() -> Dict[str, Any]:
    url = f"{_api_base()}/payments/v1/health"
    headers = sovereign_headers(payload_json="", include_auth=False)
    try:
        response = requests.get(url, headers=headers, timeout=60)
        return _parse_response(response)
    except RequestException as exc:
        return {"error": str(exc), "status": "CONNECTION_FAILED"}


def retrieve_all_documents() -> Dict[str, Any]:
    c = CANONICAL
    common = common_doc_payload()
    uetr = c["uetr"]
    instr = c["instructionId"]
    return {
        "health": call_bank_doc_api("health", method="GET"),
        "bankconnector_health": call_bankconnector("/health"),
        "payments_v1_health": call_payments_health(),
        "proof_of_payment": call_bank_doc_api("pop", common),
        "deposit_slip": call_bank_doc_api(
            "deposit-slip",
            {
                **common,
                "accountNumber": c["beneficiaryAccount"],
            },
        ),
        "wire_confirmation": call_bank_doc_api("wire-confirmation", common),
        "mt103_confirmation": call_bank_doc_api(
            "mt103-confirmation",
            {
                **common,
                "transactionReference": c["trn"],
                "orderingCustomer": f"{c['sourceEntity']} / {c['sourceAccount']}",
                "orderingInstitution": c["sourceBic"],
                "beneficiaryInstitution": c["beneficiaryBic"],
                "beneficiaryName": c["beneficiaryName"],
                "beneficiaryAccount": c["beneficiaryAccount"],
                "beneficiaryCountry": "ZA",
            },
        ),
        "payments_v1_pop": call_payments_doc_api(f"{uetr}/proof-of-payment", common),
        "payments_v1_deposit_slip": call_payments_doc_api(f"{uetr}/deposit-slip", common),
        "payments_v1_wire_confirmation": call_payments_doc_api(f"{uetr}/wire-confirmation", common),
        "connector_mt103": call_bankconnector(f"/swift/v1/messages/{instr}/mt103-confirmation"),
        "connector_pop": call_bankconnector(f"/payments/v1/{instr}/proof-of-payment"),
        "connector_deposit": call_bankconnector(f"/payments/v1/{instr}/deposit-slip"),
        "connector_wire": call_bankconnector(f"/payments/v1/{instr}/wire-confirmation"),
        "connector_swift_screen": call_bankconnector(f"/swift/v1/messages/{instr}/swift-screen"),
        "connector_mt910": call_bankconnector(f"/swift/v1/messages/{instr}/mt910"),
        "connector_statement": call_bankconnector(f"/accounts/v1/{instr}/statement-extract"),
    }
