#!/usr/bin/env python3
"""
Production-grade ISO 20022 pain.001.001.03 Payment Submission
Features:
- mTLS client certificate authentication
- HMAC-SHA256 request signing
- Mod-97 IBAN validation
- Idempotency keys for duplicate prevention
- Exponential backoff retry logic
- Comprehensive error handling and logging
"""

import os
import sys
import time
import uuid
import hmac
import hashlib
import logging
import requests
from urllib.parse import urljoin
from datetime import datetime
from requests.exceptions import RequestException

# ---------------------------------------------------------------------------
# W16-CLASSA-RAILS -- durable payment idempotency guard (canonical _w12_*
# block; identical semantics to W12-FINAL-AUDIT / W13-B02 / W15-GRPC-DIRECT
# wiring; see W12-FINAL-AUDIT.md). Money-moving dispatches are claimed on
# (payment_id, instruction_hash) BEFORE dispatch and finished
# acknowledged|rejected|indeterminate AFTER. Duplicate -> fail closed;
# indeterminate -> reconcile, never auto-resubmit. Auth/health endpoints
# pass through unguarded.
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


# ---------------------------------------------------------------------------
# W15-GRPC-DIRECT — in-process gRPC stub guard
# _w12_post/_w12_guarded_run only see HTTP/subprocess rails; unary RPCs
# dispatched on in-process grpc channels bypassed every guard. Money stub
# calls (Execute*/Process*/Pair*/Load*/...) now claim -> dispatch -> finish
# on (script, rpc, call-site, stable instruction digest) via PaymentGuard.
# gRPC outcome classification mirrors Scripts/fabric_ops/_grpc_guard.py:
# returned response -> acknowledged; RpcError carrying a definitive status
# (INVALID_ARGUMENT/NOT_FOUND/UNIMPLEMENTED/FAILED_PRECONDITION/
# PERMISSION_DENIED/UNAUTHENTICATED/ALREADY_EXISTS/OUT_OF_RANGE) -> rejected
# (safe to retry); UNAVAILABLE/INTERNAL/DEADLINE_EXCEEDED/UNKNOWN/CANCELLED/
# ABORTED/RESOURCE_EXHAUSTED/DATA_LOSS or any non-RPC exception ->
# indeterminate (reconcile, never auto-resubmit).
# ---------------------------------------------------------------------------
_W12_GRPC_DEFINITIVE = frozenset({
    "INVALID_ARGUMENT", "NOT_FOUND", "UNIMPLEMENTED", "FAILED_PRECONDITION",
    "PERMISSION_DENIED", "UNAUTHENTICATED", "ALREADY_EXISTS", "OUT_OF_RANGE",
})
_W12_GRPC_AMBIGUOUS = frozenset({
    "UNAVAILABLE", "DEADLINE_EXCEEDED", "INTERNAL", "UNKNOWN", "CANCELLED",
    "ABORTED", "RESOURCE_EXHAUSTED", "DATA_LOSS",
})


def _w12_request_dict(request):
    """Best-effort stable dict of a protobuf request for instruction hashing."""
    try:
        from google.protobuf import json_format as _w12_jf

        return _w12_jf.MessageToDict(
            request, preserving_proto_field_name=True
        )
    except Exception:
        try:
            return {"_repr": str(request)[:4000]}
        except Exception:
            return {"_repr": "<unprintable protobuf request>"}


def _w12_grpc_outcome(exc):
    """Map a failed in-process gRPC call to a dedupe finish outcome."""
    code = getattr(exc, "code", None)
    if callable(code):
        try:
            name = str(code()).rsplit(".", 1)[-1].upper()
        except Exception:
            name = ""
    elif code is not None:
        name = str(code).rsplit(".", 1)[-1].upper()
    else:
        name = ""
    if name in _W12_GRPC_DEFINITIVE:
        return _w12_idem.STATUS_REJECTED
    # Ambiguous status, unparseable RpcError, or non-RPC exception:
    # the server may have processed the call — fail closed.
    return _w12_idem.STATUS_INDETERMINATE


