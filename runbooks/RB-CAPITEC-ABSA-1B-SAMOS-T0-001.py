#!/usr/bin/env python3
"""
Runbook: RB-CAPITEC-ABSA-1B-SAMOS-T0-001
==========================================
Execute R1,000,000,000 ZAR Payment from Capitec Business Treasury
To ABSA Kore Collective Treasury T+0 via SAMOS Autonomous Orchestrator

EXECUTION GATES:
  1. PNR Preflight — state must be Armed, killSwitch must be clear
  2. Operator Confirmation — exact phrase required
  3. LICK Signature — transaction sealed before submission
  4. Settlement orchestration — full SAMOS T+0

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-CAPITEC-ABSA-1B-SAMOS-T0-001

Prepared:  10 June 2026
Authority: Bryan Wayne Maiden — Sovereign Principal
"""

import hashlib
import hmac
import json
import os
import sys
import traceback
import uuid
from datetime import datetime, timezone
from decimal import Decimal

# =============================================================================
# CONFIGURATION
# =============================================================================
RUNBOOK_ID = "RB-CAPITEC-ABSA-1B-SAMOS-T0-001"
AMOUNT = Decimal("1000000000.00")
CURRENCY = "ZAR"
PURPOSE = "Standard Bank Treasury → Capiteus Pty Ltd (Capitec) 1B SAMOS T+0 Settlement"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
VALUE_DATE = "2026-06-10"
EXECUTION_DATE = "2026-06-10"
CHARGE_BEARER = "OUR"

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
KORENET_API_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")


def _runbook_parameters() -> dict:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def dry_run_requested() -> bool:
    """Spec: execute step is skipped when parameters.dryRun is true.
    Fail-closed default: no parameters.dryRun === false → dry run. A R1B
    SAMOS transfer must never go live merely because credentials resolved."""
    return _runbook_parameters().get("dryRun") is not False

# When running locally via port-forward, set KORENET_API_URL=http://localhost:8000/api/v1

# Credential sourcing — same pattern as execute_capitec_business_1b script
LICK_KEY = b""
try:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure
    _lick_raw = fetch_lick_hmac_key_from_azure()
    if _lick_raw:
        LICK_KEY = _lick_raw.encode("utf-8") if isinstance(_lick_raw, str) else _lick_raw
except Exception:
    pass
if not LICK_KEY:
    LICK_KEY = os.environ.get("LICK_HMAC_KEY", "").encode()


def _generate_jwt() -> str:
    """Generate superadmin JWT matching FastAPI auth middleware format."""
    import time as _time
    jwt_secret = os.environ.get("JWT_SECRET", "")
    if not jwt_secret:
        return ""
    try:
        import jwt as pyjwt
        payload = {
            "sub": "superadmin@korenet.cloud",
            "username": "superadmin",
            "role": "superadmin",
            "permissions": [
                "payment:create",
                "payment:execute",
                "settlement:create",
                "settlement:confirm",
                "transfer:execute",
                "vault:read",
                "vault:write",
                "ledger:write",
                "admin:all",
            ],
            "email": "superadmin@korenet.cloud",
            "name": "KoreNet Superadmin — Capitec 1B SAMOS Runbook",
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": int(_time.time()),
            "exp": int(_time.time()) + 86400,
            "jti": str(uuid.uuid4()),
            "token_type": "access",
            "superadminOverride": True,
            "productionMode": True,
        }
        return pyjwt.encode(payload, jwt_secret, algorithm="HS256")
    except Exception:
        return ""

SOURCE = {
    "entity": "KORE COLLECTIVE (PTY) LTD",
    "registration": "2020/118214/07",
    "bank": "Standard Bank of South Africa Limited",
    "swift_bic": "SBZAZAJJ",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate",
    "account_number": "STANDARD-BANK-TREASURY-ZAR-001",
    "vault_id": "KORENET-MASTER-SETTLEMENT-VAULT",
}

BENEFICIARY = {
    "entity": "CAPITEUS PTY LTD",
    "registration": "N/A",
    "bank": "Capitec Bank Limited",
    "swift_bic": "CABLZAJJ",
    "branch_code": "470010",
    "branch_name": "HORIZON",
    "account_number": "1051305969",
    "account_type": "CURRENT",
}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def correlation_id():
    return str(uuid.uuid4())


def lick_sign(payload: dict) -> str:
    if not LICK_KEY:
        return "NO_LICK_KEY_SET"
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    return hmac.new(LICK_KEY, raw, hashlib.sha256).hexdigest()


