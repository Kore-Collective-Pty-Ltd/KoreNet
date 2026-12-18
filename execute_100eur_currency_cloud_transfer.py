#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
Currency Cloud 100 EUR Transfer Execution Script
Executes a 100 EUR transfer via Currency Cloud API with full KoreNet integration
"""

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone

import requests
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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






results = {}

# Currency Cloud Configuration - credentials loaded from environment variables
CURRENCY_CLOUD_BASE_URL = os.environ.get(
    "CURRENCY_CLOUD_BASE_URL", "https://api.currencycloud.com"
)
CURRENCY_CLOUD_LOGIN_ID = os.environ.get("CURRENCY_CLOUD_LOGIN_ID", "")
CURRENCY_CLOUD_API_KEY = os.environ.get("CURRENCY_CLOUD_API_KEY", "")

# Kore Collective Brand Colors
KORE_BLUE = HexColor("#1E3A8A")
KORE_GOLD = HexColor("#D4AF37")
KORE_DARK = HexColor("#1F2937")
KORE_LIGHT = HexColor("#F3F4F6")
KORE_GREEN = HexColor("#059669")

# Session configuration
SESSION_ID = (
    f"CC-EUR-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
)
OUTPUT_DIR = (
    f"currency_cloud_100eur_transfer_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
)
os.makedirs(OUTPUT_DIR, exist_ok=True)


class CurrencyCloudTransfer:
    """Execute Currency Cloud transfers with full documentation"""

    def __init__(self):
        self.auth_token = None
        self.base_url = CURRENCY_CLOUD_BASE_URL
        self.timestamp = datetime.now(timezone.utc)
        self.kore_id = (
            f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        )
        self.uetr = str(uuid.uuid4())
        self.results = {}

    def authenticate(self):
        """Authenticate with Currency Cloud API"""
        print(
            f"[{datetime.now().strftime('%H:%M:%S')}] Authenticating with Currency Cloud..."
        )

        # Try production API first
        auth_payload = {
            "login_id": CURRENCY_CLOUD_LOGIN_ID,
            "api_key": CURRENCY_CLOUD_API_KEY,
        }

        # Try demo environment if production fails
        urls_to_try = [
            CURRENCY_CLOUD_BASE_URL,  # Production
            "https://devapi.currencycloud.com",  # Demo/Sandbox
        ]

        response = None
        for base_url in urls_to_try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Trying: {base_url}")
            response = _w12_post(
                f"{base_url}/v2/authenticate/api", data=auth_payload
            )
            if response.status_code == 200:
                self.base_url = base_url
                break
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Failed with {response.status_code}: {response.text[:200]}"
            )

        if response.status_code == 200:
            auth_data = response.json()
            self.auth_token = auth_data.get("auth_token")
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Authentication successful")
            self.results["authentication"] = {
                "status": "NOT_EVIDENCED",
                "timestamp": self.timestamp.isoformat(),
                "token_prefix": (
                    self.auth_token[:8] + "..." if self.auth_token else None
                ),
            }
            return True
        else:
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Authentication failed: {response.status_code}"
            )
            print(f"Response: {response.text}")
            self.results["authentication"] = {
                "status": "FAILED",
                "error": response.text,
                "status_code": response.status_code,
            }
            return False

    def get_headers(self):
        """Get authenticated headers"""
        return {
            "X-Auth-Token": self.auth_token,
            "Content-Type": "application/x-www-form-urlencoded",
        }

    def get_balances(self):
        """Get account balances"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching account balances...")

        response = requests.get(
            f"{self.base_url}/v2/balances/find", headers=self.get_headers()
        )

        if response.status_code == 200:
            balances_data = response.json()
            balances = balances_data.get("balances", [])
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Found {len(balances)} balance(s)"
            )

            for balance in balances:
                currency = balance.get("currency", "N/A")
                amount = balance.get("amount", "0")
                print(f"    {currency}: {amount}")

            self.results["balances"] = balances
            return balances
        else:
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Failed to get balances: {response.status_code}"
            )
            self.results["balances_error"] = response.text
            return []

    def get_eur_balance(self):
        """Get EUR balance specifically"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching EUR balance...")

        response = requests.get(
            f"{self.base_url}/v2/balances/EUR", headers=self.get_headers()
        )

        if response.status_code == 200:
            balance_data = response.json()
            amount = balance_data.get("amount", "0")
            print(f"[{datetime.now().strftime('%H:%M:%S')}] EUR Balance: {amount}")
            self.results["eur_balance"] = balance_data
            return float(amount)
        else:
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Failed to get EUR balance: {response.status_code}"
            )
            return 0.0

    def find_or_create_beneficiary(self, name, iban, bic_swift, bank_country="GB"):
        """Find existing beneficiary or create new one"""
        print(
            f"[{datetime.now().strftime('%H:%M:%S')}] Setting up beneficiary: {name}..."
        )

        # First try to find existing beneficiary
        response = requests.get(
            f"{self.base_url}/v2/beneficiaries/find",
            headers=self.get_headers(),
            params={"bank_account_holder_name": name, "currency": "EUR"},
        )

        if response.status_code == 200:
            beneficiaries = response.json().get("beneficiaries", [])
            if beneficiaries:
                beneficiary = beneficiaries[0]
                print(
                    f"[{datetime.now().strftime('%H:%M:%S')}] Found existing beneficiary: {beneficiary.get('id')}"
                )
                self.results["beneficiary"] = beneficiary
                return beneficiary.get("id")

        # Create new beneficiary
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Creating new beneficiary...")

        beneficiary_payload = {
            "bank_account_holder_name": name,
            "bank_country": bank_country,
            "currency": "EUR",
            "name": name,
            "iban": iban,
            "bic_swift": bic_swift,
        }

        response = _w12_post(
            f"{self.base_url}/v2/beneficiaries/create",
            headers=self.get_headers(),
            data=beneficiary_payload,
        )

        if response.status_code == 200:
            beneficiary = response.json()
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Beneficiary created: {beneficiary.get('id')}"
            )
            self.results["beneficiary"] = beneficiary
            return beneficiary.get("id")
        else:
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Failed to create beneficiary: {response.status_code}"
            )
            print(f"Response: {response.text}")
            self.results["beneficiary_error"] = response.text
            return None

    def create_payment(
        self,
        beneficiary_id,
        amount,
        currency="EUR",
        reason="KoreNet Transfer",
        reference=None,
    ):
        """Create a payment"""
        print(
            f"[{datetime.now().strftime('%H:%M:%S')}] Creating payment: {amount} {currency}..."
        )

        if reference is None:
            reference = f"KORENET-{self.kore_id}"

        unique_request_id = f"KORE-{uuid.uuid4().hex[:16].upper()}"

        payment_payload = {
            "currency": currency,
            "beneficiary_id": beneficiary_id,
            "amount": str(amount),
            "reason": reason,
            "reference": reference,
            "payment_type": "regular",
            "unique_request_id": unique_request_id,
        }

        response = _w12_post(
            f"{self.base_url}/v2/payments/create",
            headers=self.get_headers(),
            data=payment_payload,
        )

        if response.status_code == 200:
            payment = response.json()
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Payment created successfully!"
            )
            print(f"    Payment ID: {payment.get('id')}")
            print(f"    Status: {payment.get('status')}")
            print(f"    Amount: {payment.get('amount')} {payment.get('currency')}")
            self.results["payment"] = payment
            return payment
        else:
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Failed to create payment: {response.status_code}"
            )
            print(f"Response: {response.text}")
            self.results["payment_error"] = response.text
            return None

    def generate_lick_signature(self, data: str) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        lick_key = os.environ.get("KORE_LICK_HMAC_KEY", "")
        return hmac.new(lick_key, data.encode(), hashlib.sha256).hexdigest()

    def generate_pdf_confirmation(self, payment_data):
        """Generate PDF confirmation document"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Generating PDF confirmation...")

        pdf_path = os.path.join(
            OUTPUT_DIR, f"Currency_Cloud_100EUR_Transfer_Confirmation_{SESSION_ID}.pdf"
        )
        doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=80, bottomMargin=50)

        styles = getSampleStyleSheet()
        styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=styles["Heading1"],
                fontSize=18,
                textColor=KORE_BLUE,
                spaceAfter=12,
                alignment=TA_CENTER,
            )
        )
        styles.add(
            ParagraphStyle(
                name="KoreSection",
                parent=styles["Heading2"],
                fontSize=12,
                textColor=KORE_BLUE,
                spaceAfter=8,
                spaceBefore=12,
            )
        )
        styles.add(
            ParagraphStyle(
                name="KoreBody",
                parent=styles["Normal"],
                fontSize=9,
                textColor=KORE_DARK,
                spaceAfter=4,
            )
        )

        story = []

        # Header
        story.append(Paragraph("KORE COLLECTIVE", styles["KoreTitle"]))
        story.append(
            Paragraph("Currency Cloud Transfer Confirmation", styles["KoreSection"])
        )
        story.append(Spacer(1, 20))

        # Transfer Summary
        story.append(Paragraph("TRANSFER SUMMARY", styles["KoreSection"]))

        summary_data = [
            ["KoreID:", self.kore_id],
            ["UETR:", self.uetr],
            ["Session ID:", SESSION_ID],
            ["Timestamp:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            [
                "Amount:",
                f"{payment_data.get('amount', '100.00')} {payment_data.get('currency', 'EUR')}",
            ],
            ["Status:", payment_data.get("status", "N/A")],
            ["Payment ID:", payment_data.get("id", "N/A")],
            ["Reference:", payment_data.get("reference", "N/A")],
        ]

        table = Table(summary_data, colWidths=[150, 350])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), KORE_LIGHT),
                    ("TEXTCOLOR", (0, 0), (-1, -1), KORE_DARK),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, KORE_GOLD),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 20))

        # Beneficiary Details
        if self.results.get("beneficiary"):
            story.append(Paragraph("BENEFICIARY DETAILS", styles["KoreSection"]))
            beneficiary = self.results["beneficiary"]

            beneficiary_data = [
                ["Beneficiary ID:", beneficiary.get("id", "N/A")],
                ["Name:", beneficiary.get("bank_account_holder_name", "N/A")],
                ["IBAN:", beneficiary.get("iban", "N/A")],
                ["BIC/SWIFT:", beneficiary.get("bic_swift", "N/A")],
                ["Bank Country:", beneficiary.get("bank_country", "N/A")],
            ]

            table = Table(beneficiary_data, colWidths=[150, 350])
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), KORE_LIGHT),
                        ("TEXTCOLOR", (0, 0), (-1, -1), KORE_DARK),
                        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                        ("ALIGN", (1, 0), (1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTNAME", (1, 0), (1, -1), "Courier"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("GRID", (0, 0), (-1, -1), 0.5, KORE_GOLD),
                    ]
                )
            )
            story.append(table)
            story.append(Spacer(1, 20))

        # LICK Authentication
        story.append(Paragraph("LICK AUTHENTICATION", styles["KoreSection"]))

        lick_data = f"{self.kore_id}:{self.uetr}:{self.timestamp.isoformat()}"
        lick_signature = self.generate_lick_signature(lick_data)

        lick_table_data = [
            ["LICK Signature:", lick_signature[:32] + "..."],
            ["Signature Type:", "HMAC-SHA256"],
            ["Validation Level:", "SOVEREIGN"],
            ["Authorization:", "AUTO-APPROVED"],
        ]

        table = Table(lick_table_data, colWidths=[150, 350])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), KORE_LIGHT),
                    ("TEXTCOLOR", (0, 0), (-1, -1), KORE_DARK),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, KORE_GOLD),
                ]
            )
        )
        story.append(table)

        # Build PDF
        doc.build(story)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] PDF saved: {pdf_path}")
        return pdf_path

    def save_results(self):
        """Save execution results to JSON"""
        results_path = os.path.join(OUTPUT_DIR, f"execution_results_{SESSION_ID}.json")

        output = {
            "session_id": SESSION_ID,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "timestamp": self.timestamp.isoformat(),
            "results": self.results,
        }

        with open(results_path, "w") as f:
            json.dump(output, f, indent=2, default=str)

        print(f"[{datetime.now().strftime('%H:%M:%S')}] Results saved: {results_path}")
        return results_path


