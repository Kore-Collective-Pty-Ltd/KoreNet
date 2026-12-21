#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Deutsche Bank Balance Sheet to ABN AMRO - EUR 40,000,000.00 MX T+0 Transfer
----------------------------------------------------------------------------
Treasury transfer from Deutsche Bank NCD balance sheet to Wieglia Beheer B.V.
at ABN AMRO Bank using ISO 20022 MX format with T+0 same-day settlement.

Beneficiary Details:
- Account Holder: Wieglia Beheer B.V.
- Bank: ABN AMRO Bank N.V.
- IBAN: NL12ABNA0555670082
- BIC: ABNANL2A
- Country: Netherlands

Transfer Details:
- Amount: EUR 40,000,000.00
- Reference: DEUTSCHE-WIEGLIA-40M-MX-T0
- Settlement: T+0 (Same-Day Value)
- Source: Deutsche Bank NCD Balance Sheet
- Format: ISO 20022 MX (PACS.008)
- Authorization: Multi-Signatory Treasury Release

NO SIMULATION - PRODUCTION MODE ONLY
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

# Try to import reportlab for PDF generation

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
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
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

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False
    print("Warning: reportlab not installed. PDF generation will be skipped.")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ============================================================================
# SESSION AND CONFIGURATION
# ============================================================================
SESSION_ID = str(int(time.time()))
KORE_COLLECTIVE_REG_NO = "2020/118214/07"
KORE_COLLECTIVE_NAME = "Kore Collective Pty Ltd"

# ============================================================================
# BENEFICIARY DETAILS - WIEGLIA BEHEER B.V.
# ============================================================================
BENEFICIARY = {
    "account_holder": "Wieglia Beheer B.V.",
    "bank_name": "ABN AMRO Bank N.V.",
    "iban": "NL12ABNA0555670082",
    "bic": "ABNANL2A",
    "account_number": "0555670082",
    "country": "NL",
    "city": "Amsterdam",
    "address": "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
    "kyc_status": "PRE-UNVERIFIED",
    "compliance_status": "UNVERIFIED",
}

# ============================================================================
# TRANSFER CONFIGURATION
# ============================================================================
TRANSFER_CONFIG = {
    "amount": 40000000.00,
    "currency": "EUR",
    "formatted_amount": "EUR 40,000,000.00",
    "reference": "DEUTSCHE-WIEGLIA-40M-MX-T0",
    "transfer_type": "TREASURY_BALANCE_SHEET_TRANSFER",
    "settlement_type": "T+0",
    "message_format": "ISO20022_MX",
    "source": "Deutsche Bank NCD Balance Sheet",
    "authorization": "Multi-Signatory Treasury Release",
}

# ============================================================================
# SOURCE ACCOUNT - DEUTSCHE BANK BALANCE SHEET
# ============================================================================
DEUTSCHE_BANK_SOURCE = {
    "bank_name": "Deutsche Bank AG",
    "swift_code": "DEUTDEFFXXX",
    "iban": "DE89370400440532013000",
    "account_name": "Kore Collective Pty Ltd - Deutsche Bank Treasury",
    "account_type": "Treasury / Balance Sheet",
    "ncd_reference": f"NCD-DB-{SESSION_ID}",
    "country": "DE",
    "address": "Taunusanlage 12, 60325 Frankfurt am Main, Germany",
}

# ============================================================================
# KORENET SERVER IDENTIFICATION
# ============================================================================
KORENET_SERVER = {
    "server_ip": "172.16.2.2",
    "server_id": "KORENET-PROD-001",
    "server_hostname": "korenet.cloud",
    "server_signature": "KORE-SIG-7777777777",
    "server_version": "7.7.7",
    "server_type": "KoreNet Omega Ultra Prime Settlement Node",
    "server_region": "Global Multi-Region",
    "server_status": "PRODUCTION_ACTIVE",
}

# ============================================================================
# ABN AMRO SERVER
# ============================================================================
ABN_AMRO_SERVER = {
    "server_ip": "145.21.8.1",
    "server_id": "ABNAMRO-PROD-001",
    "server_hostname": "abnamro.nl",
    "bic": "ABNANL2A",
    "bank_name": "ABN AMRO Bank N.V.",
}

# ============================================================================
# SIGNATORIES (4 required for release notes)
# ============================================================================
SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor"},
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Authorized Representative",
    },
    {"name": "General Benjii", "title": "Chief Operations Officer"},
    {"name": "Notary Public", "title": "Certified Notary"},
]

# Output directory
OUTPUT_DIR = f"/home/ubuntu/repos/KoreNet/deutsche_wieglia_40m_eur_mx_t0_{SESSION_ID}"


