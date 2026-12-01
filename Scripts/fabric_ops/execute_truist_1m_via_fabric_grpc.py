import os
import json
import sys
import time
import uuid
import hmac
import hashlib
import subprocess
from pathlib import Path

# W8-FABRIC-OPS: durable idempotency + outcome decisions (canonical truth
# model). Scripts/ and Scripts/fabric_ops/ are placed on sys.path so the
# shared helpers resolve regardless of invocation cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _grpc_guard import (  # noqa: E402
    classify_grpc_attempt,
    deterministic_idem_key,
    get_guard,
    record_leg_decision,
)

ART = Path.home() / "artifacts" / "wf_truist_1m"
ART.mkdir(parents=True, exist_ok=True)

# Stable payment identity for the Truist $1M USD SWIFT payout leg. Derived
# ONLY from the payment spec — volatile kore_ids, UUIDs and timestamps are
# deliberately excluded so a rerun of the same instruction dedupes instead
# of double-dispatching.
PAYMENT_ID = "FABRIC-TRUIST-1M:USD:1000000.0:BRBTUS33:1110027088868"
LEG_SERVICE = "fabric.payments.v1.Payments"
LEG_METHOD = "ExecuteWiseGbpTransfer"
LEG_CHANNEL = f"{LEG_SERVICE}.{LEG_METHOD}"
DECISION_SCOPE = f"fabric-ops:{PAYMENT_ID}"
DECISION_SERVICE = "fabric_ops.execute_truist_1m_via_fabric_grpc"


def now_ms():
    return int(time.time() * 1000)


def compact_json(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=False)


def compute_hex_hmac(body_compact: str, ts_ms: int, lick_key: str) -> str:
    try:
        try:
            key_bytes = bytes.fromhex(lick_key)
        except Exception:
            try:
                import base64

                key_bytes = base64.b64decode(lick_key)
            except Exception:
                key_bytes = lick_key.encode("utf-8")
        canonical = body_compact
        msg = f"{canonical}{ts_ms}".encode("utf-8")
        return hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()
    except Exception:
        return hmac.new(
            lick_key.encode(), f"{body_compact}{ts_ms}".encode(), hashlib.sha256
        ).hexdigest()


def kore_id():
    ts = int(time.time())
    return f"KORE-TXN-{ts}-{str(uuid.uuid4())[:4].upper()}"


def write_json(path: Path, data: dict):
    path.write_text(json.dumps(data, indent=2))


def get_jwt_and_lick():
    try:
        from ops.secrets_loader import get_jwt_and_lick as loader_fn

        return loader_fn()
    except Exception:
        jwt = os.getenv("KORENET_PROD_TOKEN")
        lick = os.getenv("KORE_LICK_HMAC_KEY")
        if not lick:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
        return jwt, lick


