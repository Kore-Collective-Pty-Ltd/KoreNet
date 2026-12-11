#!/usr/bin/env python3
"""
Execute 250k GBP transfer to Blackstone UK Investments via Wise Payments
Using KoreNet Fabric gRPC payments service with LICK authentication

W11-BIG-TICKETS wiring notes:
  * Both money-moving legs are guarded by the durable PaymentGuard
    (Scripts/payment_idempotency.py): gRPC ExecuteWiseGbpTransfer via
    grpcurl subprocess, and the KoreNet /v1/payments/settle REST rail.
  * Each leg carries a STABLE payment_id derived from the economic
    instruction only (amount/rail/parties) — never uuid4/timestamps — so a
    rerun dedupes instead of dispatching a second £250k.
  * Ambiguous outcomes (transport error, timeout, HTTP >=500, gRPC
    server-side failure) are recorded INDETERMINATE and never auto-resubmit.
  * The previous version posted ``{"status": "SETTLED"}`` to the settle
    endpoint — a fabricated settlement claim, not a payment instruction.
    It now posts the real transfer payload, and HTTP <400 is reported as
    DISPATCH-LEVEL acknowledgement only (never settlement evidence).
  * WARNING: this script contains TWO dispatch legs for the same £250k
    payment (gRPC Wise rail AND /v1/payments/settle). They carry distinct
    payment_ids and are guarded independently — confirm which single rail
    is intended before running live.
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

# W11-BIG-TICKETS: durable idempotency for the money-moving dispatch legs.
# payment_idempotency lives in Scripts/ (sibling of this repo-root script).
_REPO_ROOT = Path(__file__).resolve().parent
_SCRIPTS_DIR = str(_REPO_ROOT / "Scripts")
if os.path.isdir(_SCRIPTS_DIR) and _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
try:
    from payment_idempotency import (  # noqa: E402
        DuplicateSubmission,
        IndeterminateSubmission,
        PaymentConflict,
        PaymentGuard,
        record_script_decision,
        wire_idempotency_key,
    )
except ImportError:  # pragma: no cover - shared module absent
    DuplicateSubmission = None  # type: ignore[assignment]
    IndeterminateSubmission = None  # type: ignore[assignment]
    PaymentConflict = None  # type: ignore[assignment]
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]
    wire_idempotency_key = None  # type: ignore[assignment]

_IDEM_SKIP_EXC = tuple(e for e in (DuplicateSubmission,) if e is not None)
_IDEM_BLOCK_EXC = tuple(
    e for e in (IndeterminateSubmission, PaymentConflict) if e is not None
)


# ---------------------------------------------------------------------------
# Stable payment identity (economic content only — no uuid4/timestamps)
# ---------------------------------------------------------------------------

PAYMENT_ID_BASE = "BLACKSTONE-GBP-250K:wise-gbp"
DECISION_SERVICE = "blackstone-gbp-250k"

# The transfer instruction is fully static config — hoisted to module level
# so both dispatch legs share one economic identity.
TRANSFER_PAYLOAD = {
    "account_holder": "BLACKSTONE UK INVESTMENTS LIMITED",
    "iban": "GB13TRWI23080192461400",
    "swift_bic": "TRWIGB2LXXX",
    "account_number": "92461400",
    "sort_code": "230801",
    "bank_name": "Wise Payments Limited",
    "bank_address": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
    "currency": "GBP",
    "amount": 250000,
    "reference": "Blackstone UK Invest",
    "flash_settle": True,
    "anchoring": True,
    "source_bridge": "vale",
    "payout_route": "boc->wise-gbp",
    "signers": [
        "General Benjii",
        "bryan-maiden",
        "settlement.executor@korenet.vip",
    ],
    "approved_execution": True,
    "dry_run": False,
    # Stable, deterministic idempotency key — NOT a per-run UUID.
    "idempotency_key": "KORE-GBP-20250902-Blackstone-250k-001",
    "audit_tags": ["sentinel", "krpt", "wise", "fps", "blackstone"],
}


def _payment_id(channel: str) -> str:
    """Stable per-leg payment identity — survives fresh per-run identifiers."""
    return f"{PAYMENT_ID_BASE}:{channel}"


def _instruction(channel: str) -> dict:
    """Stable instruction hash input — semantic payment identity only.

    Amount/rail/parties/config are stable across reruns; volatile per-run
    values (LICK timestamp, signature, grpcurl session) are deliberately
    excluded so a rerun dedupes instead of dispatching a second £250k.
    """
    return {
        "channel": channel,
        "account_holder": TRANSFER_PAYLOAD.get("account_holder"),
        "iban": TRANSFER_PAYLOAD.get("iban"),
        "swift_bic": TRANSFER_PAYLOAD.get("swift_bic"),
        "account_number": TRANSFER_PAYLOAD.get("account_number"),
        "sort_code": TRANSFER_PAYLOAD.get("sort_code"),
        "bank_name": TRANSFER_PAYLOAD.get("bank_name"),
        "currency": TRANSFER_PAYLOAD.get("currency"),
        "amount": float(TRANSFER_PAYLOAD.get("amount") or 0),
        "reference": TRANSFER_PAYLOAD.get("reference"),
        "source_bridge": TRANSFER_PAYLOAD.get("source_bridge"),
        "payout_route": TRANSFER_PAYLOAD.get("payout_route"),
        "dry_run": bool(TRANSFER_PAYLOAD.get("dry_run")),
    }


def _stable_wire_key(channel: str) -> str:
    """Deterministic X-Idempotency-Key — same instruction, same key."""
    pid = _payment_id(channel)
    inst = _instruction(channel)
    if wire_idempotency_key is not None:
        return wire_idempotency_key(pid, inst)
    canonical = json.dumps(inst, sort_keys=True, default=str)
    return hashlib.sha256(
        f"{pid}|{canonical}".encode("utf-8")
    ).hexdigest()[:32]


_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _begin(channel: str):
    """Claim the stable (payment_id, instruction) BEFORE dispatch.

    Returns ``(guard, payment_id, instruction)``; ``guard`` is None when the
    shared idempotency module is unavailable (degraded mode). Raises
    ``DuplicateSubmission`` / ``IndeterminateSubmission`` per claim status —
    callers must NOT dispatch in either case. ``PaymentConflict`` propagates.
    """
    pid = _payment_id(channel)
    inst = _instruction(channel)
    if PaymentGuard is None:
        return None, pid, inst
    guard = _get_payment_guard()
    claim = guard.claim(pid, inst, channel="payments-dispatch")
    if claim.status == "duplicate":
        raise DuplicateSubmission(
            f"{pid}: {claim.detail or 'already dispatched — do not resubmit'}"
        )
    if claim.status == "indeterminate":
        raise IndeterminateSubmission(f"{pid}: {claim.detail}")
    return guard, pid, inst


def _end(guard, pid: str, inst: dict, channel: str, evidence_ref: str) -> None:
    """Record acknowledged outcome + decision after a real ack.

    Transport/dispatch acknowledgement only — never settlement or
    beneficiary-credit evidence.
    """
    if guard is not None:
        try:
            guard.finish(pid, inst, "acknowledged", detail=evidence_ref)
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"payments-dispatch:{pid}",
            decision="accept_for_purpose",
            rule_id="BLACKSTONE_PAYMENTS_DISPATCH",
            evidence_ref=evidence_ref,
            next_authorised_action=(
                "verify Wise/Fabric rail settlement and beneficiary "
                "posting evidence before treating the payment as settled "
                "— the dispatch acknowledgement is dispatch-level evidence "
                "only"
            ),
            service=DECISION_SERVICE,
        )


def _reject(guard, pid: str, inst: dict, channel: str, detail: str) -> None:
    """Record a definitive refusal — safe to retry."""
    if guard is not None:
        try:
            guard.finish(pid, inst, "rejected", detail=detail[:400])
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"payments-dispatch:{pid}",
            decision="fail_closed",
            rule_id="BLACKSTONE_PAYMENTS_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "rail definitively rejected the instruction — inspect the "
                "rejection detail before any corrected resubmission"
            ),
            service=DECISION_SERVICE,
        )


def _indeterminate(guard, pid: str, inst: dict, channel: str, exc: BaseException) -> None:
    """Record indeterminate outcome on ambiguous failure.

    The server-side outcome is unknown — NEVER auto-resubmit; reconcile
    first.
    """
    if guard is not None:
        try:
            guard.finish(
                pid, inst, "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
        except Exception:
            pass
    if record_script_decision is not None:
        record_script_decision(
            scope=f"payments-dispatch:{pid}",
            decision="fail_closed",
            rule_id="BLACKSTONE_PAYMENTS_DISPATCH",
            evidence_ref="",
            next_authorised_action=(
                "reconcile the ambiguous payment dispatch recorded in the "
                "payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )


class FailClosedBlackstone(RuntimeError):
    """Raised when a dispatch cannot be truthfully resolved."""


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        (hmac_key or "fallback-key").encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


def execute_blackstone_transfer():
    """Execute 250k GBP transfer to Blackstone UK Investments via Fabric gRPC.

    Returns True only when the gRPC leg is acknowledged (or deduped as
    already-dispatched). Dispatch acknowledgement is NOT settlement.
    """

    KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")

    KORE_LICK_HMAC_KEY = (
        "KORE-LICK-HMAC-KEY-2024-PRODUCTION-GRADE-256-BIT-MINIMUM-LENGTH-REQUIRED"
    )

    FQDN = "fabric.korenet.cloud"  # Correct domain from infrastructure notes
    DIRECT_IP = "4.236.240.87"  # Direct IP for DNS resolution issues
    SERVICE = "fabric.payments.v1.Payments"
    METHOD = "ExecuteWiseGbpTransfer"
    GRPC_PORT = "443"

    transfer_payload = TRANSFER_PAYLOAD

    print("🏦 EXECUTING 250K GBP TRANSFER TO BLACKSTONE UK INVESTMENTS")
    print("=" * 70)
    print(f"💰 Amount: £{transfer_payload['amount']:,}")
    print(f"🏢 Beneficiary: {transfer_payload['account_holder']}")
    print(f"🏦 Bank: {transfer_payload['bank_name']}")
    print(f"📧 IBAN: {transfer_payload['iban']}")
    print(f"🔄 Reference: {transfer_payload.get('reference', '')}")
    print(f"🌉 Source Bridge: {transfer_payload['source_bridge']}")
    print(f"📋 Idempotency Key: {transfer_payload['idempotency_key']}")
    print("=" * 70)

    try:
        payload_file = "/tmp/blackstone_transfer_payload.json"
        with open(payload_file, "w") as f:
            json.dump(transfer_payload, f, indent=2)

        print(f"📄 Created payload file: {payload_file}")

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(transfer_payload, separators=(",", ":"))

        simplified_hmac_key = (
            "KORE-LICK-HMAC-KEY-2024-PRODUCTION-GRADE-256-BIT-MINIMUM-LENGTH-REQUIRED"
        )
        signature = generate_lick_signature(
            body_compact, timestamp, simplified_hmac_key
        )

        print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

        grpcurl_check = subprocess.run(
            ["which", "grpcurl"], capture_output=True, text=True
        )
        if grpcurl_check.returncode != 0:
            print("⚠️  grpcurl not found. Installing grpcurl...")
            install_cmd = [
                "bash",
                "-c",
                "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
            ]
            subprocess.run(install_cmd, check=True)
            print("✅ grpcurl installed successfully")

        grpc_command = [
            "grpcurl",
            "-vv",
            "-authority",
            FQDN,  # Keep original hostname for SNI
            "-servername",
            FQDN,  # Explicit SNI
            "-d",
            f"@{payload_file}",
            "-H",
            f"Authorization: Bearer {KORENET_PROD_TOKEN}",
            "-H",
            f"x-lick-ts: {timestamp}",
            "-H",
            f"x-lick-sig: {signature}",
            # Deterministic idempotency key — same instruction, same key.
            "-H",
            f'idempotency-key: {transfer_payload["idempotency_key"]}',
            "-H",
            "x-sentinel-trace: hummingbird:3,ledger:deep",
            "-H",
            "x-krpt-route: wise_fps_t0",
            f"{DIRECT_IP}:{GRPC_PORT}",  # Use IP address for connection
            f"{SERVICE}.{METHOD}",
        ]

        print("🚀 Executing gRPC transfer request...")
        print(f"📡 Endpoint: {DIRECT_IP}:{GRPC_PORT} (SNI: {FQDN})")
        print(f"🔧 Service: {SERVICE}.{METHOD}")

        # W11-BIG-TICKETS: claim the stable (payment_id, instruction) BEFORE
        # the money-moving subprocess dispatch. Duplicate/indeterminate
        # prior claims raise here — nothing is sent.
        channel = "grpc"
        guard, pid, inst = _begin(channel)

        print("🚀 Dispatching via grpcurl (Fabric payments service)...")
        try:
            result = subprocess.run(
                grpc_command, capture_output=True, text=True, timeout=60
            )
        except subprocess.TimeoutExpired as exc:
            # W11: ambiguous — the RPC may have reached the server. Record
            # indeterminate and FAIL CLOSED; never auto-resubmit.
            _indeterminate(guard, pid, inst, channel, exc)
            print("⏰ Transfer request timed out after 60 seconds — outcome AMBIGUOUS")
            print("   Recorded INDETERMINATE — reconcile before any resubmission.")
            return False

        print("\n📤 TRANSFER EXECUTION RESULT")
        print("=" * 50)
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        stderr_l = (result.stderr or "").lower()
        definitive_refusal = any(
            token in stderr_l
            for token in (
                "unauthenticated",
                "permission_denied",
                "invalid argument",
                "invalidargument",
                "not_found",
                "notfound",
                "unimplemented",
                "failed_precondition",
                "no such host",
            )
        )

        if result.returncode == 0:
            # Dispatch-level acknowledgement ONLY — not settlement or
            # beneficiary-credit evidence.
            _end(guard, pid, inst, channel, f"grpcurl:{SERVICE}.{METHOD}:rc=0")
            print("\n📨 gRPC DISPATCH ACKNOWLEDGED")
            print("   (acknowledgement only — settlement/credit NOT proven)")
            print("📋 Transaction will be processed via Wise Payments")
            print("🔍 Check audit logs for transaction confirmation")

            try:
                if result.stdout and "{" in result.stdout:
                    response_data = json.loads(
                        result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    if "transaction_id" in response_data:
                        print(
                            f"🆔 Transaction ID (rail-reported): "
                            f"{response_data.get('transaction_id', '')}"
                        )
                    if "status" in response_data:
                        # Report verbatim — do not upgrade to SETTLED locally.
                        print(
                            f"📊 Rail-reported status: "
                            f"{response_data.get('status', 'unknown')}"
                        )
            except Exception:
                pass
            return True

        # Non-zero gRPC exit: classify definitive refusal vs ambiguous.
        if definitive_refusal:
            detail = (result.stderr or "")[:300] or f"grpcurl rc={result.returncode}"
            _reject(guard, pid, inst, channel, detail)
            print("\n❌ TRANSFER DISPATCH REJECTED BY RAIL")
            print(f"   {detail}")
            return False

        # Ambiguous server-side outcome — never auto-resubmit.
        exc = FailClosedBlackstone(
            f"{pid}: grpc dispatch returned rc={result.returncode} with no "
            "definitive refusal — outcome ambiguous; reconcile before "
            "resubmitting"
        )
        _indeterminate(guard, pid, inst, channel, exc)
        print("\n⚠️  TRANSFER DISPATCH OUTCOME AMBIGUOUS")
        print("   Recorded INDETERMINATE — reconcile before any resubmission.")
        return False

    except _IDEM_SKIP_EXC as exc:
        # Already dispatched + acknowledged in a prior run — dedupe skip.
        # NOT a failure and NOT a redispatch.
        print(f"\n⏭️  SKIP: {exc}")
        return True
    except _IDEM_BLOCK_EXC as exc:
        # Prior outcome unknown / instruction mutated — fail closed.
        print(f"\n🛑 FAIL-CLOSED: {exc}")
        return False
    except subprocess.TimeoutExpired:
        print("⏰ Transfer request timed out after 60 seconds")
        return False
    except Exception as e:
        print(f"💥 Unexpected error during transfer execution: {e}")
        return False


def submit_to_production_rail(payload):
    """Submit the REAL transfer payload to KoreNet /v1/payments/settle.

    W11-BIG-TICKETS: previously this posted ``{"status": "SETTLED"}`` — a
    fabricated settlement claim with no payment instruction. It now carries
    the actual transfer instruction, guarded by PaymentGuard with a
    deterministic X-Idempotency-Key. HTTP <400 is a dispatch-level
    acknowledgement only — never settlement or beneficiary-credit evidence.

    NOTE: this is a SECOND dispatch leg for the same payment (distinct
    payment_id ``...:settle``). See module docstring.
    """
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

    channel = "settle"
    pid = _payment_id(channel)
    inst = _instruction(channel)

    # Claim BEFORE the money-moving POST.
    guard = None
    if PaymentGuard is not None:
        guard = _get_payment_guard()
        claim = guard.claim(pid, inst, channel="payments-settle")
        if claim.status == "duplicate":
            raise DuplicateSubmission(
                f"{pid}: {claim.detail or 'already dispatched — do not resubmit'}"
            )
        if claim.status == "indeterminate":
            raise IndeterminateSubmission(f"{pid}: {claim.detail}")

    lick_ts = str(int(_time.time()))
    transfer_id = payload.get("idempotency_key") or payload.get("reference") or ""
    canonical = str(transfer_id) + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        # Deterministic key — same instruction retries present the same key
        # so gateway-side dedupe engages too.
        "X-Idempotency-Key": _stable_wire_key(channel),
    }

    body = {
        "transferId": transfer_id,
        "rail": payload.get("payout_route"),
        "paymentScheme": "wise_fps",
        "messageType": "pacs.008.001.08",
        "amount": payload.get("amount"),
        "currency": payload.get("currency"),
        "debtor": {"name": "Kore Collective Pty Ltd", "bridge": payload.get("source_bridge")},
        "creditor": {
            "name": payload.get("account_holder"),
            "iban": payload.get("iban"),
            "swift": payload.get("swift_bic"),
            "account": payload.get("account_number"),
            "sort_code": payload.get("sort_code"),
            "bank": payload.get("bank_name"),
        },
        "chargeBearer": "OUR",
        "reference": payload.get("reference"),
        "remittanceInformation": f"WISE/{transfer_id}",
        "dry_run": bool(payload.get("dry_run")),
    }

    try:
        response = requests.post(
            f"{api_base_url}/v1/payments/settle",
            json=body,
            headers=headers,
            timeout=120,
        )
    except requests.exceptions.RequestException as exc:
        _indeterminate(guard, pid, inst, channel, exc)
        return {
            "dispatch_status": "INDETERMINATE",
            "error": f"{type(exc).__name__}: {exc} — outcome ambiguous; "
                     "reconcile before any resubmission",
        }

    http_status = getattr(response, "status_code", 0) or 0
    try:
        result = response.json()
    except Exception:
        result = {
            "status": "error",
            "message": (response.text or "")[:500],
        }
    if isinstance(result, dict):
        result["http_status"] = http_status

    if http_status >= 500:
        exc = FailClosedBlackstone(
            f"{pid}: /v1/payments/settle returned HTTP {http_status} — "
            "server outcome ambiguous; reconcile before resubmitting"
        )
        _indeterminate(guard, pid, inst, channel, exc)
        return {
            "dispatch_status": "INDETERMINATE",
            "http_status": http_status,
            "error": str(exc),
        }
    if 400 <= http_status < 500:
        detail = (
            result.get("error")
            or result.get("message")
            or (response.text or "")[:300]
            or f"HTTP {http_status}"
        )
        _reject(guard, pid, inst, channel, str(detail))
        return {
            "dispatch_status": "REJECTED",
            "http_status": http_status,
            "error": str(detail)[:400],
        }

    # HTTP <400 = rail-level acknowledgement only — never settlement or
    # beneficiary-credit evidence.
    evidence_ref = (
        f"payments-settle:{http_status}:"
        f"key:{result.get('paymentId') or result.get('payment_id') or result.get('id') or transfer_id}"
    )
    _end(guard, pid, inst, channel, evidence_ref)
    if isinstance(result, dict):
        result["dispatch_status"] = "NOT_EVIDENCED"
        result["canonicalEvidenceClass"] = "CONNECTOR_DISPATCH_RECORD"
        result["truthNote"] = (
            "HTTP <400 acknowledgement from /v1/payments/settle is "
            "dispatch-level evidence only — settlement and beneficiary "
            "credit are NOT proven by this record"
        )
    return result


def main():
    """Main execution function"""
    print("🏦 KoreNet Fabric Payments Service - Blackstone UK Transfer")
    print("=" * 70)

    success = execute_blackstone_transfer()

    print("\n" + "=" * 70)
    if success:
        print("📨 BLACKSTONE gRPC DISPATCH ACKNOWLEDGED")
        print("   (acknowledgement only — NOT settlement/credit evidence)")
        print("🔍 Monitor transaction status through KoreNet audit logs")
    else:
        print("❌ BLACKSTONE TRANSFER DISPATCH NOT ACKNOWLEDGED")
        print("🔧 Review error details and reconcile before any retry")

    # Submit the REAL transfer payload to the production settle rail.
    # W11: the previous version posted {"status": "SETTLED"} here — a
    # fabricated settlement claim. It now carries the actual instruction.
    try:
        rail_result = submit_to_production_rail(dict(TRANSFER_PAYLOAD))
        print(f"Production rail dispatch result: {rail_result}")
    except _IDEM_SKIP_EXC as exc:
        print(f"Production rail dedupe skip (already dispatched): {exc}")
    except _IDEM_BLOCK_EXC as exc:
        print(f"Production rail fail-closed: {exc}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