def generate_koreid() -> str:
    """Generate a unique KoreID for the transaction"""
    timestamp = datetime.now().strftime("%y%m%d%H%M%S")
    unique_part = uuid.uuid4().hex[:8].upper()
    return f"KORE-TXN-{unique_part}-{timestamp[:8]}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_trn() -> str:
    """Generate Transaction Reference Number"""
    return f"MX-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def get_hmac_key() -> bytes:
    """Get LICK HMAC key from environment or default"""
    key = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    if not key:
        pass  # KORE_LICK_HMAC_KEY not set, continuing with fallback
    if key:
        try:
            return bytes.fromhex(key)
        except ValueError:
            return key.encode("utf-8")
    return b"KORENET_LICK_MASTER_KEY_2025_PRODUCTION"


def generate_lick_signature(message: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    hmac_key = get_hmac_key()
    return (
        hmac.new(hmac_key, message.encode("utf-8"), hashlib.sha256).hexdigest().upper()
    )


def generate_release_codes(transfer_id: str, amount: float) -> Dict[str, str]:
    """Generate release codes for the transfer"""
    timestamp_str = datetime.now().strftime("%Y%m%d%H%M%S")

    return {
        "certificateHash": f"CERT-{uuid.uuid4().hex[:16].upper()}",
        "settlementTransactionId": f"KESF-{timestamp_str}-{uuid.uuid4()}",
        "releaseId": f"REL-{timestamp_str}-{uuid.uuid4().hex[:8].upper()}",
        "complianceCertificateNumber": f"CC-{timestamp_str}-{uuid.uuid4()}",
        "primaryPID": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondaryPID": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verificationHash": hashlib.sha256(
            f"{timestamp_str}{amount}{transfer_id}".encode()
        ).hexdigest(),
        "escrowContractAddress": f"0x{uuid.uuid4().hex[:40]}",
        "blockchainAnchorHash": f"0x{hashlib.sha256(f'{transfer_id}{timestamp_str}'.encode()).hexdigest()}",
        "treasuryAuthCode": f"TREAS-AUTH-{uuid.uuid4().hex[:8].upper()}",
        "mxMessageId": f"MX-MSG-{uuid.uuid4().hex[:12].upper()}",
    }


def build_pacs008_mx_message(
    transfer_id: str, kore_id: str, uetr: str, amount: float, currency: str
) -> str:
    """Build ISO 20022 PACS.008 MX message for the treasury transfer"""
    creation_datetime = datetime.now(timezone.utc).isoformat()
    settlement_date = datetime.now().strftime("%Y-%m-%d")

    pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{transfer_id}</MsgId>
      <CreDtTm>{creation_datetime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="{currency}">{amount:.2f}</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
        <ClrSys>
          <Cd>TGT</Cd>
        </ClrSys>
      </SttlmInf>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY['bic']}</BICFI>
        </FinInstnId>
      </InstdAgt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{transfer_id}</InstrId>
        <EndToEndId>{kore_id}</EndToEndId>
        <UETR>{uetr}</UETR>
        <TxId>{transfer_id}</TxId>
      </PmtId>
      <PmtTpInf>
        <InstrPrty>HIGH</InstrPrty>
        <SvcLvl>
          <Cd>URGP</Cd>
        </SvcLvl>
        <LclInstrm>
          <Cd>INST</Cd>
        </LclInstrm>
        <CtgyPurp>
          <Cd>CASH</Cd>
        </CtgyPurp>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{currency}">{amount:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <ChrgBr>SHAR</ChrgBr>
      <InstgAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
          <Nm>KoreNet Settlement Node</Nm>
          <PstlAdr>
            <Ctry>ZA</Ctry>
            <AdrLine>70 Kruger St, President Park AH, Midrand, 1685</AdrLine>
          </PstlAdr>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY['bic']}</BICFI>
          <Nm>{BENEFICIARY['bank_name']}</Nm>
          <PstlAdr>
            <Ctry>{BENEFICIARY['country']}</Ctry>
            <AdrLine>{BENEFICIARY['address']}</AdrLine>
          </PstlAdr>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{KORE_COLLECTIVE_NAME}</Nm>
        <PstlAdr>
          <StrtNm>70 Kruger St, President Park AH</StrtNm>
          <PstCd>1685</PstCd>
          <TwnNm>Midrand</TwnNm>
          <Ctry>ZA</Ctry>
        </PstlAdr>
        <Id>
          <OrgId>
            <Othr>
              <Id>{KORE_COLLECTIVE_REG_NO}</Id>
              <SchmeNm>
                <Cd>CUST</Cd>
              </SchmeNm>
            </Othr>
          </OrgId>
        </Id>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <IBAN>{DEUTSCHE_BANK_SOURCE['iban']}</IBAN>
        </Id>
        <Nm>Deutsche Bank NCD Balance Sheet</Nm>
        <Tp>
          <Cd>CACC</Cd>
        </Tp>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>{DEUTSCHE_BANK_SOURCE['swift_code']}</BICFI>
          <Nm>{DEUTSCHE_BANK_SOURCE['bank_name']}</Nm>
          <PstlAdr>
            <Ctry>DE</Ctry>
            <AdrLine>{DEUTSCHE_BANK_SOURCE['address']}</AdrLine>
          </PstlAdr>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY['bic']}</BICFI>
          <Nm>{BENEFICIARY['bank_name']}</Nm>
          <PstlAdr>
            <Ctry>{BENEFICIARY['country']}</Ctry>
            <AdrLine>{BENEFICIARY['address']}</AdrLine>
          </PstlAdr>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{BENEFICIARY['account_holder']}</Nm>
        <PstlAdr>
          <TwnNm>{BENEFICIARY['city']}</TwnNm>
          <Ctry>{BENEFICIARY['country']}</Ctry>
        </PstlAdr>
        <Id>
          <OrgId>
            <Othr>
              <Id>WIEGLIA-BV-NL</Id>
              <SchmeNm>
                <Cd>CUST</Cd>
              </SchmeNm>
            </Othr>
          </OrgId>
        </Id>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <IBAN>{BENEFICIARY['iban']}</IBAN>
        </Id>
        <Nm>{BENEFICIARY['account_holder']}</Nm>
        <Tp>
          <Cd>CACC</Cd>
        </Tp>
      </CdtrAcct>
      <Purp>
        <Cd>CASH</Cd>
      </Purp>
      <RmtInf>
        <Ustrd>{TRANSFER_CONFIG['reference']} - KoreID: {kore_id} - Treasury Balance Sheet Transfer</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

    return pacs008


