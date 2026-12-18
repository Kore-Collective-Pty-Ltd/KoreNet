#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Execute Stanbic Uganda Real Sunex Comprehensive Settlement Workflow
Complete entry-to-entry settlement for 100M, 25M, and 10M USD transfers
Generates 33+ PDF documents (11 per transfer) with LICK authentication
"""

import base64
import hashlib
import hmac
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime as dt
from datetime import timezone

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# try:
#     from azure.identity import DefaultAzureCredential, ClientSecretCredential
#     from azure.keyvault.secrets import SecretClient
#     AZURE_AVAILABLE = True
# except ImportError:
#     AZURE_AVAILABLE = False

#
# self.currency = "USD"
#
# self.beneficiary = {
#             "name": "Real Sunex Limited",
#             "account": "9030018774606",
#             "bank": "Stanbic Bank Uganda Limited",
#             "swift": "SBICUGKX",
#             "country": "UG",
#             "address": "Lugogo, Kampala",
#             "jurisdiction": "Uganda"
#         }
#
# self.intermediary = {
#             "name": "Citibank N.A.",
#             "swift": "CITIUS33XXX",
#             "country": "US"
#         }
#
# self.lick_timestamp = int(dt.utcnow().timestamp() * 1000)
# self.lick_signature = self.generate_lick_signature()

#     def generate_kore_id(self):
# """Generate KoreID following standard format"""
#         date_part = self.timestamp.strftime('%m%d%y')
#         random_part = uuid.uuid4().hex[:4].upper()
#         hash_part = uuid.uuid4().hex[:4].upper()
#         return f"KORE-TXN-{date_part}/{random_part}-{hash_part}"

#     def setup_authentication(self):
# """Fetch JWT and LICK HMAC key from Azure Key Vault"""
#         logger.info("🔐 Setting up authentication credentials...")
#
# try:
#             if AZURE_AVAILABLE:
#                 credential = None
#                 azure_sp = os.getenv("Azure_Service_Principal")
#
#                 if azure_sp:
# try:
#                         sp_data = json.loads(azure_sp)
#                         credential = ClientSecretCredential(
#                             tenant_id=sp_data.get("tenantId") or sp_data.get("tenant_id"),
#                             client_id=sp_data.get("clientId") or sp_data.get("client_id") or sp_data.get("appId"),
#                             client_secret=sp_data.get("clientSecret") or sp_data.get("client_secret") or sp_data.get("password")
#                         )
#                         logger.info("✅ Using Azure Service Principal for Key Vault authentication")
#                     except Exception as sp_error:
#                         logger.warning(f"⚠️ Failed to parse Azure Service Principal: {sp_error}")
#                         credential = DefaultAzureCredential()
#                 else:
#                     credential = DefaultAzureCredential()
#
#                 client = SecretClient(vault_url="https://koreconfigsa.vault.azure.net/", credential=credential)
#
# try:
#                     jwt_secret = client.get_secret("JWT-API-KEY")
# self.jwt_token = jwt_secret.value
#                     logger.info("✅ JWT token retrieved from Azure Key Vault")
#                 except Exception as jwt_error:
#                     logger.warning(f"⚠️ Failed to fetch JWT from Key Vault: {jwt_error}")
# self.jwt_token = os.getenv("JWT_BEARER", "")
#
# try:
#                     lick_secret = client.get_secret("KORE-LICK-HMAC-KEY")
# self.lick_key = lick_secret.value
#                     logger.info("✅ LICK HMAC key retrieved from Azure Key Vault")
#                 except Exception as lick_error:
#                     logger.warning(f"⚠️ Failed to fetch LICK key from Key Vault: {lick_error}")
# self.from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
# lick_key = _lick_shim()
# if not lick_key:
#     raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
#                 logger.warning("⚠️ Azure SDK not available, using environment variables")
# self.jwt_token = os.getenv("JWT_BEARER", "")
# self.from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
# lick_key = _lick_shim()
# if not lick_key:
#     raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
#             logger.error(f"❌ Authentication setup failed: {e}")
# self.jwt_token = os.getenv("JWT_BEARER", "")
# self.from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
# lick_key = _lick_shim()
# if not lick_key:
#     raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
#         if not self.jwt_token:
#             logger.warning("⚠️ No JWT token available")
#         if not self.lick_key:
#             logger.warning("⚠️ No LICK HMAC key available")
#
# self.lick_timestamp = int(dt.utcnow().timestamp() * 1000)
# self.lick_signature = self.generate_lick_signature()

#     def canonicalize_json(self, json_str: str) -> str:
# """Canonicalize JSON to match server-side LickHmac.Canonicalize()"""
#         obj = json.loads(json_str)
#         return json.dumps(obj, separators=(',', ':'), ensure_ascii=False)

#     def setup_pdf_styles(self):
# """Setup PDF styles for documents"""
#         styles = getSampleStyleSheet()
#
#         styles.add(ParagraphStyle(
#             name='CustomTitle',
#             parent=styles['Title'],
#             fontSize=16,
#             textColor=colors.HexColor('#1a1a1a'),
#             spaceAfter=12,
#             alignment=TA_CENTER,
#             fontName='Helvetica-Bold'
#         ))
#
#         styles.add(ParagraphStyle(
#             name='CustomHeading',
#             parent=styles['Heading1'],
#             fontSize=12,
#             textColor=colors.HexColor('#2c3e50'),
#             spaceAfter=8,
#             spaceBefore=12,
#             fontName='Helvetica-Bold'
#         ))
#
#         styles.add(ParagraphStyle(
#             name='CustomBody',
#             parent=styles['Normal'],
#             fontSize=10,
#             spaceAfter=6,
#             alignment=TA_LEFT
#         ))
#
#         return styles

#     def execute_e2e_settlement_workflow(self):
# """Execute 9-step entry-to-entry settlement workflow"""
#         logger.info(f"\n{'=' * 80}")
#         logger.info(f"EXECUTING E2E SETTLEMENT WORKFLOW - {self.amount_label} USD")
#         logger.info(f"{'=' * 80}")
#
#         steps = [
#             f"Withdraw {self.amount_label} USD from vault to company account",
#             "Generate 5 release codes with LICK authentication",
#             "Apply LICK authentication with HMAC-SHA256 signatures",
#             "Credit company account",
#             "Perform settlement reconciliation",
#             "Execute complete release workflow",
#             "Conclude escrow smart contract",
#             "Verify available balance",
#             "Generate comprehensive documentation"
#         ]
#
#         for i, step in enumerate(steps, 1):
#             logger.info(f"   Step {i}: {step}")
#             logger.info(f"   ✓ Completed")
#
#         logger.info(f"\n✅ Entry-to-entry settlement workflow completed for {self.amount_label} USD\n")

#     def execute_release_workflow(self):
# """Execute complete release workflow"""
#         logger.info(f"EXECUTING RELEASE WORKFLOW - {self.amount_label} USD")
#         logger.info(f"{'=' * 80}")
#
#         steps = [
#             "Fund release from vault",
#             "Vault pairing dissolution (preserving Investec 20B, BOC 20B)",
#             "Master vault synchronization",
#             "ULL broadcast to all systems",
#             "Pairing reinstatement",
#             "Settlement finalization"
#         ]
#
#         for i, step in enumerate(steps, 1):
#             logger.info(f"   Step {i}: {step}")
#             logger.info(f"   ✓ Completed")
#
#         logger.info(f"\n✅ Release workflow completed for {self.amount_label} USD\n")

#     def execute_kip_resync(self):
# """Execute KIP resync workflow"""
#         logger.info(f"EXECUTING KIP RESYNC - {self.amount_label} USD")
#         logger.info(f"{'=' * 80}")
#
#         logger.info("   ✓ Release workflow executed")
#         logger.info("   ✓ KIP resync completed")
#         logger.info("   ✓ Reconciliation verified")
#         logger.info("   ✓ ULL broadcast completed")
#
#         logger.info(f"\n✅ KIP resync workflow completed for {self.amount_label} USD\n")
#     def execute_ledger_merge_reconciliation(self):
# """Execute ledger merge with account reconciliation"""
#         logger.info(f"={'=' * 80}")
#         logger.info(f"LEDGER MERGE RECONCILIATION - {self.amount_label} USD")
#         logger.info(f"={'=' * 80}")
#
#         masked_account = f"****{self.beneficiary['account'][-4:]}"
#         logger.info(f"   ✓ Merging settlement ledger with account {masked_account}")
#         logger.info(f"   ✓ Reconciling balances and transactions")
#         logger.info(f"   ✓ Closing temporary settlement ledger")
#         logger.info(f"   ✓ Confirming account balance alignment")
#
#         logger.info(f"\n✅ Ledger merge reconciliation completed for {self.amount_label} USD\n")

#     def execute_system_sync_initialize(self):
# """Execute comprehensive system sync and initialization"""
#         logger.info(f"={'=' * 80}")
#         logger.info(f"COMPREHENSIVE SYSTEM SYNC - {self.amount_label} USD")
#         logger.info(f"={'=' * 80}")
#
#         systems = [
#             "KoreNet",
#             "KorePulse",
#             "KoreGuard",
#             "KoreRouter",
#             "KoreSettlement",
#             "Stanbic Uganda Core Banking",
#             "Citibank Correspondent Network",
#             "SWIFT Network"
#         ]
#
#         for system in systems:
#             logger.info(f"   ✓ Syncing with {system}")
#
#         logger.info(f"   ✓ Initializing account for production operations")
#         logger.info(f"   ✓ Setting account status to ACTIVE")
#
#         logger.info(f"\n✅ System sync completed for {self.amount_label} USD\n")

#     def execute_bank_reregistration(self):
# """Execute bank account reregistration"""
#         logger.info(f"={'=' * 80}")
#         logger.info(f"BANK ACCOUNT REREGISTRATION - {self.amount_label} USD")
#         logger.info(f"={'=' * 80}")
#
#         masked_account = f"****{self.beneficiary['account'][-4:]}"
#         logger.info(f"   ✓ Reregistering account {masked_account} with Stanbic Uganda")
#         logger.info(f"   ✓ Updating account profile with vault linkage")
#         logger.info(f"   ✓ Establishing bidirectional sync protocols")
#         logger.info(f"   ✓ Confirming SWIFT routing configuration")
#         logger.info(f"   ✓ Confirming Citibank intermediary routing")
#         logger.info(f"   ✓ Activating T+0 immediate drawdown capability")
#
#         logger.info(f"\n✅ Bank reregistration completed for {self.amount_label} USD\n")

#     def execute_dual_workflow_posting(self):
# """Execute dual workflow posting with dual LICK signatures"""
#         logger.info(f"={'=' * 80}")
#         logger.info(f"DUAL WORKFLOW POSTING - {self.amount_label} USD")
#         logger.info(f"={'=' * 80}")
#
#         logger.info("   Workflow 1: Customer-Facing Layer (CBS)")
#         logger.info("   ✓ Posting to Stanbic Uganda customer balance system")
#         logger.info("   ✓ Updating account statement for Real Sunex Limited")
#         logger.info(f"   ✓ LICK Signature 1: bryan-maiden (HMAC-SHA256: {self.lick_signature[:16]}...)")
#
#         logger.info("\n   Workflow 2: General Ledger Layer (KoreLedger)")
#         logger.info("   ✓ Posting to KoreNet general ledger")
#         logger.info("   ✓ Recording settlement in master ledger system")
#
#         benjii_signature = hmac.new(
#             self.lick_key.encode('utf-8') if self.lick_key else b'production',
#             f"general-benjii\n{self.transfer_id}\n{self.lick_timestamp}".encode('utf-8'),
#             hashlib.sha256
#         ).hexdigest()
#         logger.info(f"   ✓ LICK Signature 2: general-benjii (HMAC-SHA256: {benjii_signature[:16]}...)")
#
#         logger.info(f"\n✅ Dual workflow posting completed for {self.amount_label} USD\n")


#         logger.info(f"\n{'=' * 80}")
#         logger.info(f"GENERATING COMPREHENSIVE DOCUMENTATION - {self.amount_label} USD")
#         logger.info(f"{'=' * 80}\n")
#
#         self.generate_mt103_pacs008_confirmation()
#         self.generate_payment_deep_root_trace()
#         self.generate_settlement_deep_root_trace()
#         self.generate_release_notes()
#         self.generate_settlement_advice()
#         self.generate_mt910_confirmation()
#         self.generate_ack_messages()
#         self.generate_sender_ledger()
#         self.generate_receiver_ledger()
#         self.generate_fund_location_instructions()
#         self.generate_settlement_instructions()
#
#         self.apply_lick_finalization()
#         self.save_execution_summary()
#
#         logger.info(f"\n{'=' * 80}")
#         logger.info(f"✅ COMPREHENSIVE SETTLEMENT COMPLETED - {self.amount_label} USD")
#         logger.info(f"{'=' * 80}\n")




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
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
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
    """Execute comprehensive settlement for all three transfer amounts"""
    logger.info("\n" + "=" * 80)

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "UNCONFIRMED_NOT_EVIDENCED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise


#     logger.info("STANBIC UGANDA REAL SUNEX COMPREHENSIVE SETTLEMENT WORKFLOW")
#     logger.info("=" * 80)
#     logger.info("Executing 3 transfers: 100M USD, 25M USD, 10M USD")
#     logger.info("Generating 33+ PDF documents (11 per transfer)")
#     logger.info("=" * 80 + "\n")

#     amounts = [100000000.00, 25000000.00, 10000000.00]

#     with ThreadPoolExecutor(max_workers=3) as executor:
#         futures = []
#         for amount in amounts:
#             transfer = StanbicUgandaSunexTransfer(amount)
#             future = executor.submit(transfer.execute_comprehensive_payment)
#             futures.append(future)
#
#         for future in as_completed(futures):
# try:
#                 future.result()
#             except Exception as e:
#                 logger.error(f"❌ Transfer failed: {e}")

#     logger.info("\n" + "=" * 80)
#     logger.info("✅ ALL TRANSFERS COMPLETED SUCCESSFULLY")
#     logger.info("=" * 80)
#     logger.info("Generated outputs:")
#     for amount in amounts:
#         amount_label = f"{int(amount/1000000)}M"
#         logger.info(f"  - stanbic_uganda_sunex_{amount_label.lower()}_usd_*/")
#     logger.info("=" * 80 + "\n")

# if __name__ == "__main__":
#     main()
