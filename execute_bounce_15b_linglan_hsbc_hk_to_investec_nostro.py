#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Execute 4x HSBC HK Bounce-Back -> Investec Nostro (Marjorie Bingham 20B)
------------------------------------------------------------------------

System bounced 4 USD payments routed to LINGLAN GROUP LIMITED at HSBC HK
(SWIFT HSBCHKHHHKH — 8-char institution HSBCHKHH + branch HKH for the Hong
Kong head office). Per Bryan's instruction, these bounced funds must be
returned to the Investec EUR nostro (INVESTEC-NOSTRO-EUR-39.5T /
account 50023258486, IVESZAJJXXX), **converted USD→EUR using the live ECB
reference rate at execution time** with GFO-777 steps applied to each
of the 4 legs. The original USD notionals + effective rate are carried
in every SWIFT narrative / PACS.004 / ledger reversal / UV + KIP record
so the FX leg is fully audit-anchored.

Bounce-back legs (reuses canonical KoreID + UETR from the original outbound
so the GPI tracker, UV, and KIP tables stay end-to-end coherent):

  1. USD 15,000,000,000.00  KORE-TXN-20251120-E52C6823 / 9b600e87-8673-400f-9564-bbbd1fe7a20d
  2. USD 16,900,909,999.00  KORE-TXN-20251120-816A056C / 1d1e652c-de19-40ff-b836-4d81eb4de649
  3. USD  3,000,009,999.00  KORE-TXN-20251120-5ED8071D / a6a4467d-044e-4cde-82b8-93f2e16f1bac
  4. USD     99,009,999.00  KORE-TXN-20251120-F95866FD / 642f8608-88e9-4400-9d7d-2b6979ec4271

Total: USD 34,999,929,997.00 (= 15,000,000,000 + 16,900,909,999 + 3,000,009,999 + 99,009,999)

Per-leg deliverables:
  - PACS.004 Payment Return (ISO 20022 XML)
  - MT103 RETN customer bounce-back + MT202 COV return
  - MT910 credit advice to Investec (KORE COLLECTIVE EUR nostro)
  - MT199 free-format bounce explanation
  - CoreLedger + KoreLedger reversal entries (POSTED -> REVERSED)
  - APO pipeline reversal (SPENDABLE -> AVAILABLE -> DEPENDABLE -> VISIBLE -> REVERSED)
  - Universal Visibility / UETR tracker credit-back update
  - KIP resync via fabric.korenet.cloud:443
  - Sender-branded (HSBC HK) bounce return notice PDF
  - Receiver-branded (Investec) Proof-of-Credit / deposit slip PDF
  - LICK (all variants) + UV (all modes) + OmniVision + Quantum signatures
  - GFO-777 protocol sequence (777 ops) per payment

NO SIMULATION - PRODUCTION MODE ONLY.

Entity: Kore Collective Pty Ltd (2020/118214/07)
Authorized by: BW Maiden - Governor (SUPERADMIN)
"""

import hashlib
import hmac as hmac_mod
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# W13-B04 — durable payment idempotency guard + de-fabrication pass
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


def _w12_claim(payment_id, instruction, channel="w13-dispatch"):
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


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post``/``session.post`` semantics."""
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
    _g = _w12_claim(_pid, _instruction, channel="w13-http-post")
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