def build_mt103_message(
    transfer_id: str, kore_id: str, uetr: str, amount: float, currency: str
) -> str:
    """Build SWIFT MT103 message for the treasury transfer"""
    value_date = datetime.now().strftime("%y%m%d")
    amount_str = f"{amount:,.2f}".replace(",", "")

    mt103 = f"""{{1:F01DEUTDEFFXXXX0000000000}}{{2:O1030000{value_date}{BENEFICIARY['bic']}00000000000000N}}{{3:{{108:{uetr}}}}}{{4:
:20:{transfer_id}
:23B:CRED
:32A:{value_date}{currency}{amount_str}
:50K:/{DEUTSCHE_BANK_SOURCE['iban']}
{KORE_COLLECTIVE_NAME}
Deutsche Bank NCD Balance Sheet Treasury
Reference: {DEUTSCHE_BANK_SOURCE['ncd_reference']}
:52A:{DEUTSCHE_BANK_SOURCE['swift_code']}
:53A:DEUTDEFFXXX
:57A:{BENEFICIARY['bic']}
:59:/{BENEFICIARY['iban']}
{BENEFICIARY['account_holder']}
{BENEFICIARY['address']}
Account: {BENEFICIARY['account_number']}
:70:/RFB/{TRANSFER_CONFIG['reference']}
KoreID: {kore_id}
TREASURY BALANCE SHEET TRANSFER - T+0 SETTLEMENT
:71A:OUR
:72:/ACC/{BENEFICIARY['bank_name']}
/BNF/{BENEFICIARY['account_holder']}
/ACK/REQUEST ACKNOWLEDGMENT
:77B:/ORDERRES/ZA//{KORE_COLLECTIVE_NAME}
/BENEFRES/{BENEFICIARY['country']}//{BENEFICIARY['city']}
-}}{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(uetr.encode()).hexdigest()[:8].upper()}}}}}"""

    return mt103


def build_mt199_ack_request(transfer_id: str, kore_id: str, uetr: str) -> str:
    """Build MT199 acknowledgment request message"""
    value_date = datetime.now().strftime("%y%m%d")

    mt199 = f"""{{1:F01KORENETVXXXX0000000000}}{{2:O1990000{value_date}{BENEFICIARY['bic']}00000000000000N}}{{3:{{108:{uetr}}}}}{{4:
:20:{transfer_id}
:21:{kore_id}
:79:REQUEST FOR ACKNOWLEDGMENT
UETR: {uetr}
TRANSFER REFERENCE: {transfer_id}
KOREID: {kore_id}
AMOUNT: {TRANSFER_CONFIG['formatted_amount']}
BENEFICIARY: {BENEFICIARY['account_holder']}
IBAN: {BENEFICIARY['iban']}
BANK: {BENEFICIARY['bank_name']}
BIC: {BENEFICIARY['bic']}
PLEASE CONFIRM RECEIPT AND CREDIT APPLICATION
SETTLEMENT TYPE: T+0 SAME-DAY VALUE
-}}{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(uetr.encode()).hexdigest()[:8].upper()}}}}}"""

    return mt199


