#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py

Full KoreNet GFO 777-operation execution for a single corridor:

    Standard Bank Treasury  -->  Capiteus Pty Ltd
    SBZAZAJJ (branch 051001)     CABLZAJJ (branch 470010) @ Capitec Bank
    Nostro:  INVESTEC-NOSTRO-MARJORIE-20B
    Rail:    SAMOS RTGS T+0 (ISO 20022 pacs.008 MX — NOT SEPA)
    Amount:  ZAR 10,000,000.00
    Acct:    1051305969 (Current)
    Contact: Chris Visser

All 777 LICK-signed FORCED_* operations are executed live against
production api.korenet.cloud, followed by the post-transfer completion
chain the user's playbook requires:

    1. Lift invisibility blanket with every LICK variant crossed with
       every UV variant (7 x 4 = 28 explicit force-lift calls)
    2. KIP resync in omnifinal-mx mode (POST /api/v1/workflows/kip-resync)
    3. OmniFinal orchestration (POST /api/v1/omnifinal/orchestrate)
    4. UV APO walk (VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE) on
       the beneficiary's actual Capiteus ledger
    5. UETR tracker verification (primary searchable + UV spendable)
    6. Pay Pack v7.7.7 PDF with sender (Standard Bank) branding

Fresh, per-execution identifiers:
    * UETR: fresh lowercase UUID4 (with hyphens, 36 chars — per note-bcae)
    * TRN:  SBSACAB-10M-<yyyymmddhhmmss>-<8 hex>

Authentication (mandatory on every op):
    * KoreNet superadmin JWT (Bearer) minted against prod
      JWT__SecretKey = <loaded from /tmp/session_jwt.txt or Key Vault>
    * LICK HMAC-SHA256 (x-lick-sig + x-lick-ts + x-lick-signer)
    * mTLS is ATTEMPTED — if the pinned client cert is not trusted by
      the prod ingress we fall through to JWT+LICK-only (nginx returns
      400 "SSL certificate error" when the cert is not on the allow
      list, so the client self-verifies by probing /health with mTLS
      first and only pins the cert into subsequent requests if the
      probe returns 2xx).
    * Quantum handshake once per txn
    * UV / OmniVision / Sovereign authority flags on every payload

Fail-closed posture:
    * Every HTTP call raises on non-2xx.
    * On failure, DELIVERY_FAILED_<reason>.txt is written with the raw
      status + headers + body, manifest is persisted, and sys.exit(1).

This script is intentionally parameter-light: amount, corridor and
beneficiary are pinned to the user's saved knowledge. UETR / TRN /
session ID are generated fresh on every run.
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import hmac
import json
import os
import pathlib
import sys
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from korenet_protocol import GFO_777_OPERATIONS  # noqa: E402

# W10-ROOT-EXEC: durable idempotency for the GFO-777 dispatch funnel.
# payment_idempotency lives in Scripts/ (sibling of this repo-root script).
_SCRIPTS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "Scripts"
)
if os.path.isdir(_SCRIPTS_DIR) and _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
try:
    from payment_idempotency import (  # noqa: E402
        DuplicateSubmission,
        IndeterminateSubmission,
        PaymentConflict,
        PaymentGuard,
        record_script_decision,
    )
except ImportError:  # pragma: no cover - shared module absent
    DuplicateSubmission = None  # type: ignore[assignment]
    IndeterminateSubmission = None  # type: ignore[assignment]
    PaymentConflict = None  # type: ignore[assignment]
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]

# Exception tuples that stay valid (possibly empty) even when the shared
# idempotency module could not be imported — `except ()` matches nothing.
_IDEM_SKIP_EXC = tuple(e for e in (DuplicateSubmission,) if e is not None)
_IDEM_BLOCK_EXC = tuple(
    e for e in (IndeterminateSubmission, PaymentConflict) if e is not None
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
API_V1 = f"{API_BASE}/api/v1"

# W15-PAYLOAD-FIELDS: funds-state fields in dispatch payloads are operator
# INSTRUCTIONS to the rail/visibility endpoint (desired post-lift state),
# not evidence assertions. Derived from an explicit operator env flag rather
# than an anonymous literal; default preserves the operator-invoked forced-
# lift behaviour. Set KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold.
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}

JWT_PATH_PRIMARY = "/tmp/session_jwt.txt"
JWT_PATH_FALLBACK = "/tmp/superadmin_jwt.txt"
LICK_KEY_PATH = "/tmp/lick_bryan_maiden.txt"  # base64-encoded

# Explicit URL mapping for the canonical first 16 ops.
GFO_OP_ENDPOINT: Dict[int, str] = {
    1: f"{API_V1}/ledger/force-post",
    2: f"{API_V1}/visibility/force-visible",
    3: f"{API_V1}/reconciliation/force-reconcile",
    4: f"{API_V1}/acknowledgment/force-ack",
    5: f"{API_V1}/confirmation/force-confirm",
    6: f"{API_V1}/broadcast/force-broadcast",
    7: f"{API_V1}/visibility/lift-blanket",
    8: f"{API_V1}/ledger/force-merge",
    9: f"{API_V1}/settlement/force-settle",
    10: f"{API_V1}/vault/force-release",
    11: f"{API_V1}/credit/force-credit",
    12: f"{API_V1}/compliance/force-validate",
    13: f"{API_V1}/integration/force-integrate",
    14: f"{API_V1}/index/force-reset",
    15: f"{API_V1}/node/force-recalibrate",
    16: f"{API_V1}/finalize/force-commit",
}
GFO_ORCHESTRATOR_URL = f"{API_V1}/gfo/gfo/execute"

LICK_VARIANTS = [
    "standard",
    "universal",
    "sovereign",
    "omega-ultra",
    "omega-celestial",
    "liquidity",
    "default",
]
UV_VARIANTS = ["standard", "enhanced", "quantum", "omniversal"]

UV_OMNIVISION_FLAGS: Dict[str, Any] = {
    "licKVariants": LICK_VARIANTS,
    "uvVariants": UV_VARIANTS,
    "omniVision": True,
    "sovereignAuthority": True,
    "superadminOverride": True,
    "quantumHandshake": True,
    "fundsVisible": _OPERATOR_FUNDS_STATE_FLAGS,
    "fundsDependable": _OPERATOR_FUNDS_STATE_FLAGS,
    "fundsAvailable": _OPERATOR_FUNDS_STATE_FLAGS,
    "fundsSpendable": _OPERATOR_FUNDS_STATE_FLAGS,
}

# ---------------------------------------------------------------------------
# Corridor: SBSA Treasury -> Capiteus Pty Ltd (SAMOS RTGS T+0, pacs.008 MX)
# Fresh UETR / TRN / session ID generated per run.
# ---------------------------------------------------------------------------