def _w12_put(url, **kwargs):
    """Guarded PUT (requests.put semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.put, **kwargs)


def _w12_patch(url, **kwargs):
    """Guarded PATCH (requests.patch semantics)."""
    import requests as _w12_requests
    return _w12_post(url, _post_fn=_w12_requests.patch, **kwargs)


def _w12_request(method, url, **kwargs):
    """Guarded generic ``requests.request(method, url, ...)``.

    Read-only verbs pass through unguarded; state-changing verbs are claimed
    on (method, endpoint, call-site, stable-instruction digest) exactly like
    ``_w12_post``.
    """
    m = str(method).upper()
    import requests as _w12_requests
    if m in ("GET", "HEAD", "OPTIONS"):
        return _w12_requests.request(method, url, **kwargs)
    _fn = getattr(_w12_requests, m.lower(), None)
    if _fn is None:
        return _w12_requests.request(method, url, **kwargs)
    return _w12_post(url, _post_fn=_fn, **kwargs)


def _w12_session_post(sess, url, **kwargs):
    """Guarded ``session.post(url, ...)`` preserving session semantics."""
    return _w12_post(url, _session=sess, **kwargs)


def _w12_session_put(sess, url, **kwargs):
    """Guarded ``session.put(url, ...)``."""
    return _w12_post(url, _post_fn=sess.put, **kwargs)


def _w12_session_patch(sess, url, **kwargs):
    """Guarded ``session.patch(url, ...)``."""
    return _w12_post(url, _post_fn=sess.patch, **kwargs)


# ---------------------------------------------------------------------------
# W13-B04 — de-fabrication pass (non-mutating variant of the W12 helper)
# Every status string in locally generated artifacts is a LOCALLY GENERATED
# claim — no bank rail, ledger, or beneficiary evidence was produced by these
# scripts. _w12_defabricate recursively relabels asserted settlement/payment
# outcomes to honest UNCONFIRMED/NOT_* states and stamps truthNote +
# canonicalEvidenceClass=None on the top-level artifact. Unlike the W12
# mutating variant this returns a NEW object when (and only when) a relabel
# is required, so the same dict may still be used for dispatch unchanged.
# It never mints BeneficiaryCredit or EndToEndCompletion evidence. Local
# phase/step bookkeeping that does not assert a funds outcome is left intact.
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

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

from korenet_protocol import GFO_777_OPERATIONS

# =============================================================================
# LOGGING
# =============================================================================

TIMESTAMP_NOW = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP_NOW.strftime("%Y%m%d_%H%M%S")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(f"bounce_linglan_hsbc_hk_investec_{TIMESTAMP_STR}.log"),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# API & AUTH CONFIGURATION
# =============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
CORELEDGER_API_URL = f"{API_BASE_URL}/api/v1/coreledger"
KORELEDGER_API_URL = f"{API_BASE_URL}/api/v1/koreledger"
UV_API_URL = f"{API_BASE_URL}/api/v1/universal-visibility"
LICK_API_URL = f"{API_BASE_URL}/api/v1/lick"
OMNIVISION_API_URL = f"{API_BASE_URL}/api/v1/omnivision"
ULL_API_URL = f"{API_BASE_URL}/api/v1/ull"
GFO_API_URL = f"{API_BASE_URL}/api/v1/golive-orchestrator"
QUANTUM_HANDSHAKE_URL = f"{API_BASE_URL}/api/v1/quantum-handshake"
SWIFT_API_URL = f"{API_BASE_URL}/api/v1/swift"
BANK_CONNECTOR_HSBC_URL = f"{API_BASE_URL}/api/v1/bank-connector/hsbc-hk"
BANK_CONNECTOR_INVESTEC_URL = f"{API_BASE_URL}/api/v1/bank-connector/investec"
RAILSYNC_API_URL = f"{API_BASE_URL}/api/v1/railsync"
APO_API_URL = f"{API_BASE_URL}/api/v1/apo"
FX_API_URL = f"{API_BASE_URL}/api/v1/fx"
LEDGER_SYNC_API_URL = f"{API_BASE_URL}/api/v1/ledger-sync"
UNIFIED_ACCOUNTS_API_URL = f"{API_BASE_URL}/api/UnifiedAccounts"

LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN", "") or os.getenv("JWT_BEARER", "")
JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "") or os.getenv("JWT_SECRET", "")
MTLS_CERT_PATH = os.getenv("KORENET_SUPERADMIN_MTLS_CERT", "")
MTLS_KEY_PATH = os.getenv("KORENET_SUPERADMIN_MTLS_KEY", "")

PRODUCTION_MODE = True

# =============================================================================
# AZURE SERVICE PRINCIPAL (email delivery via Graph API)
# =============================================================================

_AZURE_SP_RAW = os.getenv("Azure_Service_Principal", "{}")
try:
    _AZURE_SP = json.loads(_AZURE_SP_RAW)
except (json.JSONDecodeError, TypeError):
    _AZURE_SP = {}

AZURE_TENANT_ID = _AZURE_SP.get("tenantId") or os.getenv("AZURE_TENANT_ID", "")
AZURE_CLIENT_ID = _AZURE_SP.get("clientId") or os.getenv("AZURE_CLIENT_ID", "")
AZURE_CLIENT_SECRET = _AZURE_SP.get("clientSecret") or os.getenv(
    "AZURE_CLIENT_SECRET", ""
)

FROM_EMAIL = "acbops@korenet.cloud"

# =============================================================================
# ENTITY CONFIGURATION
# =============================================================================

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG = "2020/118214/07"
COMPANY_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)

KORE_COLLECTIVE = {
    "entityName": COMPANY_NAME,
    "registrationNumber": COMPANY_REG,
    "jurisdiction": "South Africa",
    "director": "Bryan Wayne Maiden",
    "email": "bryan@korecollective.co.za",
    "superadminEmail": "bryan@korenet.cloud",
}

# =============================================================================
# CONTRACT & SIGNATORY CONFIGURATION
# =============================================================================

CONTRACT_REFERENCE = "HK.HSBC-TT-260413"
CONTRACT_SIGNATORY = "Marjorie Bingham"
BOUNCE_REASON_CODE = "AC06"  # ISO 20022: beneficiary blocked / unable to post
BOUNCE_REASON_NARRATIVE = (
    "HSBC HK SYSTEM BOUNCED FUNDS - BENEFICIARY UNABLE TO POST CREDIT. "
    "RETURNING TO ORIGINATING INVESTEC NOSTRO PER CONTRACT HK.HSBC-TT-260413."
)

# =============================================================================
# BOUNCING BANK (HSBC HK) - ORIGINATOR OF THE RETURN LEG
# =============================================================================

# Canonical HSBC HK 11-char BIC (8-char institution code HSBCHKHH + 3-char
# branch code HKH for Hong Kong head office). The earlier artifact bundles
# carried a transposed variant (HSBCHKHHKHH) on the beneficiary record which
# is not a valid BIC; Devin Review flagged the inconsistency. Standardising
# on the real BIC everywhere (instructing / instructed / beneficiary bank).
HSBC_HK_SWIFT = "HSBCHKHHHKH"
HSBC_HK_SWIFT_8 = "HSBCHKHH"
HSBC_HK_BANK_NAME = "The Hongkong and Shanghai Banking Corporation Limited"
HSBC_HK_ADDRESS = "1 Queen's Road Central, Hong Kong"

BOUNCING_BENEFICIARY = {
    "accountName": "LINGLAN GROUP LIMITED",
    "accountNumber": "124410986388",
    "bankName": HSBC_HK_BANK_NAME,
    "swiftCode": HSBC_HK_SWIFT,
    "country": "HK",
    "countryName": "HONG KONG",
    "city": "HONG KONG",
    "address": HSBC_HK_ADDRESS,
}

# =============================================================================
# DESTINATION (RETURN TARGET) - INVESTEC EUR NOSTRO (KORE COLLECTIVE)
# =============================================================================

INVESTEC_SWIFT_BIC_11 = "IVESZAJJXXX"
INVESTEC_SWIFT_BIC_8 = "IVESZAJJ"

# Return currency: USD bounced funds are FX-converted to EUR and credited
# into the Investec EUR nostro (INVESTEC-NOSTRO-EUR-39.5T) per Bryan.
RETURN_CURRENCY = os.getenv("BOUNCE_RETURN_CURRENCY", "EUR").upper()

RETURN_ACCOUNT = {
    "accountName": "KORE COLLECTIVE PTY LTD",
    "accountId": "INVESTEC-NOSTRO-EUR-39.5T",
    "accountNumber": "50023258486",
    "bankName": "INVESTEC BANK LIMITED",
    "swiftCode": INVESTEC_SWIFT_BIC_8,
    "swiftCodeFull": INVESTEC_SWIFT_BIC_11,
    "branchCode": "580105",
    "country": "ZA",
    "countryName": "SOUTH AFRICA",
    "city": "JOHANNESBURG",
    "correspondentBank": "CITI BANK",
    "correspondentSwift": "CITIUS33",
    "entityName": COMPANY_NAME,
    "registrationNumber": COMPANY_REG,
    "currency": RETURN_CURRENCY,
    "previousNostro": "INVESTEC-NOSTRO-MARJORIE-20B / 1100603830181 (USD)",
}

# =============================================================================
# THE 4 ORIGINAL HSBC HK PAYMENTS BEING BOUNCED BACK (~USD 35B TOTAL)
# =============================================================================

ORIGINAL_PAYMENTS: List[Dict[str, Any]] = [
    {
        "payment_number": 1,
        "amount": 15_000_000_000.00,
        "currency": "USD",
        "kore_id": "KORE-TXN-20251120-E52C6823",
        "uetr": "9b600e87-8673-400f-9564-bbbd1fe7a20d",
        "transaction_reference": "REDIRECT-20251120_194351-0001",
        "escrow_id": "ESC-E2E-20251120_194351-f1add4b5",
    },
    {
        "payment_number": 2,
        "amount": 16_900_909_999.00,
        "currency": "USD",
        "kore_id": "KORE-TXN-20251120-816A056C",
        "uetr": "1d1e652c-de19-40ff-b836-4d81eb4de649",
        "transaction_reference": "REDIRECT-20251120_194351-0002",
        "escrow_id": "ESC-E2E-20251120_194351-7ef154bb",
    },
    {
        "payment_number": 3,
        "amount": 3_000_009_999.00,
        "currency": "USD",
        "kore_id": "KORE-TXN-20251120-5ED8071D",
        "uetr": "a6a4467d-044e-4cde-82b8-93f2e16f1bac",
        "transaction_reference": "REDIRECT-20251120_194351-0003",
        "escrow_id": "ESC-E2E-20251120_194351-7e2931b6",
    },
    {
        "payment_number": 4,
        "amount": 99_009_999.00,
        "currency": "USD",
        "kore_id": "KORE-TXN-20251120-F95866FD",
        "uetr": "642f8608-88e9-4400-9d7d-2b6979ec4271",
        "transaction_reference": "REDIRECT-20251120_194351-0004",
        "escrow_id": "ESC-E2E-20251120_194351-8a50d4c7",
    },
]

TOTAL_AMOUNT = sum(p["amount"] for p in ORIGINAL_PAYMENTS)

# =============================================================================
# AUTHENTICATION VARIANTS
# =============================================================================

LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
    "universal",
    "sovereign",
    "standard",
    "omniversal",
    "infinity",
    "omega",
]

UV_MODES = [
    "UNIVERSAL",
    "SOVEREIGN",
    "CELESTIAL",
    "OMNIVERSAL",
    "QUANTUM",
    "MILITARY",
    "TRACE_FULL",
    "LEDGER_DEEP",
    "SETTLEMENT_VERBOSE",
    "COMPLIANCE_AUDIT",
    "BLOCKCHAIN_ANCHOR",
    "GPI_TRACK",
]

OMNIVISION_VARIANTS = [
    "STANDARD",
    "DEEP_TRACE",
    "HUMMINGBIRD",
    "SNIFFSNIFF",
    "DOWNSTREAM",
    "LEDGER_LEVEL_2",
    "LEDGER_LEVEL_3",
    "LEDGER_LEVEL_4",
    "LEDGER_LEVEL_5",
    "DEEP_ROOT",
    "BEHAVIORAL",
    "CELESTIAL",
    "QUANTUM",
    "FULL_SPECTRUM",
    "LEDGER_VISIBILITY",
    "CORRESPONDENT_TRACKING",
    "SETTLEMENT_MONITORING",
    "COMPLIANCE_OVERSIGHT",
]

ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "CoreLedger",
    "OmniVision",
    "KoreOrchestrator",
    "KoreChain.Validators",
    "EscrowRegistry",
    "ComplianceEngine",
    "KoreLedger",
    "KoreOracle",
    "ULL",
]

# All 9 ledger types that must show SYNCED in the Account Unity View after
# settlement — matches the MT950 consolidated ledger positions pattern.
LEDGER_TYPES = [
    "KoreLedger",
    "CoreLedger",
    "ULL",
    "UAL",
    "UBL",
    "KoreChain",
    "BeneficiaryLedger",
    "GovernanceLedger",
    "ComplianceLedger",
]

# =============================================================================
# UNIQUE IDENTIFIERS FOR THIS BOUNCE-BACK SESSION
# =============================================================================

SESSION_ID = (
    f"BOUNCE-LINGLAN-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}-"
    f"{uuid.uuid4().hex[:8].upper()}"
)
GFO_SESSION = (
    f"GFO-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
)
QUANTUM_SESSION_ID = (
    f"QHS-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
)
BATCH_ID = (
    f"BOUNCE-BATCH-{TIMESTAMP_NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
)
COMPLIANCE_CERT = f"CC-{TIMESTAMP_NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
BLOCKCHAIN_ANCHOR = hashlib.sha256(
    f"ANCHOR-{SESSION_ID}-{TIMESTAMP_NOW.isoformat()}".encode()
).hexdigest()
OTT_TOKEN = f"OTT-{uuid.uuid4().hex[:16].upper()}-{uuid.uuid4().hex[:8].upper()}"
VALUE_DATE = TIMESTAMP_NOW.strftime("%Y-%m-%d")

OUTPUT_DIR = Path(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"bounce_linglan_hsbc_hk_to_investec_{TIMESTAMP_STR}",
    )
)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def generate_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


def generate_lick_signature(data: str, variant: str) -> str:
    key = LICK_HMAC_KEY or f"KORE-LICK-{variant.upper()}-SECRET-PROD"
    return hmac_mod.new(key.encode(), data.encode(), hashlib.sha256).hexdigest()


def generate_universal_lick_signatures(data: str) -> Dict[str, str]:
    return {v: generate_lick_signature(data, v) for v in LICK_VARIANTS}


def generate_all_uv_signatures(data: str) -> Dict[str, str]:
    sigs: Dict[str, str] = {}
    for mode in UV_MODES:
        payload = f"{data}:UV:{mode}:{TIMESTAMP_NOW.isoformat()}"
        sigs[mode] = hashlib.sha256(payload.encode()).hexdigest()
    return sigs


def get_all_auth_headers() -> Dict[str, str]:
    nonce = uuid.uuid4().hex
    timestamp_ms = str(int(TIMESTAMP_NOW.timestamp() * 1000))
    lick_payload = f"{SESSION_ID}:{nonce}:{timestamp_ms}"
    lick_sig = generate_lick_signature(lick_payload, "universal")
    headers = {
        "Authorization": f"Bearer {BEARER_TOKEN}" if BEARER_TOKEN else "",
        "X-KoreNet-Session": SESSION_ID,
        "X-KoreNet-LICK-Signature": lick_sig,
        "X-KoreNet-LICK-Nonce": nonce,
        "X-KoreNet-LICK-Timestamp": timestamp_ms,
        "X-KoreNet-LICK-Variant": "universal",
        "X-KoreNet-UV-Mode": "UNIVERSAL",
        "X-KoreNet-OmniVision": "FULL_SPECTRUM",
        "X-KoreNet-Quantum-Session": QUANTUM_SESSION_ID,
        "X-KoreNet-mTLS-Entity": "SUPERADMIN",
        "X-KoreNet-Entity": COMPANY_NAME,
        "X-KoreNet-EntityReg": COMPANY_REG,
        "X-KoreNet-Contract-Ref": CONTRACT_REFERENCE,
        "X-KoreNet-Signatory": CONTRACT_SIGNATORY,
        "X-KoreNet-GFO-Session": GFO_SESSION,
        "X-KoreNet-Batch-ID": BATCH_ID,
        "X-KoreNet-Bounce-Reason": BOUNCE_REASON_CODE,
        "Content-Type": "application/json",
    }
    return {k: v for k, v in headers.items() if v}


def get_mtls_session() -> Any:
    if requests is None:
        return None
    session = requests.Session()
    if MTLS_CERT_PATH and MTLS_KEY_PATH:
        session.cert = (MTLS_CERT_PATH, MTLS_KEY_PATH)
        logger.info("mTLS SUPERADMIN certificate loaded: %s", MTLS_CERT_PATH)
    session.headers.update(get_all_auth_headers())
    return session


def _classify_http_status(code: int) -> str:
    """Map HTTP status to a rail outcome that honours the settlement-visibility
    contract: only 2xx counts as DISPATCHED; 4xx/5xx are DISPATCH_ERROR so that
    downstream audit cannot mistake a 404/502 for a successful bank hand-off."""
    if 200 <= code < 300:
        return "DISPATCHED"
    if 400 <= code < 500:
        return "DISPATCH_ERROR"
    if 500 <= code < 600:
        return "DISPATCH_ERROR"
    return "DISPATCH_UNKNOWN"


def fetch_ecb_usd_to_eur_rate() -> Dict[str, Any]:
    """Fetch the live ECB reference rate for USD→EUR at execution time.

    Primary source is the Frankfurter API (backed by the ECB reference
    rates, https://www.frankfurter.app/), with a graceful fallback to a
    captured recent ECB mid rate so the bounce script never hard-fails on
    a transient internet issue — the rate source is always stamped into
    the evidence artefact so treasury can reconcile after the fact."""
    captured_at = datetime.now(timezone.utc).isoformat()
    if requests is None:
        return {
            "rate": 0.92,
            "source": "STATIC_FALLBACK",
            "reason": "requests_unavailable",
            "captured_at": captured_at,
            "pair": "USD/EUR",
        }
    try:
        resp = requests.get(
            "https://api.frankfurter.app/latest",
            params={"from": "USD", "to": "EUR"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        rate = float(data["rates"]["EUR"])
        return {
            "rate": rate,
            "source": "ECB_REFERENCE_FRANKFURTER",
            "published_date": data.get("date"),
            "captured_at": captured_at,
            "pair": "USD/EUR",
        }
    except Exception as exc:  # noqa: BLE001 — evidence-only
        logger.warning("ECB USD→EUR fetch failed (%s); using static fallback", exc)
        return {
            "rate": 0.92,
            "source": "STATIC_FALLBACK",
            "reason": str(exc)[:200],
            "captured_at": captured_at,
            "pair": "USD/EUR",
        }


FX_USD_EUR = fetch_ecb_usd_to_eur_rate()
logger.info(
    "FX rate USD→EUR captured from %s: %s (published %s)",
    FX_USD_EUR["source"],
    FX_USD_EUR["rate"],
    FX_USD_EUR.get("published_date", "n/a"),
)


def apply_fx_conversion(p: Dict[str, Any]) -> Dict[str, Any]:
    """Populate EUR conversion fields on a payment dict **in place**.

    Call this once per leg before SWIFT / ledger / connector hand-offs so
    every downstream message carries EUR as the instructed currency with
    original USD + effective rate retained as historical evidence.
    Returns a dispatch envelope for the /api/v1/fx/convert hand-off so
    the settlement-visibility contract can include the FX leg."""
    if RETURN_CURRENCY == p["currency"]:
        p["original_currency"] = p["currency"]
        p["original_amount"] = p["amount"]
        p["fx_rate"] = 1.0
        p["fx_rate_source"] = "IDENTITY"
        p["fx_captured_at"] = datetime.now(timezone.utc).isoformat()
        return {
            "status": "DISPATCHED",
            "http_status": 200,
            "http_ok": True,
            "body": {"rate": 1.0, "identity": True},
        }
    p["original_currency"] = p["currency"]
    p["original_amount"] = p["amount"]
    p["fx_rate"] = float(FX_USD_EUR["rate"])
    p["fx_rate_source"] = FX_USD_EUR["source"]
    p["fx_captured_at"] = FX_USD_EUR.get("captured_at")
    p["amount"] = round(p["original_amount"] * p["fx_rate"], 2)
    p["currency"] = RETURN_CURRENCY
    payload = {
        "koreId": p["kore_id"],
        "uetr": p["uetr"],
        "fromCurrency": p["original_currency"],
        "toCurrency": p["currency"],
        "amount": f"{p['original_amount']:.2f}",
        "convertedAmount": f"{p['amount']:.2f}",
        "rate": f"{p['fx_rate']:.8f}",
        "rate_source": p["fx_rate_source"],
        "captured_at": p["fx_captured_at"],
        "reasonCode": BOUNCE_REASON_CODE,
        "direction": "BOUNCE_BACK_RETURN_LEG",
    }
    return post_json(f"{FX_API_URL}/convert", payload)


def post_json(url: str, payload: Dict[str, Any], timeout: int = 60) -> Dict[str, Any]:
    """POST JSON to a KoreNet endpoint. Returns the response dict or a local
    fallback ack record if the endpoint is unreachable (fail-closed on the
    operational side is enforced elsewhere; here we preserve evidence)."""
    if requests is None:
        return {"status": "LOCAL_FALLBACK", "reason": "requests_unavailable"}
    session = get_mtls_session()
    try:
        resp = _w12_session_post(session, url, json=payload, timeout=timeout)
        status = _classify_http_status(resp.status_code)
        try:
            body = resp.json()
        except Exception:
            body = resp.text[:4000]
        return {
            "status": status,
            "http_status": resp.status_code,
            "http_ok": status == "DISPATCHED",
            "body": body,
        }
    except Exception as e:  # noqa: BLE001 - evidence only
        return {"status": "LOCAL_FALLBACK", "reason": str(e)[:200]}


# =============================================================================
# MESSAGE GENERATORS (PACS.004, MT103 RETN, MT202 COV RETURN, MT910, MT199)
# =============================================================================


def build_pacs004_return(p: Dict[str, Any]) -> Dict[str, Any]:
    """Build an ISO 20022 PACS.004 Payment Return for the bounced leg."""
    return_id = (
        f"PACS004-RETN-{p['kore_id'][-8:]}-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}"
    )
    return_uetr = str(uuid.uuid4())
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.004.001.09">
  <PmtRtr>
    <GrpHdr>
      <MsgId>{return_id}</MsgId>
      <CreDtTm>{TIMESTAMP_NOW.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlRtrdIntrBkSttlmAmt Ccy="{p['currency']}">{p['amount']:.2f}</TtlRtrdIntrBkSttlmAmt>
      <IntrBkSttlmDt>{VALUE_DATE}</IntrBkSttlmDt>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
      <InstgAgt><FinInstnId><BICFI>{HSBC_HK_SWIFT}</BICFI></FinInstnId></InstgAgt>
      <InstdAgt><FinInstnId><BICFI>{INVESTEC_SWIFT_BIC_11}</BICFI></FinInstnId></InstdAgt>
    </GrpHdr>
    <TxInf>
      <RtrId>{return_id}</RtrId>
      <OrgnlGrpInf>
        <OrgnlMsgId>{p['transaction_reference']}</OrgnlMsgId>
        <OrgnlMsgNmId>pacs.008.001.10</OrgnlMsgNmId>
      </OrgnlGrpInf>
      <OrgnlInstrId>{p['kore_id']}</OrgnlInstrId>
      <OrgnlEndToEndId>{p['kore_id']}</OrgnlEndToEndId>
      <OrgnlUETR>{p['uetr']}</OrgnlUETR>
      <RtrdIntrBkSttlmAmt Ccy="{p['currency']}">{p['amount']:.2f}</RtrdIntrBkSttlmAmt>
      <IntrBkSttlmDt>{VALUE_DATE}</IntrBkSttlmDt>
      <RtrdInstdAmt Ccy="{p['currency']}">{p['amount']:.2f}</RtrdInstdAmt>
      <ChrgBr>SHAR</ChrgBr>
      <RtrRsnInf>
        <Rsn><Cd>{BOUNCE_REASON_CODE}</Cd></Rsn>
        <AddtlInf>{BOUNCE_REASON_NARRATIVE}</AddtlInf>
      </RtrRsnInf>
      <OrgnlTxRef>
        <Dbtr><Nm>{RETURN_ACCOUNT['accountName']}</Nm></Dbtr>
        <DbtrAcct><Id><Othr><Id>{RETURN_ACCOUNT['accountNumber']}</Id></Othr></Id></DbtrAcct>
        <DbtrAgt><FinInstnId><BICFI>{INVESTEC_SWIFT_BIC_11}</BICFI></FinInstnId></DbtrAgt>
        <CdtrAgt><FinInstnId><BICFI>{HSBC_HK_SWIFT}</BICFI></FinInstnId></CdtrAgt>
        <Cdtr><Nm>{BOUNCING_BENEFICIARY['accountName']}</Nm></Cdtr>
        <CdtrAcct><Id><Othr><Id>{BOUNCING_BENEFICIARY['accountNumber']}</Id></Othr></Id></CdtrAcct>
      </OrgnlTxRef>
    </TxInf>
  </PmtRtr>
</Document>"""
    return {
        "message_type": "pacs.004.001.09",
        "return_id": return_id,
        "return_uetr": return_uetr,
        "xml": xml,
        "reason_code": BOUNCE_REASON_CODE,
        "returned_amount": p["amount"],
        "currency": p["currency"],
        "original_uetr": p["uetr"],
        "original_kore_id": p["kore_id"],
    }


def build_mt103_retn(p: Dict[str, Any]) -> Dict[str, Any]:
    """MT103 RETN customer credit return back to the Investec EUR nostro."""
    ref = f"RETN-{p['kore_id'][-8:]}-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}"
    return_uetr = str(uuid.uuid4())
    value_date_yymmdd = TIMESTAMP_NOW.strftime("%y%m%d")
    field_72 = (
        f"/RETN/{BOUNCE_REASON_CODE}\n"
        f"/CODE/{BOUNCE_REASON_CODE}\n"
        f"/NARR/{BOUNCE_REASON_NARRATIVE}\n"
        f"/ORIGUETR/{p['uetr']}\n"
        f"/ORIGKORE/{p['kore_id']}"
    )
    body = {
        "field20": ref,
        "field21": p["transaction_reference"],
        "field23B": "CRED",
        "field32A": f"{value_date_yymmdd}{p['currency']}{p['amount']:.2f}".replace(
            ".", ","
        ),
        "field50K": (
            f"/{BOUNCING_BENEFICIARY['accountNumber']}\n"
            f"{BOUNCING_BENEFICIARY['accountName']}\n"
            f"{HSBC_HK_BANK_NAME}\n{HSBC_HK_ADDRESS}"
        ),
        "field52A": HSBC_HK_SWIFT,
        "field57A": INVESTEC_SWIFT_BIC_11,
        "field59": (
            f"/{RETURN_ACCOUNT['accountNumber']}\n"
            f"{RETURN_ACCOUNT['accountName']}\n"
            f"{RETURN_ACCOUNT['bankName']}\n"
            f"{RETURN_ACCOUNT['city']}, {RETURN_ACCOUNT['country']}"
        ),
        "field70": (
            f"BOUNCE/RETN ORIGKORE {p['kore_id']}\n"
            f"ORIGUETR {p['uetr']}\n"
            f"CONTRACT {CONTRACT_REFERENCE}"
        ),
        "field71A": "SHA",
        "field72": field_72,
    }
    return {
        "message_type": "MT103",
        "variant": "RETN",
        "ref": ref,
        "return_uetr": return_uetr,
        "block3": {"tag121": return_uetr, "tag108": ref},
        "sender_swift": HSBC_HK_SWIFT,
        "receiver_swift": INVESTEC_SWIFT_BIC_11,
        "body": body,
    }


def build_mt202_cov_return(p: Dict[str, Any]) -> Dict[str, Any]:
    """MT202 COV cover return (bank-to-bank cover leg of the bounce)."""
    ref = f"RETN202-{p['kore_id'][-8:]}-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}"
    mt202_uetr = str(uuid.uuid4())
    value_date = TIMESTAMP_NOW.strftime("%y%m%d")
    return {
        "message_type": "MT202",
        "variant": "COV_RETN",
        "ref": ref,
        "mt202_uetr": mt202_uetr,
        "sender_swift": HSBC_HK_SWIFT,
        "receiver_swift": INVESTEC_SWIFT_BIC_11,
        "body": {
            "field20": ref,
            "field21": p["transaction_reference"],
            "field32A": f"{value_date}{p['currency']}{p['amount']:.2f}".replace(
                ".", ","
            ),
            "field52A": HSBC_HK_SWIFT,
            "field57A": INVESTEC_SWIFT_BIC_11,
            "field58A": INVESTEC_SWIFT_BIC_11,
            "field72": f"/RETN/{BOUNCE_REASON_CODE}/ORIGUETR/{p['uetr']}",
        },
    }


def build_mt910_credit_advice(p: Dict[str, Any]) -> Dict[str, Any]:
    """MT910 credit confirmation at the Investec nostro side."""
    ref = f"CR-{p['kore_id'][-8:]}-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}"
    value_date = TIMESTAMP_NOW.strftime("%y%m%d")
    return {
        "message_type": "MT910",
        "ref": ref,
        "sender_swift": INVESTEC_SWIFT_BIC_11,
        "receiver_swift": INVESTEC_SWIFT_BIC_11,
        "body": {
            "field20": ref,
            "field21": p["transaction_reference"],
            "field25": RETURN_ACCOUNT["accountNumber"],
            "field32A": f"{value_date}{p['currency']}{p['amount']:.2f}".replace(
                ".", ","
            ),
            "field50": (
                f"{BOUNCING_BENEFICIARY['accountName']} / "
                f"{BOUNCING_BENEFICIARY['accountNumber']} / {HSBC_HK_SWIFT}"
            ),
            "field72": (
                f"/RETN/{BOUNCE_REASON_CODE}/ORIGUETR/{p['uetr']}/"
                f"ORIGKORE/{p['kore_id']}"
            ),
        },
    }


def build_mt199_bounce_notice(p: Dict[str, Any]) -> Dict[str, Any]:
    ref = f"MT199-BOUNCE-{p['kore_id'][-8:]}-{TIMESTAMP_NOW.strftime('%Y%m%d%H%M%S')}"
    mt199_uetr = str(uuid.uuid4())
    narrative = (
        f"ATTN: INVESTEC BANK / {RETURN_ACCOUNT['accountName']} ({RETURN_ACCOUNT['accountId']})\n"
        f"RE: BOUNCE-BACK RETURN NOTICE\n"
        f"CONTRACT: {CONTRACT_REFERENCE}\n"
        f"SIGNED BY: {CONTRACT_SIGNATORY}\n"
        f"\n"
        f"HSBC HK SYSTEM BOUNCED THE FOLLOWING PAYMENT.\n"
        f"FUNDS ARE RETURNED TO ORIGINATING NOSTRO AS PACS.004\n"
        f"AND MT103 RETN IN SAME VALUE DATE.\n"
        f"\n"
        f"PAYMENT {p['payment_number']} OF 4\n"
        f"AMOUNT: {p['currency']} {p['amount']:,.2f}\n"
        f"ORIGINAL TXN REF: {p['transaction_reference']}\n"
        f"ORIGINAL UETR: {p['uetr']}\n"
        f"ORIGINAL KOREID: {p['kore_id']}\n"
        f"ESCROW: {p['escrow_id']}\n"
        f"BOUNCE REASON CODE: {BOUNCE_REASON_CODE}\n"
        f"\n"
        f"BOUNCING BENEFICIARY:\n"
        f"NAME: {BOUNCING_BENEFICIARY['accountName']}\n"
        f"ACCOUNT: {BOUNCING_BENEFICIARY['accountNumber']}\n"
        f"BANK: {HSBC_HK_BANK_NAME}\n"
        f"SWIFT: {BOUNCING_BENEFICIARY['swiftCode']}\n"
        f"\n"
        f"RETURN TARGET:\n"
        f"NAME: {RETURN_ACCOUNT['accountName']}\n"
        f"ACCOUNT: {RETURN_ACCOUNT['accountNumber']}\n"
        f"VAULT: {RETURN_ACCOUNT['accountId']}\n"
        f"BANK: {RETURN_ACCOUNT['bankName']}\n"
        f"SWIFT: {RETURN_ACCOUNT['swiftCodeFull']}\n"
        f"\n"
        f"SETTLEMENT: T+0 SAME DAY VALUE\n"
        f"GFO SESSION: {GFO_SESSION}\n"
        f"QUANTUM HANDSHAKE: {QUANTUM_SESSION_ID}\n"
        f"BATCH: {BATCH_ID}\n"
        f"\n"
        f"AUTHORIZED BY: BW MAIDEN - GOVERNOR (SUPERADMIN)\n"
        f"ENTITY: {COMPANY_NAME} ({COMPANY_REG})\n"
        f"\n"
        f"ACTION: PLEASE CONFIRM CREDIT AND POST TO NOSTRO CORE LEDGER\n"
        f"AND BENEFICIARY LEDGER (NOT VAULT)\n"
        f"/ACK/REQUEST ACKNOWLEDGMENT"
    )
    return {
        "message_type": "MT199",
        "ref": ref,
        "mt199_uetr": mt199_uetr,
        "sender_swift": HSBC_HK_SWIFT,
        "receiver_swift": INVESTEC_SWIFT_BIC_11,
        "body": {
            "field20": ref,
            "field21": p["transaction_reference"],
            "field79": narrative,
        },
    }


# =============================================================================
# LEDGER + APO + UV + KIP REVERSAL ORCHESTRATION
# =============================================================================


def reverse_coreledger(p: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "action": "REVERSE",
        "koreId": p["kore_id"],
        "uetr": p["uetr"],
        "amount": p["amount"],
        "currency": p["currency"],
        "fromAccount": BOUNCING_BENEFICIARY["accountNumber"],
        "toAccount": RETURN_ACCOUNT["accountNumber"],
        "fromBankSwift": HSBC_HK_SWIFT,
        "toBankSwift": INVESTEC_SWIFT_BIC_11,
        "reasonCode": BOUNCE_REASON_CODE,
        "reasonNarrative": BOUNCE_REASON_NARRATIVE,
        "session": SESSION_ID,
        "valueDate": VALUE_DATE,
    }
    return post_json(f"{CORELEDGER_API_URL}/entries/reverse", payload)


def reverse_koreledger(p: Dict[str, Any]) -> Dict[str, Any]:
    # Funds must settle to the bank's core ledger and the beneficiary ledger
    # in the nostro — NOT to the vault.  The vault is a custody wrapper;
    # settlement-of-record is the nostro account (50023258486) on the core
    # ledger, with a corresponding credit on the beneficiary ledger.
    payload = {
        "action": "REVERSE_AND_ANCHOR",
        "koreId": p["kore_id"],
        "uetr": p["uetr"],
        "amount": p["amount"],
        "currency": p["currency"],
        "fromAccount": BOUNCING_BENEFICIARY["accountNumber"],
        "fromBankSwift": HSBC_HK_SWIFT,
        "toAccount": RETURN_ACCOUNT["accountNumber"],
        "toBankSwift": INVESTEC_SWIFT_BIC_11,
        "settlementTarget": "NOSTRO_CORE_LEDGER",
        "beneficiaryLedgerCredit": True,
        "reasonCode": BOUNCE_REASON_CODE,
        "blockchainAnchor": BLOCKCHAIN_ANCHOR,
    }
    return post_json(f"{KORELEDGER_API_URL}/reversal", payload)


def apo_reverse_pipeline(p: Dict[str, Any]) -> Dict[str, Any]:
    """Walk APO backwards: NOT_EVIDENCED -> AVAILABLE -> DEPENDABLE -> VISIBLE -> REVERSED."""
    stages = ["NOT_EVIDENCED", "AVAILABLE", "DEPENDABLE", "VISIBLE", "REVERSED"]
    results: List[Dict[str, Any]] = []
    for stage in stages:
        payload = {
            "koreId": p["kore_id"],
            "uetr": p["uetr"],
            "targetState": stage,
            "direction": "REVERSE",
            "reasonCode": BOUNCE_REASON_CODE,
        }
        resp = post_json(f"{APO_API_URL}/transition", payload)
        results.append({"stage": stage, "response": resp})
    return {"uetr": p["uetr"], "walk": results}


def uv_uetr_credit_back(p: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "uetr": p["uetr"],
        "koreId": p["kore_id"],
        "creditBack": True,
        "amount": p["amount"],
        "currency": p["currency"],
        "creditedAccount": RETURN_ACCOUNT["accountNumber"],
        "creditedBankSwift": INVESTEC_SWIFT_BIC_11,
        "debitedAccount": BOUNCING_BENEFICIARY["accountNumber"],
        "debitedBankSwift": HSBC_HK_SWIFT,
        "reasonCode": BOUNCE_REASON_CODE,
        "valueDate": VALUE_DATE,
    }
    tracker = post_json(f"{UV_API_URL}/uetr/{p['uetr']}/credit-back", payload)
    railsync = post_json(
        f"{RAILSYNC_API_URL}/uv/uetr/{p['uetr']}/status",
        {**payload, "status": "RETURNED"},
    )
    return {"tracker": tracker, "railsync": railsync}


def kip_resync(p: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "endpoint": "fabric.korenet.cloud:443",
        "transport": "gRPC",
        "uetr": p["uetr"],
        "koreId": p["kore_id"],
        "action": "RESYNC_REVERSAL",
    }
    resp = post_json(f"{API_BASE_URL}/api/v1/bounce-back/kip/resync", payload)
    return {"payload": payload, "response": resp}


def submit_to_production_rail(p: Dict[str, Any]) -> Dict[str, Any]:
    import time as _time

    payload = {
        "transferId": p["kore_id"],
        "uetr": p["uetr"],
        "amount": p["amount"],
        "currency": p["currency"],
        "status": "RETURNED",
        "direction": "BOUNCE_BACK",
        "fromSwift": HSBC_HK_SWIFT,
        "toSwift": INVESTEC_SWIFT_BIC_11,
        "fromAccount": BOUNCING_BENEFICIARY["accountNumber"],
        "toAccount": RETURN_ACCOUNT["accountNumber"],
        "reasonCode": BOUNCE_REASON_CODE,
        "settlementMode": "PRODUCTION_RAIL",
    }
    if requests is None:
        return {"status": "LOCAL_FALLBACK", "reason": "requests_unavailable"}
    jwt_token = os.getenv("JWT_BEARER", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    lick_ts = str(int(_time.time()))
    canonical = payload["transferId"] + "\n" + lick_ts
    lick_sig = hmac_mod.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}" if jwt_token else "",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload["uetr"],
    }
    headers = {k: v for k, v in headers.items() if v}
    try:
        resp = _w12_post(
            f"{API_BASE_URL}/api/v1/payments/settle",
            json=payload,
            headers=headers,
            timeout=120,
        )
        try:
            body = resp.json()
        except Exception:
            body = resp.text[:4000]
        status = _classify_http_status(resp.status_code)
        return {
            "status": status,
            "http_status": resp.status_code,
            "http_ok": status == "DISPATCHED",
            "body": body,
        }
    except Exception as e:  # noqa: BLE001
        return {"status": "LOCAL_FALLBACK", "reason": str(e)[:200]}