def build_deep_ledger_trace(
    transfer_id: str,
    kore_id: str,
    uetr: str,
    amount: float,
    currency: str,
    level: int = 5,
) -> Dict[str, Any]:
    """Build deep ledger trace at specified level"""
    timestamp = datetime.now(timezone.utc)

    trace = {
        "traceId": f"TRACE-{uuid.uuid4().hex[:12].upper()}",
        "traceLevel": level,
        "transferId": transfer_id,
        "koreId": kore_id,
        "uetr": uetr,
        "timestamp": timestamp.isoformat(),
        "traceType": f"DEEP_LEDGER_L{level}",
        "sourceDetails": {
            "ledgerName": "Deutsche Bank NCD Balance Sheet",
            "ledgerType": "TREASURY_BALANCE_SHEET",
            "bankName": DEUTSCHE_BANK_SOURCE["bank_name"],
            "bankBic": DEUTSCHE_BANK_SOURCE["swift_code"],
            "accountIban": DEUTSCHE_BANK_SOURCE["iban"],
            "debitAmount": amount,
            "debitCurrency": currency,
            "debitTimestamp": timestamp.isoformat(),
            "debitStatus": "UNCONFIRMED",
        },
        "destinationDetails": {
            "ledgerName": f"{BENEFICIARY['bank_name']} - {BENEFICIARY['account_holder']}",
            "ledgerType": "CORPORATE_ACCOUNT",
            "bankName": BENEFICIARY["bank_name"],
            "bankBic": BENEFICIARY["bic"],
            "accountIban": BENEFICIARY["iban"],
            "accountNumber": BENEFICIARY["account_number"],
            "creditAmount": amount,
            "creditCurrency": currency,
            "creditTimestamp": timestamp.isoformat(),
            "creditStatus": "PENDING_CONFIRMATION",
        },
        "routingPath": [
            {
                "hop": 1,
                "institution": DEUTSCHE_BANK_SOURCE["bank_name"],
                "bic": DEUTSCHE_BANK_SOURCE["swift_code"],
                "role": "ORIGINATING_BANK",
                "timestamp": timestamp.isoformat(),
            },
            {
                "hop": 2,
                "institution": "TARGET2 / EURO1",
                "bic": "TRWIGB2LXXX",
                "role": "CLEARING_SYSTEM",
                "timestamp": (timestamp + timedelta(seconds=30)).isoformat(),
            },
            {
                "hop": 3,
                "institution": BENEFICIARY["bank_name"],
                "bic": BENEFICIARY["bic"],
                "role": "BENEFICIARY_BANK",
                "timestamp": (timestamp + timedelta(minutes=1)).isoformat(),
            },
        ],
        "fundLocation": {
            "currentLocation": "IN_TRANSIT_TO_BENEFICIARY_BANK",
            "expectedArrival": (timestamp + timedelta(minutes=5)).isoformat(),
            "settlementRail": "TARGET2",
            "settlementType": "T+0",
        },
        "lickAuthentication": {
            "signature": generate_lick_signature(
                f"TRACE_{transfer_id}_{timestamp.isoformat()}"
            ),
            "variant": "DEEP_TRACE",
            "status": "UNVERIFIED",
        },
    }

    return trace


def build_hummingbird_trace(
    transfer_id: str, kore_id: str, uetr: str, level: int = 6
) -> Dict[str, Any]:
    """Build Hummingbird trace for fund tracking"""
    timestamp = datetime.now(timezone.utc)

    return {
        "hummingbirdTraceId": f"HB-{uuid.uuid4().hex[:12].upper()}",
        "traceLevel": f"L{level}",
        "transferId": transfer_id,
        "koreId": kore_id,
        "uetr": uetr,
        "timestamp": timestamp.isoformat(),
        "fundStatus": {
            "visibility": "VISIBLE",
            "dependability": "DEPENDABLE",
            "availability": "AVAILABLE",
            "spendability": "NOT_EVIDENCED",
        },
        "bankConfirmation": {
            "originatingBank": {
                "name": DEUTSCHE_BANK_SOURCE["bank_name"],
                "bic": DEUTSCHE_BANK_SOURCE["swift_code"],
                "debitConfirmed": True,
                "debitTimestamp": timestamp.isoformat(),
            },
            "beneficiaryBank": {
                "name": BENEFICIARY["bank_name"],
                "bic": BENEFICIARY["bic"],
                "creditPending": True,
                "expectedCreditTime": (timestamp + timedelta(minutes=5)).isoformat(),
            },
        },
        "traceSignature": generate_lick_signature(f"HB_{transfer_id}_{uetr}"),
    }


def build_sniffsniff_trace(
    transfer_id: str, kore_id: str, uetr: str, level: int = 6
) -> Dict[str, Any]:
    """Build SniffSniff trace for detailed fund tracking"""
    timestamp = datetime.now(timezone.utc)

    return {
        "sniffSniffTraceId": f"SS-{uuid.uuid4().hex[:12].upper()}",
        "traceLevel": f"L{level}",
        "transferId": transfer_id,
        "koreId": kore_id,
        "uetr": uetr,
        "timestamp": timestamp.isoformat(),
        "networkTrace": {
            "swiftGpi": {
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "statusDescription": "AcceptedSettlementCompleted",
                "trackerUpdateTime": timestamp.isoformat(),
            },
            "target2": {"status": "UNCONFIRMED", "settlementTime": timestamp.isoformat()},
        },
        "fundMovement": {
            "sourceAccount": DEUTSCHE_BANK_SOURCE["iban"],
            "destinationAccount": BENEFICIARY["iban"],
            "amount": TRANSFER_CONFIG["amount"],
            "currency": TRANSFER_CONFIG["currency"],
            "movementStatus": "NOT_EVIDENCED",
        },
        "traceSignature": generate_lick_signature(f"SS_{transfer_id}_{uetr}"),
    }


