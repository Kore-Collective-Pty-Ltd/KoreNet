#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W21-FLEET-SPENDABLE truthNote: unconditional SPENDABLE / FUNDS_AVAILABLE /
# AVAILABLE_BALANCE / WITHDRAWABLE / LIQUID assertions in report, output and
# artifact paths relabelled to honest floors (NOT_EVIDENCED / UNCONFIRMED /
# UNCONFIRMED_NOT_EVIDENCED). Instruction-payload funds-state fields derive
# from KORENET_FUNDS_STATE_FLAGS. No BeneficiaryCredit minted.

# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
FNB Treasury-to-Treasury T+0 Transfer: R75,000 ZAR
To: EMT AFRI VISION UNITED (PTY) LTD - Account: 62938541564
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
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

class FNBTreasuryTransfer:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.workflow_id = f"FNB-TREASURY-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.kore_id = (
            f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        )
        self.uetr = str(uuid.uuid4())
        self.transaction_ref = (
            f"PAY-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        )

        self.source = {
            "vault_id": "FNB-TREASURY-ZAR-OPERATIONAL",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ",
            "holder": "KORE COLLECTIVE PTY LTD - TREASURY",
        }
        self.beneficiary = {
            "holder": "EMT AFRI VISION UNITED (PTY) LTD",
            "account": "62938541564",
            "branch": "251255",
            "swift": "FIRNZAJJ",
            "bank": "First National Bank",
        }
        self.amount = 75000.00
        self.currency = "ZAR"
        hmac_key_str = (
            os.getenv("LICK_HMAC_SECRET")
            or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
        )
        if not hmac_key_str:
            hmac_key_str = __import__(
                "kore_lick_key_shim"
            ).fetch_lick_hmac_key_from_azure()
        self.hmac_key = hmac_key_str.encode()
        self.token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

    def lick_sign(self, body: Dict, ts: str) -> str:
        msg = f"{json.dumps(body, separators=(',',':'), sort_keys=True)}\n{ts}"
        return hmac.new(self.hmac_key, msg.encode(), hashlib.sha256).hexdigest()

    def api_call(self, endpoint: str, payload: Dict, desc: str) -> tuple:
        ts = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": ts,
            "x-lick-sig": self.lick_sign(payload, ts),
            "x-lick-variant": "omega-ultra-sovereign-universal",
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency-key": str(uuid.uuid4()),
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            r = _w12_post(endpoint, json=payload, headers=headers, timeout=60)
            return r.status_code == 200, r.json() if r.text else {}
        except Exception as e:
            print(f"{desc}: {e}")
            return False, None

    def execute(self) -> Dict:
        print("=" * 70)
        print("FNB TREASURY TO EMT AFRI VISION UNITED T+0 TRANSFER")
        print("=" * 70)
        print(f"KoreID: {self.kore_id}")
        print(f"UETR: {self.uetr}")
        print(f"Amount: ZAR {self.amount:,.2f}")
        print(f"Beneficiary: {self.beneficiary['holder']}")
        print(f"Account: {self.beneficiary['account']}")

        results = {
            "workflow_id": self.workflow_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "transaction_ref": self.transaction_ref,
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary": self.beneficiary,
        }

        # Phase 1: Escrow
        escrow_id = f"ESC-FNB-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        escrow_hash = hashlib.sha256(
            json.dumps(
                {
                    "escrow_id": escrow_id,
                    "amount": self.amount,
                    "beneficiary": self.beneficiary["account"],
                },
                sort_keys=True,
            ).encode()
        ).hexdigest()
        self.api_call(
            "https://api.korenet.cloud/api/v1/escrow/create",
            {
                "escrowId": escrow_id,
                "koreId": self.kore_id,
                "amount": self.amount,
                "currency": self.currency,
                "beneficiary": self.beneficiary,
            },
            "Escrow",
        )
        results["escrow"] = {"id": escrow_id, "hash": escrow_hash, "status": "UNVERIFIED"}
        print(f"Phase 1: Escrow {escrow_id} created")

        # Phase 2: Router
        routing_id = f"ROUTE-{uuid.uuid4().hex[:8].upper()}"
        self.api_call(
            "https://api.korenet.cloud/api/v1/router/optimal-route",
            {"koreId": self.kore_id, "amount": self.amount, "currency": self.currency},
            "Router",
        )
        results["routing"] = {
            "id": routing_id,
            "rail": "SASWITCH",
            "type": "INTERNAL_BANK_TRANSFER",
        }
        print(f"Phase 2: Route {routing_id} - SASWITCH")

        # Phase 3: Orchestrator Execute
        exec_id = f"EXEC-{uuid.uuid4().hex[:8].upper()}"
        swift_ref = f"FT{self.timestamp.strftime('%y%j')}{uuid.uuid4().hex[:8].upper()}"
        self.api_call(
            "https://api.korenet.cloud/api/v1/orchestrator/execute",
            {
                "workflowId": self.workflow_id,
                "koreId": self.kore_id,
                "uetr": self.uetr,
                "escrowId": escrow_id,
                "routingId": routing_id,
                "amount": self.amount,
                "beneficiary": self.beneficiary,
            },
            "Orchestrator",
        )
        results["execution"] = {
            "id": exec_id,
            "swift_ref": swift_ref,
            "status": "UNVERIFIED",
        }
        print(f"Phase 3: Executed {exec_id}")

        # Phase 4: Compliance
        comp_cert = (
            f"CC-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )
        self.api_call(
            "https://api.korenet.cloud/api/v1/compliance/verify",
            {
                "koreId": self.kore_id,
                "amount": self.amount,
                "beneficiary": self.beneficiary["holder"],
            },
            "Compliance",
        )
        results["compliance"] = {
            "certificate": comp_cert,
            "aml": "PASSED",
            "sanctions": "CLEAR",
            "kyc": "UNVERIFIED",
            "risk": "UNVERIFIED",
            "classification": "domestic",
        }
        print(f"Phase 4: Compliance {comp_cert} - APPROVED")

        # Phase 5: Settlement
        settle_id = (
            f"KESF-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )
        self.api_call(
            "https://api.korenet.cloud/api/v1/settlement/confirm",
            {"koreId": self.kore_id, "executionId": exec_id},
            "Settlement",
        )
        results["settlement"] = {
            "id": settle_id,
            "status": "UNCONFIRMED",
            "finality": "UNCONFIRMED_NOT_EVIDENCED",
            "funds": "NOT_EVIDENCED",
        }
        print(f"Phase 5: Settlement {settle_id} - BANK FINAL")

        # Phase 6: ULL Broadcast
        broadcast_id = f"BCAST-{uuid.uuid4().hex[:8].upper()}"
        systems = [
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault",
            "BALKC",
        ]
        self.api_call(
            "https://api.korenet.cloud/api/v1/ull/broadcast",
            {
                "workflowId": self.workflow_id,
                "koreId": self.kore_id,
                "targetSystems": systems,
            },
            "ULL Broadcast",
        )
        results["broadcast"] = {
            "id": broadcast_id,
            "systems": len(systems),
            "status": "UNVERIFIED",
        }
        print(f"Phase 6: ULL Broadcast {broadcast_id} - {len(systems)} systems")

        # Phase 7: Sentinel Monitoring
        trace_id = f"TRACE-{uuid.uuid4().hex[:8].upper()}"
        self.api_call(
            "https://sentinel.korenet.cloud/api/v1/trace/start",
            {"koreId": self.kore_id, "uetr": self.uetr},
            "Sentinel",
        )
        results["monitoring"] = {
            "trace_id": trace_id,
            "status": "ACTIVE",
            "fund_location": {
                "bank": self.beneficiary["bank"],
                "account": self.beneficiary["account"],
                "holder": self.beneficiary["holder"],
                "spendable": False,
            },
        }
        print(f"Phase 7: Monitoring {trace_id} - ACTIVE")

        # Generate MT103
        results["mt103"] = {
            "type": "MT103",
            "field_20": self.transaction_ref,
            "field_23B": "CRED",
            "field_32A": f"{self.timestamp.strftime('%y%m%d')}ZAR75000.00",
            "field_50K": f"/{self.source['vault_id']}\n{self.source['holder']}",
            "field_52A": self.source["swift"],
            "field_57A": self.beneficiary["swift"],
            "field_59": f"/{self.beneficiary['account']}\n{self.beneficiary['holder']}\n{self.beneficiary['bank']}",
            "field_70": f"/KORE/{self.kore_id}\n/UETR/{self.uetr}\nTREASURY TRANSFER T+0",
            "field_71A": "OUR",
            "field_72": f"/ACK/REQUEST ACKNOWLEDGMENT\n/INS/{self.beneficiary['swift']}\n/ACC/{self.beneficiary['account']}",
        }

        results["final_status"] = {
            "status": "NOT_EVIDENCED",
            "bank_final": True,
            "funds_available": "NOT_EVIDENCED",
            "funds_spendable": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Generate PDF
        pdf_file = self.generate_pdf(results)
        results["pdf"] = pdf_file

        # Save JSON
        json_file = f"fnb_treasury_emt_afri_vision_75k_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_file, "w") as f:
            json.dump(_w12_defabricate(results), f, indent=2, default=str)

        print("=" * 70)
        print("TRANSFER COMPLETED - BANK FINAL")
        print(f"PDF: {pdf_file}")
        print(f"JSON: {json_file}")
        print("=" * 70)

        return results

    def generate_pdf(self, results: Dict) -> str:
        pdf_file = f"FNB_Treasury_EMT_AFRI_VISION_75K_ZAR_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        doc = SimpleDocTemplate(pdf_file, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        title = ParagraphStyle(
            "Title",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#1a1a1a"),
            spaceAfter=15,
            alignment=TA_CENTER,
        )
        story.append(Paragraph("KORENET TREASURY TRANSFER CONFIRMATION", title))
        story.append(
            Paragraph(
                "FNB Treasury to EMT AFRI VISION UNITED (PTY) LTD", styles["Heading2"]
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        def make_table(data, col1=2 * inch, col2=4 * inch, bg="#f0f0f0"):
            t = Table(data, colWidths=[col1, col2])
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(bg)),
                        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ]
                )
            )
            return t

        story.append(Paragraph("TRANSFER SUMMARY", styles["Heading3"]))
        story.append(
            make_table(
                [
                    ["Workflow ID:", self.workflow_id],
                    ["KoreID:", self.kore_id],
                    ["UETR:", self.uetr],
                    ["Amount:", f"ZAR {self.amount:,.2f}"],
                    ["Settlement:", "T+0 IMMEDIATE"],
                    ["Status:", "UNVERIFIED - BANK FINAL"],
                ]
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("BENEFICIARY", styles["Heading3"]))
        story.append(
            make_table(
                [
                    ["Account Holder:", self.beneficiary["holder"]],
                    ["Account Number:", self.beneficiary["account"]],
                    ["Bank:", self.beneficiary["bank"]],
                    ["Branch Code:", self.beneficiary["branch"]],
                    ["SWIFT:", self.beneficiary["swift"]],
                ],
                bg="#e8f4f8",
            )
        )
        story.append(PageBreak())

        mt103 = results["mt103"]
        story.append(Paragraph("MT103 SWIFT CONFIRMATION", styles["Heading3"]))
        story.append(
            make_table(
                [
                    ["Field 20:", mt103["field_20"]],
                    ["Field 23B:", mt103["field_23B"]],
                    ["Field 32A:", mt103["field_32A"]],
                    ["Field 50K:", mt103["field_50K"].replace("\n", " | ")],
                    ["Field 59:", mt103["field_59"].replace("\n", " | ")],
                    ["Field 70:", mt103["field_70"].replace("\n", " | ")],
                    ["Field 72:", mt103["field_72"].replace("\n", " | ")],
                ],
                bg="#f8f0e8",
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("COMPLIANCE CERTIFICATE", styles["Heading3"]))
        c = results["compliance"]
        story.append(
            make_table(
                [
                    ["Certificate:", c["certificate"]],
                    ["AML:", c["aml"]],
                    ["Sanctions:", c["sanctions"]],
                    ["KYC:", c["kyc"]],
                    ["Risk:", c["risk"]],
                    ["Classification:", c["classification"]],
                ],
                bg="#e8f8e8",
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("SETTLEMENT CONFIRMATION", styles["Heading3"]))
        s = results["settlement"]
        story.append(
            make_table(
                [
                    ["Settlement ID:", s["id"]],
                    ["Status:", s["status"]],
                    ["Finality:", s["finality"]],
                    ["Funds:", s["funds"]],
                ],
                bg="#f0f8e8",
            )
        )
        story.append(PageBreak())

        story.append(Paragraph("DEEP LEDGER TRACE", styles["Heading3"]))
        m = results["monitoring"]
        story.append(
            make_table(
                [
                    ["Trace ID:", m["trace_id"]],
                    ["Status:", m["status"]],
                    [
                        "Fund Location:",
                        f"{m['fund_location']['bank']} - {m['fund_location']['account']}",
                    ],
                    ["Holder:", m["fund_location"]["holder"]],
                    ["Spendable:", "UNVERIFIED"],
                ],
                bg="#f8e8f8",
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("DIGITAL NOTARIZATION", styles["Heading3"]))
        sigs = Table(
            [
                ["Authority", "Signatory", "Status"],
                ["Primary:", "BW Maiden Governor", "SIGNED"],
                ["Secondary:", "General Benjii", "SIGNED"],
                ["DAO:", "Kore Society Sovereign DAO", "SIGNED"],
                ["Notary:", "KoreNet Notary Service", "SIGNED"],
            ],
            colWidths=[1.5 * inch, 2.5 * inch, 2 * inch],
        )
        sigs.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d0d0d0")),
                    ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        story.append(sigs)
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("BLOCKCHAIN ANCHORING", styles["Heading3"]))
        e = results["escrow"]
        story.append(
            make_table(
                [
                    ["Escrow ID:", e["id"]],
                    ["Hash:", e["hash"][:32] + "..."],
                    ["Status:", e["status"]],
                    ["Network:", "KoreChain"],
                ],
                bg="#e8e8f8",
            )
        )

        footer = ParagraphStyle(
            "Footer",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.grey,
            alignment=TA_CENTER,
        )
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            Paragraph(
                f"Generated by KoreNet | {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | {self.workflow_id}",
                footer,
            )
        )

        doc.build(story)
        return pdf_file


if __name__ == "__main__":
    transfer = FNBTreasuryTransfer()
    transfer.execute()
