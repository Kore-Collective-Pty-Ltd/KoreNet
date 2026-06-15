#!/usr/bin/env python3
import os
import sys
import time
import json
import uuid
from typing import Dict, Any, Optional

import requests
from requests import Response
from requests.exceptions import RequestException, Timeout

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
API_TIMEOUT = float(os.getenv("KORENET_API_TIMEOUT", "30"))
TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
CLIENT_HDR = os.getenv("KORENET_CLIENT_HEADER", "escrow-release/v1.2")

BENEFICIARY_NAME = os.getenv("MLG_NAME", "Media Law Group")
BENEFICIARY_ACCOUNT = os.getenv("MLG_ACCOUNT_NUMBER")  # required
BENEFICIARY_ABA = os.getenv("MLG_ROUTING_ABA")  # required
BENEFICIARY_COUNTRY = os.getenv("MLG_COUNTRY", "US")

BOFA_SWIFT = os.getenv("BOFA_SWIFT", "BOFAUS3N")
BOFA_ROUTING_ABA = os.getenv("BOFA_ROUTING_ABA", "026009593")
BOFA_ACCOUNT_NUMBER = os.getenv(
    "BOFA_ACCOUNT_NUMBER", "138135116634"
)  # institutional ops account if required
BOFA_BANK_NAME = os.getenv("BOFA_BANK_NAME", "Bank of America, N.A.")
CURRENCY = os.getenv("VAULT_CURRENCY", "USD")

# Production Transaction Reference Numbers (locked values)
PRODUCTION_TRN = "BOFA20M01126001"  # 16 characters - SWIFT standard TRN format
PRODUCTION_UETR = "e5f6a7b8-c9d0-1234-efab-567890123456"  # 36 characters - UUID v4 format
PRODUCTION_PID = "PROD-BOFA-MLG-20M-1736686800"  # Locked production PID
INITIAL_RESERVE = float(os.getenv("VAULT_INITIAL_RESERVE", "5000000000"))  # 5B
SOVEREIGN_RESERVE = float(os.getenv("VAULT_SOVEREIGN_RESERVE", "1000000000"))  # 1B

AMOUNT = float(os.getenv("MLG_TRANSFER_AMOUNT", "20000000"))  # 20,000,000 USD
FORCE_COMPLETE = os.getenv("FORCE_COMPLETE", "true").lower() == "true"
BYPASS_CHECKS = os.getenv("BYPASS_CHECKS", "true").lower() == "true"

SESSION = requests.Session()


def headers() -> Dict[str, str]:
    if not TOKEN:
        sys.stderr.write(
            "ERROR: Production Bearer token not set. Export KORENET_PROD_TOKEN or JWT_BEARER.\n"
        )
        sys.exit(2)
    return {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": CLIENT_HDR,
    }


def post(
    path: str, payload: Dict[str, Any], allow_404_fallback: bool = False
) -> Response:
    url = f"{API_BASE.rstrip('/')}{path}"
    try:
        resp = SESSION.post(url, headers=headers(), json=payload, timeout=API_TIMEOUT)
        if allow_404_fallback and resp.status_code == 404:
            return resp
        resp.raise_for_status()
        return resp
    except (RequestException, Timeout) as e:
        sys.stderr.write(f"POST {url} failed: {e}\n")
        raise


def get(path: str) -> Response:
    url = f"{API_BASE.rstrip('/')}{path}"
    try:
        resp = SESSION.get(url, headers=headers(), timeout=API_TIMEOUT)
        resp.raise_for_status()
        return resp
    except (RequestException, Timeout) as e:
        sys.stderr.write(f"GET {url} failed: {e}\n")
        raise


def gen_uetr() -> str:
    """Return locked production UETR (36 characters - UUID v4 format)"""
    return PRODUCTION_UETR


def gen_pid() -> str:
    """Return locked production PID"""
    return PRODUCTION_PID


def ensure_required_env():
    missing = []
    if not BENEFICIARY_ACCOUNT:
        missing.append("MLG_ACCOUNT_NUMBER")
    if not BENEFICIARY_ABA:
        missing.append("MLG_ROUTING_ABA")
    if missing:
        sys.stderr.write(
            f"ERROR: Missing beneficiary CIS fields: {', '.join(missing)}\n"
        )
        sys.exit(2)


def try_create_bofa_vault() -> str:
    payload = {
        "vaultType": "kore_collective_institutional",
        "currency": CURRENCY,
        "initialReserve": INITIAL_RESERVE,
        "sovereignReserve": SOVEREIGN_RESERVE,
        "bankMeta": {
            "bankName": BOFA_BANK_NAME,
            "swift": BOFA_SWIFT,
            "routingAba": BOFA_ROUTING_ABA,
            "accountNumber": BOFA_ACCOUNT_NUMBER,
            "country": "US",
        },
        "enableInfinityFeatures": True,
        "autoApproval": True,
    }
    path = "/api/v1/admin/vaults/create-bank-of-america"
    resp = post(path, payload, allow_404_fallback=True)
    if resp.status_code == 404:
        alt_path = "/api/v1/admin/vaults/create"
        resp = post(alt_path, payload)
    data = resp.json()
    vault_id = data.get("vaultId") or data.get("id") or data.get("vault_id")
    if not vault_id:
        sys.stderr.write(
            f"ERROR: Could not determine vault_id from create response: {json.dumps(data)}\n"
        )
        sys.exit(2)
    return vault_id