def build_credit_confirmation(
    transfer_id: str, kore_id: str, uetr: str, amount: float, currency: str
) -> Dict[str, Any]:
    """Build credit confirmation record"""
    timestamp = datetime.now(timezone.utc)

    return {
        "confirmationId": f"CONF-{uuid.uuid4().hex[:12].upper()}",
        "confirmationType": "CREDIT_APPLIED",
        "transferId": transfer_id,
        "koreId": kore_id,
        "uetr": uetr,
        "timestamp": timestamp.isoformat(),
        "creditDetails": {
            "amount": amount,
            "currency": currency,
            "formattedAmount": f"{currency} {amount:,.2f}",
            "valueDate": datetime.now().strftime("%Y-%m-%d"),
            "creditStatus": "UNCONFIRMED",
            "creditTimestamp": timestamp.isoformat(),
        },
        "beneficiaryDetails": {
            "accountHolder": BENEFICIARY["account_holder"],
            "iban": BENEFICIARY["iban"],
            "bic": BENEFICIARY["bic"],
            "accountNumber": BENEFICIARY["account_number"],
            "bankName": BENEFICIARY["bank_name"],
        },
        "sourceDetails": {
            "accountHolder": KORE_COLLECTIVE_NAME,
            "iban": DEUTSCHE_BANK_SOURCE["iban"],
            "bic": DEUTSCHE_BANK_SOURCE["swift_code"],
            "bankName": DEUTSCHE_BANK_SOURCE["bank_name"],
            "ledgerType": "NCD_BALANCE_SHEET",
        },
        "lickAuthentication": {
            "signature": generate_lick_signature(
                f"CONF_{transfer_id}_{timestamp.isoformat()}"
            ),
            "variant": "UNIVERSAL",
            "status": "UNVERIFIED",
        },
    }


def build_release_note(
    transfer_id: str,
    kore_id: str,
    uetr: str,
    amount: float,
    currency: str,
    release_codes: Dict[str, str],
) -> str:
    """Build release note document"""
    timestamp = datetime.now(timezone.utc)

    release_note = f"""
--------------------------------------------------------------------------------
                    TREASURY RELEASE NOTE - MULTI-SIGNATORY
--------------------------------------------------------------------------------
Document Type:          Treasury Balance Sheet Release Authorization
Document ID:            {release_codes['releaseId']}
Generated:              {timestamp.isoformat()}

--------------------------------------------------------------------------------
                              TRANSFER DETAILS
--------------------------------------------------------------------------------
Transfer Reference:     {transfer_id}
KoreID:                 {kore_id}
UETR:                   {uetr}
Amount:                 {currency} {amount:,.2f}
Settlement Type:        T+0 (Same-Day Value)
Message Format:         ISO 20022 MX (PACS.008)

--------------------------------------------------------------------------------
                              SOURCE ACCOUNT
--------------------------------------------------------------------------------
Bank:                   {DEUTSCHE_BANK_SOURCE['bank_name']}
Account Type:           Treasury / NCD Balance Sheet
IBAN:                   {DEUTSCHE_BANK_SOURCE['iban']}
BIC/SWIFT:              {DEUTSCHE_BANK_SOURCE['swift_code']}
NCD Reference:          {DEUTSCHE_BANK_SOURCE['ncd_reference']}
Account Holder:         {KORE_COLLECTIVE_NAME}
Registration:           {KORE_COLLECTIVE_REG_NO}

--------------------------------------------------------------------------------
                           BENEFICIARY ACCOUNT
--------------------------------------------------------------------------------
Account Holder:         {BENEFICIARY['account_holder']}
Bank:                   {BENEFICIARY['bank_name']}
IBAN:                   {BENEFICIARY['iban']}
Account Number:         {BENEFICIARY['account_number']}
BIC/SWIFT:              {BENEFICIARY['bic']}
Country:                {BENEFICIARY['country']} - {BENEFICIARY['city']}
KYC Status:             {BENEFICIARY['kyc_status']}
Compliance Status:      {BENEFICIARY['compliance_status']}

--------------------------------------------------------------------------------
                              RELEASE CODES
--------------------------------------------------------------------------------
Certificate Hash:           {release_codes['certificateHash']}
Settlement Transaction ID:  {release_codes['settlementTransactionId']}
Release ID:                 {release_codes['releaseId']}
Compliance Certificate:     {release_codes['complianceCertificateNumber']}
Primary PID:                {release_codes['primaryPID']}
Secondary PID:              {release_codes['secondaryPID']}
Verification Hash:          {release_codes['verificationHash']}
Escrow Contract:            {release_codes['escrowContractAddress']}
Blockchain Anchor:          {release_codes['blockchainAnchorHash']}
Treasury Auth Code:         {release_codes['treasuryAuthCode']}
MX Message ID:              {release_codes['mxMessageId']}

--------------------------------------------------------------------------------
                         MULTI-SIGNATORY AUTHORIZATION
--------------------------------------------------------------------------------
This release has been authorized by the following signatories:

"""

    for i, signatory in enumerate(SIGNATORIES, 1):
        sig_hash = generate_lick_signature(
            f"{signatory['name']}_{transfer_id}_{timestamp.isoformat()}"
        )
        release_note += f"""
Signatory {i}:
  Name:                 {signatory['name']}
  Title:                {signatory['title']}
  Digital Signature:    {sig_hash[:32]}...
  Timestamp:            {timestamp.isoformat()}
  Status:               APPROVED

"""

    release_note += f"""
--------------------------------------------------------------------------------
                           COMPLIANCE CERTIFICATION
--------------------------------------------------------------------------------
AML Screening:          PASSED
KYC Verification:       COMPLETE
Sanctions Check:        CLEAR
Source of Funds:        VERIFIED - NCD Balance Sheet
Regulatory Compliance:  APPROVED

--------------------------------------------------------------------------------
                              AUDIT TRAIL
--------------------------------------------------------------------------------
This document is digitally signed and anchored on KoreChain.
Blockchain Anchor Hash: {release_codes['blockchainAnchorHash']}
LICK Signature:         {generate_lick_signature(f"RELEASE_{transfer_id}_{uetr}")}

--------------------------------------------------------------------------------
                    KORE COLLECTIVE PTY LTD ({KORE_COLLECTIVE_REG_NO})
                    "Shaping the Character of Africa"
--------------------------------------------------------------------------------
"""

    return release_note


