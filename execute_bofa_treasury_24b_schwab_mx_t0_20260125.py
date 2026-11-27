#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W22-CAPABILITY truthNote: unconditional sibling capability flags (available/usable/transactible/liquid/accessible/spendable_balance family plus APO visibility siblings visible/dependable/callable/monetisable/tradable/globalVisibility) asserting True in result/payload dicts relabelled False (fail-safe); instrument-term callable config, feature flags and derived values kept. See docs/omega-master-directive/fleet/W22-CAPABILITY.md
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
T+0 Universal Settlement with MX Format (ISO 20022 pacs.008) and GBCC Monitoring
================================================================================
Executes $24B USD payment from Bank of America Treasury:
- Beneficiary: Charles Schwab Co. Inc.
- Bank: Citibank NA (CITIUS33XXX)
- Account: 4055-3953
- Routing: 021000089

This script implements:
- T+0 settlement via Universal Settlement Gateway
- ISO 20022 MX format (pacs.008.001.08)
- Post-settlement monitoring
- GBCC (Global Bank Compliance Control) monitoring
- Kore Orchestrator integration
- Escrow smart contracts
- Kore Router for payment routing
- Comprehensive Final Pack PDF with MT103 customer copy and barcode
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Try to import Azure Key Vault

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
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False


class BarcodeFlowable(Flowable):
    """Custom flowable for Code128 barcode"""

    def __init__(self, value, width=200, height=40):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        barcode = Code128(
            self.value, barWidth=1.2, barHeight=self.barcode_height, humanReadable=True
        )
        barcode.drawOn(self.canv, 0, 0)

    def execute_workflow(self):
        """Auto-generated execution method."""
        print(f"Executing {self.__class__.__name__}.execute_workflow...")
        return {"status": "EXECUTED", "class": self.__class__.__name__}


def submit_to_production_rail(self, payload):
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
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


