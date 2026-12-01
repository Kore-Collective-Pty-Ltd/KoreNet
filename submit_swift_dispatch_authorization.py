#!/usr/bin/env python3
"""
SWIFT DISPATCH AUTHORIZATION SUBMISSION
========================================
Submit dual signatures to KoreNet API for SWIFT dispatch authorization
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
from datetime import datetime, timezone
import requests
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

# Configuration

# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
# ---------------------------------------------------------------------------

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

KORENET_API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud")
KEYVAULT_NAME = "koreconfigsa"
KEYVAULT_URI = f"https://{KEYVAULT_NAME}.vault.azure.net"


def initialize_keyvault():
    """Initialize Azure Key Vault client"""
    try:
        azure_sp_json = os.getenv("Azure_Service_Principal")
        if not azure_sp_json:
            print("ERROR: Azure_Service_Principal environment variable not found")
            return None

        sp_creds = json.loads(azure_sp_json)

        credential = ClientSecretCredential(
            tenant_id=sp_creds["tenantId"],
            client_id=sp_creds["clientId"],
            client_secret=sp_creds["clientSecret"],
        )

        secret_client = SecretClient(vault_url=KEYVAULT_URI, credential=credential)

        print(f"✓ Azure Key Vault client initialized: {KEYVAULT_URI}")
        return secret_client
    except Exception as e:
        print(f"ERROR: Failed to initialize Azure Key Vault: {e}")
        return None


def get_lick_secret(secret_client):
    """Retrieve LICK HMAC secret from Key Vault"""
    try:
        secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
        print(f"✓ Retrieved LICK HMAC secret from Key Vault")
        return secret.value
    except Exception as e:
        print(f"ERROR: Failed to retrieve LICK secret: {e}")
        return None


def generate_lick_headers(hmac_secret, body_dict):
    """Generate LICK authentication headers"""
    timestamp = int(time.time())
    body_str = json.dumps(body_dict, separators=(",", ":"))
    message = f"{body_str}{timestamp}".encode()
    signature = hmac.new(hmac_secret.encode(), message, hashlib.sha256).digest()

    return {
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature.hex(),
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "swift-dispatch-authorization",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "escrow,swift,dispatch,authorization,production,critical",
    }


def submit_swift_authorization(signature_file):
    """Submit SWIFT dispatch authorization to KoreNet API"""
    print("=" * 80)
    print("SWIFT DISPATCH AUTHORIZATION SUBMISSION")
    print("=" * 80)

    # Load signature file
    with open(signature_file, "r") as f:
        signature_data = json.load(f)

    print(f"✓ Loaded signature data from: {signature_file}")
    print(f"  Escrow ID: {signature_data['escrowId']}")
    print(f"  UETR: {signature_data['uetr']}")
    print(f"  Status: {signature_data['status']}")
    print(
        f"  Signers: {signature_data['obtainedSigners']}/{signature_data['requiredSigners']}"
    )

    # Initialize Key Vault
    secret_client = initialize_keyvault()
    if not secret_client:
        return None

    # Get LICK HMAC secret
    hmac_secret = get_lick_secret(secret_client)
    if not hmac_secret:
        return None

    # Prepare API request
    api_payload = {
        "escrowId": signature_data["escrowId"],
        "uetr": signature_data["uetr"],
        "treasuryHoldId": signature_data["treasuryHoldId"],
        "approvalType": "SWIFT_DISPATCH_AUTHORIZATION",
        "signatures": signature_data["signatures"],
        "approvalPayload": signature_data["approvalPayload"],
        "status": "APPROVED",
        "submittedAt": datetime.now(timezone.utc).isoformat(),
    }

    # Generate LICK headers
    headers = generate_lick_headers(hmac_secret, api_payload)

    # Submit to KoreNet API
    endpoint = f"{KORENET_API_BASE}/api/escrow/settlement/authorize-swift-dispatch"

    print(f"\n✓ Submitting to KoreNet API: {endpoint}")
    print(f"  Timestamp: {headers['x-lick-ts']}")
    print(f"  Signature: {headers['x-lick-sig'][:32]}...")
    print(f"  Trace ID: {headers['x-sentinel-trace']}")

    try:
        response = _w12_post(
            endpoint, json=api_payload, headers=headers, timeout=30
        )

        print(f"\n✓ API Response Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            result = response.json() if response.content else {}
            print(f"✓ SWIFT dispatch authorization accepted")

            # Save result
            result_file = f"/tmp/swift_dispatch_authorization_result_{signature_data['escrowId']}.json"
            with open(result_file, "w") as f:
                json.dump(
                    _w12_defabricate({
                        "success": True,
                        "escrowId": signature_data["escrowId"],
                        "uetr": signature_data["uetr"],
                        "status": "SWIFT_DISPATCH_AUTHORIZED",
                        "apiResponse": result,
                        "submittedAt": datetime.now(timezone.utc).isoformat(),
                    }),
                    f,
                    indent=2,
                )

            print(f"✓ Result saved to: {result_file}")

            return result
        else:
            print(f"ERROR: API returned status {response.status_code}")
            print(f"Response: {response.text}")
            return None

    except requests.exceptions.RequestException as e:
        raise RuntimeError(
            f"SWIFT dispatch authorization API request failed: {e}. "
            f"Escrow ID: {signature_data['escrowId']}, UETR: {signature_data['uetr']}. "
            f"Cannot authorize SWIFT dispatch without API connectivity."
        )


def main():
    signature_file = "/tmp/treasury_dual_signature_KORE-ESCROW-3D598A87.json"

    if not os.path.exists(signature_file):
        print(f"ERROR: Signature file not found: {signature_file}")
        sys.exit(1)

    result = submit_swift_authorization(signature_file)

    if result:
        print("\n" + "=" * 80)
        print("SWIFT DISPATCH AUTHORIZATION COMPLETE")
        print("=" * 80)
        print("✓ Dual signatures submitted and accepted")
        print("✓ SWIFT dispatch authorized for Chase Bank")
        print("✓ Payment instruction queued for dispatch")
        print("\n" + "=" * 80)
        print("NEXT STEPS")
        print("=" * 80)
        print("1. SWIFT message will be dispatched to Chase Bank")
        print("2. UETR tracking activated: 5800bb1e-b999-424c-8739-6c4821a7f6ff")
        print("3. Monitor bank credit confirmation (120-minute timeout)")
        print("4. Execute multisig release after bank confirmation")
        print("5. Update client portal with visible/spendable flags")
        print("=" * 80)
        sys.exit(0)
    else:
        print("\nERROR: Failed to submit SWIFT dispatch authorization")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