def _w12_grpc_call(call, rpc_name, endpoint, instruction):
    """Claim -> dispatch -> finish around one in-process gRPC unary call.

    ``call`` is a zero-arg callable performing the stub invocation;
    ``instruction`` is the stable economic instruction (the volatile-key
    strip in _w12_stable/_w12_pid removes per-run ids before hashing).
    """
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _ep = f"grpc:{endpoint}/{rpc_name}"
    _pid = _w12_pid(_ep, _site, instruction)
    _instruction = {
        "endpoint": _ep,
        "rpc": rpc_name,
        "site": _site,
        "body": _w12_stable(_w12_parse_body(instruction)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w15-grpc")
    try:
        _resp = call()
    except Exception as _exc:
        _detail = ""
        try:
            _detail = f"{type(_exc).__name__}: {_exc}"
        except Exception:
            _detail = type(_exc).__name__
        _w12_finish(_g, _pid, _instruction, _w12_grpc_outcome(_exc),
                    detail=_detail[:300])
        raise
    _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                detail=f"{rpc_name} returned")
    return _resp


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

def _w12_guarded_run(cmd, site_tag, instr_body=None, channel="w12-subprocess", **kwargs):
    """Idempotency-guarded subprocess dispatch (curl/grpcurl/kubectl-exec rails).

    Claims on (script, 'subprocess:<site>', digest of stable instruction)
    BEFORE dispatch and finishes acknowledged|rejected|indeterminate AFTER.
    Duplicate -> fail closed; indeterminate -> reconcile, never auto-resubmit.
    """
    import subprocess
    _instr = {
        "endpoint": f"subprocess:{site_tag}",
        "site": site_tag,
        "body": _w12_stable(_w12_parse_body(instr_body if instr_body is not None else str(cmd))),
    }
    _pid = _w12_pid(f"subprocess:{site_tag}", 0, _instr["body"])
    _g = _w12_claim(_pid, _instr, channel=channel)
    try:
        _res = subprocess.run(cmd, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instr, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _rc = getattr(_res, "returncode", 0) or 0
    _w12_finish(
        _g, _pid, _instr,
        _w12_idem.STATUS_ACKNOWLEDGED if _rc == 0 else _w12_idem.STATUS_REJECTED,
        detail=f"rc={_rc}",
    )
    return _res






logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("iso20022_production_submission.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

DSERVER_BASE = os.getenv("DSERVER_BASE_URL", "https://api.korenet.cloud/api/payments")
CLIENT_CERT_PATH = os.getenv("CLIENT_CERT_PATH", "/opt/korenet/certs/client.crt")
CLIENT_KEY_PATH = os.getenv("CLIENT_KEY_PATH", "/opt/korenet/certs/client.key")
CA_BUNDLE_PATH = os.getenv("CA_BUNDLE_PATH", "/opt/korenet/certs/ca_bundle.pem")
HMAC_SECRET = os.getenv("KORENET_HMAC_SECRET", "super-secret-hmac-key").encode("utf-8")

DEFAULT_SENDER_IBAN = "DE89370400440532013000"
DEFAULT_BENEF_IBAN = "FR7630006000011234567890189"
DEFAULT_AMOUNT = "1700000000000.00"
DEFAULT_CURRENCY = "EUR"

TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "6"))

_alpha_map = {chr(i + 55): str(i) for i in range(10, 36)}  # A->10 ... Z->35


def iban_to_numeric(iban: str) -> str:
    """Convert IBAN to numeric string for mod-97 validation"""
    s = iban.replace(" ", "").upper()
    s = s[4:] + s[:4]
    out = []
    for ch in s:
        if ch.isdigit():
            out.append(ch)
        else:
            out.append(_alpha_map.get(ch, ""))
    return "".join(out)


def mod97_check(iban: str) -> bool:
    """
    Validate IBAN using mod-97 algorithm (ISO 7064)
    Returns True if IBAN is valid
    """
    try:
        num = iban_to_numeric(iban)
        remainder = 0
        for i in range(0, len(num), 7):  # 7 digits at a time is safe
            chunk = str(remainder) + num[i : i + 7]
            remainder = int(chunk) % 97
        return remainder == 1
    except Exception as e:
        logger.error(f"IBAN validation error: {e}")
        return False


def validate_iban(iban: str) -> bool:
    """
    Comprehensive IBAN validation
    - Length check (15-34 characters)
    - Format check (2 letters + 2 digits + alphanumeric)
    - Mod-97 checksum validation
    """
    iban_clean = iban.replace(" ", "").upper()

    if not (15 <= len(iban_clean) <= 34):
        logger.error(f"IBAN length invalid: {len(iban_clean)} (must be 15-34)")
        return False

    if not (iban_clean[:2].isalpha() and iban_clean[2:4].isdigit()):
        logger.error(f"IBAN format invalid: must start with 2 letters + 2 digits")
        return False

    if not mod97_check(iban_clean):
        logger.error(f"IBAN checksum validation failed: {iban}")
        return False

    logger.info(f"✓ IBAN validated: {iban}")
    return True


def sign_body(body_bytes: bytes, secret: bytes) -> str:
    """
    Generate HMAC-SHA256 signature for request body
    Returns hex-encoded signature
    """
    mac = hmac.new(secret, body_bytes, hashlib.sha256)
    return mac.hexdigest()


def build_iso20022_xml(
    msgid: str,
    sender_iban: str,
    benef_iban: str,
    amount: str,
    currency: str,
    sender_name: str = "Your Company Ltd",
    benef_name: str = "Beneficiary Name",
    remittance_info: str = "Automated transfer",
) -> bytes:
    """
    Build ISO 20022 pain.001.001.03 XML message
    In production, use proper XML templating library (lxml, ElementTree)
    """
    timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    exec_date = datetime.now().strftime("%Y-%m-%d")

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{msgid}</MsgId>
      <CreDtTm>{timestamp}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount}</CtrlSum>
      <InitgPty>
        <Nm>{sender_name}</Nm>
      </InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{msgid}-PI</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount}</CtrlSum>
      <ReqdExctnDt>{exec_date}</ReqdExctnDt>
      <Dbtr>
        <Nm>{sender_name}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <IBAN>{sender_iban}</IBAN>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BIC>DEUTDEFF</BIC>
        </FinInstnId>
      </DbtrAgt>
      <CdtTrfTxInf>
        <PmtId>
          <InstrId>{msgid}-I</InstrId>
          <EndToEndId>{msgid}-E2E</EndToEndId>
        </PmtId>
        <Amt>
          <InstdAmt Ccy="{currency}">{amount}</InstdAmt>
        </Amt>
        <CdtrAgt>
          <FinInstnId>
            <BIC>BNPAFRPP</BIC>
          </FinInstnId>
        </CdtrAgt>
        <Cdtr>
          <Nm>{benef_name}</Nm>
        </Cdtr>
        <CdtrAcct>
          <Id>
            <IBAN>{benef_iban}</IBAN>
          </Id>
        </CdtrAcct>
        <RmtInf>
          <Ustrd>{remittance_info}</Ustrd>
        </RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>"""

    return xml.encode("utf-8")


def validate_certificates():
    """
    Validate that required certificates exist and are readable
    Returns tuple (cert_path, key_path, ca_bundle) or None if invalid
    """
    if not os.path.exists(CLIENT_CERT_PATH) or not os.path.exists(CLIENT_KEY_PATH):
        logger.warning("⚠️ Client certificates not found, will attempt without mTLS")
        logger.warning(f"   Cert path: {CLIENT_CERT_PATH}")
        logger.warning(f"   Key path: {CLIENT_KEY_PATH}")
        return None

    ca_bundle = CA_BUNDLE_PATH if os.path.exists(CA_BUNDLE_PATH) else True

    logger.info(f"✓ Client certificate found: {CLIENT_CERT_PATH}")
    logger.info(f"✓ Client key found: {CLIENT_KEY_PATH}")
    if ca_bundle != True:
        logger.info(f"✓ CA bundle found: {CA_BUNDLE_PATH}")

    return (CLIENT_CERT_PATH, CLIENT_KEY_PATH), ca_bundle


def submit_payment(
    sender_iban: str,
    benef_iban: str,
    amount: str,
    currency: str,
    sender_name: str = "Your Company Ltd",
    benef_name: str = "Beneficiary Name",
    remittance_info: str = "Automated transfer",
) -> dict:
    """
    Submit ISO 20022 payment with full production security
    Returns dict with submission result
    """
    logger.info("=" * 80)
    logger.info("STARTING ISO 20022 PRODUCTION PAYMENT SUBMISSION")
    logger.info("=" * 80)

    logger.info("Step 1: Validating IBANs...")
    if not validate_iban(sender_iban):
        logger.error(f"❌ Sender IBAN validation failed: {sender_iban}")
        return {"success": False, "error": "Invalid sender IBAN"}

    if not validate_iban(benef_iban):
        logger.error(f"❌ Beneficiary IBAN validation failed: {benef_iban}")
        return {"success": False, "error": "Invalid beneficiary IBAN"}

    msgid = f"MSG-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
    logger.info(f"Message ID: {msgid}")

    logger.info("Step 2: Building ISO 20022 XML payload...")
    xml_bytes = build_iso20022_xml(
        msgid,
        sender_iban,
        benef_iban,
        amount,
        currency,
        sender_name,
        benef_name,
        remittance_info,
    )
    logger.info(f"✓ XML payload built: {len(xml_bytes)} bytes")

    idem_key = f"idem-{msgid}"

    logger.info("Step 3: Generating HMAC signature...")
    signature = sign_body(xml_bytes, HMAC_SECRET)
    logger.info(f"✓ HMAC-SHA256 signature: {signature[:16]}...")

    headers = {
        "Content-Type": "application/xml",
        "X-Idempotency-Key": idem_key,
        "X-Signature-SHA256": signature,
        "X-Request-Timestamp": str(int(time.time())),
        "X-Message-ID": msgid,
        "X-Amount": amount,
        "X-Currency": currency,
        "Accept": "application/xml",
        "User-Agent": "KoreNet-ISO20022-Client/1.0",
    }

    logger.info("Step 4: Validating certificates...")
    cert_config = validate_certificates()
    if cert_config:
        client_cert, ca_bundle = cert_config
        logger.info("✓ mTLS enabled")
    else:
        client_cert = None
        ca_bundle = True
        logger.info("⚠️ mTLS disabled (certificates not found)")

    url = urljoin(DSERVER_BASE, "/inbound/iso20022")
    logger.info(f"Target endpoint: {url}")

    logger.info("Step 5: Submitting payment with retry logic...")
    backoff = 1
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info(f"Attempt {attempt}/{MAX_RETRIES}...")

            r = _w12_post(
                url,
                data=xml_bytes,
                headers=headers,
                timeout=TIMEOUT,
                cert=client_cert,
                verify=ca_bundle,
            )

            if r.status_code in (200, 201, 202):
                logger.info(f"✅ Payment submitted successfully!")
                logger.info(f"   Status: {r.status_code}")
                logger.info(f"   Response: {r.text[:400]}")

                return {
                    "success": True,
                    "status_code": r.status_code,
                    "message_id": msgid,
                    "idempotency_key": idem_key,
                    "response": r.text,
                    "timestamp": datetime.now().isoformat(),
                }

            if r.status_code == 409:
                logger.warning(f"⚠️ Duplicate/Conflict detected (idempotency)")
                logger.warning(f"   Status: {r.status_code}")
                logger.warning(f"   Response: {r.text}")

                return {
                    "success": True,
                    "duplicate": True,
                    "status_code": r.status_code,
                    "message_id": msgid,
                    "idempotency_key": idem_key,
                    "response": r.text,
                    "timestamp": datetime.now().isoformat(),
                }

            if 400 <= r.status_code < 500:
                logger.error(f"❌ Client error (no retry)")
                logger.error(f"   Status: {r.status_code}")
                logger.error(f"   Response: {r.text}")

                return {
                    "success": False,
                    "error": f"Client error: {r.status_code}",
                    "response": r.text,
                    "timestamp": datetime.now().isoformat(),
                }

            logger.warning(f"⚠️ Server error, will retry...")
            logger.warning(f"   Status: {r.status_code}")
            logger.warning(f"   Response: {r.text[:400]}")
            last_error = f"HTTP {r.status_code}: {r.text[:200]}"

        except RequestException as e:
            logger.warning(f"⚠️ Request exception: {e}")
            last_error = str(e)

        if attempt < MAX_RETRIES:
            logger.info(f"Waiting {backoff}s before retry...")
            time.sleep(backoff)
            backoff *= 2

    logger.error(f"❌ Payment submission failed after {MAX_RETRIES} attempts")
    logger.error(f"   Last error: {last_error}")

    return {
        "success": False,
        "error": f"Failed after {MAX_RETRIES} retries",
        "last_error": last_error,
        "timestamp": datetime.now().isoformat(),
    }


def main():
    """Main entry point for CLI usage"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Submit ISO 20022 pain.001.001.03 payment with production security"
    )
    parser.add_argument(
        "--sender-iban", default=DEFAULT_SENDER_IBAN, help="Sender IBAN"
    )
    parser.add_argument(
        "--benef-iban", default=DEFAULT_BENEF_IBAN, help="Beneficiary IBAN"
    )
    parser.add_argument("--amount", default=DEFAULT_AMOUNT, help="Transfer amount")
    parser.add_argument(
        "--currency", default=DEFAULT_CURRENCY, help="Currency code (EUR, USD, etc.)"
    )
    parser.add_argument("--sender-name", default="Your Company Ltd", help="Sender name")
    parser.add_argument(
        "--benef-name", default="Beneficiary Name", help="Beneficiary name"
    )
    parser.add_argument(
        "--remittance", default="Automated transfer", help="Remittance information"
    )

    args = parser.parse_args()

    result = submit_payment(
        sender_iban=args.sender_iban,
        benef_iban=args.benef_iban,
        amount=args.amount,
        currency=args.currency,
        sender_name=args.sender_name,
        benef_name=args.benef_name,
        remittance_info=args.remittance,
    )

    logger.info("=" * 80)
    logger.info("SUBMISSION RESULT")
    logger.info("=" * 80)

    if result["success"]:
        logger.info("✅ SUCCESS")
        if result.get("duplicate"):
            logger.info("   (Duplicate detected via idempotency)")
        logger.info(f"   Message ID: {result.get('message_id')}")
        logger.info(f"   Idempotency Key: {result.get('idempotency_key')}")
        sys.exit(0)
    else:
        logger.error("❌ FAILED")
        logger.error(f"   Error: {result.get('error')}")
        logger.error(f"   Last Error: {result.get('last_error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()