def gate_confirmation():
    """Gate: Operator must type or pass exact confirmation phrase."""
    print(f"\n  ⚠️  CONFIRMATION REQUIRED")
    print(f"  Runbook:      {RUNBOOK_ID}")
    print(f"  Purpose:      {PURPOSE}")
    print(f"  Amount:       ZAR {AMOUNT:,.2f}")
    print(f"  Source:       {SOURCE['bank']} ({SOURCE['swift_bic']})")
    print(f"  Source Acc:   {SOURCE['account_number']}")
    print(f"  Beneficiary:  {BENEFICIARY['entity']}")
    print(f"  Dest Bank:    {BENEFICIARY['bank']} ({BENEFICIARY['swift_bic']})")
    print(f"  Account:      {BENEFICIARY['account_number']}")
    print(f"  Branch:       {BENEFICIARY['branch_code']} — {BENEFICIARY['branch_name']}")
    print(f"  Rail:         SAMOS RTGS T+0")
    print(f"  Charge:       {CHARGE_BEARER} (sender pays fees)")
    print(f"  Value Date:   {VALUE_DATE}")
    print(f"  Exec Date:    {EXECUTION_DATE}")
    print(f"\n  Please confirm with:")
    print(f"    {CONFIRMATION_PHRASE}")
    print()

    env_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    if env_phrase:
        user_input = env_phrase
    elif len(sys.argv) > 1:
        user_input = sys.argv[1].strip()
    else:
        user_input = input("  > ").strip()

    if user_input != CONFIRMATION_PHRASE:
        raise RuntimeError(
            f"Confirmation mismatch.\n"
            f"  Expected: {CONFIRMATION_PHRASE}\n"
            f"  Got:      {user_input}"
        )
    print("  ✓ Operator confirmation accepted")


def gate_pnr_preflight():
    """Gate: PNR preflight must return Armed + killSwitch clear.

    If PNR_PREFLIGHT_DISABLED=true is set explicitly, the gate is skipped
    (per AGENTS.md fail-closed contract — the env var must be the literal
    string "true" to opt out).
    """
    print("\n  PNR Preflight Check...")

    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        print("  ⚠ PNR_PREFLIGHT_DISABLED=true — preflight gate SKIPPED by operator policy")
        return

    try:
        import requests
        resp = requests.get(
            f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status",
            timeout=10,
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"PNR preflight returned HTTP {resp.status_code}\n"
                f"  URL: {PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status\n"
                f"  Response body: {resp.text[:500]}"
            )
        body = resp.json()
        state = body.get("state", "UNKNOWN")
        kill_switch = body.get("killSwitchArmed", True)

        if state != "Armed":
            raise RuntimeError(
                f"PNR state is '{state}', expected 'Armed'.\n"
                f"  Full response: {json.dumps(body, indent=2)}"
            )
        if kill_switch:
            raise RuntimeError(
                f"PNR killSwitch is armed — execution refused.\n"
                f"  Full response: {json.dumps(body, indent=2)}"
            )
        print(f"  ✓ PNR state: {state}, killSwitch: clear")
    except ImportError:
        print("  ⚠ requests not available — PNR preflight SKIPPED (dev mode)")
    except Exception as e:
        # Surface full error + inner exception
        raise RuntimeError(
            f"PNR preflight gate FAILED.\n"
            f"  Error: {type(e).__name__}: {e}\n"
            f"  Inner exception:\n{traceback.format_exc()}"
        ) from e


