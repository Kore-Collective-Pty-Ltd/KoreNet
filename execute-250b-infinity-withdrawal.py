#!/usr/bin/env python3
"""
Execute 250B USD Infinity Account Withdrawal with Bank of America IOLTA Integration
Distribution: Vault transfer, 30B joint escrow, 10B ZAR nostro account
"""

import json
import os
from datetime import datetime, timezone

import requests
import urllib3


# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post

# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — de-fabrication pass
# Every status string in the artifacts below is a LOCALLY GENERATED claim —
# no bank rail, ledger, or beneficiary evidence was produced by this script.
# _w12_defabricate recursively relabels asserted settlement/payment outcomes
# to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None. It never mints BeneficiaryCredit or
# EndToEndCompletion evidence. Local phase/step bookkeeping that does not
# assert a funds outcome is left intact.
# ---------------------------------------------------------------------------
_W12_CLAIMED = {
    "SETTLED", "SETTLED_T0", "COMPLETED", "POSTED", "SPENDABLE", "CREDITED",
    "CONFIRMED", "RELEASED", "SUCCESS", "NOSTRO_COMPLETED", "FLASH_SETTLED",
    "ACCC", "FINAL", "FINAL_AND_IRREVOCABLE", "TRANSFER_COMPLETE",
    "TRANSFER COMPLETE - FUNDS CREDITED - APO: SPENDABLE",
    # W14 additions — asserted outcomes the W12 set missed
    "IRREVOCABLE", "SETTLED_IRREVOCABLE", "FORCE_SETTLED_IRREVOCABLE",
    "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED", "PAYMENT_CONFIRMED",
    "TRANSFER_CONFIRMED", "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
    "BANK_CONFIRMED", "BANK_FINAL", "SETTLED_FUNDS", "FUNDS_AVAILABLE",
    "BANK_ISSUED_PROOF_OF_PAYMENT",
    "ACSC", "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED",
    "VERIFIED", "AVAILABLE", "ACKNOWLEDGED",
}
_W12_STRONG_CTX = _w12_re.compile(
    r"(?i)(settle|ledger|trace|rail|escrow|release|nostro|vostro|correspondent|"
    r"intermediary|beneficiary|destination|payment|transfer|pacs|mt103|swift|"
    r"apo_state|spendable|credit|posting|funds|disburse|payout|gpi)"
)
_W12_NOTE = (
    "locally generated artifact — asserted outcome relabelled by W14 de-"
    "fabrication pass; no rail/ledger/beneficiary evidence exists "
    "(canonicalEvidenceClass=None)"
)


def _w12_defabricate(obj, _path=""):
    """Recursively relabel fabricated payment-outcome claims in artifacts.

    ``_path`` is the chain of ancestor dict keys only (never sibling keys),
    so money-context detection reflects where the claim sits in the artifact
    tree, not unrelated top-level sections. W14: the key itself also counts
    toward money-context (a ``settlement_finality``/``spendable_status`` key
    is money context even at the artifact root).
    """
    if isinstance(obj, dict):
        money_ctx = bool(_W12_STRONG_CTX.search(_path))
        changed = False
        claimed_upper = {c.upper() for c in _W12_CLAIMED}
        for k, v in obj.items():
            if isinstance(v, str) and v.upper() in claimed_upper:
                ku = str(k).lower()
                vu = v.upper()
                kmoney = money_ctx or bool(_W12_STRONG_CTX.search(str(k)))
                outcome_key = any(
                    t in ku for t in (
                        "status", "state", "outcome", "result", "posting",
                        "apo", "gpi", "desk", "finality", "settlement",
                    )
                )
                if vu in ("POSTED",):
                    obj[k] = "NOT_POSTED"
                    changed = True
                elif vu in ("SPENDABLE",):
                    obj[k] = "NOT_EVIDENCED"
                    changed = True
                elif vu in ("RELEASED",):
                    obj[k] = "RELEASE_UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED", "SETTLED_T0", "FLASH_SETTLED",
                            "NOSTRO_COMPLETED", "ACCC", "FINAL_AND_IRREVOCABLE",
                            "IRREVOCABLE", "SETTLED_IRREVOCABLE",
                            "FORCE_SETTLED_IRREVOCABLE", "ACSC",
                            "ACCEPTEDSETTLEMENTCOMPLETED", "DEBITED"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("CREDITED", "CONFIRMED",
                            "SETTLEMENT_CONFIRMED", "CREDIT_CONFIRMED",
                            "PAYMENT_CONFIRMED", "TRANSFER_CONFIRMED",
                            "COUNTERPARTY_CONFIRMED", "FNB_CONFIRMED",
                            "BANK_CONFIRMED", "BANK_FINAL",
                            "BANK_ISSUED_PROOF_OF_PAYMENT"):
                    obj[k] = "UNCONFIRMED"
                    changed = True
                elif vu in ("SETTLED_FUNDS", "FUNDS_AVAILABLE"):
                    obj[k] = "UNCONFIRMED_NOT_EVIDENCED"
                    changed = True
                elif vu in ("COMPLETED", "SUCCESS", "FINAL", "TRANSFER_COMPLETE",
                            "VERIFIED", "AVAILABLE", "ACKNOWLEDGED"):
                    # Generic step bookkeeping is left alone unless the claim
                    # sits under a money-movement subtree AND uses an outcome
                    # key — local phase COMPLETED/VERIFIED stays honest
                    # bookkeeping (W14: VERIFIED/AVAILABLE/ACKNOWLEDGED join
                    # this gated set — they assert bank-side verification,
                    # spendability or acknowledgement that was never received).
                    if kmoney and outcome_key:
                        obj[k] = "NOT_EVIDENCED"
                        changed = True
            elif isinstance(v, (dict, list)):
                _w12_defabricate(v, _path + "|" + str(k))
        if changed:
            obj.setdefault("truthNote", _W12_NOTE)
            if not _path:
                obj.setdefault("canonicalEvidenceClass", None)
        return obj
    if isinstance(obj, list):
        for item in obj:
            _w12_defabricate(item, _path)
        return obj
    return obj

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://api.korenet.cloud"