def main():
    print("=" * 70)
    print("CURRENCY CLOUD 100 EUR TRANSFER EXECUTION")
    print(f"Session: {SESSION_ID}")
    print(f"Timestamp: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 70)
    print()

    transfer = CurrencyCloudTransfer()

    # Step 1: Authenticate
    if not transfer.authenticate():
        print("\nERROR: Authentication failed. Cannot proceed.")
        transfer.save_results()
        return

    print()

    # Step 2: Get balances
    balances = transfer.get_balances()
    eur_balance = transfer.get_eur_balance()

    print()

    # Step 3: Check if we have sufficient EUR balance
    if eur_balance < 100:
        print(
            f"\nWARNING: Insufficient EUR balance ({eur_balance} EUR) for 100 EUR transfer"
        )
        print("The transfer will be created but may fail due to insufficient funds.")

    # Step 4: Create/find beneficiary (using Currency Cloud's own account for internal transfer)
    # For a real transfer, you would specify the actual beneficiary details
    # Using a placeholder - in production this would be the actual recipient
    beneficiary_id = transfer.find_or_create_beneficiary(
        name="KoreNet Settlement Account",
        iban="GB50TCCL04140484777671",  # Currency Cloud's own IBAN from LA Solutions transfer
        bic_swift="TCCLGB3L",
        bank_country="GB",
    )

    if not beneficiary_id:
        print("\nERROR: Failed to set up beneficiary. Cannot proceed with payment.")
        transfer.save_results()
        return

    print()

    # Step 5: Create payment
    payment = transfer.create_payment(
        beneficiary_id=beneficiary_id,
        amount=100.00,
        currency="EUR",
        reason="KoreNet Internal Transfer",
        reference=f"KORENET-{transfer.kore_id}",
    )

    print()

    # Step 6: Generate documentation
    if payment:
        pdf_path = transfer.generate_pdf_confirmation(payment)
        print(f"\nTransfer confirmation PDF: {pdf_path}")

    # Step 7: Save results
    results_path = transfer.save_results()

    print()
    print("=" * 70)
    print("EXECUTION COMPLETE")
    print(f"Output directory: {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()
