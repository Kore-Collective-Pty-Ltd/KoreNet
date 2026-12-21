import json
import subprocess
import sys
from pathlib import Path

# W8-FABRIC-OPS: durable idempotency + outcome decisions (canonical truth
# model — services/shared/payment_truth.py via Scripts/payment_idempotency.py).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _grpc_guard import (  # noqa: E402
    classify_grpc_attempt,
    deterministic_idem_key,
    get_guard,
    record_leg_decision,
)

ART = Path.home() / "artifacts" / "wf_truist_1m"
REL = ART / "release_workflow.json"
RES = ART / "resync_results.json"
REC = ART / "reconciliation.json"

DECISION_SERVICE = "fabric_ops.run_release_and_kip_via_fabric"


def _leg_ids(service: str, method: str, payload: dict):
    """Stable (payment_id, instruction) for one fabric leg.

    Derived ONLY from the leg spec — no volatile uuids/timestamps — so a
    rerun of the same leg dedupes instead of double-dispatching.
    """
    payment_id = f"FABRIC-OPS:{service}.{method}:{json.dumps(payload, sort_keys=True)}"
    instruction = {
        "payment": payment_id,
        "service": service,
        "method": method,
        "payload": payload,
    }
    return payment_id, instruction


def grpc_call_json(service: str, method: str, payload: dict):
    """Guarded grpcurl dispatch: claim -> endpoint failover -> finish.

    Returns the attempt record dict. On a guard block the dict carries
    ``guard_blocked`` and NO dispatch is attempted. Definitive gRPC
    rejections fail over to the next endpoint; ambiguous outcomes
    (timeout / INTERNAL / UNAVAILABLE without dial failure / unparseable)
    finish ``indeterminate`` and abort — never auto-resubmit.
    """
    body = json.dumps(payload, separators=(",", ":"), sort_keys=False)
    payment_id, instruction = _leg_ids(service, method, payload)
    scope = f"fabric-ops:{payment_id}"
    channel = f"{service}.{method}"

    guard = get_guard()
    try:
        claim = guard.claim(payment_id, instruction, channel=channel)
    except Exception as exc:
        record_leg_decision(
            scope=scope,
            decision="fail_closed",
            rule_id="FABRIC_OPS_IDEMPOTENCY_CONFLICT",
            next_authorised_action=(
                "reconcile the prior claim in the payment-idempotency "
                "store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )
        return {
            "endpoint": None,
            "method": channel,
            "paymentId": payment_id,
            "canonicalEvidenceClass": None,
            "guard_blocked": "conflict",
            "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
        }
    if claim.status != "proceed":
        record_leg_decision(
            scope=scope,
            decision="fail_closed",
            rule_id="FABRIC_OPS_IDEMPOTENT_BLOCK",
            next_authorised_action=(
                "reconcile the prior attempt recorded in the "
                "payment-idempotency store before any resubmission"
            ),
            service=DECISION_SERVICE,
        )
        return {
            "endpoint": None,
            "method": channel,
            "paymentId": payment_id,
            "canonicalEvidenceClass": None,
            "guard_blocked": claim.status,
            "detail": claim.detail,
        }

    data_file = ART / f"{method}_payload.json"
    data_file.write_text(body)
    # Deterministic idempotency key — same leg + same instruction => same key.
    idem_key = deterministic_idem_key(payment_id, instruction)
    headers = [
        "-H",
        "content-type: application/grpc+json",
        "-H",
        "x-sentinel-trace: hummingbird:5,ledger:deep",
        "-H",
        f"idempotency-key: {idem_key}",
    ]
    endpoints = [
        ("fabric.korenet.cloud:443", []),
        ("4.236.240.87:80", ["-plaintext"]),
    ]
    tried = []
    last = None
    for endpoint, opts in endpoints:
        cmd = [
            "grpcurl",
            "-vv",
            *opts,
            "-d",
            f"@{data_file}",
            *headers,
            endpoint,
            f"{service}.{method}",
        ]
        tried.append({"endpoint": endpoint, "method": channel})
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except Exception as e:
            # Ambiguous transport failure — fail closed.
            try:
                guard.finish(
                    payment_id, instruction, "indeterminate",
                    detail=f"{type(e).__name__}: {e}",
                )
            except Exception:
                pass
            record_leg_decision(
                scope=scope,
                decision="fail_closed",
                rule_id="FABRIC_OPS_DISPATCH_INDETERMINATE",
                next_authorised_action=(
                    "reconcile the fabric leg outcome before any resubmission"
                ),
                service=DECISION_SERVICE,
            )
            return {
                "endpoint": endpoint,
                "method": channel,
                "paymentId": payment_id,
                "canonicalEvidenceClass": None,
                "truthNote": (
                    "dispatch outcome indeterminate after transport error — "
                    "reconcile, never auto-resubmit"
                ),
                "tried": tried,
                "error": f"{type(e).__name__}: {e}",
            }
        outcome = classify_grpc_attempt(res.returncode, res.stdout, res.stderr)
        out = {
            "endpoint": endpoint,
            "method": channel,
            "paymentId": payment_id,
            "canonicalEvidenceClass": (
                "transport_ack" if outcome == "acknowledged" else None
            ),
            "rc": res.returncode,
            "grpcOutcome": outcome,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "tried": tried,
        }
        if outcome == "acknowledged":
            try:
                guard.finish(
                    payment_id, instruction, "acknowledged",
                    detail=f"grpcurl rc=0 @{endpoint}",
                )
            except Exception:
                pass
            record_leg_decision(
                scope=scope,
                decision="accept_for_purpose",
                rule_id="FABRIC_OPS_GRPC_ACK",
                evidence_ref=(
                    f"grpcurl:{channel}@{endpoint}:{data_file}"
                ),
                next_authorised_action=(
                    "verify downstream settlement/vault-release evidence — "
                    "transport ack is not settlement"
                ),
                service=DECISION_SERVICE,
            )
            return out
        if outcome == "indeterminate":
            try:
                guard.finish(
                    payment_id, instruction, "indeterminate",
                    detail=f"grpcurl rc={res.returncode} @{endpoint}",
                )
            except Exception:
                pass
            record_leg_decision(
                scope=scope,
                decision="fail_closed",
                rule_id="FABRIC_OPS_DISPATCH_INDETERMINATE",
                next_authorised_action=(
                    "reconcile the fabric leg outcome before any resubmission"
                ),
                service=DECISION_SERVICE,
            )
            out["truthNote"] = (
                "dispatch outcome indeterminate — reconcile, never "
                "auto-resubmit"
            )
            return out
        # Definitive gRPC rejection — safe to fail over to next endpoint.
        last = out
    # All endpoints definitively rejected — safe for a corrected retry.
    try:
        guard.finish(
            payment_id, instruction, "rejected",
            detail="all grpc endpoints returned definitive errors",
        )
    except Exception:
        pass
    record_leg_decision(
        scope=scope,
        decision="fail_closed",
        rule_id="FABRIC_OPS_ALL_ENDPOINTS_REJECTED",
        next_authorised_action=(
            "correct the leg payload or fabric endpoint configuration, "
            "then retry"
        ),
        service=DECISION_SERVICE,
    )
    return last or {"endpoint": None, "method": channel, "tried": tried}


def main():
    ART.mkdir(parents=True, exist_ok=True)
    rel = grpc_call_json(
        "fabric.release.v1.Release",
        "ExecuteVaultReleaseWorkflow",
        {"preserveEscrows": True},
    )
    REL.write_text(json.dumps(rel, indent=2))
    rs = grpc_call_json(
        "fabric.kip.v1.Resync", "ExecuteKipResync", {"detectAndComplete": True}
    )
    RES.write_text(json.dumps(rs, indent=2))
    rec = grpc_call_json(
        "fabric.reconcile.v1.Ledgers", "ReconcileAndBroadcast", {"scope": "global"}
    )
    REC.write_text(json.dumps(rec, indent=2))
    print(str(REL))
    print(str(RES))
    print(str(REC))


if __name__ == "__main__":
    main()