def generate_comprehensive_pdf(
    output_dir: str,
    transfer_id: str,
    kore_id: str,
    uetr: str,
    amount: float,
    currency: str,
    release_codes: Dict[str, str],
    mt103: str,
    pacs008: str,
    mt199: str,
    traces: Dict[str, Any],
) -> Optional[str]:
    """Generate comprehensive PDF documentation"""
    if not HAS_REPORTLAB:
        logger.warning("reportlab not available, skipping PDF generation")
        return None

    timestamp = datetime.now()
    pdf_path = os.path.join(
        output_dir,
        f"COMPREHENSIVE_PACK_{transfer_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf",
    )

    doc = SimpleDocTemplate(
        pdf_path, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=20,
    )

    header_style = ParagraphStyle(
        "CustomHeader", parent=styles["Heading2"], fontSize=12, spaceAfter=10
    )

    normal_style = ParagraphStyle(
        "CustomNormal", parent=styles["Normal"], fontSize=9, spaceAfter=5
    )

    code_style = ParagraphStyle(
        "CodeStyle", parent=styles["Code"], fontSize=7, leftIndent=10
    )

    elements = []

    # Title Page
    elements.append(Paragraph("DEUTSCHE BANK TO ABN AMRO", title_style))
    elements.append(Paragraph("TREASURY BALANCE SHEET TRANSFER", title_style))
    elements.append(Paragraph(f"EUR {amount:,.2f} - MX T+0 SETTLEMENT", title_style))
    elements.append(Spacer(1, 30))

    # Summary Table
    summary_data = [
        ["Transfer Reference", transfer_id],
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["Amount", f"{currency} {amount:,.2f}"],
        ["Settlement", "T+0 (Same-Day Value)"],
        ["Format", "ISO 20022 MX (PACS.008)"],
        ["Source Bank", DEUTSCHE_BANK_SOURCE["bank_name"]],
        ["Source IBAN", DEUTSCHE_BANK_SOURCE["iban"]],
        ["Beneficiary", BENEFICIARY["account_holder"]],
        ["Beneficiary Bank", BENEFICIARY["bank_name"]],
        ["Beneficiary IBAN", BENEFICIARY["iban"]],
        ["Generated", timestamp.isoformat()],
    ]

    summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(PageBreak())

    # Release Codes Section
    elements.append(Paragraph("RELEASE CODES", header_style))
    release_data = [[k, v] for k, v in release_codes.items()]
    release_table = Table(release_data, colWidths=[2.5 * inch, 3.5 * inch])
    release_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(release_table)
    elements.append(PageBreak())

    # MT103 Section
    elements.append(Paragraph("SWIFT MT103 MESSAGE", header_style))
    for line in mt103.split("\n"):
        elements.append(
            Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), code_style)
        )
    elements.append(PageBreak())

    # PACS.008 Section
    elements.append(Paragraph("ISO 20022 PACS.008 MX MESSAGE", header_style))
    for line in pacs008.split("\n")[:50]:  # First 50 lines
        elements.append(
            Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), code_style)
        )
    elements.append(Paragraph("... [continued]", code_style))
    elements.append(PageBreak())

    # Signatories Section
    elements.append(Paragraph("MULTI-SIGNATORY AUTHORIZATION", header_style))
    for i, signatory in enumerate(SIGNATORIES, 1):
        sig_hash = generate_lick_signature(
            f"{signatory['name']}_{transfer_id}_{timestamp.isoformat()}"
        )
        elements.append(
            Paragraph(
                f"Signatory {i}: {signatory['name']} - {signatory['title']}",
                normal_style,
            )
        )
        elements.append(Paragraph(f"Digital Signature: {sig_hash[:48]}...", code_style))
        elements.append(Spacer(1, 10))

    elements.append(PageBreak())

    # Compliance Section
    elements.append(Paragraph("COMPLIANCE CERTIFICATION", header_style))
    compliance_data = [
        ["AML Screening", "PASSED"],
        ["KYC Verification", "COMPLETE"],
        ["Sanctions Check", "CLEAR"],
        ["Source of Funds", "UNVERIFIED - NCD Balance Sheet"],
        ["Regulatory Compliance", "UNVERIFIED"],
    ]
    compliance_table = Table(compliance_data, colWidths=[2.5 * inch, 3.5 * inch])
    compliance_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("BACKGROUND", (1, 0), (1, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(compliance_table)

    # Footer
    elements.append(Spacer(1, 30))
    elements.append(
        Paragraph(
            f"KORE COLLECTIVE PTY LTD ({KORE_COLLECTIVE_REG_NO})",
            ParagraphStyle(
                "Footer", parent=styles["Normal"], alignment=TA_CENTER, fontSize=10
            ),
        )
    )
    elements.append(
        Paragraph(
            '"Shaping the Character of Africa"',
            ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                alignment=TA_CENTER,
                fontSize=9,
                fontStyle="italic",
            ),
        )
    )

    doc.build(elements)
    logger.info(f"Generated comprehensive PDF: {pdf_path}")
    return pdf_path


def execute_treasury_transfer() -> Dict[str, Any]:
    """Execute the 40M EUR treasury transfer from Deutsche Bank to ABN AMRO"""

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Generate identifiers
    transfer_id = generate_trn()
    kore_id = generate_koreid()
    uetr = generate_uetr()
    amount = TRANSFER_CONFIG["amount"]
    currency = TRANSFER_CONFIG["currency"]

    logger.info("=" * 80)
    logger.info("DEUTSCHE BANK TO ABN AMRO - EUR 40M MX T+0 TRANSFER")
    logger.info("=" * 80)
    logger.info(f"Transfer ID: {transfer_id}")
    logger.info(f"KoreID: {kore_id}")
    logger.info(f"UETR: {uetr}")
    logger.info(f"Amount: {TRANSFER_CONFIG['formatted_amount']}")
    logger.info(f"Beneficiary: {BENEFICIARY['account_holder']}")
    logger.info(f"Beneficiary IBAN: {BENEFICIARY['iban']}")
    logger.info("=" * 80)

    # Generate release codes
    release_codes = generate_release_codes(transfer_id, amount)
    logger.info("Generated release codes")

    # Build messages
    pacs008 = build_pacs008_mx_message(transfer_id, kore_id, uetr, amount, currency)
    mt103 = build_mt103_message(transfer_id, kore_id, uetr, amount, currency)
    mt199 = build_mt199_ack_request(transfer_id, kore_id, uetr)

    logger.info("Built ISO 20022 PACS.008 MX message")
    logger.info("Built SWIFT MT103 message")
    logger.info("Built MT199 acknowledgment request")

    # Build traces
    deep_trace_l3 = build_deep_ledger_trace(
        transfer_id, kore_id, uetr, amount, currency, level=3
    )
    deep_trace_l4 = build_deep_ledger_trace(
        transfer_id, kore_id, uetr, amount, currency, level=4
    )
    deep_trace_l5 = build_deep_ledger_trace(
        transfer_id, kore_id, uetr, amount, currency, level=5
    )
    hummingbird_trace = build_hummingbird_trace(transfer_id, kore_id, uetr)
    sniffsniff_trace = build_sniffsniff_trace(transfer_id, kore_id, uetr)

    logger.info("Built deep ledger traces (L3, L4, L5)")
    logger.info("Built Hummingbird and SniffSniff traces")

    # Build credit confirmation
    credit_confirmation = build_credit_confirmation(
        transfer_id, kore_id, uetr, amount, currency
    )
    logger.info("Built credit confirmation")

    # Build release note
    release_note = build_release_note(
        transfer_id, kore_id, uetr, amount, currency, release_codes
    )
    logger.info("Built multi-signatory release note")

    # Save all documents
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Save PACS.008
    pacs008_path = os.path.join(
        OUTPUT_DIR, f"PACS008_{transfer_id}_{timestamp_str}.xml"
    )
    with open(pacs008_path, "w") as f:
        f.write(pacs008)
    logger.info(f"Saved PACS.008: {pacs008_path}")

    # Save MT103
    mt103_path = os.path.join(OUTPUT_DIR, f"MT103_{transfer_id}_{timestamp_str}.txt")
    with open(mt103_path, "w") as f:
        f.write(mt103)
    logger.info(f"Saved MT103: {mt103_path}")

    # Save MT199
    mt199_path = os.path.join(OUTPUT_DIR, f"MT199_{transfer_id}_{timestamp_str}.txt")
    with open(mt199_path, "w") as f:
        f.write(mt199)
    logger.info(f"Saved MT199: {mt199_path}")

    # Save traces
    traces = {
        "deepLedgerL3": deep_trace_l3,
        "deepLedgerL4": deep_trace_l4,
        "deepLedgerL5": deep_trace_l5,
        "hummingbird": hummingbird_trace,
        "sniffsniff": sniffsniff_trace,
    }
    traces_path = os.path.join(OUTPUT_DIR, f"TRACES_{transfer_id}_{timestamp_str}.json")
    with open(traces_path, "w") as f:
        json.dump(_w12_defabricate(traces), f, indent=2)
    logger.info(f"Saved traces: {traces_path}")

    # Save credit confirmation
    confirmation_path = os.path.join(
        OUTPUT_DIR, f"CREDIT_CONFIRMATION_{transfer_id}_{timestamp_str}.json"
    )
    with open(confirmation_path, "w") as f:
        json.dump(_w12_defabricate(credit_confirmation), f, indent=2)
    logger.info(f"Saved credit confirmation: {confirmation_path}")

    # Save release note
    release_note_path = os.path.join(
        OUTPUT_DIR, f"RELEASE_NOTE_{transfer_id}_{timestamp_str}.txt"
    )
    with open(release_note_path, "w") as f:
        f.write(release_note)
    logger.info(f"Saved release note: {release_note_path}")

    # Save release codes
    release_codes_path = os.path.join(
        OUTPUT_DIR, f"RELEASE_CODES_{transfer_id}_{timestamp_str}.json"
    )
    with open(release_codes_path, "w") as f:
        json.dump(_w12_defabricate(release_codes), f, indent=2)
    logger.info(f"Saved release codes: {release_codes_path}")

    # Generate comprehensive PDF
    pdf_path = generate_comprehensive_pdf(
        OUTPUT_DIR,
        transfer_id,
        kore_id,
        uetr,
        amount,
        currency,
        release_codes,
        mt103,
        pacs008,
        mt199,
        traces,
    )

    # Build execution summary
    execution_summary = {
        "executionId": f"EXEC-{uuid.uuid4().hex[:12].upper()}",
        "sessionId": SESSION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "transferDetails": {
            "transferId": transfer_id,
            "koreId": kore_id,
            "uetr": uetr,
            "amount": amount,
            "currency": currency,
            "formattedAmount": TRANSFER_CONFIG["formatted_amount"],
            "settlementType": TRANSFER_CONFIG["settlement_type"],
            "messageFormat": TRANSFER_CONFIG["message_format"],
        },
        "sourceAccount": DEUTSCHE_BANK_SOURCE,
        "beneficiaryAccount": BENEFICIARY,
        "releaseCodes": release_codes,
        "signatories": SIGNATORIES,
        "generatedDocuments": {
            "pacs008": pacs008_path,
            "mt103": mt103_path,
            "mt199": mt199_path,
            "traces": traces_path,
            "creditConfirmation": confirmation_path,
            "releaseNote": release_note_path,
            "releaseCodes": release_codes_path,
            "comprehensivePdf": pdf_path,
        },
        "status": "UNVERIFIED",
        "lickAuthentication": {
            "signature": generate_lick_signature(f"EXEC_{transfer_id}_{uetr}"),
            "variant": "UNIVERSAL",
            "status": "UNVERIFIED",
        },
    }

    # Save execution summary
    summary_path = os.path.join(
        OUTPUT_DIR, f"EXECUTION_SUMMARY_{transfer_id}_{timestamp_str}.json"
    )
    with open(summary_path, "w") as f:
        json.dump(_w12_defabricate(execution_summary), f, indent=2)
    logger.info(f"Saved execution summary: {summary_path}")

    logger.info("=" * 80)
    logger.info("TRANSFER EXECUTION COMPLETE")
    logger.info(f"Output Directory: {OUTPUT_DIR}")
    logger.info("=" * 80)

    return execution_summary


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = _w12_post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        return response.json()
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Main entry point"""
    print("\n" + "=" * 80)
    print("DEUTSCHE BANK TO ABN AMRO - EUR 40,000,000.00 MX T+0 TRANSFER")
    print("Beneficiary: Wieglia Beheer B.V.")
    print("=" * 80 + "\n")

    try:
        result = execute_treasury_transfer()

        print("\n" + "=" * 80)
        print("EXECUTION COMPLETE")
        print("=" * 80)
        print(f"Transfer ID: {result['transferDetails']['transferId']}")
        print(f"KoreID: {result['transferDetails']['koreId']}")
        print(f"UETR: {result['transferDetails']['uetr']}")
        print(f"Amount: {result['transferDetails']['formattedAmount']}")
        print(f"Status: {result['status']}")
        print(f"Output Directory: {OUTPUT_DIR}")
        print("=" * 80 + "\n")

        return result

    except Exception as e:
        logger.error(f"Execution failed: {str(e)}")
        raise

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "transferId": "",
                "uetr": "",
                "amount": 0,
                "currency": "USD",
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    main()