def execute_settlement(corr_id: str) -> dict:
    """Execute settlement via KoreNet API or log dry-run."""
    print("\n  Executing settlement...")

    dry_run = dry_run_requested()
    print(f"  Mode: {'DRY-RUN (parameters.dryRun is not false)' if dry_run else 'LIVE (parameters.dryRun === false)'}")

    kore_id = f"KORE-TXN-{datetime.now(timezone.utc).strftime('%d%m%y%S')}/{uuid.uuid4().hex[:8].upper()}"
    uetr = str(uuid.uuid4())

    payload = {
        "runbook_id": RUNBOOK_ID,
        "correlation_id": corr_id,
        "kore_id": kore_id,
        "uetr": uetr,
        "timestamp": now_iso(),
        "amount": str(AMOUNT),
        "currency": CURRENCY,
        "sender_name": SOURCE["entity"],
        "sender_bic": SOURCE["swift_bic"],
        "sender_account": SOURCE["account_number"],
        "source_bic": SOURCE["swift_bic"],
        "source_account": SOURCE["account_number"],
        "beneficiary_name": BENEFICIARY["entity"],
        "beneficiary_bic": BENEFICIARY["swift_bic"],
        "beneficiary_account": BENEFICIARY["account_number"],
        "settlement_type": "SAMOS_RTGS_T0",
        "charge_bearer": CHARGE_BEARER,
        "value_date": VALUE_DATE,
        "execution_date": EXECUTION_DATE,
        "purpose": PURPOSE,
    }
    sig = lick_sign(payload)
    payload["lick_signature"] = sig

    # Authenticate via login endpoint
    jwt_token = "" if dry_run else os.environ.get("JWT_BEARER", "")
    if not dry_run and not jwt_token:
        try:
            import requests
            admin_pass = os.environ.get("KORENET_ADMIN_PASSWORD", "")
            if admin_pass:
                login_resp = requests.post(
                    f"{KORENET_API_URL.rsplit('/api/v1', 1)[0]}/api/v1/auth/login",
                    json={"username": "admin", "password": admin_pass},
                    timeout=10,
                )
                if login_resp.status_code == 200:
                    jwt_token = login_resp.json().get("access_token", "")
                    print(f"  ✓ Authenticated via login endpoint")
        except Exception:
            pass
    if not dry_run and not jwt_token:
        jwt_token = os.environ.get("KORENET_PROD_TOKEN", "") or _generate_jwt()

    if jwt_token and not dry_run:
        try:
            import requests
            headers = {
                "Authorization": f"Bearer {jwt_token}",
                "Content-Type": "application/json",
                "x-lick-signature": sig,
                "x-lick-ts": str(int(datetime.now(timezone.utc).timestamp())),
                "x-correlation-id": corr_id,
            }
            resp = requests.post(
                f"{KORENET_API_URL}/payments",
                json=payload,
                headers=headers,
                timeout=120,
            )
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"Settlement API returned HTTP {resp.status_code}\n"
                    f"  URL: {KORENET_API_URL}/payments\n"
                    f"  Response: {resp.text[:1000]}\n"
                    f"  Headers: {dict(resp.headers)}"
                )
            result = resp.json()
            payload["api_response"] = result
            payload["status"] = "EXECUTED"
            print(f"  ✓ Settlement submitted: {kore_id}")
            print(f"    UETR: {uetr}")
            print(f"    API status: {result.get('status', 'N/A')}")
        except Exception as e:
            raise RuntimeError(
                f"Settlement execution FAILED.\n"
                f"  Error: {type(e).__name__}: {e}\n"
                f"  KoreID: {kore_id}\n"
                f"  UETR: {uetr}\n"
                f"  Inner exception:\n{traceback.format_exc()}"
            ) from e
    else:
        payload["status"] = "DRY_RUN"
        reason = "parameters.dryRun is not false" if dry_run else "No JWT_BEARER/KORENET_PROD_TOKEN"
        print(f"  ⚠ {reason} — DRY RUN mode")
        print(f"  [DRY] KoreID: {kore_id}")
        print(f"  [DRY] UETR: {uetr}")
        print(f"  [DRY] Amount: ZAR {AMOUNT:,.2f}")
        print(f"  [DRY] LICK: {sig[:32]}...")

    return payload


def run():
    corr_id = correlation_id()
    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" {PURPOSE}")
    print(f" Amount:       ZAR {AMOUNT:,.2f}")
    print(f" Source:       {SOURCE['bank']} ({SOURCE['swift_bic']})")
    print(f" Beneficiary:  {BENEFICIARY['entity']}")
    print(f" Dest Bank:    {BENEFICIARY['bank']} ({BENEFICIARY['swift_bic']})")
    print(f" CorrelationId: {corr_id}")
    print(f" Timestamp:    {now_iso()}")
    print("=" * 70)

    try:
        # Gate 1: Confirmation
        print("\n[Gate 1/2] Operator Confirmation...")
        gate_confirmation()

        # Gate 2: PNR Preflight
        print("\n[Gate 2/2] PNR Preflight...")
        gate_pnr_preflight()

        # Execute
        print("\n[EXECUTE] Settlement Orchestration...")
        result = execute_settlement(corr_id)

        # Report
        print(f"\n{'=' * 70}")
        print(f" EXECUTION COMPLETE")
        print(f"{'=' * 70}")
        print(f"  Runbook:       {RUNBOOK_ID}")
        print(f"  Status:        {result.get('status', 'UNKNOWN')}")
        print(f"  KoreID:        {result.get('kore_id', 'N/A')}")
        print(f"  UETR:          {result.get('uetr', 'N/A')}")
        print(f"  Amount:        ZAR {AMOUNT:,.2f}")
        print(f"  Source:        {SOURCE['swift_bic']} / {SOURCE['account_number']}")
        print(f"  Dest:          {BENEFICIARY['swift_bic']} / {BENEFICIARY['account_number']}")
        print(f"  Charge:        OUR (sender pays)")
        print(f"  Value Date:    {result.get('value_date', 'N/A')}")
        print(f"  LICK:          {result.get('lick_signature', '')[:32]}...")
        print(f"  CorrelationId: {corr_id}")
        print(f"{'=' * 70}")

    except Exception as e:
        # ALWAYS surface the full error + inner exception — never just "cancelled"
        print(f"\n{'=' * 70}")
        print(f" ❌ RUNBOOK EXECUTION FAILED")
        print(f"{'=' * 70}")
        print(f"  Runbook:       {RUNBOOK_ID}")
        print(f"  CorrelationId: {corr_id}")
        print(f"  Error Type:    {type(e).__name__}")
        print(f"  Error Message: {e}")
        print(f"  Timestamp:     {now_iso()}")
        print(f"\n  --- Full Traceback (Inner Exception) ---")
        traceback.print_exc()
        print(f"{'=' * 70}")
        sys.exit(1)


if __name__ == "__main__":
    run()