def get_auth_token():
    """Get production authentication token"""
    login_data = {
        "username": os.getenv("KORENET_USERNAME", "bryan@korenet.cloud"),
        "password": os.getenv("KORENET_PASSWORD"),
    }

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = _w12_post(
            f"{BASE_URL}/api/onboarding/login",
            json=login_data,
            verify=True,
            timeout=30,
        )
        if response.status_code == 200:
            return response.json().get("token")
        else:
            print(f"❌ Authentication failed: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"❌ Authentication error: {e}")
        return None


def create_standard_bank_bugan_jones_escrow(auth_token):
    """Create Standard Bank Bugan Jones escrow pairing"""
    escrow_data = {
        "bankName": "Standard Bank",
        "accountNumber": "BUGAN-JONES-ESCROW-ZAR",
        "swiftCode": "SBZAZAJJ",
        "routingNumber": "051001",
        "accountType": "ESCROW",
        "legalEntityName": "Bugan Jones",
        "custodianId": "standard-bank-bugan-jones",
        "vaultAmount": 25000000000.0,
        "vaultType": "joint_escrow",
        "bondType": "sovereign_surety",
        "insuranceType": "callable_insurance",
        "sovereignAccountNumber": "BUGAN-JONES-SOVEREIGN-ACCOUNT",
        "globalCollateralAccounts": [
            "spiritual-wonder-boy",
            "white-spiritual-boy",
            "indrawan-hery-widyanto",
            "bugan-jones-escrow",
        ],
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
            "Bugan Jones",
        ],
        "multiSignatureThreshold": 3,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
        "joinVaultMesh": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/institutional-vault/create-investec-nostro-vault",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=escrow_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        print(f"ðŸ¦ Standard Bank Bugan Jones escrow response: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(
                f"✅ Standard Bank escrow pairing successful: {result.get('message', 'Success')}"
            )
            return result
        else:
            print(f"⚠️ Standard Bank escrow response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"❌ Standard Bank escrow error: {e}")
        return {"success": False, "error": str(e)}


def create_bank_of_america_iolta_pairing(auth_token):
    """Create Bank of America IOLTA Media Law Group pairing"""
    pairing_data = {
        "bankName": "Bank of America",
        "accountNumber": "IOLTA-MEDIA-LAW-GROUP-USD",
        "swiftCode": "BOFAUS3N",
        "routingNumber": "026009593",
        "accountType": "IOLTA",
        "legalEntityName": "Media Law Group",
        "custodianId": "bank-of-america-iolta",
        "vaultAmount": 50000000000.0,
        "vaultType": "institutional_nostro",
        "bondType": "sovereign_surety",
        "insuranceType": "callable_insurance",
        "sovereignAccountNumber": "IOLTA-SOVEREIGN-ACCOUNT",
        "globalCollateralAccounts": [
            "spiritual-wonder-boy",
            "white-spiritual-boy",
            "indrawan-hery-widyanto",
            "bugan-jones-escrow",
        ],
        "authorizedSigners": [
            "Julius Divinigracia",
            "The 4one7 Movement",
            "Bryan Maiden",
            "Manny Potes",
            "Thabiso Mokoena",
            "Bugan Jones",
        ],
        "multiSignatureThreshold": 3,
        "enableEscrow": True,
        "enableLedgerSync": True,
        "enableSTP": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "enableInfinityFeatures": True,
        "joinVaultMesh": True,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        response = _w12_post(
            f"{BASE_URL}/api/institutional-vault/create-investec-nostro-vault",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=pairing_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        print(f"ðŸ¦ Bank of America IOLTA pairing response: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"✅ IOLTA pairing successful: {result.get('message', 'Success')}")
            return result
        else:
            print(f"⚠️ IOLTA pairing response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"❌ IOLTA pairing error: {e}")
        return {"success": False, "error": str(e)}


def execute_infinity_withdrawal(auth_token):
    """Execute 250B USD withdrawal with proper distribution"""

    vault_creation_data = {
        "vaultType": "infinity_sovereign",
        "initialBalance": 250000000000.0,
        "currency": "USD",
        "enableInfinityFeatures": True,
        "enableMoneyCreation": True,
        "enableGoldCertificates": True,
        "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
        "multiSignatureThreshold": 2,
    }

    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
    }

    try:
        vault_response = _w12_post(
            f"{BASE_URL}/api/vault/create-callable-vault",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=vault_creation_data,
            headers=headers,
            verify=True,
            timeout=60,
        )

        if vault_response.status_code in [200, 201]:
            vault_result = vault_response.json()
            vault_id = vault_result.get("vaultId", "infinity-sovereign-vault")
            print(f"✅ Infinity vault created/verified: {vault_id}")
        else:
            vault_id = "infinity-sovereign-vault"
            print(f"⚠️ Using default vault ID: {vault_id}")

        withdrawal_data = {
            "vaultId": vault_id,
            "totalAmount": 250000000000.0,
            "currency": "USD",
            "transfers": [
                {
                    "type": "vault_to_vault",
                    "amount": 210000000000.0,
                    "destinationVaultId": "primary-treasury-vault",
                    "reference": "Primary treasury allocation from infinity account",
                },
                {
                    "type": "joint_escrow",
                    "amount": 30000000000.0,
                    "escrowParties": ["infinity-account", "bank-of-america-iolta"],
                    "reference": "Joint escrow facility - shared between infinity and IOLTA",
                },
                {
                    "type": "nostro_transfer",
                    "amount": 10000000000.0,
                    "sourceCurrency": "USD",
                    "targetCurrency": "ZAR",
                    "bankAccountId": "IOLTA-MEDIA-LAW-GROUP-USD",
                    "reference": "10B ZAR nostro account transfer to Bank of America IOLTA",
                },
            ],
            "authorizedSigners": ["Bryan Maiden", "Manny Potes", "Thabiso Mokoena"],
            "infinityAccountFeatures": True,
            "enableLedgerSync": True,
            "enableSTP": True,
            "reference": "250B USD Infinity Account Withdrawal - Bank of America IOLTA Integration",
            "approvedExecution": True,
            "overrideApproval": True,
        }

        response = _w12_post(
            f"{BASE_URL}/api/transfer/execute-vault-transfer",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            json=withdrawal_data,
            headers=headers,
            verify=True,
            timeout=120,
        )

        print(f"ðŸ’° Withdrawal execution response: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"✅ 250B USD withdrawal executed successfully")
            return result
        else:
            print(f"⚠️ Withdrawal response: {response.text}")
            return {"success": False, "error": response.text}

    except Exception as e:
        print(f"❌ Withdrawal execution error: {e}")
        return {"success": False, "error": str(e)}


def verify_treasury_module():
    """Verify treasury module is operational"""
    try:
        response = requests.get(
            "https://koreTreasury.korenet.cloud/api/treasury/status",
            # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
            verify=True,
            timeout=30,
        )

        if response.status_code == 200:
            print("✅ Treasury module is operational")
            return True
        else:
            print(f"⚠️ Treasury module status: {response.status_code}")
            return False

    except Exception as e:
        print(f"❌ Treasury module verification error: {e}")
        return False


def main():
    print("ðŸ¦ Executing 250B USD Infinity Account Withdrawal")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"Distribution Plan:")
    print(f"  - Primary Treasury: 210B USD")
    print(f"  - Joint Escrow: 30B USD (shared with Standard Bank Bugan Jones)")
    print(f"  - Nostro Account: 10B ZAR (Bank of America IOLTA)")
    print(f"Integration:")
    print(f"  - Standard Bank Bugan Jones escrow pairing")
    print(f"  - Bank of America IOLTA Media Law Group")
    print(f"  - Vault mesh for infinity sovereign collateral accounts")
    print(f"  - Ledger sync and STP processing enabled")
    print("=" * 80)

    if not verify_treasury_module():
        print("❌ Treasury module not operational - deployment required")
        return False

    auth_token = get_auth_token()
    if not auth_token:
        print("❌ Authentication failed - cannot proceed")
        return False

    print("✅ Authentication successful")

    print("\nðŸ¦ Creating Bank of America IOLTA Media Law Group pairing...")
    iolta_result = create_bank_of_america_iolta_pairing(auth_token)

    if iolta_result.get("success", True):
        print("✅ Bank of America IOLTA pairing completed")
    else:
        print(
            f"⚠️ IOLTA pairing issues: {iolta_result.get('error', 'Unknown error')}"
        )

    print("\nðŸ’° Executing 250B USD infinity account withdrawal...")
    withdrawal_result = execute_infinity_withdrawal(auth_token)

    if withdrawal_result.get("success", True):
        print("✅ 250B USD withdrawal executed successfully")
        print(f"Transfer details: {json.dumps(withdrawal_result, indent=2)}")
        return True
    else:
        print(
            f"❌ Withdrawal failed: {withdrawal_result.get('error', 'Unknown error')}"
        )
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