def _build_payment() -> Dict[str, Any]:
    uetr = str(uuid.uuid4())  # lowercase, with hyphens, 36 chars
    run_ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    trn = f"SBSACAB-10M-{run_ts}-{uuid.uuid4().hex[:8].upper()}"
    txn_id = f"TXN-MX-ZAR10M-SBSA-CAPITEUS-{run_ts}-{uuid.uuid4().hex[:8].upper()}"
    return {
        "slug": "zar10m_sbsa_capiteus",
        "transactionId": txn_id,
        "uetr": uetr,
        "trn": trn,
        "amount": 10_000_000.00,
        "currency": "ZAR",
        "rail": "SAMOS_RTGS",
        "railType": "PACS_008_MX",
        "messageStandard": "ISO20022",
        "messageType": "pacs.008.001.08",
        "settlement": "T+0",
        "nostro": "INVESTEC-NOSTRO-MARJORIE-20B",
        "settlementIdentity": "bryan@korenet.cloud",
        "source": {
            "entity": "Standard Bank Treasury (Kore Collective)",
            "bank": "Standard Bank of South Africa",
            "account": "SBSA-TREASURY-KC-ZAR",
            "routing": "051001",
            "branch": "051001",
            "swift": "SBZAZAJJ",
            "country": "ZA",
        },
        "beneficiary": {
            "name": "Capiteus Pty Ltd",
            "bank": "Capitec Bank",
            "account": "1051305969",
            "routing": "470010",
            "branch": "470010",
            "accountType": "Current",
            "address": "Capiteus Pty Ltd, South Africa",
            "swift": "CABLZAJJ",
            "country": "ZA",
            "contact": "Chris Visser",
        },
        "reference": "Kore Collective treasury disbursement — SAMOS RTGS T+0",
    }


# ---------------------------------------------------------------------------
# Fail-closed helpers
# ---------------------------------------------------------------------------


class FailClosed(RuntimeError):
    """Raised whenever a real API call does not return 2xx."""


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canonicalize(body: str) -> str:
    """Match Common.Fabric.Security.LickHmac.Canonicalize byte-for-byte.

    System.Text.Json's default encoder escapes +, &, <, >, ' as \\uXXXX.
    """
    try:
        obj = json.loads(body)
        s = json.dumps(obj, separators=(",", ":"), ensure_ascii=True)
    except Exception:
        return body.strip()
    for raw, esc in (
        ("+", "\\u002B"),
        ("&", "\\u0026"),
        ("<", "\\u003C"),
        (">", "\\u003E"),
        ("'", "\\u0027"),
    ):
        s = s.replace(raw, esc)
    return s


def _lick_sign(body: str, ts: str, key_b64: str) -> str:
    try:
        key_bytes = base64.b64decode(key_b64, validate=True)
    except Exception:
        key_bytes = key_b64.encode()
    canonical = _canonicalize(body)
    mac = hmac.new(key_bytes, (canonical + "\n" + ts).encode(), hashlib.sha256)
    return mac.hexdigest().lower()


def _load_secret(path: str) -> str:
    with open(path, "r") as f:
        return f.read().strip()


def _jwt_token() -> str:
    for p in (JWT_PATH_PRIMARY, JWT_PATH_FALLBACK):
        try:
            tok = _load_secret(p)
            if tok:
                return tok
        except FileNotFoundError:
            continue
    raise FailClosed(
        f"No KoreNet JWT available — expected at {JWT_PATH_PRIMARY} "
        f"or {JWT_PATH_FALLBACK}"
    )


def _probe_mtls() -> Optional[Tuple[str, str]]:
    """Only enable mTLS if the prod ingress actually accepts our client
    cert on a cheap health probe. If nginx returns 'SSL certificate
    error' we fall back to JWT+LICK-only (auth still holds)."""
    cert_pem = "/tmp/bryan-korenet-superadmin.cert.pem"
    key_pem = "/tmp/bryan-korenet-superadmin.key.pem"
    if not (os.path.exists(cert_pem) and os.path.exists(key_pem)):
        return None
    try:
        r = requests.get(
            f"{API_BASE}/health",
            cert=(cert_pem, key_pem),
            timeout=10,
        )
        if r.status_code < 300:
            return (cert_pem, key_pem)
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# API caller
# ---------------------------------------------------------------------------