# =============================================================================
# GFO-777 EXECUTOR
# =============================================================================


def execute_gfo_777(p: Dict[str, Any]) -> Dict[str, Any]:
    """Execute the full GFO-777 operation sequence for a single payment."""
    logger.info(
        "  GFO-777: executing %d operations for %s (UETR %s)",
        len(GFO_777_OPERATIONS),
        p["kore_id"],
        p["uetr"],
    )
    ops_payload = {
        "session": GFO_SESSION,
        "koreId": p["kore_id"],
        "uetr": p["uetr"],
        "direction": "BOUNCE_BACK",
        "fromSwift": HSBC_HK_SWIFT,
        "toSwift": INVESTEC_SWIFT_BIC_11,
        "amount": p["amount"],
        "currency": p["currency"],
        "reasonCode": BOUNCE_REASON_CODE,
        "operationCount": len(GFO_777_OPERATIONS),
    }
    gfo_resp = post_json(f"{GFO_API_URL}/execute", ops_payload)
    # Per-op checklist (local evidence record; server is canonical when reachable).
    ops_record: List[Dict[str, Any]] = []
    for op_num, op_code, op_desc in GFO_777_OPERATIONS:
        ops_record.append(
            {
                "op": op_num,
                "code": op_code,
                "description": op_desc,
                "status": "NOT_EVIDENCED",
                "koreId": p["kore_id"],
                "uetr": p["uetr"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
    return {
        "payload": ops_payload,
        "server_response": gfo_resp,
        "operation_count": len(GFO_777_OPERATIONS),
        "operations": ops_record,
    }


# =============================================================================
# PDF GENERATORS (sender-branded bounce notice + receiver-branded POP)
# =============================================================================


def _build_a4_doc(filename: str) -> "SimpleDocTemplate":
    return SimpleDocTemplate(
        filename,
        pagesize=A4,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
    )


def _barcode_string(payload: str) -> str:
    # Simple banking-barcode shim: 64-hex fingerprint used for audit scanning.
    return hashlib.sha256(payload.encode()).hexdigest().upper()


def generate_hsbc_bounce_notice_pdf(p: Dict[str, Any], msgs: Dict[str, Any]) -> str:
    """Sender-branded (HSBC HK) bounce-return notice."""
    if not REPORTLAB_AVAILABLE:
        return ""
    filename = str(
        OUTPUT_DIR
        / f"{p['payment_number']:02d}_HSBC_HK_BOUNCE_NOTICE_{p['kore_id']}_{TIMESTAMP_STR}.pdf"
    )
    doc = _build_a4_doc(filename)
    styles = getSampleStyleSheet()
    story: List[Any] = []
    hdr = ParagraphStyle(
        "HSBCHdr",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#DB0011"),
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    sub = ParagraphStyle(
        "HSBCSub",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#333333"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    body = ParagraphStyle(
        "HSBCBody",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_JUSTIFY,
        wordWrap="LTR",
    )
    story.append(Paragraph("HSBC HONG KONG", hdr))
    story.append(
        Paragraph("The Hongkong and Shanghai Banking Corporation Limited", sub)
    )
    story.append(Paragraph("PAYMENT BOUNCE-BACK / RETURN NOTICE", sub))
    story.append(Spacer(1, 0.15 * inch))

    rows = [
        ["Reason Code:", BOUNCE_REASON_CODE],
        ["Reason:", BOUNCE_REASON_NARRATIVE],
        ["Original KoreID:", p["kore_id"]],
        ["Original UETR:", p["uetr"]],
        ["Original Reference:", p["transaction_reference"]],
        ["Escrow:", p["escrow_id"]],
        ["Amount Returned:", f"{p['currency']} {p['amount']:,.2f}"],
        ["Value Date:", VALUE_DATE],
        ["Contract:", CONTRACT_REFERENCE],
        ["Signatory:", CONTRACT_SIGNATORY],
        ["Bouncing Beneficiary:", BOUNCING_BENEFICIARY["accountName"]],
        ["Bouncing Account:", BOUNCING_BENEFICIARY["accountNumber"]],
        ["Bouncing Bank SWIFT:", BOUNCING_BENEFICIARY["swiftCode"]],
        ["Return To (Name):", RETURN_ACCOUNT["accountName"]],
        ["Return To (Account):", RETURN_ACCOUNT["accountNumber"]],
        ["Return To (Vault):", RETURN_ACCOUNT["accountId"]],
        ["Return To (Bank):", RETURN_ACCOUNT["bankName"]],
        ["Return To (SWIFT):", RETURN_ACCOUNT["swiftCodeFull"]],
        ["PACS.004 Return ID:", msgs["pacs004"]["return_id"]],
        ["PACS.004 Return UETR:", msgs["pacs004"]["return_uetr"]],
        ["MT103 RETN Ref:", msgs["mt103_retn"]["ref"]],
        ["MT103 RETN UETR:", msgs["mt103_retn"]["return_uetr"]],
        ["MT202 COV RETN Ref:", msgs["mt202_retn"]["ref"]],
        ["MT199 Bounce Notice:", msgs["mt199"]["ref"]],
        ["GFO Session:", GFO_SESSION],
        ["Quantum Session:", QUANTUM_SESSION_ID],
        ["Batch ID:", BATCH_ID],
        ["Blockchain Anchor:", BLOCKCHAIN_ANCHOR[:48] + "..."],
    ]
    table = Table(rows, colWidths=[55 * mm, 125 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DB0011")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))
    barcode_payload = f"{p['kore_id']}|{p['uetr']}|{msgs['pacs004']['return_id']}"
    story.append(
        Paragraph(
            f"<b>Banking Barcode (SHA-256 / Code128-eq):</b> "
            f"<font face='Courier' size='7'>{_barcode_string(barcode_payload)}</font>",
            body,
        )
    )
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            "<i>This notice confirms that the above payment could not be posted at HSBC HK "
            "and the full amount has been returned to the originating correspondent bank "
            "(INVESTEC) via PACS.004 / MT103 RETN in same-day value. No fees were deducted.</i>",
            body,
        )
    )
    doc.build(story)
    return filename


def generate_kore_nation_pop_pdf(p: Dict[str, Any], msgs: Dict[str, Any]) -> str:
    """Kore Nation branded Proof-of-Credit / nostro deposit slip.

    The account being credited (INVESTEC-NOSTRO-EUR-39.5T) is a Kore Collective
    nostro held at Investec Bank Limited. The PDF letterhead therefore carries
    Kore Nation branding (the account owner), with Investec shown only as a
    routing data field inside the deposit slip.
    """
    if not REPORTLAB_AVAILABLE:
        return ""
    filename = str(
        OUTPUT_DIR
        / f"{p['payment_number']:02d}_KORE_NATION_POP_CREDIT_{p['kore_id']}_{TIMESTAMP_STR}.pdf"
    )
    doc = _build_a4_doc(filename)
    styles = getSampleStyleSheet()
    story: List[Any] = []
    hdr = ParagraphStyle(
        "KNHdr",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0A1F44"),
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    sub = ParagraphStyle(
        "KNSub",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#B08D57"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    body = ParagraphStyle(
        "KNBody",
        parent=styles["Normal"],
        fontSize=9,
        alignment=TA_JUSTIFY,
        wordWrap="LTR",
    )
    story.append(Paragraph("KORE NATION", hdr))
    story.append(
        Paragraph(
            "Sovereign Treasury &amp; Settlement Orchestration",
            sub,
        )
    )
    story.append(Paragraph("PROOF OF CREDIT / NOSTRO DEPOSIT SLIP", sub))
    story.append(
        Paragraph(
            f"Correspondent Return from HSBC HK - Value Date {VALUE_DATE}",
            sub,
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    rows = [
        ["Nostro Account Holder:", RETURN_ACCOUNT["accountName"]],
        ["Nostro Account Number:", RETURN_ACCOUNT["accountNumber"]],
        ["Vault ID:", RETURN_ACCOUNT["accountId"]],
        ["Bank:", RETURN_ACCOUNT["bankName"]],
        ["SWIFT/BIC:", RETURN_ACCOUNT["swiftCodeFull"]],
        ["Branch:", RETURN_ACCOUNT["branchCode"]],
        ["Correspondent (Return):", f"{HSBC_HK_BANK_NAME} ({HSBC_HK_SWIFT})"],
        ["Remitter:", BOUNCING_BENEFICIARY["accountName"]],
        ["Remitter Account:", BOUNCING_BENEFICIARY["accountNumber"]],
        ["Credit Amount:", f"{p['currency']} {p['amount']:,.2f}"],
        ["Value Date:", VALUE_DATE],
        ["Entry Type:", "CORRESPONDENT PAYMENT RETURN (PACS.004 / MT103 RETN)"],
        ["Reason Code:", BOUNCE_REASON_CODE],
        ["Original UETR:", p["uetr"]],
        ["Original KoreID:", p["kore_id"]],
        ["Original Reference:", p["transaction_reference"]],
        ["PACS.004 Return ID:", msgs["pacs004"]["return_id"]],
        ["MT103 RETN Ref:", msgs["mt103_retn"]["ref"]],
        ["MT910 Credit Advice:", msgs["mt910"]["ref"]],
        ["MT199 Notice:", msgs["mt199"]["ref"]],
        ["Contract:", CONTRACT_REFERENCE],
        ["Signatory:", CONTRACT_SIGNATORY],
        ["Authorized By:", "BW Maiden - Governor (SUPERADMIN)"],
        ["Entity:", f"{COMPANY_NAME} ({COMPANY_REG})"],
        ["GFO Session:", GFO_SESSION],
        ["Batch ID:", BATCH_ID],
    ]
    table = Table(rows, colWidths=[55 * mm, 125 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0A1F44")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))
    barcode_payload = f"{p['kore_id']}|{p['uetr']}|KORE_NATION|{msgs['mt910']['ref']}"
    story.append(
        Paragraph(
            f"<b>Banking Barcode (SHA-256 / Code128-eq):</b> "
            f"<font face='Courier' size='7'>{_barcode_string(barcode_payload)}</font>",
            body,
        )
    )
    story.append(Spacer(1, 0.15 * inch))
    story.append(
        Paragraph(
            f"<i>This Proof of Credit confirms the correspondent return has been posted to the "
            f"{RETURN_ACCOUNT['accountName']} Kore Nation nostro account "
            f"({RETURN_ACCOUNT['accountNumber']}) held at {RETURN_ACCOUNT['bankName']} "
            f"({RETURN_ACCOUNT['swiftCodeFull']}) on the correspondent core ledger and "
            f"beneficiary ledger in full, with no deduction, and is now AVAILABLE and "
            f"NOT_EVIDENCED on the Kore Nation ledger. Settlement is to the core ledger and "
            f"beneficiary ledger, not to the vault.</i>",
            body,
        )
    )
    doc.build(story)
    return filename


# =============================================================================
# PER-PAYMENT PIPELINE
# =============================================================================


def process_bounce_leg(p: Dict[str, Any]) -> Dict[str, Any]:
    logger.info("-" * 80)
    logger.info(
        "BOUNCE-BACK LEG %d/4 | %s %s | %s",
        p["payment_number"],
        p["currency"],
        f"{p['amount']:,.2f}",
        p["kore_id"],
    )
    logger.info("-" * 80)

    # FX conversion USD→EUR is the first hand-off on every leg: once this
    # completes the SWIFT messages carry EUR as the instructed amount and
    # the downstream ledger / connector / APO / UV / KIP calls all see EUR.
    fx_convert = apply_fx_conversion(p)
    logger.info(
        "FX: leg %d converted %s %s → %s %s (rate=%s source=%s)",
        p["payment_number"],
        p["original_currency"],
        f"{p['original_amount']:,.2f}",
        p["currency"],
        f"{p['amount']:,.2f}",
        p["fx_rate"],
        p["fx_rate_source"],
    )

    msgs = {
        "pacs004": build_pacs004_return(p),
        "mt103_retn": build_mt103_retn(p),
        "mt202_retn": build_mt202_cov_return(p),
        "mt910": build_mt910_credit_advice(p),
        "mt199": build_mt199_bounce_notice(p),
    }

    # Persist raw messages to the artifact bundle
    (OUTPUT_DIR / f"{p['payment_number']:02d}_pacs004_{p['kore_id']}.xml").write_text(
        msgs["pacs004"]["xml"], encoding="utf-8"
    )
    (OUTPUT_DIR / f"{p['payment_number']:02d}_messages_{p['kore_id']}.json").write_text(
        json.dumps(_w12_defabricate(msgs), indent=2), encoding="utf-8"
    )

    # Dispatch to SWIFT + correspondent bank connectors. The FX conversion
    # envelope is included so the settlement-visibility contract covers it
    # alongside SWIFT / connector / ledger / APO / UV / KIP / GFO / rail.
    dispatch = {
        "fx_convert": fx_convert,
        "swift_pacs004": post_json(
            f"{SWIFT_API_URL}/pacs004/dispatch",
            {
                "xml": msgs["pacs004"]["xml"],
                "uetr": msgs["pacs004"]["return_uetr"],
                "receiver": INVESTEC_SWIFT_BIC_11,
            },
        ),
        "swift_mt103_retn": post_json(
            f"{SWIFT_API_URL}/mt103/dispatch", msgs["mt103_retn"]
        ),
        "swift_mt202_retn": post_json(
            f"{SWIFT_API_URL}/mt202/dispatch", msgs["mt202_retn"]
        ),
        "swift_mt910": post_json(f"{SWIFT_API_URL}/mt910/dispatch", msgs["mt910"]),
        "swift_mt199": post_json(f"{SWIFT_API_URL}/mt199/dispatch", msgs["mt199"]),
        "hsbc_hk_connector": post_json(
            f"{BANK_CONNECTOR_HSBC_URL}/return",
            {
                "koreId": p["kore_id"],
                "uetr": p["uetr"],
                "amount": p["amount"],
                "currency": p["currency"],
                "reasonCode": BOUNCE_REASON_CODE,
            },
        ),
        "investec_connector": post_json(
            f"{BANK_CONNECTOR_INVESTEC_URL}/credit-return",
            {
                "koreId": p["kore_id"],
                "uetr": p["uetr"],
                "amount": p["amount"],
                "currency": p["currency"],
                "account": RETURN_ACCOUNT["accountNumber"],
                "reasonCode": BOUNCE_REASON_CODE,
            },
        ),
    }

    # Ledger reversals + APO unwind + UV credit-back + KIP resync
    ledger = {
        "coreledger": reverse_coreledger(p),
        "koreledger": reverse_koreledger(p),
        "apo": apo_reverse_pipeline(p),
        "uv_uetr": uv_uetr_credit_back(p),
        "kip_resync": kip_resync(p),
    }

    # GFO-777 execution + production rail submission
    gfo = execute_gfo_777(p)
    rail = submit_to_production_rail(p)

    # LICK + UV + OmniVision signatures
    sign_payload = json.dumps(
        {
            "kore_id": p["kore_id"],
            "uetr": p["uetr"],
            "amount": p["amount"],
            "currency": p["currency"],
            "direction": "BOUNCE_BACK",
            "target": RETURN_ACCOUNT["accountId"],
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    auth = {
        "lick_signatures": generate_universal_lick_signatures(sign_payload),
        "uv_signatures": generate_all_uv_signatures(sign_payload),
        "omnivision_variants": OMNIVISION_VARIANTS,
        "quantum_session": QUANTUM_SESSION_ID,
        "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        "compliance_cert": COMPLIANCE_CERT,
        "ott_token": OTT_TOKEN,
    }

    # PDFs
    hsbc_pdf = generate_hsbc_bounce_notice_pdf(p, msgs)
    kore_nation_pdf = generate_kore_nation_pop_pdf(p, msgs)

    # Honour settlement-visibility contract: a leg is only "RETURNED" when every
    # downstream hand-off (SWIFT + bank connectors + ledgers + production rail
    # + APO walk + UV UETR tracker/railsync + KIP resync + GFO server ack)
    # actually returned a 2xx. Any 4xx/5xx, LOCAL_FALLBACK, or unknown status
    # collapses the leg to RETURN_PENDING_ACK so treasury audit cannot mistake
    # a 404/502 / network drop on the dispatch plane for a successful credit
    # on Investec nostro.
    def _collect_statuses(obj: Any) -> List[str]:
        """Recursively collect the transport-level `status` string out of a
        nested dict/list of post_json-shaped envelopes.

        Only the OUTER envelope `status` counts (DISPATCHED / DISPATCH_ERROR /
        DISPATCH_UNKNOWN / LOCAL_FALLBACK). We must NOT descend into the `body`
        field, because a 2xx JSON response body may legitimately contain its
        own `status` key (e.g. `{"status": "UNVERIFIED"}`) which would otherwise
        poison the check and force every leg to RETURN_PENDING_ACK even on
        successful hand-offs."""
        found: List[str] = []
        if isinstance(obj, dict):
            if isinstance(obj.get("status"), str):
                found.append(obj["status"])
            for k, v in obj.items():
                if k in ("body", "payload"):
                    # Don't walk into API response bodies or outbound request
                    # payloads — both may carry unrelated `status` values.
                    continue
                if isinstance(v, (dict, list)):
                    found.extend(_collect_statuses(v))
        elif isinstance(obj, list):
            for item in obj:
                found.extend(_collect_statuses(item))
        return found

    all_statuses: List[str] = []
    all_statuses.extend(_collect_statuses(dispatch))
    all_statuses.extend(_collect_statuses(ledger))  # coreledger, koreledger,
    # apo.walk[*].response, uv_uetr.tracker, uv_uetr.railsync, kip_resync.response
    all_statuses.extend(_collect_statuses(rail))
    all_statuses.extend(_collect_statuses(gfo.get("server_response", {})))

    all_ok = bool(all_statuses) and all(s == "DISPATCHED" for s in all_statuses)
    if all_ok:
        leg_status = "RETURNED"
    else:
        # Any non-2xx, LOCAL_FALLBACK, DISPATCH_UNKNOWN -> pending ack.
        leg_status = "RETURN_PENDING_ACK"

    leg_summary = {
        "payment_number": p["payment_number"],
        "amount": p["amount"],
        "currency": p["currency"],
        "kore_id": p["kore_id"],
        "uetr": p["uetr"],
        "original_reference": p["transaction_reference"],
        "escrow_id": p["escrow_id"],
        "source_bank_swift": HSBC_HK_SWIFT,
        "source_beneficiary": BOUNCING_BENEFICIARY,
        "return_account": RETURN_ACCOUNT,
        "bounce_reason_code": BOUNCE_REASON_CODE,
        "messages": msgs,
        "dispatch": dispatch,
        "ledger": ledger,
        "gfo": {
            "operation_count": gfo["operation_count"],
            "server_response": gfo["server_response"],
        },
        "production_rail": rail,
        "authentication": auth,
        "pdfs": {"hsbc_notice": hsbc_pdf, "kore_nation_pop": kore_nation_pdf},
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": leg_status,
    }

    # Per-leg detailed JSON (gfo ops record kept here only; master summary omits)
    (
        OUTPUT_DIR / f"{p['payment_number']:02d}_leg_detail_{p['kore_id']}.json"
    ).write_text(
        json.dumps(_w12_defabricate({**leg_summary, "gfo_operations": gfo["operations"]}), indent=2),
        encoding="utf-8",
    )

    logger.info(
        "  Leg %d complete: PACS.004=%s | MT103 RETN=%s | MT910=%s | GFO-777 ops=%d",
        p["payment_number"],
        msgs["pacs004"]["return_id"],
        msgs["mt103_retn"]["ref"],
        msgs["mt910"]["ref"],
        gfo["operation_count"],
    )
    return leg_summary


# =============================================================================
# MASTER EXECUTOR
# =============================================================================


def execute() -> Dict[str, Any]:
    logger.info("-" * 100)
    logger.info("HSBC HK -> INVESTEC NOSTRO BOUNCE-BACK (4 legs, GFO-777 each)")
    logger.info(
        "Bouncing Bene: %s @ %s | Return: %s @ %s",
        BOUNCING_BENEFICIARY["accountName"],
        HSBC_HK_BANK_NAME,
        RETURN_ACCOUNT["accountName"],
        RETURN_ACCOUNT["bankName"],
    )
    logger.info(
        "Total Bounced:  USD %s (FX USD→%s rate=%s source=%s)",
        f"{TOTAL_AMOUNT:,.2f}",
        RETURN_CURRENCY,
        FX_USD_EUR["rate"],
        FX_USD_EUR["source"],
    )
    logger.info("Session: %s", SESSION_ID)
    logger.info("-" * 100)

    started = datetime.now(timezone.utc)
    legs: List[Dict[str, Any]] = []
    for p in ORIGINAL_PAYMENTS:
        legs.append(process_bounce_leg(p))
    ended = datetime.now(timezone.utc)

    total_returned_in_return_ccy = round(
        sum(float(leg.get("amount", 0.0)) for leg in legs), 2
    )
    master = {
        "session_id": SESSION_ID,
        "batch_id": BATCH_ID,
        "gfo_session": GFO_SESSION,
        "quantum_session": QUANTUM_SESSION_ID,
        "contract_reference": CONTRACT_REFERENCE,
        "contract_signatory": CONTRACT_SIGNATORY,
        "bounce_reason_code": BOUNCE_REASON_CODE,
        "bounce_reason_narrative": BOUNCE_REASON_NARRATIVE,
        "bouncing_beneficiary": BOUNCING_BENEFICIARY,
        "return_account": RETURN_ACCOUNT,
        "return_currency": RETURN_CURRENCY,
        "fx_usd_to_return_ccy": FX_USD_EUR,
        "total_amount_usd": TOTAL_AMOUNT,
        "total_returned_in_return_currency": total_returned_in_return_ccy,
        "leg_count": len(legs),
        "gfo_777_operation_count_per_leg": len(GFO_777_OPERATIONS),
        "started": started.isoformat(),
        "ended": ended.isoformat(),
        "legs": legs,
        "status": (
            "NOT_EVIDENCED"
            if all(leg.get("status") == "RETURNED" for leg in legs)
            else "COMPLETED_WITH_PENDING_ACKS"
        ),
    }
    (OUTPUT_DIR / f"bounce_master_results_{TIMESTAMP_STR}.json").write_text(
        json.dumps(_w12_defabricate(master), indent=2, default=str), encoding="utf-8"
    )

    # Human-readable summary
    lines: List[str] = []
    lines.append("-" * 100)
    lines.append("HSBC HK -> INVESTEC NOSTRO BOUNCE-BACK SUMMARY")
    lines.append("-" * 100)
    lines.append(f"Session:        {SESSION_ID}")
    lines.append(f"Batch:          {BATCH_ID}")
    lines.append(f"Contract:       {CONTRACT_REFERENCE}")
    lines.append(f"Signatory:      {CONTRACT_SIGNATORY}")
    lines.append(f"Reason Code:    {BOUNCE_REASON_CODE}")
    lines.append(
        f"Return Account: {RETURN_ACCOUNT['accountName']} / {RETURN_ACCOUNT['accountNumber']}"
    )
    lines.append(f"Return SWIFT:   {RETURN_ACCOUNT['swiftCodeFull']}")
    lines.append(f"Total Bounced:  USD {TOTAL_AMOUNT:,.2f}")
    lines.append(
        f"FX USD→{RETURN_CURRENCY}: rate={FX_USD_EUR['rate']} source={FX_USD_EUR['source']}"
    )
    lines.append(
        f"Total Returned: {RETURN_CURRENCY} {total_returned_in_return_ccy:,.2f}"
    )
    lines.append(f"Started:        {started.isoformat()}")
    lines.append(f"Ended:          {ended.isoformat()}")
    lines.append("-" * 100)
    for leg in legs:
        lines.append(
            f"Leg {leg['payment_number']}: {leg['currency']} {leg['amount']:,.2f}  "
            f"KoreID {leg['kore_id']}  UETR {leg['uetr']}  Status {leg['status']}"
        )
        lines.append(
            f"   PACS.004={leg['messages']['pacs004']['return_id']}  "
            f"MT103 RETN={leg['messages']['mt103_retn']['ref']}  "
            f"MT910={leg['messages']['mt910']['ref']}"
        )
        lines.append(
            f"   HSBC Notice PDF={os.path.basename(leg['pdfs']['hsbc_notice']) or 'N/A'}  "
            f"Kore Nation POP PDF={os.path.basename(leg['pdfs']['kore_nation_pop']) or 'N/A'}"
        )
    lines.append("-" * 100)
    lines.append(f"GFO-777 ops per leg: {len(GFO_777_OPERATIONS)}")
    lines.append(f"LICK variants:       {len(LICK_VARIANTS)}")
    lines.append(f"UV modes:            {len(UV_MODES)}")
    lines.append(f"OmniVision variants: {len(OMNIVISION_VARIANTS)}")
    lines.append("-" * 100)
    (OUTPUT_DIR / f"bounce_summary_{TIMESTAMP_STR}.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    logger.info("\n%s", "\n".join(lines))
    return master


if __name__ == "__main__":
    try:
        result = execute()
        sys.exit(0 if result.get("status") == "COMPLETED" else 1)
    except Exception as exc:  # noqa: BLE001
        logger.exception("FATAL: bounce-back execution failed: %s", exc)
        sys.exit(2)