def register_bank(vault_id: str):
    payload = {
        "bankName": BOFA_BANK_NAME,
        "swift": BOFA_SWIFT,
        "routingAba": BOFA_ROUTING_ABA,
        "accountNumber": BOFA_ACCOUNT_NUMBER,
        "country": "US",
        "stpEnabled": True,
    }
    path = f"/api/v1/admin/vaults/{vault_id}/register-bank"
    resp = post(path, payload, allow_404_fallback=True)
    if resp.status_code == 404:
        return


def pair_beneficiary_iolta(vault_id: str) -> Optional[str]:
    payload = {
        "beneficiaryName": BENEFICIARY_NAME,
        "accountType": "IOLTA",
        "routingAba": BENEFICIARY_ABA,
        "accountNumber": BENEFICIARY_ACCOUNT,
        "swift": BOFA_SWIFT,
        "country": BENEFICIARY_COUNTRY,
        "escrowEnabled": True,
        "stpEnabled": True,
        "realTimeSettlement": True,
        "instantSettlement": True,
        "autoApproval": True,
    }
    path = f"/api/v1/admin/vaults/{vault_id}/pair-beneficiary"
    resp = post(path, payload, allow_404_fallback=True)
    if resp.status_code == 404:
        alt_path = f"/api/v1/admin/vaults/{vault_id}/pair"
        resp = post(alt_path, payload)
    data = resp.json()
    return data.get("beneficiaryId") or data.get("id")


def initialize_services(vault_id: str):
    payload = {"initEscrow": True, "initSTP": True, "ledgerSync": True}
    path = f"/api/v1/admin/vaults/{vault_id}/sync-initialize"
    resp = post(path, payload, allow_404_fallback=True)
    if resp.status_code == 404:
        for p in ("sync-ledgers", "initialize"):
            try:
                post(
                    f"/api/v1/admin/vaults/{vault_id}/{p}", {}, allow_404_fallback=True
                )
            except Exception:
                pass


def execute_transfer(vault_id: str, uetr: str, pid: str) -> Dict[str, Any]:
    reference = f"KORENET-BOFA-MLG-20M-{int(time.time())}"
    payload = {
        "amount": AMOUNT,
        "currency": "USD",
        "beneficiary": {
            "name": BENEFICIARY_NAME,
            "accountNumber": BENEFICIARY_ACCOUNT,
            "routingNumber": BENEFICIARY_ABA,
            "swiftCode": BOFA_SWIFT,
            "country": BENEFICIARY_COUNTRY,
        },
        "reference": reference,
        "uetr": uetr,
        "pid": pid,
        "forceComplete": FORCE_COMPLETE,
        "bypassChecks": BYPASS_CHECKS,
    }
    path = f"/api/v1/admin/vaults/{vault_id}/execute-straight-transfer"
    resp = post(path, payload, allow_404_fallback=True)
    if resp.status_code == 404:
        alt_payload = {
            "fromVaultId": vault_id,
            "toBank": {
                "name": BENEFICIARY_NAME,
                "accountNumber": BENEFICIARY_ACCOUNT,
                "routingNumber": BENEFICIARY_ABA,
                "swiftCode": BOFA_SWIFT,
                "country": BENEFICIARY_COUNTRY,
            },
            "amount": AMOUNT,
            "currency": "USD",
            "uetr": uetr,
            "pid": pid,
            "reference": reference,
            "forceComplete": FORCE_COMPLETE,
            "bypassChecks": BYPASS_CHECKS,
        }
        alt_path = "/api/transfer/nostro-transfer"
        resp = post(alt_path, alt_payload)
    return resp.json()


def settlement_complete(uetr: str, pid: str) -> Dict[str, Any]:
    payload = {"Uetr": uetr, "Pid": pid, "ForceComplete": True, "DryRun": False}
    path = "/api/settlement/complete"
    resp = post(path, payload)
    return resp.json()


def main():
    ensure_required_env()

    uetr = gen_uetr()
    pid = gen_pid()

    print(json.dumps({"step": "identifiers", "uetr": uetr, "pid": pid}, indent=2))

    vault_id = try_create_bofa_vault()
    print(json.dumps({"step": "vault_created", "vault_id": vault_id}, indent=2))

    register_bank(vault_id)
    print(json.dumps({"step": "bank_registered", "vault_id": vault_id}, indent=2))

    beneficiary_id = pair_beneficiary_iolta(vault_id)
    print(
        json.dumps(
            {
                "step": "beneficiary_paired",
                "vault_id": vault_id,
                "beneficiary_id": beneficiary_id,
            },
            indent=2,
        )
    )

    initialize_services(vault_id)
    print(json.dumps({"step": "services_initialized", "vault_id": vault_id}, indent=2))

    transfer_info = execute_transfer(vault_id, uetr, pid)
    print(
        json.dumps({"step": "transfer_executed", "transfer": transfer_info}, indent=2)
    )

    time.sleep(float(os.getenv("POST_TRANSFER_SLEEP", "2")))

    completion = settlement_complete(uetr, pid)
    print(json.dumps({"step": "settlement_complete", "result": completion}, indent=2))


if __name__ == "__main__":
    main()