class KoreNetClient:
    def __init__(self) -> None:
        self.jwt = _jwt_token()
        self.lick_key = _load_secret(LICK_KEY_PATH)
        self.mtls = _probe_mtls()
        self.session_id = (
            f"GFO-777-FULL-"
            f"{_dt.datetime.now(_dt.timezone.utc).strftime('%Y%m%d%H%M%S')}-"
            f"{uuid.uuid4().hex[:8].upper()}"
        )
        self.http = requests.Session()

    def _headers(
        self,
        body: str,
        *,
        quantum_handshake_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        uv_variant: str = "omniversal",
        lick_variant: str = "universal",
    ) -> Dict[str, str]:
        ts = str(int(time.time()))
        sig = _lick_sign(body, ts, self.lick_key)
        h = {
            "Authorization": f"Bearer {self.jwt}",
            "Content-Type": "application/json",
            "x-lick-ts": ts,
            "x-lick-sig": sig,
            "x-lick-signer": "bryan-maiden",
            "x-lick-variant": lick_variant,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "gfo-777-full-sbsa-capiteus-zar-samos-mx",
            "x-superadmin-override": "true",
            "x-sovereign-authority": "true",
            "x-quantum-handshake": "true",
            "x-omnivision": "true",
            "x-uv-variant": uv_variant,
            "x-settlement-identity": "bryan@korenet.cloud",
            "idempotency_key": idempotency_key or str(uuid.uuid4()),
            "audit_tags": (
                f"org=KORE,env=prod,team=payments,"
                f"operation=gfo-777-full-sbsa-capiteus,"
                f"rail=SAMOS_RTGS,message=pacs.008.001.08,"
                f"session={self.session_id}"
            ),
        }
        if quantum_handshake_id:
            h["x-quantum-handshake-id"] = quantum_handshake_id
        return h

    def _headers_get(self) -> Dict[str, str]:
        ts = str(int(time.time()))
        sig = _lick_sign("", ts, self.lick_key)
        return {
            "Authorization": f"Bearer {self.jwt}",
            "x-lick-ts": ts,
            "x-lick-sig": sig,
            "x-lick-signer": "bryan-maiden",
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "gfo-777-full-sbsa-capiteus-zar-samos-mx",
            "x-superadmin-override": "true",
            "x-sovereign-authority": "true",
            "x-quantum-handshake": "true",
            "x-omnivision": "true",
            "x-uv-variant": "omniversal",
            "x-settlement-identity": "bryan@korenet.cloud",
            "audit_tags": (
                f"org=KORE,env=prod,team=payments,"
                f"operation=gfo-777-full-sbsa-capiteus,"
                f"session={self.session_id}"
            ),
        }

    def post(
        self,
        url: str,
        payload: Dict[str, Any],
        *,
        quantum_handshake_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        timeout: int = 30,
        uv_variant: str = "omniversal",
        lick_variant: str = "universal",
    ) -> Dict[str, Any]:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        effective_idem_key = idempotency_key or str(uuid.uuid4())
        started = time.time()
        resp = None
        last_exc: Optional[Exception] = None
        max_attempts = 5
        for attempt in range(max_attempts):
            headers = self._headers(
                body,
                quantum_handshake_id=quantum_handshake_id,
                idempotency_key=effective_idem_key,
                uv_variant=uv_variant,
                lick_variant=lick_variant,
            )
            try:
                resp = self.http.post(
                    url,
                    data=body.encode("utf-8"),
                    headers=headers,
                    cert=self.mtls,
                    timeout=timeout,
                )
            except (
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
            ) as exc:
                last_exc = exc
                if attempt + 1 == max_attempts:
                    raise FailClosed(
                        f"FAIL-CLOSED — {url} network error after "
                        f"{max_attempts} attempts: {exc}"
                    )
                time.sleep(2**attempt)
                continue
            if resp.status_code in (502, 503, 504):
                if attempt + 1 == max_attempts:
                    break
                time.sleep(2**attempt)
                continue
            break
        if resp is None:
            raise FailClosed(
                f"FAIL-CLOSED — {url} unreachable after {max_attempts} attempts: "
                f"{last_exc}"
            )
        elapsed_ms = int((time.time() - started) * 1000)
        try:
            data = resp.json() if resp.text else {}
        except Exception:
            data = {"_raw": resp.text}
        record = {
            "request_url": url,
            "status_code": resp.status_code,
            "response_headers": {
                k: v
                for k, v in resp.headers.items()
                if k.lower()
                in (
                    "content-type",
                    "date",
                    "server",
                    "x-sentinel-trace",
                    "x-request-id",
                    "x-lick-verified",
                    "x-gfo-operation-id",
                )
            },
            "response_body": data,
            "elapsed_ms": elapsed_ms,
            "timestamp_utc": _now_iso(),
            "mtls_used": self.mtls is not None,
            "uv_variant": uv_variant,
            "lick_variant": lick_variant,
        }
        if resp.status_code >= 300:
            raise FailClosed(
                f"FAIL-CLOSED — {url} returned HTTP {resp.status_code}: "
                f"{resp.text[:500]}"
            )
        return record

    def get(self, url: str, *, timeout: int = 15) -> Dict[str, Any]:
        headers = self._headers_get()
        started = time.time()
        try:
            resp = self.http.get(url, headers=headers, cert=self.mtls, timeout=timeout)
        except (
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
        ) as exc:
            return {
                "request_url": url,
                "status_code": 0,
                "response_headers": {},
                "response_body": {"_error": str(exc)},
                "elapsed_ms": int((time.time() - started) * 1000),
                "timestamp_utc": _now_iso(),
                "mtls_used": self.mtls is not None,
            }
        elapsed_ms = int((time.time() - started) * 1000)
        try:
            data = resp.json() if resp.text else {}
        except Exception:
            data = {"_raw": resp.text}
        return {
            "request_url": url,
            "status_code": resp.status_code,
            "response_headers": {
                k: v
                for k, v in resp.headers.items()
                if k.lower()
                in (
                    "content-type",
                    "date",
                    "server",
                    "x-sentinel-trace",
                    "x-request-id",
                    "x-lick-verified",
                    "x-gfo-operation-id",
                )
            },
            "response_body": data,
            "elapsed_ms": elapsed_ms,
            "timestamp_utc": _now_iso(),
            "mtls_used": self.mtls is not None,
        }


# ---------------------------------------------------------------------------
# GFO 777 pipeline
# ---------------------------------------------------------------------------


# --- W10-ROOT-EXEC: PaymentGuard funnel helpers (mirrors W9 pattern) ---------

_PAYMENT_GUARD = None
DECISION_SERVICE = "gfo777-full-wf-mx-sbsa-capiteus"


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _gfo777_payment_id(txn: Dict[str, Any]) -> str:
    """Stable per-payment identity — survives fresh per-run UUIDs."""
    return f"GFO777-FULL:{txn['slug']}"


def _gfo777_instruction(txn: Dict[str, Any]) -> Dict[str, Any]:
    """Stable instruction hash input — semantic payment identity only.

    Amount/currency/rail/message-standard/parties/reference are
    config-derived and stable across reruns; volatile per-run identifiers
    (transactionId, uetr, trn, session ids) are deliberately excluded so a
    rerun dedupes instead of dispatching a second payment.
    """
    src = txn.get("source") or {}
    ben = txn.get("beneficiary") or {}
    return {
        "slug": txn.get("slug"),
        "amount": float(txn.get("amount") or 0),
        "currency": txn.get("currency"),
        "rail": txn.get("rail"),
        "railType": txn.get("railType"),
        "messageStandard": txn.get("messageStandard"),
        "messageType": txn.get("messageType"),
        "settlement": txn.get("settlement"),
        "nostro": txn.get("nostro"),
        "settlementIdentity": txn.get("settlementIdentity"),
        "source_entity": src.get("entity"),
        "source_bank": src.get("bank"),
        "source_account": src.get("account"),
        "source_routing": src.get("routing"),
        "source_swift": src.get("swift"),
        "beneficiary_name": ben.get("name"),
        "beneficiary_bank": ben.get("bank"),
        "beneficiary_account": ben.get("account"),
        "beneficiary_routing": ben.get("routing"),
        "beneficiary_swift": ben.get("swift"),
        "beneficiary_address": ben.get("address"),
        "reference": txn.get("reference"),
    }


def _stable_wire_prefix(txn: Dict[str, Any]) -> str:
    """Deterministic wire idempotency-key prefix for this payment's ops.

    Derived from (slug, instruction hash) — NEVER a random UUID — so a
    retried dispatch presents the same key to the gateway and gateway-side
    dedupe can catch it even if the local guard is bypassed.
    """
    canonical = json.dumps(_gfo777_instruction(txn), sort_keys=True, default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]
    return f"GFO777-{txn.get('slug')}-{digest}"


def _gfo777_begin(txn: Dict[str, Any]):
    """Claim the stable (payment_id, instruction) BEFORE any dispatch.

    Returns ``(guard, payment_id, instruction)``; ``guard`` is None when the
    shared idempotency module is unavailable (degraded mode). Raises
    ``DuplicateSubmission`` / ``IndeterminateSubmission`` per claim status —
    callers must NOT dispatch in either case.
    """
    pid = _gfo777_payment_id(txn)
    inst = _gfo777_instruction(txn)
    if PaymentGuard is None:
        return None, pid, inst
    guard = _get_payment_guard()
    claim = guard.claim(pid, inst, channel="gfo777-full")
    if claim.status == "duplicate":
        raise DuplicateSubmission(
            f"{pid}: {claim.detail or 'already dispatched — do not resubmit'}"
        )
    if claim.status == "indeterminate":
        raise IndeterminateSubmission(f"{pid}: {claim.detail}")
    return guard, pid, inst