def main():
    jwt, lick = get_jwt_and_lick()
    kid = kore_id()
    payload = {
        "account_holder": "Harness Growth Solutions, LLC",
        "iban": "",
        "swift_bic": "BRBTUS33",
        "account_number": "1110027088868",
        "sort_code": "061113415",
        "bank_name": "Truist Bank",
        "bank_address": "Stockbridge, GA, US",
        "currency": "USD",
        "amount": 1000000.0,
        "reference": f"{kid}\n/ACK/REQUEST ACKNOWLEDGMENT",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "korenet",
        "payout_route": "swift",
        "signers": [
            "BW Maiden",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public",
        ],
        "approved_execution": True,
        "dry_run": False,
    }
    body = compact_json(payload)
    ts = now_ms()
    sig = compute_hex_hmac(body, ts, lick)
    # Stable instruction for dedupe — spec fields only. The per-run kore_id
    # inside ``payload["reference"]`` is a bank-facing label, NOT identity.
    instruction = {
        "payment": PAYMENT_ID,
        "service": LEG_SERVICE,
        "method": LEG_METHOD,
        "amount": payload["amount"],
        "currency": payload["currency"],
        "swift_bic": payload["swift_bic"],
        "account_number": payload["account_number"],
        "bank_name": payload["bank_name"],
        "payout_route": payload["payout_route"],
        "flash_settle": payload["flash_settle"],
        "anchoring": payload["anchoring"],
        "source_bridge": payload["source_bridge"],
    }
    # Deterministic idempotency key — a rerun presents the SAME key to the
    # gateway so server-side dedupe can catch it even if the local guard is
    # bypassed (never a random UUID).
    idem = deterministic_idem_key(PAYMENT_ID, instruction)
    headers = [
        "-H",
        f"Authorization: Bearer {jwt}",
        "-H",
        f"x-lick-ts: {ts}",
        "-H",
        f"x-lick-sig: {sig}",
        "-H",
        f"idempotency-key: {idem}",
        "-H",
        "x-sentinel-trace: hummingbird:5,ledger:deep",
        "-H",
        "x-krpt-route: fabric-payments",
        "-H",
        "content-type: application/grpc+json",
    ]
    data_file = ART / "fabric_payload.json"
    data_file.write_text(body)
    svc = "fabric.payments.v1.Payments"
    method_candidates = ["ExecuteWiseGbpTransfer"]
    endpoints = [
        ("4.236.240.87:80", ["-plaintext"]),
        ("fabric.korenet.cloud:443", []),
    ]
    # --- W8-FABRIC-OPS: durable claim BEFORE any money-moving dispatch ---
    tried = []
    guard = get_guard()
    try:
        claim = guard.claim(PAYMENT_ID, instruction, channel=LEG_CHANNEL)
    except Exception as exc:
        out = {
            "koreId": kid,
            "ts": int(time.time()),
            "payload": payload,
            "idempotencyKey": idem,
            "paymentId": PAYMENT_ID,
            "canonicalEvidenceClass": None,
            "truthNote": (
                f"idempotency guard conflict ({type(exc).__name__}): {exc} — "
                "instruction mutation or ambiguous prior attempt; reconcile "
                "before any resubmission"
            ),
            "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
            "tried": tried,
        }
        write_json(ART / "transfer_error.json", out)
        record_leg_decision(
            scope=DECISION_SCOPE,
            decision="fail_closed",
            rule_id="FABRIC_OPS_IDEMPOTENCY_CONFLICT",
            next_authorised_action=(
                "reconcile the prior claim in the payment-idempotency store "
                "before any resubmission"
            ),
            service=DECISION_SERVICE,
        )
        print(str(ART / "transfer_error.json"))
        return
    if claim.status != "proceed":
        out = {
            "koreId": kid,
            "ts": int(time.time()),
            "payload": payload,
            "idempotencyKey": idem,
            "paymentId": PAYMENT_ID,
            "canonicalEvidenceClass": None,
            "guard_blocked": claim.status,
            "truthNote": (
                "idempotency guard blocked this dispatch — a prior attempt "
                "for this payment identity exists; reconcile before any "
                "resubmission"
            ),
            "detail": claim.detail,
            "tried": tried,
        }
        write_json(ART / "transfer_error.json", out)
        record_leg_decision(
            scope=DECISION_SCOPE,
            decision="fail_closed",
            rule_id="FABRIC_OPS_IDEMPOTENT_BLOCK",
            next_authorised_action=(
                "reconcile the prior attempt recorded in the "
                "payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )
        print(str(ART / "transfer_error.json"))
        return

    for method in method_candidates:
        for endpoint, opts in endpoints:
            cmd = [
                "grpcurl",
                "-vv",
                *opts,
                "-d",
                f"@{data_file}",
                *headers,
                endpoint,
                f"{svc}.{method}",
            ]
            tried.append(
                {"endpoint": endpoint, "method": method, "opts": " ".join(opts)}
            )
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            except Exception as e:
                # Transport failure / timeout — outcome AMBIGUOUS. Finish
                # indeterminate and fail closed: never auto-resubmit.
                try:
                    guard.finish(
                        PAYMENT_ID, instruction, "indeterminate",
                        detail=f"{type(e).__name__}: {e}",
                    )
                except Exception:
                    pass
                out = {
                    "koreId": kid,
                    "ts": int(time.time()),
                    "payload": payload,
                    "idempotencyKey": idem,
                    "paymentId": PAYMENT_ID,
                    "canonicalEvidenceClass": None,
                    "truthNote": (
                        "dispatch outcome indeterminate after transport "
                        "error — reconcile the original attempt, never "
                        "auto-resubmit"
                    ),
                    "attempt": {
                        "endpoint": endpoint,
                        "method": method,
                        "opts": " ".join(opts),
                    },
                    "error": str(e),
                    "tried": tried,
                }
                write_json(ART / "transfer_error.json", out)
                record_leg_decision(
                    scope=DECISION_SCOPE,
                    decision="fail_closed",
                    rule_id="FABRIC_OPS_DISPATCH_INDETERMINATE",
                    next_authorised_action=(
                        "reconcile fabric transfer status (uetr/koreId) "
                        "before any resubmission"
                    ),
                    service=DECISION_SERVICE,
                )
                print(str(ART / "transfer_error.json"))
                return
            outcome = classify_grpc_attempt(
                res.returncode, res.stdout, res.stderr
            )
            out = {
                "koreId": kid,
                "ts": int(time.time()),
                "payload": payload,
                "idempotencyKey": idem,
                "paymentId": PAYMENT_ID,
                "canonicalEvidenceClass": (
                    "transport_ack" if outcome == "acknowledged" else None
                ),
                "attempt": {
                    "endpoint": endpoint,
                    "method": method,
                    "opts": " ".join(opts),
                },
                "returncode": res.returncode,
                "grpcOutcome": outcome,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "tried": tried,
            }
            if outcome == "acknowledged":
                try:
                    guard.finish(
                        PAYMENT_ID, instruction, "acknowledged",
                        detail=f"grpcurl rc=0 @{endpoint}",
                    )
                except Exception:
                    pass
                write_json(ART / "transfer_response.json", out)
                record_leg_decision(
                    scope=DECISION_SCOPE,
                    decision="accept_for_purpose",
                    rule_id="FABRIC_OPS_GRPC_ACK",
                    evidence_ref=(
                        f"grpcurl:{LEG_CHANNEL}@{endpoint}:"
                        f"{ART / 'transfer_response.json'}"
                    ),
                    next_authorised_action=(
                        "poll fabric transfer status for rail settlement "
                        "evidence — transport ack is not settlement"
                    ),
                    service=DECISION_SERVICE,
                )
                print(str(ART / "transfer_response.json"))
                return
            if outcome == "indeterminate":
                # Ambiguous server-side outcome — fail closed, abort all
                # further endpoint/method attempts.
                try:
                    guard.finish(
                        PAYMENT_ID, instruction, "indeterminate",
                        detail=f"grpcurl rc={res.returncode} @{endpoint}",
                    )
                except Exception:
                    pass
                write_json(ART / "transfer_error.json", out)
                record_leg_decision(
                    scope=DECISION_SCOPE,
                    decision="fail_closed",
                    rule_id="FABRIC_OPS_DISPATCH_INDETERMINATE",
                    next_authorised_action=(
                        "reconcile fabric transfer status (uetr/koreId) "
                        "before any resubmission"
                    ),
                    service=DECISION_SERVICE,
                )
                print(str(ART / "transfer_error.json"))
                return
            # Definitive gRPC rejection — safe to try the next endpoint.
            write_json(ART / "transfer_error.json", out)
    # All attempts definitively rejected — safe for a corrected retry.
    try:
        guard.finish(
            PAYMENT_ID, instruction, "rejected",
            detail="all grpc endpoints returned definitive errors",
        )
    except Exception:
        pass
    record_leg_decision(
        scope=DECISION_SCOPE,
        decision="fail_closed",
        rule_id="FABRIC_OPS_ALL_ENDPOINTS_REJECTED",
        next_authorised_action=(
            "correct the instruction or fabric endpoint configuration, "
            "then retry"
        ),
        service=DECISION_SERVICE,
    )
    print(str(ART / "transfer_error.json"))


if __name__ == "__main__":
    main()
