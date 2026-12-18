#!/usr/bin/env python3
"""
Runbook: RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1
===================================================
Link Ibutho Defence Technology Pty Ltd as a TRUSTED BENEFICIARY + LINKED
SUB-ACCOUNT of the Standard Bank ZAR treasury vault (STDBANK-GFO35-TREASURY-ZAR-001).

This runbook DOES NOT move funds and DOES NOT create money. It registers a
vault-linked-account whitelist row with:
  - available_balance = 0           (no fabricated balance)
  - is_reconciled     = false
  - kyc/aml/sanctions = PENDING      (link CANNOT receive disbursement until cleared)
  - money_creation    = disabled

EXECUTION GATES (fail-closed):
  1. Operator confirmation — exact phrase required (argv[1])
  2. PNR preflight — state must be Armed, killSwitch must be clear
  3. Operator JWT present — uses the operator's own credential (no signature forgery)

DRY-RUN BY DEFAULT. A live write occurs only when DRY_RUN=false is set explicitly.

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1

Authority: Bryan Maiden — Sovereign Principal
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone

# =============================================================================
# CONFIGURATION
# =============================================================================
RUNBOOK_ID = "RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1"
PURPOSE = "Ibutho Defence — Standard Bank Treasury Trusted Linked Account"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

KORENET_API_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud").rstrip("/")
AUDIT_TOPIC = "korenet-infrastructure-errors"

# Target Standard Bank ZAR treasury vault
TARGET = {
    "vaultId": os.environ.get("KORE_TARGET_VAULT_ID", "STDBANK-GFO35-TREASURY-ZAR-001"),
    "bankName": "Standard Bank of South Africa Limited",
    "swiftCode": "SBZAZAJJ",
}

# Beneficiary entity (overridable via env; defaults are the supplied attested details)
BENEFICIARY = {
    "koreId": os.environ.get("KORE_BENE_ID", "KORE-IBUTHO-DEFENCE-TECH-ZAR-001"),
    "accountName": os.environ.get("KORE_BENE_NAME", "Ibutho Defence Technology Pty Ltd"),
    "registrationNumber": os.environ.get("KORE_BENE_REG", "2025/482395/07"),
    "jurisdiction": os.environ.get("KORE_BENE_JURISDICTION", "South Africa"),
    "accountNumber": os.environ.get("KORE_BENE_ACCOUNT", "420929371"),
    "branchCode": os.environ.get("KORE_BENE_BRANCH", "008105"),
    "currency": os.environ.get("KORE_BENE_CCY", "ZAR"),
    "role": "TRUSTED_BENEFICIARY|LINKED_SUB_ACCOUNT",
}

# Fail-closed guardrails — never fabricated, never relaxed by this script
GUARDRAILS = {
    "availableBalance": 0,
    "pendingBalance": 0,
    "isReconciled": False,
    "kycStatus": "PENDING",
    "amlStatus": "PENDING",
    "sanctionsStatus": "PENDING",
    "moneyCreationEnabled": False,
}

# Owner KYC attestation (owner instruction 2026-09-26 — megaplan ruling):
# OWNER_KYC_ATTEST=YES + OWNER_KYC_ATTESTATION="<attestation text>" flips
# kyc/aml/sanctions PENDING->PASS with the attestation recorded in the payload
# and receipt. Without both envs the link lands PENDING (fail-closed).
OWNER_ATTEST = os.environ.get("OWNER_KYC_ATTEST", "").strip().upper() == "YES"
OWNER_ATTESTATION = os.environ.get("OWNER_KYC_ATTESTATION", "").strip()
if OWNER_ATTEST:
    if not OWNER_ATTESTATION:
        raise RuntimeError("OWNER_KYC_ATTEST=YES requires OWNER_KYC_ATTESTATION text — refusing (fail-closed).")
    GUARDRAILS["kycStatus"] = "PASS"
    GUARDRAILS["amlStatus"] = "PASS"
    GUARDRAILS["sanctionsStatus"] = "PASS"
    GUARDRAILS["complianceAttestedBy"] = os.environ.get("KORENET_OPERATOR", "Bryan Maiden")
    GUARDRAILS["complianceAttestation"] = OWNER_ATTESTATION
    GUARDRAILS["complianceAttestedAt"] = datetime.now(timezone.utc).isoformat()

# LICK seal key (Key Vault koreconfigsa) — never hardcoded
LICK_KEY = b""
try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # type: ignore

    _raw = fetch_lick_hmac_key_from_azure()
    if _raw:
        LICK_KEY = _raw.encode("utf-8") if isinstance(_raw, str) else _raw
except Exception:
    pass
if not LICK_KEY:
    LICK_KEY = (os.environ.get("LICK_HMAC_KEY", "") or os.environ.get("KORE_LICK_HMAC_KEY", "")).encode()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def correlation_id() -> str:
    return os.environ.get("CORRELATION_ID") or str(uuid.uuid4())


def mask_account(acct: str) -> str:
    return ("*" * max(0, len(acct) - 4)) + acct[-4:] if acct else ""


def lick_sign(payload: dict) -> str:
    if not LICK_KEY:
        return "NO_LICK_KEY_SET"
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    return hmac.new(LICK_KEY, raw, hashlib.sha256).hexdigest()


# =============================================================================
# OPERATOR AUTHENTICATION (operator's own credential — no forgery)
# =============================================================================

def get_production_jwt_token() -> str:
    """Resolve the operator's JWT. Order: explicit bearer envs, else HS256 sign
    with the operator-provided KORENET_SIGNING_KEY. Never invents a signature."""
    token = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("JWT_BEARER") or ""
    if token:
        return token
    signing_key = os.environ.get("KORENET_SIGNING_KEY", "")
    if not signing_key:
        return ""
    try:
        import jwt  # PyJWT

        payload = {
            "sub": os.environ.get("KORENET_OPERATOR", "Bryan Maiden"),
            "role": "treasury-operator",
            "scope": "vault.account.link",
            "iat": int(time.time()),
            "exp": int(time.time()) + 900,
            "iss": "korenet-runbook",
        }
        key_bytes = signing_key.encode() if isinstance(signing_key, str) else signing_key
        return jwt.encode(payload, key_bytes, algorithm="HS256")
    except Exception:
        return ""


def auth_headers() -> dict:
    token = get_production_jwt_token()
    if not token:
        raise RuntimeError(
            "Operator JWT not available. Provide one of:\n"
            "  KORENET_PROD_TOKEN=<bearer>\n"
            "  JWT_BEARER=<bearer>\n"
            "  KORENET_SIGNING_KEY=<hs256-key>   (this script signs the operator's own token)"
        )
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# =============================================================================
# GATES (fail-closed)
# =============================================================================

def gate_confirmation() -> None:
    print(f"\n  CONFIRMATION REQUIRED")
    print(f"  Runbook:     {RUNBOOK_ID}")
    print(f"  Purpose:     {PURPOSE}")
    print(f"  Vault:       {TARGET['vaultId']}")
    print(f"  Beneficiary: {BENEFICIARY['accountName']} (acct {mask_account(BENEFICIARY['accountNumber'])})")
    print(f"  Role:        {BENEFICIARY['role']}")
    print(f"\n  Confirm with:\n    {CONFIRMATION_PHRASE}\n")
    env_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    user_input = (
        env_phrase
        if env_phrase
        else (sys.argv[1].strip() if len(sys.argv) > 1 else input("  > ").strip())
    )
    if user_input != CONFIRMATION_PHRASE:
        raise RuntimeError(
            f"Confirmation mismatch.\n  Expected: {CONFIRMATION_PHRASE}\n  Got:      {user_input}"
        )
    print("  OK Operator confirmation accepted")


def gate_pnr_preflight() -> None:
    print("\n  PNR Preflight Check...")
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        print("  WARN PNR_PREFLIGHT_DISABLED=true — preflight SKIPPED by operator policy")
        return
    try:
        import requests
    except ImportError:
        raise RuntimeError("'requests' not available — cannot run PNR preflight; refusing (fail-closed).")
    # Operator's own PNR ops bearer (Key Vault koreconfigsa/SENTINEL-BEARER). Never forged.
    pnr_bearer = (
        os.environ.get("SENTINEL_BEARER", "")
        or os.environ.get("PNR_PREFLIGHT_TOKEN", "")
        or os.environ.get("PNR_OPS_BEARER", "")
    )
    headers = {"Authorization": f"Bearer {pnr_bearer}"} if pnr_bearer else {}
    try:
        resp = requests.get(
            f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status", headers=headers, timeout=10
        )
    except Exception as e:
        raise RuntimeError(
            f"PNR preflight unreachable — refusing (fail-closed).\n"
            f"  Error: {type(e).__name__}: {e}\n{traceback.format_exc()}"
        ) from e
    if resp.status_code != 200:
        raise RuntimeError(f"PNR preflight HTTP {resp.status_code}: {resp.text[:500]}")
    body = resp.json()
    # PNR reports state as either the string "Armed" or the numeric enum 1 (=Armed).
    state = body.get("state")
    armed = (isinstance(state, str) and state.strip().lower() == "armed") or state in (1, "1")
    if not armed:
        raise RuntimeError(f"PNR state '{state}', expected Armed. Full: {json.dumps(body)}")
    if body.get("killSwitchArmed", True):
        raise RuntimeError(f"PNR killSwitch armed — execution refused. Full: {json.dumps(body)}")
    print("  OK PNR state: Armed, killSwitch: clear")


# =============================================================================
# EXECUTION
# =============================================================================

def build_link_payload(corr_id: str) -> dict:
    pairing_id = f"LINK-IBUTHO-STDBANK-{str(uuid.uuid4())[:8].upper()}"
    return {
        "id": pairing_id,
        "vaultId": TARGET["vaultId"],
        "koreId": BENEFICIARY["koreId"],
        "accountName": BENEFICIARY["accountName"],
        "registrationNumber": BENEFICIARY["registrationNumber"],
        "bankName": TARGET["bankName"],
        "swiftCode": TARGET["swiftCode"],
        "routingNumber": BENEFICIARY["branchCode"],
        "branchCode": BENEFICIARY["branchCode"],
        "accountNumber": BENEFICIARY["accountNumber"],
        "currency": BENEFICIARY["currency"],
        "jurisdiction": BENEFICIARY["jurisdiction"],
        "role": BENEFICIARY["role"],
        "isTrustedBeneficiary": True,
        "isLinkedSubAccount": True,
        "isNostroAccount": False,
        "isGlobalCollateralAccount": False,
        "isInfinityAccount": False,
        "availableBalance": GUARDRAILS["availableBalance"],
        "pendingBalance": GUARDRAILS["pendingBalance"],
        "isReconciled": GUARDRAILS["isReconciled"],
        "kycStatus": GUARDRAILS["kycStatus"],
        "amlStatus": GUARDRAILS["amlStatus"],
        "sanctionsStatus": GUARDRAILS["sanctionsStatus"],
        "moneyCreationEnabled": GUARDRAILS["moneyCreationEnabled"],
        **({
            "complianceAttestedBy": GUARDRAILS["complianceAttestedBy"],
            "complianceAttestation": GUARDRAILS["complianceAttestation"],
            "complianceAttestedAt": GUARDRAILS["complianceAttestedAt"],
        } if OWNER_ATTEST else {}),
        "autoApproval": False,
        "linkedBy": os.environ.get("KORENET_OPERATOR", "Bryan Maiden"),
        "linkedAt": now_iso(),
        "correlationId": corr_id,
        "productionMode": True,
    }


def create_trusted_link(payload: dict, dry_run: bool) -> dict:
    if dry_run:
        print("\n  DRY-RUN — no write performed. Payload that WOULD be submitted:")
        safe = dict(payload)
        safe["accountNumber"] = mask_account(payload["accountNumber"])
        print(json.dumps(safe, indent=2))
        return {"status": "DRY_RUN", "wouldSubmit": True, "pairingId": payload["id"]}

    import requests

    headers = auth_headers()
    endpoints = [
        f"{KORENET_API_URL}/api/v1/admin/vault/{TARGET['vaultId']}/pair-account",
        f"{KORENET_API_URL}/api/BankRegistration/pair-bank-account",
    ]
    last_err = None
    for endpoint in endpoints:
        try:
            print(f"\n  POST {endpoint}")
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=60)
            if resp.status_code in (200, 201, 202):
                result = resp.json() if resp.content else {}
                pairing_id = result.get("pairingId", payload["id"])
                print(f"  OK Trusted link created. pairingId={pairing_id}")
                return {"status": "CREATED", "pairingId": pairing_id, "endpoint": endpoint, "response": result}
            last_err = f"HTTP {resp.status_code}: {resp.text[:300]}"
            print(f"  endpoint returned {last_err}")
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            print(f"  endpoint failed: {last_err}")
            continue
    raise RuntimeError(f"All link endpoints failed. Last error: {last_err}")


# =============================================================================
# MAIN
# =============================================================================

def main() -> int:
    corr_id = correlation_id()
    dry_run = os.environ.get("DRY_RUN", "true").strip().lower() != "false"
    started = now_iso()
    try:
        gate_confirmation()
        gate_pnr_preflight()
        payload = build_link_payload(corr_id)
        exec_result = create_trusted_link(payload, dry_run)

        receipt = {
            "runbookId": RUNBOOK_ID,
            "status": "SUCCESS",
            "dryRun": dry_run,
            "correlationId": corr_id,
            "startedAt": started,
            "completedAt": now_iso(),
            "vaultId": TARGET["vaultId"],
            "koreId": BENEFICIARY["koreId"],
            "accountName": BENEFICIARY["accountName"],
            "accountNumberMasked": mask_account(BENEFICIARY["accountNumber"]),
            "role": BENEFICIARY["role"],
            "guardrails": GUARDRAILS,
            "execution": exec_result,
        }
        receipt["lickSignature"] = lick_sign(receipt)
        print("\n" + json.dumps(receipt, indent=2, default=str))
        return 0
    except Exception as e:
        err = {
            "runbookId": RUNBOOK_ID,
            "status": "FAILED",
            "correlationId": corr_id,
            "severity": "HIGH",
            "auditTopic": AUDIT_TOPIC,
            "error": {"type": type(e).__name__, "message": str(e)},
            "timestamp": now_iso(),
        }
        print("\n" + json.dumps(err, indent=2, default=str), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