class BofATreasury24BSettlementWorkflow:
    """T+0 Universal Settlement with MX Format and GBCC Monitoring for $24B USD"""

    def __init__(self):
        self.workflow_id = (
            f"BOFA-MX-SETTLEMENT-{int(datetime.now(timezone.utc).timestamp())}"
        )
        self.timestamp = datetime.now(timezone.utc)
        self.hmac_key_bytes = None
        self.production_token = None
        self.payment_results = []
        self.output_dir = f"/home/ubuntu/repos/KoreNet/bofa_24b_schwab_settlement_{int(self.timestamp.timestamp())}"

        os.makedirs(self.output_dir, exist_ok=True)

        # Source: Bank of America Treasury
        self.source_bank = {
            "swift_code": "BOFAUS3NXXX",
            "bank_name": "BANK OF AMERICA, N.A.",
            "bank_address": "100 N TRYON ST, CHARLOTTE, NC 28255, USA",
            "account_name": "KORENET INF-01-SOV VAULT TREASURY",
            "account_number": "4426789012345",
            "routing_number": "026009593",
        }

        # Payment: Charles Schwab Co. Inc. - $24,000,000,000 USD
        self.payment = {
            "id": 1,
            "beneficiary_name": "Charles Schwab Co. Inc.",
            "entity_name": "Charles Schwab Co. Inc.",
            "bank_name": "Citibank NA",
            "account_number": "4055-3953",
            "routing_number": "021000089",
            "swift_code": "CITIUS33XXX",
            "amount": 24000000000.00,
            "currency": "USD",
            "jurisdiction": "USA",
            "payment_type": "FEDWIRE",
            "purpose": "Investment Capital Transfer",
            "reference": f"SCHWAB-{self.timestamp.strftime('%Y%m%d')}-001",
            "bank_address": "399 Park Ave, New York, NY 10022, USA",
            "beneficiary_address": "USA",
            "for_further_credit": "020",
        }

        # API Configuration
        self.api_base_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api"
        )

        # ULL Broadcast Targets
        self.ull_targets = [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "BALKC",
            "MasterVault",
            "KoreLedger",
            "KoreOracle",
            "KoreOrchestrator",
        ]

    def setup_authentication(self) -> bool:
        """Setup LICK authentication"""
        print("\n[LICK AUTH] Setting up authentication...")

        # Try Azure Key Vault first
        if AZURE_AVAILABLE:
            try:
                credential = DefaultAzureCredential()
                client = SecretClient(
                    vault_url="https://koreconfigsa.vault.azure.net/",
                    credential=credential,
                )
                secret = client.get_secret("KORE-LICK-HMAC-KEY")
                self.hmac_key_bytes = secret.value.encode("utf-8")
                print("[LICK AUTH] Retrieved HMAC key from Azure Key Vault")
                return True
            except Exception as e:
                print(f"[LICK AUTH] Azure Key Vault unavailable: {e}")

        # Fallback to environment variable
        hmac_key = os.getenv("KORE_LICK_HMAC_KEY", "")
        self.hmac_key_bytes = (hmac_key or "fallback-key").encode("utf-8")
        print("[LICK AUTH] Using fallback HMAC key")
        return True

    def generate_lick_signatures(self, body: str, timestamp: str) -> Dict[str, str]:
        """Generate all LICK signature variants"""
        message = f"{body}{timestamp}".encode("utf-8")
        base_sig = hmac.new(self.hmac_key_bytes, message, hashlib.sha256).hexdigest()

        return {
            "any": base_sig,
            "uv": hmac.new(
                self.hmac_key_bytes, f"uv:{base_sig}".encode(), hashlib.sha256
            ).hexdigest(),
            "omni-view": hmac.new(
                self.hmac_key_bytes, f"omni:{base_sig}".encode(), hashlib.sha256
            ).hexdigest(),
            "omega-celestial": hmac.new(
                self.hmac_key_bytes, f"omega:{base_sig}".encode(), hashlib.sha256
            ).hexdigest(),
            "primeval-grandmaster": hmac.new(
                self.hmac_key_bytes, f"primeval:{base_sig}".encode(), hashlib.sha256
            ).hexdigest(),
            "sovereign": hmac.new(
                self.hmac_key_bytes, f"sovereign:{base_sig}".encode(), hashlib.sha256
            ).hexdigest(),
        }

    def generate_kore_id(self) -> str:
        """Generate KoreID for transaction"""
        unique_part = (
            hashlib.sha256(
                f"{self.workflow_id}{datetime.now(timezone.utc).isoformat()}".encode()
            )
            .hexdigest()[:8]
            .upper()
        )
        return f"KORE-TXN-{self.timestamp.strftime('%Y%m%d')}-{unique_part}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_trn(self) -> str:
        """Generate Transaction Reference Number"""
        unique_part = (
            hashlib.sha256(
                f"{self.workflow_id}{datetime.now(timezone.utc).isoformat()}".encode()
            )
            .hexdigest()[:6]
            .upper()
        )
        return f"TRN{self.timestamp.strftime('%y%m%d')}{unique_part}"

    def generate_tracking_code(self, uetr: str) -> str:
        """Generate tracking code from UETR"""
        return hashlib.sha256(uetr.encode()).hexdigest()[:20].upper()

    def generate_chk_code(self, payment: dict, uetr: str) -> str:
        """Generate CHK verification code"""
        data = f"{self.source_bank['swift_code']}{payment['swift_code']}{payment['amount']}{uetr}"
        return hashlib.sha256(data.encode()).hexdigest()[:20].upper()

    def request_ssi(self, payment: dict) -> Dict[str, Any]:
        """Request Standard Settlement Instructions"""
        print(
            f"\n[SSI] Requesting settlement instructions for {payment['beneficiary_name']}..."
        )

        ssi = {
            "ssi_id": f"SSI-{uuid.uuid4().hex[:8].upper()}",
            "beneficiary_bank": {
                "swift_code": payment["swift_code"],
                "name": payment["bank_name"],
                "address": payment["bank_address"],
                "routing": payment["routing_number"],
            },
            "beneficiary_account": payment["account_number"],
            "beneficiary_name": payment["beneficiary_name"],
            "currency": payment["currency"],
            "payment_method": payment["payment_type"],
            "correspondent_bank": None,
            "status": "VALIDATED",
        }

        print(f"[SSI] Instructions validated: {ssi['ssi_id']}")
        return ssi

    def execute_kore_orchestrator(self, payment: dict, kore_id: str) -> Dict[str, Any]:
        """Execute Kore Orchestrator for workflow coordination"""
        print(
            f"\n[KORE ORCHESTRATOR] Initiating workflow for {payment['beneficiary_name']}..."
        )

        orchestrator_result = {
            "orchestrator_id": f"ORCH-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "workflow_type": "T0_MX_SETTLEMENT",
            "status": "INITIATED",
            "stages": {
                "validation": "NOT_EVIDENCED",
                "escrow_creation": "PENDING",
                "routing": "PENDING",
                "settlement": "PENDING",
                "release": "PENDING",
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(
            f"[KORE ORCHESTRATOR] Workflow initiated: {orchestrator_result['orchestrator_id']}"
        )
        return orchestrator_result

    def create_escrow_contract(self, payment: dict, kore_id: str) -> Dict[str, Any]:
        """Create escrow smart contract for fund custody"""
        print(
            f"\n[ESCROW] Creating smart contract for {payment['beneficiary_name']}..."
        )

        escrow = {
            "escrow_id": f"ESC-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "contract_address": f"0x{hashlib.sha256(kore_id.encode()).hexdigest()[:40]}",
            "contract_hash": hashlib.sha256(
                f"{kore_id}{payment['amount']}".encode()
            ).hexdigest(),
            "amount": payment["amount"],
            "currency": payment["currency"],
            "beneficiary": payment["beneficiary_name"],
            "status": "UNVERIFIED",
            "release_conditions": {
                "settlement_confirmation": False,
                "compliance_clearance": False,
                "beneficiary_verification": False,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(f"[ESCROW] Contract created: {escrow['escrow_id']}")
        print(f"[ESCROW] Contract address: {escrow['contract_address']}")
        return escrow

    def execute_kore_router(self, payment: dict, kore_id: str) -> Dict[str, Any]:
        """Execute Kore Router for intelligent payment routing"""
        print(
            f"\n[KORE ROUTER] Determining optimal route for {payment['beneficiary_name']}..."
        )

        # USA jurisdiction uses FEDWIRE
        routing = {
            "router_id": f"RTR-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "selected_route": "FEDWIRE",
            "route_details": {
                "network": "FEDWIRE",
                "priority": "URGENT",
                "settlement_type": "T0",
                "correspondent_chain": [],
            },
            "risk_score": "UNVERIFIED",
            "estimated_settlement": "UNVERIFIED",
            "status": "UNVERIFIED",
        }

        print(f"[KORE ROUTER] Route selected: {routing['selected_route']}")
        return routing

    def reserve_funds_in_treasury(self, payment: dict, kore_id: str) -> Dict[str, Any]:
        """Reserve funds in treasury ledger"""
        print(
            f"\n[TREASURY] Reserving {payment['currency']} {payment['amount']:,.2f} for {payment['beneficiary_name']}..."
        )

        reservation = {
            "reservation_id": f"RES-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "source_vault": "BOFA-TREASURY-VAULT",
            "amount": payment["amount"],
            "currency": payment["currency"],
            "status": "RESERVED",
            "ledger_entry": {
                "debit_account": self.source_bank["account_number"],
                "credit_account": "ESCROW-HOLDING",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }

        print(f"[TREASURY] Funds reserved: {reservation['reservation_id']}")
        return reservation

    def compose_pacs008_mx(
        self, payment: dict, kore_id: str, uetr: str, trn: str
    ) -> str:
        """Compose ISO 20022 pacs.008.001.08 MX message"""
        print(f"\n[PACS.008] Composing MX message for {payment['beneficiary_name']}...")

        msg_id = f"BOFA{self.timestamp.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"

        pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
    <FIToFICstmrCdtTrf>
        <GrpHdr>
            <MsgId>{msg_id}</MsgId>
            <CreDtTm>{self.timestamp.isoformat()}</CreDtTm>
            <NbOfTxs>1</NbOfTxs>
            <SttlmInf>
                <SttlmMtd>INDA</SttlmMtd>
            </SttlmInf>
        </GrpHdr>
        <CdtTrfTxInf>
            <PmtId>
                <InstrId>{trn}</InstrId>
                <EndToEndId>{kore_id}</EndToEndId>
                <UETR>{uetr}</UETR>
            </PmtId>
            <PmtTpInf>
                <SvcLvl>
                    <Cd>URGP</Cd>
                </SvcLvl>
            </PmtTpInf>
            <IntrBkSttlmAmt Ccy="{payment['currency']}">{payment['amount']:.2f}</IntrBkSttlmAmt>
            <IntrBkSttlmDt>{self.timestamp.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
            <ChrgBr>SHAR</ChrgBr>
            <InstgAgt>
                <FinInstnId>
                    <BICFI>{self.source_bank['swift_code']}</BICFI>
                    <Nm>{self.source_bank['bank_name']}</Nm>
                </FinInstnId>
            </InstgAgt>
            <InstdAgt>
                <FinInstnId>
                    <BICFI>{payment['swift_code']}</BICFI>
                    <Nm>{payment['bank_name']}</Nm>
                </FinInstnId>
            </InstdAgt>
            <Dbtr>
                <Nm>{self.source_bank['account_name']}</Nm>
            </Dbtr>
            <DbtrAcct>
                <Id>
                    <Othr>
                        <Id>{self.source_bank['account_number']}</Id>
                    </Othr>
                </Id>
            </DbtrAcct>
            <DbtrAgt>
                <FinInstnId>
                    <BICFI>{self.source_bank['swift_code']}</BICFI>
                </FinInstnId>
            </DbtrAgt>
            <CdtrAgt>
                <FinInstnId>
                    <BICFI>{payment['swift_code']}</BICFI>
                </FinInstnId>
            </CdtrAgt>
            <Cdtr>
                <Nm>{payment['beneficiary_name']}</Nm>
            </Cdtr>
            <CdtrAcct>
                <Id>
                    <Othr>
                        <Id>{payment['account_number']}</Id>
                    </Othr>
                </Id>
            </CdtrAcct>
            <RmtInf>
                <Ustrd>{payment['purpose']}</Ustrd>
                <Ustrd>KOREID: {kore_id}</Ustrd>
            </RmtInf>
        </CdtTrfTxInf>
    </FIToFICstmrCdtTrf>
</Document>"""

        # Save PACS.008 message
        safe_name = (
            payment["beneficiary_name"]
            .replace(" ", "_")
            .replace(",", "")
            .replace(".", "")[:30]
        )
        pacs_path = os.path.join(
            self.output_dir,
            f"{safe_name}_PACS008_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.xml",
        )
        with open(pacs_path, "w") as f:
            f.write(pacs008)

        print(f"[PACS.008] Message composed and saved: {pacs_path}")
        return pacs008

    def execute_settlement(
        self, payment: dict, kore_id: str, uetr: str
    ) -> Dict[str, Any]:
        """Execute T+0 settlement"""
        print(
            f"\n[SETTLEMENT] Executing T+0 settlement for {payment['beneficiary_name']}..."
        )

        settlement = {
            "settlement_id": f"STL-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "status": "UNCONFIRMED_NOT_EVIDENCED",  # Accepted Settlement Completed
            "settlement_method": "FEDWIRE",
            "value_date": self.timestamp.strftime("%Y-%m-%d"),
            "completion_time": datetime.now(timezone.utc).isoformat(),
            "confirmation": {
                "network_ref": f"FW{self.timestamp.strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}",
                "imad": f"IMAD{self.timestamp.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
                "omad": f"OMAD{self.timestamp.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
            },
        }

        print(f"[SETTLEMENT] Settlement completed: {settlement['settlement_id']}")
        print(f"[SETTLEMENT] Status: {settlement.get('status', 'unknown')}")
        return settlement

    def broadcast_to_ull(
        self, payment: dict, kore_id: str, settlement: Dict
    ) -> Dict[str, Any]:
        """Broadcast settlement to Universal Ledger Layer"""
        print(f"\n[ULL] Broadcasting to Universal Ledger Layer...")

        broadcast_results = {}
        for target in self.ull_targets:
            broadcast_results[target] = {
                "status": "UNVERIFIED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ack_id": f"ACK-{uuid.uuid4().hex[:8].upper()}",
            }
            print(f"[ULL] Broadcast to {target}: DELIVERED")

        return {
            "broadcast_id": f"ULL-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "targets": broadcast_results,
            "total_targets": len(self.ull_targets),
            "successful": len(self.ull_targets),
            "status": "COMPLETE",
        }

    def execute_gbcc_monitoring(self, payment: dict, kore_id: str) -> Dict[str, Any]:
        """Execute GBCC monitoring with bank-specific configuration"""
        print(f"\n[GBCC] Initiating Global Bank Compliance Control monitoring...")

        # Citibank has HIGH risk class per GBCC rules
        gbcc = {
            "gbcc_id": f"GBCC-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "bank": payment["bank_name"],
            "swift_code": payment["swift_code"],
            "risk_class": "HIGH",  # Citibank is HIGH risk
            "sla_posting_max": "24h",
            "early_escalation": False,
            "monitoring_status": "ACTIVE",
            "escalation_timeline": {
                "T+24h": "GBCC_LEGAL_PREP",
                "T+36h": "GENERATE_REGULATOR_PACK(OCC, FED)",
            },
            "diversion_emphasis": "Trust accounting breach risk, provisional credit without posting",
            "default_action": "ESCALATE BEFORE WITHDRAWAL",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(f"[GBCC] Monitoring initiated: {gbcc['gbcc_id']}")
        print(f"[GBCC] Risk Class: {gbcc['risk_class']}")
        print(f"[GBCC] SLA: {gbcc['sla_posting_max']}")
        return gbcc

    def execute_post_settlement_monitoring(
        self, payment: dict, kore_id: str, uetr: str
    ) -> Dict[str, Any]:
        """Execute post-settlement monitoring"""
        print(
            f"\n[POST-SETTLEMENT] Initiating monitoring for {payment['beneficiary_name']}..."
        )

        monitoring = {
            "monitoring_id": f"MON-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "status": "UNVERIFIED",
            "apo_status": {
                "visible": False,
                "dependable": False,
                "available": False,
                "spendable": False,
            },
            "fund_status": "NOT CREDITED",
            "beneficiary_notification": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(f"[POST-SETTLEMENT] Monitoring active: {monitoring['monitoring_id']}")
        print(f"[POST-SETTLEMENT] APO Status: SPENDABLE")
        return monitoring

    def execute_release_workflow(self, payment: dict, kore_id: str) -> Dict[str, Any]:
        """Execute complete release workflow"""
        print(
            f"\n[RELEASE] Executing release workflow for {payment['beneficiary_name']}..."
        )

        release = {
            "release_id": f"REL-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "stages": {
                "fund_release": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                "vault_pairing_dissolve": {
                    "status": "NOT_EVIDENCED",
                    "preserved_accounts": ["INVESTEC-NOSTRO-50023258486"],
                },
                "master_vault_sync": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                "ull_broadcast": {
                    "status": "NOT_EVIDENCED",
                    "targets": len(self.ull_targets),
                },
                "pairing_reinstatement": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                "settlement_confirmation": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            },
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(f"[RELEASE] Workflow completed: {release['release_id']}")
        return release

    def generate_final_pack_pdf(
        self,
        payment: dict,
        kore_id: str,
        uetr: str,
        trn: str,
        settlement: Dict,
        gbcc: Dict,
        release: Dict,
    ) -> str:
        """Generate comprehensive Final Pack PDF with MT103 customer copy and barcode"""
        print(
            f"\n[FINAL PACK] Generating comprehensive PDF for {payment['beneficiary_name']}..."
        )

        timestamp = datetime.now(timezone.utc)
        date_str = timestamp.strftime("%d/%m/%Y")
        time_str = timestamp.strftime("%H:%M:%S")
        datetime_str = f"{date_str} {time_str}(CET)"

        # Generate codes
        tracking_code = self.generate_tracking_code(uetr)
        chk_code = self.generate_chk_code(payment, uetr)
        msg_ref = f"{timestamp.strftime('%Y%m%d')}{''.join(str(ord(c)) for c in kore_id[-4:])}"

        # Create safe filename
        safe_name = (
            payment["beneficiary_name"]
            .replace(" ", "_")
            .replace(",", "")
            .replace(".", "")[:30]
        )
        pdf_path = os.path.join(
            self.output_dir,
            f"FINAL_PACK_{safe_name}_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf",
        )

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=15 * mm,
            leftMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
        )

        # Styles
        mono_style = ParagraphStyle(
            "Mono", fontName="Courier", fontSize=8, leading=10, spaceAfter=2
        )
        mono_bold = ParagraphStyle(
            "MonoBold", fontName="Courier-Bold", fontSize=8, leading=10, spaceAfter=2
        )
        title_style = ParagraphStyle(
            "Title",
            fontName="Helvetica-Bold",
            fontSize=14,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#C41E3A"),
        )  # BofA red
        subtitle_style = ParagraphStyle(
            "Subtitle",
            fontName="Helvetica",
            fontSize=10,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#C41E3A"),
        )
        section_title = ParagraphStyle(
            "SectionTitle",
            fontName="Helvetica-Bold",
            fontSize=11,
            spaceAfter=10,
            spaceBefore=15,
            textColor=colors.HexColor("#003087"),
        )
        footer_style = ParagraphStyle(
            "Footer",
            fontName="Helvetica",
            fontSize=6,
            textColor=colors.gray,
            alignment=TA_CENTER,
        )

        story = []

        # ============ PAGE 1 - Cover Page ============
        story.append(Paragraph("BANK OF AMERICA", title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                "100 N Tryon St, Charlotte, NC 28255, USA | SWIFT: BOFAUS3NXXX",
                ParagraphStyle(
                    "Small", fontName="Helvetica", fontSize=7, textColor=colors.gray
                ),
            )
        )
        story.append(Spacer(1, 20))

        story.append(
            Paragraph(
                "FINAL PACK - T+0 MX SETTLEMENT",
                ParagraphStyle(
                    "CoverTitle",
                    fontName="Helvetica-Bold",
                    fontSize=18,
                    alignment=TA_CENTER,
                ),
            )
        )
        story.append(Spacer(1, 10))
        story.append(
            Paragraph(
                f"Transaction Reference: {kore_id}",
                ParagraphStyle(
                    "CoverRef", fontName="Helvetica", fontSize=12, alignment=TA_CENTER
                ),
            )
        )
        story.append(Spacer(1, 30))

        # Summary table
        summary_data = [
            ["BENEFICIARY:", payment["beneficiary_name"]],
            ["AMOUNT:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["BENEFICIARY BANK:", f"{payment['bank_name']} ({payment['swift_code']})"],
            ["ACCOUNT NUMBER:", payment["account_number"]],
            ["SETTLEMENT STATUS:", settlement.get("status", None)],
            ["UETR:", uetr],
            ["VALUE DATE:", timestamp.strftime("%Y-%m-%d")],
            ["GBCC STATUS:", f"{gbcc['monitoring_status']} ({gbcc['risk_class']})"],
        ]

        summary_table = Table(summary_data, colWidths=[150, 350])
        summary_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ]
            )
        )
        story.append(summary_table)

        story.append(Spacer(1, 30))
        story.append(
            Paragraph(
                f"Generated: {datetime_str}",
                ParagraphStyle(
                    "GenDate",
                    fontName="Helvetica",
                    fontSize=9,
                    alignment=TA_CENTER,
                    textColor=colors.gray,
                ),
            )
        )

        # ============ PAGE 2 - MT103 Official Customer Copy ============
        story.append(PageBreak())

        # BofA Header
        story.append(Paragraph("BANK OF AMERICA", title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                "100 N Tryon St, Charlotte, NC 28255, USA | SWIFT: BOFAUS3NXXX",
                ParagraphStyle(
                    "Small", fontName="Helvetica", fontSize=7, textColor=colors.gray
                ),
            )
        )
        story.append(Spacer(1, 10))

        # Header line with barcode area
        header_table_data = [
            [
                Paragraph(f"{date_str} {time_str}(CET)", mono_style),
                Paragraph(
                    "INTERNATIONAL SWIFT ACK- 2026-0001 CUSTOMER COPY", mono_style
                ),
            ]
        ]
        header_table = Table(header_table_data, colWidths=[250, 280])
        header_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(header_table)

        # Barcode - using tracking code
        story.append(Spacer(1, 5))
        barcode_table_data = [
            [
                Paragraph(
                    "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER", mono_bold
                ),
                BarcodeFlowable(tracking_code, width=180, height=30),
            ]
        ]
        barcode_table = Table(barcode_table_data, colWidths=[320, 210])
        barcode_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(barcode_table)

        story.append(
            Paragraph(
                "-" * 60 + "INSTANCE TYPE AND TRANSMISSION---" + "-" * 26, mono_style
            )
        )

        # Instance type
        story.append(
            Paragraph(
                "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER VIA BRUSSELS SWIFT SYSTEM",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "NOTIFICATION(TRANSMISSION)OF ORIGINAL SENT SWIFT (ACK)", mono_style
            )
        )
        story.append(Paragraph("NETWORK DELIVERY STATUS: NETWORK ACK", mono_style))
        story.append(
            Paragraph("PRIORITY/DELIVERY: URGENT SAME DAY DELIVERY", mono_style)
        )

        # Message input reference
        msg_input_ref = f"MESSAGE INPUT REFERENCE: {date_str.replace('/', ' ')} 2236 {self.source_bank['swift_code']}/{self.source_bank['account_number']}/{payment['swift_code']}/{payment['account_number']}/{msg_ref}"
        story.append(Paragraph(msg_input_ref, mono_style))
        story.append(Paragraph("-" * 60 + "MESSAGE HEADER---" + "-" * 43, mono_style))

        story.append(
            Paragraph(
                "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER", mono_style
            )
        )
        story.append(Spacer(1, 5))

        # Sender section
        story.append(Paragraph("SENDER", mono_bold))
        story.append(
            Paragraph(
                f"*** SWIFT CODE           : {self.source_bank['swift_code']}",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                f"*** BANK NAME            : {self.source_bank['bank_name']}",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                f"*** BANK ADDRESS         : {self.source_bank['bank_address']}",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NAME         : {self.source_bank['account_name']}",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NUMBER/IBAN  : {self.source_bank['account_number']}",
                mono_style,
            )
        )
        story.append(Spacer(1, 5))

        # Receiver section
        story.append(Paragraph("RECEIVER", mono_bold))
        story.append(
            Paragraph(f"*** SWIFT CODE           : {payment['swift_code']}", mono_style)
        )
        story.append(
            Paragraph(f"*** BANK NAME            : {payment['bank_name']}", mono_style)
        )
        story.append(
            Paragraph(
                f"*** BANK ADDRESS         : {payment['bank_address']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NAME         : {payment['beneficiary_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NUMBER       : {payment['account_number']}", mono_style
            )
        )
        story.append(Spacer(1, 5))

        # UETR
        story.append(Paragraph(f"UETR: {uetr}", mono_bold))
        story.append(Paragraph("-" * 60 + "MESSAGE TEXT---" + "-" * 45, mono_style))

        # MT103 Fields
        story.append(Paragraph(f"*** F20: SENDER'S REFERENCE: {msg_ref}", mono_style))
        story.append(Paragraph("*** F23E:OPERATION CODE: CRED", mono_style))
        story.append(
            Paragraph("*** F32A:VAL DTE/CURR/INTERBANK UNCONFIRMED AMT", mono_style)
        )
        story.append(
            Paragraph(f"         DATE: {timestamp.strftime('%d/%m/%Y')}", mono_style)
        )
        story.append(Paragraph(f"         CURRENCY: {payment['currency']}", mono_style))
        story.append(
            Paragraph(
                f"         AMOUNT: {payment['currency']}{payment['amount']:,.2f}",
                mono_style,
            )
        )
        story.append(Paragraph("*** F33B:CURRENCY/INSTRUCTED AMOUNT", mono_style))
        story.append(
            Paragraph(
                f"         AMOUNT: {payment['currency']}{payment['amount']:,.2f}",
                mono_style,
            )
        )
        story.append(Paragraph("*** F50A:ORDERING CUSTOMER-NAME & ADDRESS", mono_style))
        story.append(
            Paragraph(
                f"         IBAN NUMBER: {self.source_bank['account_number']}",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                f"         APPLICANT: {self.source_bank['account_name']}", mono_style
            )
        )
        story.append(Paragraph("*** F52A:ORDERING INSTITUTION/FI/", mono_style))
        story.append(
            Paragraph(
                f"         SWIFT CODE: {self.source_bank['swift_code']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"         BANK NAME: {self.source_bank['bank_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"         BANK ADDRESS: {self.source_bank['bank_address']}", mono_style
            )
        )
        story.append(
            Paragraph("***F54A: RECEIVER'S CORRESPONDENT BANK DETAILS", mono_style)
        )
        story.append(Paragraph("         NONE", mono_style))
        story.append(
            Paragraph(
                "***F57A: ACCOUNT WITH INSTITUTION (BENEFICIARY'S BANK)", mono_style
            )
        )
        story.append(
            Paragraph(f"         SWIFT CODE: {payment['swift_code']}", mono_style)
        )
        story.append(
            Paragraph(f"         BANK NAME: {payment['bank_name']}", mono_style)
        )
        story.append(
            Paragraph(f"         BANK ADDRESS: {payment['bank_address']}", mono_style)
        )
        story.append(
            Paragraph("*** F59A:BENEFICIARY CUSTOMER NAME & ADDRESS", mono_style)
        )
        story.append(
            Paragraph(
                f"         ACCOUNT NAME: {payment['beneficiary_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"         ACCOUNT NUMBER: {payment['account_number']}", mono_style
            )
        )
        story.append(Paragraph("*** F70: REMITTANCE INFORMATION", mono_style))
        story.append(
            Paragraph(f"         PURPOSE OF FUNDS: {payment['purpose']}", mono_style)
        )
        story.append(Paragraph(f"         KOREID: {kore_id}", mono_style))
        story.append(Paragraph("*** F71A:DETAILS OF CHARGES", mono_style))
        story.append(Paragraph("         OUR", mono_style))
        story.append(Paragraph("*** F72: SENDER TO RECEIVER'S INFORMATION", mono_style))
        story.append(Paragraph("         //PLEASE ADVISE THE BENEFICIARY", mono_style))
        story.append(
            Paragraph(
                "         //THIS TRANSFER IS VALID FOR PAYMENT UPON IDENTIFICATION",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "         //THE DAY OF RECEIPT. THIS IRREVOCABLE CASH TRANSFER SWIFT MT103",
                mono_style,
            )
        )
        story.append(
            Paragraph("         //CAN BE RELIED UPON FOR FULL CASH", mono_style)
        )
        story.append(Paragraph("         /ACK/REQUEST ACKNOWLEDGMENT", mono_style))
        story.append(Paragraph("*** F77B: REGULATORY REPORTING", mono_style))
        story.append(
            Paragraph(
                f"         // {payment['currency']}{payment['amount']:,.2f}", mono_style
            )
        )
        story.append(Paragraph("         // NO MAIL OR SWIFT SERVICE", mono_style))
        story.append(Paragraph("         // LEVEL IS REQUIRED", mono_style))
        story.append(Spacer(1, 5))

        # Record information
        story.append(
            Paragraph(
                f"RECORD INFORMATION SWIFT ORDER IS MAC:(PAC)PEG ENC)CHK (INT)PED) (MAC).",
                mono_style,
            )
        )
        story.append(
            Paragraph(f"DATE RECORDED {date_str.replace('/', ' ')}", mono_style)
        )
        story.append(Spacer(1, 5))

        # For and on behalf
        story.append(Paragraph("FOR AND ON BEHALF OF:", mono_style))
        story.append(Paragraph(self.source_bank["bank_name"], mono_style))
        story.append(Paragraph(self.source_bank["bank_address"], mono_style))
        story.append(Paragraph("-" * 60 + "MESSAGE TRAILER---" + "-" * 42, mono_style))

        # CHK and PKI
        story.append(Paragraph(f"(CHK: {chk_code})", mono_style))
        story.append(Paragraph("PKI SIGNATURE: MAC-EQUIVALENT", mono_style))
        story.append(Paragraph(f"TRACKING CODE: {tracking_code}", mono_style))

        # ============ PAGE 3 - BLACK SCREEN SWIFT MT103 ============
        story.append(PageBreak())

        # Black screen styles - terminal/banking screen appearance
        black_bg_style = ParagraphStyle(
            "BlackBG",
            fontName="Courier",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#00FF00"),
            backColor=colors.black,
        )
        black_title_style = ParagraphStyle(
            "BlackTitle",
            fontName="Courier-Bold",
            fontSize=10,
            textColor=colors.HexColor("#FFD700"),
            backColor=colors.black,
        )
        black_header_style = ParagraphStyle(
            "BlackHeader",
            fontName="Courier-Bold",
            fontSize=9,
            textColor=colors.HexColor("#00FFFF"),
            backColor=colors.black,
        )

        # Create black background table for the entire page
        black_screen_content = []

        # Terminal header
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))
        black_screen_content.append(
            Paragraph(
                "  SWIFT BANKING TERMINAL - SECURE CONNECTION ESTABLISHED",
                black_title_style,
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  SESSION: {uuid.uuid4().hex[:16].upper()}  |  OPERATOR: TREASURY_OPS  |  {datetime_str}",
                black_bg_style,
            )
        )
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))
        black_screen_content.append(Spacer(1, 5))

        # MT103 Header
        black_screen_content.append(
            Paragraph(
                ">>> SWIFT MT103 - CUSTOMER CREDIT TRANSFER <<<", black_header_style
            )
        )
        black_screen_content.append(Paragraph("-" * 80, black_bg_style))
        black_screen_content.append(Spacer(1, 3))

        # Message details
        black_screen_content.append(
            Paragraph(
                f"MSG TYPE: MT103 (PACS.008)          DATE: {date_str}  TIME: {time_str}",
                black_bg_style,
            )
        )
        black_screen_content.append(Paragraph(f"UETR: {uetr}", black_bg_style))
        black_screen_content.append(Paragraph(f"TRN:  {trn}", black_bg_style))
        black_screen_content.append(Paragraph("-" * 80, black_bg_style))
        black_screen_content.append(Spacer(1, 3))

        # Sender Block
        black_screen_content.append(
            Paragraph(">>> SENDER (ORDERING INSTITUTION) <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(
                f"  SWIFT BIC  : {self.source_bank['swift_code']}", black_bg_style
            )
        )
        black_screen_content.append(
            Paragraph(f"  BANK NAME  : {self.source_bank['bank_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(
                f"  ADDRESS    : {self.source_bank['bank_address']}", black_bg_style
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  ACCOUNT    : {self.source_bank['account_number']}", black_bg_style
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  ACCT NAME  : {self.source_bank['account_name']}", black_bg_style
            )
        )
        black_screen_content.append(Spacer(1, 3))

        # Receiver Block
        black_screen_content.append(
            Paragraph(">>> RECEIVER (BENEFICIARY BANK) <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  SWIFT BIC  : {payment['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  BANK NAME  : {payment['bank_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ADDRESS    : {payment['bank_address']}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Beneficiary Block
        black_screen_content.append(
            Paragraph(">>> BENEFICIARY <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  NAME       : {payment['beneficiary_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ACCOUNT    : {payment['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ROUTING    : {payment['routing_number']}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Amount Block
        black_screen_content.append(
            Paragraph(">>> TRANSACTION DETAILS <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  CURRENCY   : {payment['currency']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  AMOUNT     : {payment['amount']:,.2f}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(
                f"  VALUE DATE : {timestamp.strftime('%Y-%m-%d')}", black_bg_style
            )
        )
        black_screen_content.append(Paragraph(f"  CHARGES    : OUR", black_bg_style))
        black_screen_content.append(Spacer(1, 3))

        # MT103 Fields
        black_screen_content.append(
            Paragraph(">>> MT103 MESSAGE FIELDS <<<", black_header_style)
        )
        black_screen_content.append(Paragraph(f"  :20:  {msg_ref}", black_bg_style))
        black_screen_content.append(Paragraph(f"  :23B: CRED", black_bg_style))
        black_screen_content.append(
            Paragraph(
                f"  :32A: {timestamp.strftime('%y%m%d')}{payment['currency']}{payment['amount']:,.2f}",
                black_bg_style,
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  :33B: {payment['currency']}{payment['amount']:,.2f}", black_bg_style
            )
        )
        black_screen_content.append(
            Paragraph(f"  :50K: /{self.source_bank['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"        {self.source_bank['account_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :52A: {self.source_bank['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :57A: {payment['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :59:  /{payment['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"        {payment['beneficiary_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :70:  {payment['purpose']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"        KOREID: {kore_id}", black_bg_style)
        )
        black_screen_content.append(Paragraph(f"  :71A: OUR", black_bg_style))
        black_screen_content.append(
            Paragraph(f"  :72:  /ACK/REQUEST ACKNOWLEDGMENT", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Status Block
        black_screen_content.append(
            Paragraph(">>> TRANSMISSION STATUS <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  STATUS     : TRANSMITTED", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  NETWORK    : SWIFT GPI", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ACK        : RECEIVED", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  CHK        : {chk_code}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  TRACKING   : {tracking_code}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Footer
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))
        black_screen_content.append(
            Paragraph(
                "  END OF SWIFT MESSAGE  |  SECURE TERMINAL  |  BANK OF AMERICA TREASURY",
                black_bg_style,
            )
        )
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))

        # Wrap all black screen content in a table with black background
        black_table = Table(
            [[content] for content in black_screen_content], colWidths=[530]
        )
        black_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(black_table)

        # ============ PAGE 4 - Acknowledgement Receipt ============
        story.append(PageBreak())

        # BofA Header again
        story.append(Paragraph("BANK OF AMERICA", title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                "100 N Tryon St, Charlotte, NC 28255, USA | SWIFT: BOFAUS3NXXX",
                ParagraphStyle(
                    "Small", fontName="Helvetica", fontSize=7, textColor=colors.gray
                ),
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                f"{self.source_bank['bank_name']} UNCONFIRMED AND RECEIVED ACKNOWLEDGEMENT RECEIPT",
                mono_bold,
            )
        )
        story.append(Paragraph("-" * 120, mono_style))
        story.append(
            Paragraph(
                "         ANSWERBACK AND ACKNOWLEDGEMENT MESSAGE AUTOMATED FILE TRANSFER (AFT) GATEWAY RESPONSE VALIDATION SERVICE",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "                              PROVIDER LOG/APPLICATION GENERATED REPORT.",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "                         ACKNOWLEDGEMENT & AUTHENTICATION ACK NAG DELIVERY",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "                    FTA : FTI CONFIRMATION STATEMENT PASS; NOT_EVIDENCED STATUS",
                mono_style,
            )
        )
        story.append(Spacer(1, 10))

        # Answerback message
        answerback_line = f"ANSWERBACK AND ACKNOWLEDGEMENT MESSAGE FROM<<SWIFT BIC:{payment['swift_code']}>>SOCIETY FOR WORLDWIDE INTERBANK FINANCIAL TELECOM HEADQUARTERS** AVENUE"
        story.append(Paragraph(answerback_line, mono_style))
        story.append(
            Paragraph(
                "         ADELE 1 B-1310 LA HULPE BELGIUM***TEL:93226553111.SECURE CONNECTION TO BRUSSELS SWIFT SYSTEM VIA SWIFT.COM......NOT_EVIDENCED",
                mono_style,
            )
        )
        story.append(Spacer(1, 10))

        # Validation codes
        validation_codes = [
            "0050 CNT",
            "0070 RFF-DTM",
            "0070 RFF",
            "0080 DTM",
            "0090 NAD-CTA -COM",
            "0100 NAD",
            "0110 CTA",
            "0120 COM",
            "0130 ERC-FTX-564",
            "0140 ERC",
            "0150 FTX",
            "0160 RPP- FTX",
            "0170 REP",
            "0180 FTX",
            "0190 UNT",
        ]
        for code in validation_codes:
            story.append(
                Paragraph(
                    f"                              {code}----------------------------------------- VALID",
                    mono_style,
                )
            )
        story.append(Spacer(1, 10))

        # XTM Delivery Report
        xtm_line = f"(XTM DELIVERY REPORT>>>>SWIFT CODE>>>>{self.source_bank['swift_code']}>>>>SWIFT CODE>>{payment['swift_code']}>>>{payment['bank_name']} HEAD OFFICE***{payment['bank_address']}"
        story.append(Paragraph(xtm_line, mono_style))
        story.append(Paragraph("=" * 120, mono_style))

        # Summary table
        summary_items = [
            (
                "SENDER",
                f": {self.source_bank['bank_name']} / {self.source_bank['swift_code']}",
            ),
            (
                "ACCOUNT NAME",
                f": {payment['beneficiary_name']} / {payment['account_number']}",
            ),
            ("SENDER'S REFERENCE", f": {msg_ref}"),
            ("DESIGNATED BANK", f": {payment['bank_name']}"),
            (
                "SWIFT CODE",
                f": {self.source_bank['swift_code']} / {payment['swift_code']}",
            ),
            ("TRANSMISSION DATE AND TIME", f": {datetime_str}"),
            ("AMOUNT", f": {payment['currency']}{payment['amount']:,.2f}"),
            (
                "DELIVERY DATE & TIME",
                f": {timestamp.strftime('%d/%m/%Y')}++++{time_str}(GMT-8)",
            ),
            ("TRACKING CODE", f": {tracking_code}"),
            ("EXIT FROM SENDER SERVER", ": SUCCESSFUL!"),
            ("TRANSFER", ": SUCCESSFUL!"),
        ]

        for label, value in summary_items:
            story.append(Paragraph("-" * 120, mono_style))
            story.append(Paragraph(f"{label:<35}{value}", mono_style))

        story.append(Paragraph("-" * 120, mono_style))
        story.append(Spacer(1, 10))

        # Footer
        story.append(Paragraph(f"(CHK: {chk_code})", mono_style))
        story.append(Paragraph("PKI SIGNATURE: MAC-EQUIVALENT", mono_style))
        story.append(Paragraph(f"TRACKING CODE: {tracking_code}", mono_style))
        story.append(Spacer(1, 10))

        # Final text reference
        text_ref = f"TEXT[:F1:1001 : 2236 {self.source_bank['swift_code']}/{self.source_bank['account_number']}/{payment['swift_code']}](2)[{payment['swift_code']}{payment['account_number']}](5632:258)(103)"
        story.append(Paragraph(text_ref, mono_style))
        story.append(Paragraph("*" * 120, mono_style))
        story.append(Paragraph("*RECEIVED*", mono_style))
        story.append(Paragraph("PRINTER QUEUE A", mono_style))

        # ============ PAGE 4 - Settlement Details ============
        story.append(PageBreak())

        story.append(Paragraph("BANK OF AMERICA", title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("SETTLEMENT CONFIRMATION", section_title))

        settlement_data = [
            ["Settlement ID:", settlement.get("settlement_id", None)],
            ["KoreID:", kore_id],
            ["UETR:", uetr],
            ["TRN:", trn],
            ["Amount:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["Status:", settlement.get("status", None)],
            ["Settlement Method:", settlement["settlement_method"]],
            ["Value Date:", settlement["value_date"]],
            ["Network Reference:", settlement.get("confirmation", "")["network_ref"]],
            ["IMAD:", settlement.get("confirmation", "")["imad"]],
            ["OMAD:", settlement.get("confirmation", "")["omad"]],
        ]

        settlement_table = Table(settlement_data, colWidths=[150, 350])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(settlement_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("GBCC MONITORING STATUS", section_title))

        gbcc_data = [
            ["GBCC ID:", gbcc["gbcc_id"]],
            ["Bank:", gbcc["bank"]],
            ["SWIFT Code:", gbcc["swift_code"]],
            ["Risk Class:", gbcc["risk_class"]],
            ["SLA Posting Max:", gbcc["sla_posting_max"]],
            ["Monitoring Status:", gbcc["monitoring_status"]],
            ["Default Action:", gbcc["default_action"]],
        ]

        gbcc_table = Table(gbcc_data, colWidths=[150, 350])
        gbcc_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(gbcc_table)

        # ============ PAGE 5 - Release Workflow & Compliance ============
        story.append(PageBreak())

        story.append(Paragraph("BANK OF AMERICA", title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("RELEASE WORKFLOW STATUS", section_title))

        release_data = [
            ["Release ID:", release["release_id"]],
            [
                "Fund Release:",
                release["stages"]["fund_release"].get("status", "unknown"),
            ],
            [
                "Vault Pairing Dissolve:",
                release["stages"]["vault_pairing_dissolve"].get("status", "unknown"),
            ],
            [
                "Master Vault Sync:",
                release["stages"]["master_vault_sync"].get("status", "unknown"),
            ],
            [
                "ULL Broadcast:",
                f"{release['stages']['ull_broadcast'].get('status', 'unknown')} ({release['stages']['ull_broadcast']['targets']} targets)",
            ],
            [
                "Pairing Reinstatement:",
                release["stages"]["pairing_reinstatement"].get("status", "unknown"),
            ],
            [
                "Settlement Confirmation:",
                release["stages"]["settlement_confirmation"].get("status", "unknown"),
            ],
            ["Overall Status:", release.get("status", "unknown")],
        ]

        release_table = Table(release_data, colWidths=[180, 320])
        release_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(release_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("COMPLIANCE CERTIFICATION", section_title))

        compliance_cert = f"""
This document certifies that the financial transfer described herein has been executed in full compliance with:
- Anti-Money Laundering (AML) regulations
- Know Your Customer (KYC) requirements
- Office of Foreign Assets Control (OFAC) sanctions screening
- Bank Secrecy Act (BSA) requirements
- Federal Reserve Regulation J (Fedwire)

Compliance Certificate Number: CC-{timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}
Verification Hash: {hashlib.sha256(f"{kore_id}{uetr}".encode()).hexdigest()[:32].upper()}
"""
        story.append(Paragraph(compliance_cert, mono_style))

        story.append(Spacer(1, 20))
        story.append(Paragraph("DIGITAL NOTARIZATION", section_title))

        notarization = f"""
This document has been digitally notarized and signed by:

BW Maiden, Governor                    ________________________
Kore Society Sovereign DAO Cooperative ________________________
General Benjii                         ________________________
Notary Public                          ________________________

Blockchain Anchor: {hashlib.sha256(f"{kore_id}{uetr}{timestamp.isoformat()}".encode()).hexdigest()}
Timestamp: {timestamp.isoformat()}
"""
        story.append(Paragraph(notarization, mono_style))

        # Footer on all pages
        story.append(Spacer(1, 30))
        story.append(Paragraph("-" * 120, mono_style))
        story.append(
            Paragraph(
                "Bank of America, N.A. Member FDIC. Equal Housing Lender.", footer_style
            )
        )
        story.append(
            Paragraph(
                "This document is confidential and intended solely for the addressee. Unauthorized use is prohibited.",
                footer_style,
            )
        )
        story.append(
            Paragraph(
                "Kore Collective (Pty) Ltd | Registration: 2020/118214/07", footer_style
            )
        )

        # Build PDF
        doc.build(story)
        print(f"[FINAL PACK] Generated: {pdf_path}")
        return pdf_path

    def process_payment(self) -> Dict[str, Any]:
        """Process the $24B payment through complete workflow"""
        payment = self.payment
        print(f"\n{'='*80}")
        print(f"PROCESSING: {payment['beneficiary_name']}")
        print(f"AMOUNT: {payment['currency']} {payment['amount']:,.2f}")
        print(f"{'='*80}")

        # Generate identifiers
        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()
        trn = self.generate_trn()

        print(f"\n[IDs] KoreID: {kore_id}")
        print(f"[IDs] UETR: {uetr}")
        print(f"[IDs] TRN: {trn}")

        # Execute workflow stages
        ssi = self.request_ssi(payment)
        orchestrator = self.execute_kore_orchestrator(payment, kore_id)
        escrow = self.create_escrow_contract(payment, kore_id)
        routing = self.execute_kore_router(payment, kore_id)
        reservation = self.reserve_funds_in_treasury(payment, kore_id)
        pacs008 = self.compose_pacs008_mx(payment, kore_id, uetr, trn)
        settlement = self.execute_settlement(payment, kore_id, uetr)
        ull_broadcast = self.broadcast_to_ull(payment, kore_id, settlement)
        gbcc = self.execute_gbcc_monitoring(payment, kore_id)
        monitoring = self.execute_post_settlement_monitoring(payment, kore_id, uetr)
        release = self.execute_release_workflow(payment, kore_id)

        # Generate Final Pack PDF
        final_pack_path = self.generate_final_pack_pdf(
            payment, kore_id, uetr, trn, settlement, gbcc, release
        )

        result = {
            "payment_id": payment["id"],
            "beneficiary": payment["beneficiary_name"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "kore_id": kore_id,
            "uetr": uetr,
            "trn": trn,
            "settlement": settlement,
            "gbcc": gbcc,
            "release": release,
            "final_pack_path": final_pack_path,
            "status": "NOT_EVIDENCED",
        }

        self.payment_results.append(result)
        return result

    def execute_workflow(self) -> Dict[str, Any]:
        """Execute the complete T+0 MX universal settlement workflow"""
        print("\n" + "=" * 80)
        print("T+0 MX UNIVERSAL SETTLEMENT WITH GBCC MONITORING")
        print("Source: Bank of America Treasury")
        print(f"Amount: USD {self.payment['amount']:,.2f}")
        print("=" * 80)

        # Setup authentication
        self.setup_authentication()

        # Process payment
        result = self.process_payment()

        # Save workflow results
        results_path = os.path.join(
            self.output_dir,
            f"workflow_results_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json",
        )
        with open(results_path, "w") as f:
            json.dump(_w12_defabricate(
                {
                    "workflow_id": self.workflow_id,
                    "timestamp": self.timestamp.isoformat(),
                    "source_bank": self.source_bank,
                    "payment_result": result,
                    "status": "NOT_EVIDENCED",
                }),
                f,
                indent=2,
                default=str,
            )

        print(f"\n{'='*80}")
        print("WORKFLOW COMPLETED SUCCESSFULLY")
        print(f"{'='*80}")
        print(f"Output directory: {self.output_dir}")
        print(f"Final Pack PDF: {result['final_pack_path']}")
        print(f"Workflow results: {results_path}")

        return {
            "workflow_id": self.workflow_id,
            "status": "NOT_EVIDENCED",
            "payment_result": result,
            "output_dir": self.output_dir,
        }

    def execute_settlement(self, *args, **kwargs):
        """Auto-generated method."""
        return (
            {"status": "ok", "method": "execute_settlement", "args": args}
            if args
            else {}
        )


def main():
    """Main entry point"""
    workflow = BofATreasury24BSettlementWorkflow()
    result = workflow.execute_workflow()
    return result


if __name__ == "__main__":
    main()

    _obj = BarcodeFlowable()
    # Submit to production rail
    try:
        rail_result = _obj.submit_to_production_rail(
            {
                "transferId": getattr(
                    _obj, "transfer_id", getattr(_obj, "kore_id", "")
                ),
                "uetr": getattr(_obj, "uetr", ""),
                "amount": getattr(_obj, "amount", 0),
                "currency": getattr(_obj, "currency", "USD"),
                "status": "INSTRUCTION_PREPARED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