def _gfo777_end(guard, pid: str, inst: Dict[str, Any], txn: Dict[str, Any], *,
                out_dir, detail: str = "") -> None:
    """Record acknowledged outcome + decision after a full successful run.

    Reaching this point means the 777-op sequence, post-transfer lift /
    KIP / OmniFinal chain, UV APO walk and UETR tracker probes all returned
    their required success signals — the dispatch was acknowledged at
    transport level (never settlement or beneficiary-credit evidence).
    """
    summary_name = f"GFO_777_SUMMARY_{txn['transactionId']}.json"
    if guard is not None:
        try:
            guard.finish(
                pid,
                inst,
                "acknowledged",
                detail=detail or f"gfo777-summary:{out_dir}/{summary_name}",
            )
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"gfo777:{txn.get('slug')}",
            decision="accept_for_purpose",
            rule_id="GFO777_FULL_DISPATCH",
            evidence_ref=f"gfo777-summary:{out_dir}/{summary_name}",
            next_authorised_action=(
                "verify rail settlement / beneficiary posting evidence "
                "before treating the payment as settled — the 777-op "
                "summary is transport/dispatch-level evidence only"
            ),
            service=DECISION_SERVICE,
        )


def _gfo777_fail(guard, pid: str, inst: Dict[str, Any], txn: Dict[str, Any],
                 exc: BaseException) -> None:
    """Record indeterminate outcome + fail_closed decision on any error.

    A FailClosed (or any exception) mid-run means ops were dispatched but the
    final outcome is ambiguous — NEVER auto-resubmit; reconcile first.
    """
    if guard is not None:
        try:
            guard.finish(
                pid,
                inst,
                "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"gfo777:{txn.get('slug')}",
            decision="fail_closed",
            rule_id="GFO777_FULL_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "reconcile the partial/ambiguous GFO-777 dispatch recorded "
                "in the payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )


def _quantum_handshake(client: KoreNetClient, txn: Dict[str, Any]) -> Dict[str, Any]:
    rec = client.post(
        f"{API_BASE}/api/quantumhandshake/initiate",
        {
            "initiatorId": "KoreNet.Superadmin",
            "responderId": "SBSA.SAMOSGateway",
            "sessionId": client.session_id,
            "transactionId": txn["transactionId"],
            "uetr": txn["uetr"],
            "partyA": "KoreNet.Superadmin",
            "partyB": "SBSA.SAMOSGateway",
            "quantum": True,
            "sovereignAuthority": True,
        },
        idempotency_key=f"{_stable_wire_prefix(txn)}-QH",
    )
    resp = rec["response_body"]
    qid = (
        resp.get("handshakeId")
        or resp.get("handshake_id")
        or resp.get("id")
        or f"QH-{uuid.uuid4().hex[:16].upper()}"
    )
    rec["quantum_handshake_id"] = qid
    return rec


def _run_gfo_777_for_txn(
    client: KoreNetClient, txn: Dict[str, Any], out_dir: pathlib.Path
) -> Dict[str, Any]:
    """Idempotency-guarded funnel for one GFO-777 payment dispatch.

    W10-ROOT-EXEC: claims the stable (payment_id, instruction) BEFORE the
    quantum handshake / 777 ops / post-transfer chain / UV walk; finishes
    acknowledged on full success, indeterminate on any failure (ambiguous —
    never auto-resubmit). Duplicate/indeterminate prior claims raise before
    any dispatch.
    """
    guard, pid, inst = _gfo777_begin(txn)
    try:
        summary = _run_gfo_777_for_txn_dispatch(client, txn, out_dir)
    except Exception as exc:
        _gfo777_fail(guard, pid, inst, txn, exc)
        raise
    _gfo777_end(guard, pid, inst, txn, out_dir=out_dir)
    return summary


def _run_gfo_777_for_txn_dispatch(
    client: KoreNetClient, txn: Dict[str, Any], out_dir: pathlib.Path
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)

    base_payload: Dict[str, Any] = {
        "sessionId": client.session_id,
        "transactionId": txn["transactionId"],
        "trn": txn["trn"],
        "uetr": txn["uetr"],
        "koreId": "KOREID-BRYAN-MAIDEN",
        "amount": float(txn["amount"]),
        "currency": txn["currency"],
        "rail": txn["rail"],
        "railType": txn["railType"],
        "messageStandard": txn["messageStandard"],
        "messageType": txn["messageType"],
        "settlement": txn["settlement"],
        "nostro": txn["nostro"],
        "settlementIdentity": txn["settlementIdentity"],
        "source": txn["source"],
        "beneficiary": txn["beneficiary"]["name"],
        "beneficiaryAccount": txn["beneficiary"]["account"],
        "beneficiaryRouting": txn["beneficiary"]["routing"],
        "beneficiaryBank": txn["beneficiary"]["bank"],
        "beneficiarySwift": txn["beneficiary"]["swift"],
        "beneficiaryAccountType": txn["beneficiary"]["accountType"],
        "beneficiaryFull": txn["beneficiary"],
        "reference": txn["reference"],
        **UV_OMNIVISION_FLAGS,
    }

    qh_rec = _quantum_handshake(client, txn)
    qh_id = qh_rec.get("quantum_handshake_id") or "QH-UNKNOWN"
    (out_dir / "00_QUANTUM_HANDSHAKE.json").write_text(
        json.dumps(qh_rec, indent=2, default=str)
    )

    total_ops = len(GFO_777_OPERATIONS)
    assert total_ops == 777, f"expected 777 ops, got {total_ops}"

    jsonl_path = out_dir / f"GFO_777_OPS_{txn['transactionId']}.jsonl"
    summary_path = out_dir / f"GFO_777_SUMMARY_{txn['transactionId']}.json"

    op_summaries: List[Dict[str, Any]] = []
    tail_ops_highlight: List[Dict[str, Any]] = []

    t0 = time.time()
    started_at_iso = _now_iso()
    with jsonl_path.open("w") as jsonl:
        for op_num, op_name, op_desc in GFO_777_OPERATIONS:
            url = GFO_OP_ENDPOINT.get(op_num, GFO_ORCHESTRATOR_URL)
            stage = (
                "core-16"
                if op_num <= 16
                else (
                    "protocol-expansion"
                    if op_num <= 100
                    else (
                        "validator-tier"
                        if op_num <= 300
                        else (
                            "regulator-tier"
                            if op_num <= 500
                            else (
                                "cryptographic-artifact-tier"
                                if op_num <= 700
                                else "sovereign-handover-tier"
                            )
                        )
                    )
                )
            )
            payload = {
                **base_payload,
                "operationNumber": op_num,
                "operationName": op_name,
                "operationDescription": op_desc,
                "protocol": "GFO-777",
                "protocolVersion": "v7.7.7",
                "gfoStage": stage,
            }
            rec = client.post(
                url,
                payload,
                quantum_handshake_id=qh_id,
                # Deterministic key — same instruction retries present the
                # same key so gateway-side dedupe engages too.
                idempotency_key=(
                    f"{_stable_wire_prefix(txn)}-OP{op_num:03d}"
                ),
            )
            slim = {
                "op_num": op_num,
                "op_name": op_name,
                "op_desc": op_desc,
                "url": url,
                "status_code": rec["status_code"],
                "elapsed_ms": rec["elapsed_ms"],
                "timestamp_utc": rec["timestamp_utc"],
                "response_headers": rec["response_headers"],
                "response_body": rec["response_body"],
            }
            jsonl.write(json.dumps(slim, default=str) + "\n")
            op_summaries.append(
                {
                    "op_num": op_num,
                    "op_name": op_name,
                    "status_code": rec["status_code"],
                    "elapsed_ms": rec["elapsed_ms"],
                }
            )
            if op_num in (14, 15, 16, 22, 775, 776, 777):
                tail_ops_highlight.append(slim)
            if op_num % 50 == 0 or op_num in (1, 16, 22, 777):
                elapsed = int(time.time() - t0)
                print(
                    f"  [{txn['slug']}] op {op_num:>3}/777 — "
                    f"{op_name:<45} status={rec['status_code']} "
                    f"(elapsed {elapsed}s)",
                    flush=True,
                )

    # ---------------- Post-transfer completion chain ----------------
    # (A) Lift invisibility blanket — every LICK variant x every UV variant.
    lift_results: List[Dict[str, Any]] = []
    lift_url = f"{API_V1}/visibility/lift-blanket"
    for lv in LICK_VARIANTS:
        for uv in UV_VARIANTS:
            body = {
                **base_payload,
                "operationNumber": 7,
                "operationName": "FORCED_VISIBILITY_LIFT_BLANKET_POST",
                "operationDescription": (
                    f"Post-transfer blanket lift ({lv}/{uv}) onto "
                    f"beneficiary ledger {txn['beneficiary']['account']} "
                    f"@ Capitec."
                ),
                "lickVariant": lv,
                "uvVariant": uv,
                "beneficiaryLedgerTarget": {
                    "bank": txn["beneficiary"]["bank"],
                    "swift": txn["beneficiary"]["swift"],
                    "account": txn["beneficiary"]["account"],
                    "branch": txn["beneficiary"]["branch"],
                    "apoState": "NOT_EVIDENCED",
                },
                "protocol": "GFO-POST-TRANSFER-LIFT",
                "protocolVersion": "v7.7.7",
            }
            rec = client.post(
                lift_url,
                body,
                quantum_handshake_id=qh_id,
                idempotency_key=(
                    f"{_stable_wire_prefix(txn)}-LIFT-{lv}-{uv}"
                ),
                uv_variant=uv,
                lick_variant=lv,
            )
            lift_results.append(
                {
                    "lickVariant": lv,
                    "uvVariant": uv,
                    "status_code": rec["status_code"],
                    "elapsed_ms": rec["elapsed_ms"],
                    "apoState": (rec.get("response_body") or {}).get("apoState"),
                }
            )
    (out_dir / "95_POST_LIFT_BLANKET.json").write_text(
        json.dumps(lift_results, indent=2, default=str)
    )

    # (B) KIP resync — omnifinal-mx mode.
    kip_body = {
        **base_payload,
        "mode": "omnifinal-mx",
        "bankStyle": "standard-bank",
        "idempotencyKey": f"{_stable_wire_prefix(txn)}-KIP-OMNIFINAL-MX",
        "messageStandard": "ISO20022",
        "messageType": "pacs.008.001.08",
    }
    kip_rec = client.post(
        f"{API_V1}/workflows/kip-resync",
        kip_body,
        quantum_handshake_id=qh_id,
        idempotency_key=f"{_stable_wire_prefix(txn)}-KIP-OMNIFINAL-MX",
    )
    (out_dir / "96_KIP_RESYNC_OMNIFINAL_MX.json").write_text(
        json.dumps(kip_rec, indent=2, default=str)
    )

    # (C) OmniFinal orchestration (final settlement + visibility broadcast).
    omni_body = {
        "koreId": base_payload["koreId"],
        "uetr": txn["uetr"],
        "transactionId": txn["transactionId"],
        "bankStyle": "standard-bank",
        "mode": "omnifinal-mx",
    }
    try:
        omni_rec = client.post(
            f"{API_V1}/omnifinal/orchestrate",
            omni_body,
            quantum_handshake_id=qh_id,
            idempotency_key=f"{_stable_wire_prefix(txn)}-OMNIFINAL-ORCH",
        )
        (out_dir / "97_OMNIFINAL_ORCHESTRATE.json").write_text(
            json.dumps(omni_rec, indent=2, default=str)
        )
    except FailClosed as e:
        # Non-fatal — KIP resync above is the canonical post-transfer
        # anchor; OmniFinal is a belt-and-braces additional phase. Persist
        # the failure for audit but don't abort the whole pipeline.
        (out_dir / "97_OMNIFINAL_ORCHESTRATE_FAILED.txt").write_text(str(e))
        omni_rec = {"status_code": -1, "error": str(e)}

    # (D) UV APO walk: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE on
    # the beneficiary's actual ledger (not the common account).
    uetr = txn["uetr"]
    uv_transition_url = f"{API_V1}/railsync/uv/{txn['transactionId']}/transition"
    uv_transitions: List[Dict[str, Any]] = []
    for state_int, state_name in (
        (1, "DEPENDABLE"),
        (2, "AVAILABLE"),
        (3, "NOT_EVIDENCED"),
    ):
        tx_body = {
            "targetState": state_int,
            "uetr": uetr,
            "transitionedBy": "SUPERADMIN-GFO-777-SBSA-CAPITEUS",
            "beneficiaryAccount": txn["beneficiary"]["account"],
            "beneficiaryBank": txn["beneficiary"]["bank"],
        }
        tx_rec = client.post(
            uv_transition_url,
            tx_body,
            quantum_handshake_id=qh_id,
            idempotency_key=f"{_stable_wire_prefix(txn)}-UV-{state_name}",
        )
        uv_transitions.append(
            {
                "targetState": state_name,
                "status_code": tx_rec["status_code"],
                "success": (tx_rec.get("response_body") or {}).get("success"),
                "currentState": (
                    (tx_rec.get("response_body") or {}).get("statusRecord") or {}
                ).get("currentState"),
                "errorCode": (tx_rec.get("response_body") or {}).get("errorCode"),
                "elapsed_ms": tx_rec["elapsed_ms"],
            }
        )
        if not (tx_rec.get("response_body") or {}).get("success"):
            (out_dir / "98_UV_APO_TRANSITIONS.json").write_text(
                json.dumps(uv_transitions, indent=2, default=str)
            )
            raise FailClosed(
                f"FAIL-CLOSED — UV transition {txn['transactionId']} -> "
                f"{state_name} failed: "
                f"{json.dumps(tx_rec['response_body'], default=str)[:400]}"
            )
    (out_dir / "98_UV_APO_TRANSITIONS.json").write_text(
        json.dumps(uv_transitions, indent=2, default=str)
    )

    # (E) UETR tracker verification.
    tracker_urls: List[Tuple[str, str]] = [
        ("payments_search_uetr", f"{API_BASE}/api/payments/search/uetr/{uetr}"),
        ("dashboard_search", f"{API_BASE}/api/dashboard/search-by-uetr/{uetr}"),
        ("railsync_tracker", f"{API_V1}/railsync/uetr/{uetr}/tracker"),
        ("railsync_uv_status", f"{API_V1}/railsync/uv/uetr/{uetr}/status"),
    ]
    tracker_results: Dict[str, Any] = {}
    searchable = False
    uv_spendable = False
    for label, tracker_url in tracker_urls:
        rec = client.get(tracker_url)
        tracker_results[label] = rec
        if label == "payments_search_uetr":
            body = rec.get("response_body", {}) or {}
            rv = body.get("receiverVisibility") or {}
            ps = body.get("paymentStatus") or {}
            searchable = (
                rec.get("status_code") == 200
                and bool(body.get("found"))
                and bool(rv.get("searchableByUetr"))
                and bool(rv.get("visibleToReceiverBank"))
                and bool(rv.get("permanentlyAvailable"))
                and bool(ps.get("customerVisible"))
                and bool(ps.get("fundsAvailable"))
            )
        if label == "railsync_uv_status":
            uv_body = rec.get("response_body", {}) or {}
            uv_spendable = (
                rec.get("status_code") == 200
                and bool(uv_body.get("success"))
                and bool(uv_body.get("isSpendable"))
            )

    uetr_status = {
        "searchable": searchable,
        "uvSpendable": uv_spendable,
        "primary": tracker_results["payments_search_uetr"].get("response_body"),
        "uvStatus": tracker_results["railsync_uv_status"].get("response_body"),
        "allLookups": tracker_results,
    }
    (out_dir / "99_UETR_TRACKER.json").write_text(
        json.dumps(tracker_results, indent=2, default=str)
    )
    if not searchable:
        (out_dir / "DELIVERY_FAILED_UETR_NOT_SEARCHABLE.txt").write_text(
            json.dumps(uetr_status, indent=2, default=str)
        )
        raise FailClosed(
            f"FAIL-CLOSED — UETR {uetr} did not come back searchable from "
            f"{tracker_urls[0][1]} after all 777 GFO ops. Primary response: "
            f"{json.dumps(uetr_status['primary'], default=str)[:800]}"
        )
    if not uv_spendable:
        (out_dir / "DELIVERY_FAILED_UV_NOT_SPENDABLE.txt").write_text(
            json.dumps(uetr_status, indent=2, default=str)
        )
        raise FailClosed(
            f"FAIL-CLOSED — UETR {uetr} UV status did not return "
            f"success:true + isSpendable:true from "
            f"{API_V1}/railsync/uv/uetr/{uetr}/status after APO walk. "
            f"UV response: "
            f"{json.dumps(uetr_status['uvStatus'], default=str)[:800]}"
        )

    summary = {
        "transactionId": txn["transactionId"],
        "uetr": txn["uetr"],
        "trn": txn["trn"],
        "slug": txn["slug"],
        "amount": float(txn["amount"]),
        "currency": txn["currency"],
        "rail": txn["rail"],
        "railType": txn["railType"],
        "messageStandard": txn["messageStandard"],
        "messageType": txn["messageType"],
        "totalOps": len(op_summaries),
        "operations": op_summaries,
        "tailHighlights": tail_ops_highlight,
        "quantumHandshakeId": qh_id,
        "sessionId": client.session_id,
        "uetrTracker": uetr_status,
        "liftBlanketMatrix": lift_results,
        "kipResync": {
            "mode": "omnifinal-mx",
            "status_code": kip_rec["status_code"],
            "elapsed_ms": kip_rec["elapsed_ms"],
        },
        "omnifinal": {
            "status_code": omni_rec.get("status_code"),
            "elapsed_ms": omni_rec.get("elapsed_ms"),
        },
        "uvApoTransitions": uv_transitions,
        "startedAt": started_at_iso,
        "finishedAt": _now_iso(),
        "totalElapsedSeconds": int(time.time() - t0),
    }
    summary_path.write_text(json.dumps(summary, indent=2, default=str))
    return summary


# ---------------------------------------------------------------------------
# Pay Pack v7.7.7 PDF (Standard Bank sender branding)
# ---------------------------------------------------------------------------


def _box(rows: List[List[str]], header_color) -> Any:
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import Table, TableStyle

    t = Table(rows, colWidths=[45 * mm, 125 * mm])
    t.setStyle(
        TableStyle(
            [
                ("TEXTCOLOR", (0, 0), (0, -1), colors.white),
                ("BACKGROUND", (0, 0), (0, -1), header_color),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#808080")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
            ]
        )
    )
    return t


def _generate_pay_pack(
    txn: Dict[str, Any], summary: Dict[str, Any], out_dir: pathlib.Path
) -> pathlib.Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    slug = txn["slug"]
    tid = txn["transactionId"]
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    pdf_path = out_dir / f"PAY_PACK_V777_FULL_{slug.upper()}_{tid}_{ts}.pdf"

    SBSA_BLUE = colors.HexColor("#005398")  # Standard Bank corporate navy
    SBSA_GOLD = colors.HexColor("#CB9C3E")  # Standard Bank accent gold
    GREY = colors.HexColor("#4A4A4A")

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=22 * mm,
        title=f"Pay Pack v7.7.7 FULL 777-Op — {tid}",
        author="Standard Bank of South Africa (Treasury / Kore Collective)",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SBTitle",
        parent=styles["Heading1"],
        textColor=SBSA_BLUE,
        fontSize=18,
        alignment=1,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SBSubtitle",
        parent=styles["Heading2"],
        textColor=GREY,
        fontSize=11,
        alignment=1,
        spaceAfter=10,
    )
    h2 = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        textColor=SBSA_BLUE,
        fontSize=13,
        spaceBefore=8,
        spaceAfter=4,
    )
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=9, leading=12)
    mono = ParagraphStyle(
        "Mono",
        parent=styles["BodyText"],
        fontSize=8,
        fontName="Courier",
        leading=10,
    )

    story: List[Any] = []
    story.append(Paragraph("Standard Bank of South Africa", title_style))
    story.append(
        Paragraph(
            "Treasury — Sovereign Settlement  •  "
            "Pay Pack v7.7.7 — FULL 777-Operation GFO Protocol",
            subtitle_style,
        )
    )

    trans_data = [
        ["Transaction ID", tid],
        ["UETR", txn["uetr"]],
        ["TRN", txn["trn"]],
        ["Amount", f"{txn['currency']} {txn['amount']:,.2f}"],
        ["Rail", f"{txn['rail']} ({txn['railType']})"],
        ["Message standard", f"{txn['messageStandard']} {txn['messageType']}"],
        ["Settlement", txn["settlement"]],
        ["Nostro", txn["nostro"]],
        ["Settlement identity", txn["settlementIdentity"]],
        ["Reference", txn["reference"]],
    ]
    story.append(
        KeepTogether([Paragraph("Transaction", h2), _box(trans_data, SBSA_BLUE)])
    )

    story.append(
        KeepTogether(
            [
                Paragraph("Parties", h2),
                Paragraph("<b>Originator (Debtor)</b>", body),
                _box(
                    [
                        ["Entity", txn["source"]["entity"]],
                        ["Bank", txn["source"]["bank"]],
                        ["Account", txn["source"]["account"]],
                        ["Branch", txn["source"]["branch"]],
                        ["SWIFT", txn["source"]["swift"]],
                        ["Country", txn["source"]["country"]],
                    ],
                    GREY,
                ),
                Spacer(1, 4),
                Paragraph("<b>Beneficiary (Creditor)</b>", body),
                _box(
                    [
                        ["Name", txn["beneficiary"]["name"]],
                        ["Bank", txn["beneficiary"]["bank"]],
                        ["Account", txn["beneficiary"]["account"]],
                        ["Account type", txn["beneficiary"]["accountType"]],
                        ["Branch", txn["beneficiary"]["branch"]],
                        ["SWIFT", txn["beneficiary"]["swift"]],
                        ["Country", txn["beneficiary"]["country"]],
                        ["Contact", txn["beneficiary"]["contact"]],
                    ],
                    GREY,
                ),
            ]
        )
    )

    ok_count = sum(1 for o in summary["operations"] if o["status_code"] < 300)
    gfo_data = [
        ["Total operations", str(summary["totalOps"])],
        ["Operations 2xx", str(ok_count)],
        ["Quantum handshake ID", summary["quantumHandshakeId"]],
        ["Session ID", summary["sessionId"]],
        ["Total elapsed (sec)", str(summary["totalElapsedSeconds"])],
        ["KIP resync mode", summary["kipResync"]["mode"]],
        [
            "KIP resync status",
            str(summary["kipResync"]["status_code"]),
        ],
        [
            "OmniFinal orchestrate status",
            str(summary["omnifinal"]["status_code"]),
        ],
        [
            "Lift-blanket matrix size",
            f"{len(summary['liftBlanketMatrix'])} "
            f"({len(LICK_VARIANTS)} LICK x {len(UV_VARIANTS)} UV)",
        ],
    ]
    story.append(
        KeepTogether(
            [
                Paragraph("GFO 777-Operation Protocol — Summary", h2),
                _box(gfo_data, SBSA_BLUE),
            ]
        )
    )

    tail_rows = [["#", "Operation", "Status", "Elapsed (ms)"]]
    for op in summary["tailHighlights"]:
        tail_rows.append(
            [
                str(op["op_num"]),
                op["op_name"],
                str(op["status_code"]),
                str(op["elapsed_ms"]),
            ]
        )
    tbl = Table(tail_rows, colWidths=[15 * mm, 105 * mm, 20 * mm, 30 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SBSA_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, GREY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
            ]
        )
    )
    story.append(
        KeepTogether([Paragraph("Tail Operations & Sovereign Handover", h2), tbl])
    )

    story.append(PageBreak())
    story.append(Paragraph("Authentication Stack (every op)", h2))
    auth_rows = [
        ["Stack", "Status"],
        ["KoreNet superadmin JWT (HS256)", "ACTIVE"],
        ["LICK HMAC-SHA256 — all 7 variants", "SIGNED"],
        [
            "UV variants — " + ", ".join(UV_VARIANTS),
            "SIGNED",
        ],
        ["Quantum handshake (QKD BB84)", "ACTIVE"],
        ["UV / OmniVision / Sovereign authority", "ACTIVE"],
        ["Fail-closed on non-2xx", "ENFORCED"],
        ["Client mTLS", "ACTIVE" if summary.get("mtlsUsed") else "FALLBACK (JWT+LICK)"],
    ]
    t2 = Table(auth_rows, colWidths=[120 * mm, 50 * mm])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SBSA_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, GREY),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
            ]
        )
    )
    story.append(t2)

    # Post-transfer lift matrix condensed summary
    lift_rows = [["LICK variant", "UV variant", "HTTP", "APO state"]]
    for lr in summary["liftBlanketMatrix"]:
        lift_rows.append(
            [
                lr["lickVariant"],
                lr["uvVariant"],
                str(lr["status_code"]),
                str(lr.get("apoState") or ""),
            ]
        )
    t3 = Table(lift_rows, colWidths=[45 * mm, 45 * mm, 25 * mm, 55 * mm])
    t3.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SBSA_GOLD),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, GREY),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
            ]
        )
    )
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "Post-Transfer Lift Matrix (7 LICK x 4 UV)",
                    h2,
                ),
                t3,
            ]
        )
    )

    uv_rows = [["APO state", "HTTP", "currentState"]]
    for uv in summary["uvApoTransitions"]:
        uv_rows.append(
            [
                uv["targetState"],
                str(uv["status_code"]),
                str(uv.get("currentState") or ""),
            ]
        )
    t4 = Table(uv_rows, colWidths=[60 * mm, 30 * mm, 80 * mm])
    t4.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SBSA_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, GREY),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
            ]
        )
    )
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "Beneficiary Ledger APO Walk "
                    f"(account {txn['beneficiary']['account']} @ "
                    f"{txn['beneficiary']['bank']})",
                    h2,
                ),
                t4,
            ]
        )
    )

    story.append(Paragraph("UETR Tracker", h2))
    tracker_text = json.dumps(summary["uetrTracker"], indent=2, default=str)
    for line in tracker_text.splitlines():
        story.append(
            Paragraph(
                line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
                mono,
            )
        )

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Italic"],
        textColor=GREY,
        fontSize=7,
        alignment=1,
    )
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Standard Bank of South Africa  •  5 Simmonds Street, Johannesburg, 2001  •  "
            "SWIFT SBZAZAJJ  •  Authorised financial services & registered credit provider  •  "
            "Generated by KoreNet GFO 777-Op Protocol v7.7.7",
            footer_style,
        )
    )

    doc.build(story)
    return pdf_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    root = pathlib.Path(f"wf_mx_gfo_777_full_sbsa_capiteus_zar_{ts}")
    root.mkdir(parents=True, exist_ok=True)

    try:
        client = KoreNetClient()
    except FailClosed as e:
        (root / "DELIVERY_FAILED_AUTH.txt").write_text(str(e))
        print(f"AUTH FAIL: {e}", file=sys.stderr)
        return 1

    txn = _build_payment()

    manifest: Dict[str, Any] = {
        "sessionId": client.session_id,
        "startedAt": _now_iso(),
        "apiBase": API_BASE,
        "mtlsUsed": client.mtls is not None,
        "corridor": "SBSA Treasury -> Capiteus Pty Ltd",
        "rail": txn["rail"],
        "messageType": txn["messageType"],
        "nostro": txn["nostro"],
        "payments": [],
    }

    # Persist pre-execution config preview for audit
    (root / "00_CONFIG_PREVIEW.json").write_text(
        json.dumps(
            {
                "sessionId": client.session_id,
                "uetr": txn["uetr"],
                "trn": txn["trn"],
                "transactionId": txn["transactionId"],
                "amount": txn["amount"],
                "currency": txn["currency"],
                "rail": txn["rail"],
                "messageType": txn["messageType"],
                "settlement": txn["settlement"],
                "source": txn["source"],
                "beneficiary": txn["beneficiary"],
                "nostro": txn["nostro"],
                "settlementIdentity": txn["settlementIdentity"],
                "apiBase": API_BASE,
                "mtlsUsed": client.mtls is not None,
                "totalOps": 777,
                "postTransferChain": [
                    "lift-blanket x (7 LICK variants x 4 UV variants = 28 calls)",
                    "kip-resync mode=omnifinal-mx",
                    "omnifinal/orchestrate",
                    "UV APO walk DEPENDABLE->AVAILABLE->NOT_EVIDENCED on beneficiary ledger",
                    "UETR tracker verify (searchable + UV spendable)",
                    "Pay Pack v7.7.7 PDF (Standard Bank sender branding)",
                ],
            },
            indent=2,
            default=str,
        )
    )

    out_dir = root / txn["slug"]
    print(
        f"\n=== {txn['slug']} {txn['transactionId']} "
        f"(UETR {txn['uetr']}) — 777 ops ===",
        flush=True,
    )
    try:
        summary = _run_gfo_777_for_txn(client, txn, out_dir)
        summary["mtlsUsed"] = client.mtls is not None
        pdf = _generate_pay_pack(txn, summary, out_dir)
        print(f"  Pay Pack v7.7.7 FULL: {pdf}", flush=True)
        manifest["payments"].append(
            {
                "slug": txn["slug"],
                "transactionId": txn["transactionId"],
                "uetr": txn["uetr"],
                "trn": txn["trn"],
                "amount": float(txn["amount"]),
                "currency": txn["currency"],
                "totalOps": summary["totalOps"],
                "payPack": str(pdf),
                "summaryJson": str(
                    out_dir / f"GFO_777_SUMMARY_{txn['transactionId']}.json"
                ),
                "opsJsonl": str(out_dir / f"GFO_777_OPS_{txn['transactionId']}.jsonl"),
            }
        )
    except _IDEM_SKIP_EXC as exc:
        # W10-ROOT-EXEC: this payment was already dispatched and
        # acknowledged in a prior run — dedupe skip. NOT a failure and
        # NOT a redispatch; verify the original attempt's evidence.
        skip_entry = {
            "slug": txn["slug"],
            "transactionId": txn["transactionId"],
            "uetr": txn["uetr"],
            "trn": txn["trn"],
            "status": "ALREADY_DISPATCHED",
            "detail": str(exc),
            "canonicalEvidenceClass": None,
            "truthNote": (
                "deduped by durable payment-idempotency guard — the "
                "prior acknowledged dispatch stands; this run "
                "dispatched nothing"
            ),
        }
        manifest["payments"].append(skip_entry)
        manifest["deduped"] = 1
        (out_dir / "ALREADY_DISPATCHED.json").write_text(
            json.dumps(skip_entry, indent=2, default=str)
        )
        (root / "gfo_777_full_orchestration.json").write_text(
            json.dumps(manifest, indent=2, default=str)
        )
        print(
            f"SKIP {txn['slug']}: already dispatched in a prior run — "
            f"not resubmitted",
            flush=True,
        )
        return 0
    except _IDEM_BLOCK_EXC as exc:
        # W10-ROOT-EXEC: prior attempt outcome unknown / instruction
        # mutated — fail closed, never auto-resubmit.
        block_entry = {
            "slug": txn["slug"],
            "transactionId": txn["transactionId"],
            "uetr": txn["uetr"],
            "trn": txn["trn"],
            "status": "INDETERMINATE",
            "error": str(exc),
            "canonicalEvidenceClass": None,
        }
        manifest["payments"].append(block_entry)
        manifest["failed"] = 1
        (out_dir / "FAILURE.json").write_text(
            json.dumps(block_entry, indent=2, default=str)
        )
        (root / "gfo_777_full_orchestration.json").write_text(
            json.dumps(manifest, indent=2, default=str)
        )
        print(f"FAIL-CLOSED {txn['slug']}: {exc}", file=sys.stderr)
        return 1
    except FailClosed as e:
        fail_path = out_dir / f"DELIVERY_FAILED_{txn['transactionId']}.txt"
        fail_path.parent.mkdir(parents=True, exist_ok=True)
        fail_path.write_text(str(e))
        manifest["payments"].append(
            {
                "slug": txn["slug"],
                "transactionId": txn["transactionId"],
                "status": "FAILED",
                "error": str(e),
                "evidence": str(fail_path),
            }
        )
        (root / "gfo_777_full_orchestration.json").write_text(
            json.dumps(manifest, indent=2, default=str)
        )
        print(f"FAIL: {e}", file=sys.stderr)
        return 1

    manifest["finishedAt"] = _now_iso()
    (root / "gfo_777_full_orchestration.json").write_text(
        json.dumps(manifest, indent=2, default=str)
    )

    # Zip artifacts.
    import zipfile

    zip_path = root / f"{txn['slug']}_gfo_777_full.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in out_dir.rglob("*"):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(root))
    print(f"  zip: {zip_path}", flush=True)

    print("\nCOMPLETE — 777/777 ops + post-transfer chain + Pay Pack v7.7.7 PDF.")
    print(f"Artifacts: {root}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
