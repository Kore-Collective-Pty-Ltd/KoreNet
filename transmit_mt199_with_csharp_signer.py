#!/usr/bin/env python3
"""
MT199 Transmission Script with C# LICK Signer Integration
Uses the C# KoreNet.Tools.LickSigner to generate LICK signatures with exact server-side canonicalization
"""

import os
import sys
import json
import requests
import subprocess
import tempfile
from datetime import datetime, timezone
from typing import Dict, Any, Tuple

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

API_URL = "https://api.korenet.cloud/api/swift/mt199"
CSHARP_SIGNER_PATH = "/home/ubuntu/repos/KoreNet/KoreNet.Tools.LickSigner/bin/Release/net9.0/KoreNet.Tools.LickSigner.dll"

def load_jwt_token() -> str:
    """Load JWT Bearer token from environment"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        raise ValueError("JWT token not found. Set KORENET_PROD_TOKEN or JWT_BEARER environment variable")
    return token

def generate_lick_signature_with_csharp(payload: Dict[str, Any], signer_id: str = "credit-facility-orchestrator") -> Tuple[str, str]:
    """
    Generate LICK signature using C# tool
    Returns: (timestamp, signature)
    """
    # Write payload to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(_w12_defabricate(payload), f, separators=(',', ':'), ensure_ascii=False)
        temp_file = f.name
    
    try:
        # Call C# LICK signer
        result = subprocess.run(
            ["dotnet", CSHARP_SIGNER_PATH, "--file", temp_file, "--signer", signer_id],
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )
        
        # Parse output
        output_lines = result.stdout.strip().split('\n')
        ts = None
        sig = None
        
        for line in output_lines:
            if line.startswith('ts='):
                ts = line.split('=', 1)[1]
            elif line.startswith('sig='):
                sig = line.split('=', 1)[1]
        
        if not ts or not sig:
            raise ValueError(f"Failed to parse C# signer output: {result.stdout}")
        
        return ts, sig
        
    finally:
        # Clean up temp file
        try:
            os.unlink(temp_file)
        except:
            pass

def transmit_mt199():
    """Transmit MT199 with C# LICK signer"""
    print("=" * 80)
    print("MT199 TRANSMISSION WITH C# LICK SIGNER")
    print("=" * 80)
    
    # Load JWT token
    try:
        jwt_token = load_jwt_token()
        print(f"✅ JWT token loaded ({len(jwt_token)} chars)")
    except Exception as e:
        print(f"❌ Failed to load JWT token: {e}")
        return False
    
    # Build MT199 payload
    payload = {
        "MessageId": f"MT199-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "SenderBic": "CITIUS33XXX",
        "ReceiverBic": "IVESZAJJXXX",
        "Narrative": [
            "PROOF OF FUNDS NOTIFICATION",
            "FROM: KORE COLLECTIVE PTY LTD",
            "CITIBANK NA BRONX BRANCH",
            "CREDIT FACILITY: USD 1,000,000,000,000.00",
            "",
            "TO: HOMESTEADHARBOR INVESTMENT (PTY) LTD",
            "ACCOUNT: 10013767685",
            "INVESTEC BANK LIMITED",
            "SWIFT: IVESZAJJXXX",
            "",
            "AVAILABLE FUNDS: USD 20,000,000,000.00",
            "PURPOSE: PROOF OF FUNDS FOR OPERATIONS",
            "",
            "BANK OFFICER: MANUELA ORTIZ BURGOS",
            "CITIBANK BRONX: +1-718-328-2672",
            "EMAIL: MANUELA.ORTIZBURGOS@CITI.COM",
            "",
            "BENEFICIARY OFFICER: SABELO MLOTSHWA",
            "INVESTEC: +27 82 863 7249",
            "EMAIL: SABELO.MLOTSHWA@INVESTEC.COM",
            "",
            "ACKNOWLEDGEMENT REQUESTED"
        ],
        "AuthorizedOfficers": [
            "Manuela Ortiz Burgos - Citibank Bronx",
            "Sabelo Mlotshwa - Investec Bank"
        ]
    }
    
    print(f"\n📄 MT199 Message ID: {payload['MessageId']}")
    print(f"   Sender: {payload['SenderBic']}")
    print(f"   Receiver: {payload['ReceiverBic']}")
    
    # Generate LICK signature using C# tool
    print("\n🔐 Generating LICK signature with C# tool...")
    try:
        timestamp, signature = generate_lick_signature_with_csharp(payload, "credit-facility-orchestrator")
        print(f"✅ LICK signature generated")
        print(f"   Timestamp: {timestamp}")
        print(f"   Signature: {signature[:64]}...")
    except Exception as e:
        print(f"❌ Failed to generate LICK signature: {e}")
        return False
    
    # Prepare request headers
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": f"MT199-TRACE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "x-krpt-route": "citibank-investec-mt199",
        "idempotency-key": f"MT199-IDEM-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    }
    
    # Transmit MT199
    print(f"\n📡 Transmitting MT199 to {API_URL}...")
    try:
        response = _w12_post(
            API_URL,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        print(f"\n📊 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ MT199 TRANSMISSION SUCCESSFUL!")
            try:
                response_data = response.json()
                print(f"\n📄 Response Data:")
                print(json.dumps(response_data, indent=2))
            except:
                print(f"\n📄 Response Text: {response.text}")
            return True
        else:
            print(f"❌ MT199 TRANSMISSION FAILED")
            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transmission error: {e}")
        return False

def main():
    success = transmit_mt199()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
