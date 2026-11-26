#!/usr/bin/env python3
"""
FNB Awanprop 1B ZAR Payment Executor - gRPC Cluster Edition
Executes via KoreSettlement gRPC service from inside the Kubernetes cluster
"""

import hashlib
import hmac
import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

# W11-BIG-TICKETS: durable idempotency for the money-moving dispatch legs
# (KoreSettlement.ProcessSettlement gRPC + /v1/payments/settle rail).
# payment_idempotency lives in Scripts/ (sibling of this repo-root script).
from pathlib import Path as _Path

_REPO_ROOT = _Path(__file__).resolve().parent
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

PAYMENT_ID_BASE = "AWANPROP-ZAR-1B:fnb-grpc"
DECISION_SERVICE = "fnb-awanprop-1b-grpc"

# Stable economic identity of the R1B ZAR payment (no per-run UUIDs).
PAYMENT_IDENTITY = {
    "amount": 1000000000.00,
    "source_currency": "ZAR",
    "target_currency": "ZAR",
    "source_account_kore_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "target_account_kore_id": "FNB-AWANPROP-63099748130",
    "settlement_rail": "SWIFT",
    "priority": "INSTANT",
    "compliance_checks": [
        "AML_KYC",
        "OFAC_SANCTIONS",
        "FICA_COMPLIANCE",
        "SARB_REPORTING",
    ],
}

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _payment_id(channel: str) -> str:
    return f"{PAYMENT_ID_BASE}:{channel}"


def _instruction(channel: str) -> dict:
    """Stable instruction hash — economic content only (no uuid4/timestamps)."""
    inst = dict(PAYMENT_IDENTITY)
    inst["channel"] = channel
    return inst


def _stable_wire_key(channel: str) -> str:
    pid = _payment_id(channel)
    inst = _instruction(channel)
    if wire_idempotency_key is not None:
        return wire_idempotency_key(pid, inst)
    canonical = json.dumps(inst, sort_keys=True, default=str)
    return hashlib.sha256(f"{pid}|{canonical}".encode("utf-8")).hexdigest()[:32]


def _begin(channel: str):
    """Claim the stable (payment_id, instruction) BEFORE dispatch."""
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


def _end(guard, pid, inst, channel, evidence_ref):
    if guard is not None:
        try:
            guard.finish(pid, inst, "acknowledged", detail=evidence_ref)
        except Exception:
            pass
    if record_script_decision is not None:
        try:
            record_script_decision(
                scope=f"payments-dispatch:{pid}",
                decision="accept_for_purpose",
                rule_id="AWANPROP_PAYMENTS_DISPATCH",
                evidence_ref=evidence_ref,
                next_authorised_action=(
                    "verify KoreSettlement/FNB rail settlement and "
                    "beneficiary posting evidence before treating the "
                    "payment as settled — dispatch acknowledgement is "
                    "dispatch-level evidence only"
                ),
                service=DECISION_SERVICE,
            )
        except Exception:
            pass


def _reject(guard, pid, inst, channel, detail):
    if guard is not None:
        try:
            guard.finish(pid, inst, "rejected", detail=detail[:400])
        except Exception:
            pass
    if record_script_decision is not None:
        try:
            record_script_decision(
                scope=f"payments-dispatch:{pid}",
                decision="fail_closed",
                rule_id="AWANPROP_PAYMENTS_DISPATCH",
                evidence_ref="",
                next_authorised_action=(
                    "rail definitively rejected the instruction — inspect "
                    "the rejection detail before any corrected resubmission"
                ),
                service=DECISION_SERVICE,
            )
        except Exception:
            pass


def _indeterminate(guard, pid, inst, channel, exc):
    if guard is not None:
        try:
            guard.finish(
                pid, inst, "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
        except Exception:
            pass
    if record_script_decision is not None:
        try:
            record_script_decision(
                scope=f"payments-dispatch:{pid}",
                decision="fail_closed",
                rule_id="AWANPROP_PAYMENTS_DISPATCH",
                evidence_ref="",
                next_authorised_action=(
                    "reconcile the ambiguous payment dispatch recorded in "
                    "the payment-idempotency store before any resubmission"
                ),
                service=DECISION_SERVICE,
            )
        except Exception:
            pass


def generate_kore_id(prefix="KORE-TXN"):
    """Generate a KoreID for the transaction"""
    import random
    import string

    timestamp = int(time.time())
    rand_suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    return f"{prefix}-{timestamp}-{rand_suffix}"


def create_proto_files():
    """Create proto files for grpcurl"""
    koresettlement_proto = """syntax = "proto3";

option csharp_namespace = "KoreSettlement.Module.Protos";

package koresettlement;

service KoreSettlementService {
  rpc ProcessSettlement(SettlementRequest) returns (SettlementResponse);
  rpc GetSettlementStatus(SettlementStatusRequest) returns (SettlementStatusResponse);
}

message SettlementRequest {
  string transaction_kore_id = 1;
  string route_kore_id = 2;
  double amount = 3;
  string source_currency = 4;
  string target_currency = 5;
  string source_account_kore_id = 6;
  string target_account_kore_id = 7;
  string settlement_rail = 8;
  string priority = 9;
  repeated string compliance_checks = 10;
}

message SettlementResponse {
  string settlement_kore_id = 1;
  string transaction_kore_id = 2;
  string status = 3;
  double finality_time_seconds = 4;
  string blockchain_tx_hash = 5;
  string swift_reference = 6;
  string fedwire_reference = 7;
  double actual_cost = 8;
  string settlement_timestamp = 9;
}

message SettlementStatusRequest {
  string settlement_kore_id = 1;
  string transaction_kore_id = 2;
}

message SettlementStatusResponse {
  string settlement_kore_id = 1;
  string status = 2;
  double progress_percentage = 3;
  string current_step = 4;
  string estimated_completion = 6;
}
"""

    postpaymentreport_proto = """syntax = "proto3";

option csharp_namespace = "KoreSettlement.Proto";

package postpaymentreport;

service PostPaymentReportService {
  rpc GeneratePostPaymentReport (GeneratePostPaymentReportRequest) returns (GeneratePostPaymentReportResponse);
}

message GeneratePostPaymentReportRequest {
  string uetr = 1;
  string pid = 2;
  bool force_complete = 3;
}

message ArtifactRecord {
  string artifact_id = 1;
  string type = 2;
  string storage_uri = 3;
  string hash = 4;
  string kore_id = 5;
  string created_at = 6;
}

message GeneratePostPaymentReportResponse {
  string status = 1;
  string kore_id = 2;
  repeated ArtifactRecord artifacts = 3;
  repeated string events = 4;
  string consolidated_pdf_uri = 6;
  string consolidated_pdf_filename = 7;
}
"""

    with open("/tmp/koresettlement.proto", "w") as f:
        f.write(koresettlement_proto)

    with open("/tmp/postpaymentreport.proto", "w") as f:
        f.write(postpaymentreport_proto)

    print("✅ Proto files created at /tmp/")


def execute_settlement_via_grpcurl():
    """Execute the settlement using grpcurl to call the gRPC service"""

    create_proto_files()

    payment_data = {
        "transaction_kore_id": generate_kore_id("KORE-TXN"),
        "route_kore_id": generate_kore_id("KORE-ROUTE"),
        **{k: v for k, v in PAYMENT_IDENTITY.items() if k != "compliance_checks"},
        "compliance_checks": PAYMENT_IDENTITY["compliance_checks"],
    }

    print(f"🚀 Initiating FNB Awanprop 1B ZAR Payment")
    print(f"   Transaction KoreID: {payment_data['transaction_kore_id']}")
    print(f"   Route KoreID: {payment_data['route_kore_id']}")
    print(f"   Amount: {payment_data['amount']:,.2f} ZAR")
    print(f"   From: {payment_data['source_account_kore_id']}")
    print(f"   To: {payment_data['target_account_kore_id']}")
    print(f"   Rail: {payment_data['settlement_rail']}")
    print(f"   Priority: {payment_data['priority']}")

    payload_file = "/tmp/settlement_request.json"
    with open(payload_file, "w") as f:
        json.dump(payment_data, f, indent=2, default=str)

    grpc_endpoint = "fabric-data.korenet-prod.svc.cluster.local:5001"

    import subprocess

    # W11-BIG-TICKETS: claim the stable (payment_id, instruction) BEFORE the
    # money-moving gRPC dispatch. Duplicate/indeterminate prior claims raise
    # here — nothing is sent.
    channel = "process-settlement"
    try:
        guard, pid, inst = _begin(channel)
    except _IDEM_SKIP_EXC as exc:
        print(f"\n⏭️  SKIP: {exc}")
        return {
            "status": "ALREADY_DISPATCHED",
            "detail": str(exc),
            "canonicalEvidenceClass": "IDEMPOTENCY_DEDUPE",
            "truthNote": (
                "deduped by durable payment-idempotency guard — the prior "
                "acknowledged dispatch stands; this run dispatched nothing"
            ),
        }
    except _IDEM_BLOCK_EXC as exc:
        print(f"\n🛑 FAIL-CLOSED: {exc}")
        return {
            "status": "INDETERMINATE",
            "error": str(exc),
            "canonicalEvidenceClass": "IDEMPOTENCY_BLOCK",
        }

    print(f"\n📡 Calling KoreSettlement.ProcessSettlement on {grpc_endpoint}...")

    cmd = [
        "grpcurl",
        "-plaintext",
        "-proto",
        "/tmp/koresettlement.proto",
        "-d",
        f"@{payload_file}",
        grpc_endpoint,
        "koresettlement.KoreSettlementService/ProcessSettlement",
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired as exc:
        # W11: ambiguous — the RPC may have reached the server. Record
        # indeterminate and NEVER auto-resubmit.
        _indeterminate(guard, pid, inst, channel, exc)
        print("❌ Settlement timed out after 120 seconds — outcome AMBIGUOUS")
        print("   Recorded INDETERMINATE — reconcile before any resubmission.")
        return {"status": "INDETERMINATE", "error": str(exc)}
    except Exception as exc:
        _indeterminate(guard, pid, inst, channel, exc)
        print(f"❌ Exception during settlement (AMBIGUOUS): {exc}")
        return {"status": "INDETERMINATE", "error": str(exc)}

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
            "unavailable",
        )
    )

    if result.returncode == 0:
        # Dispatch-level acknowledgement ONLY — not settlement or
        # beneficiary-credit evidence.
        _end(guard, pid, inst, channel, "grpcurl:ProcessSettlement:rc=0")
        print("✅ Settlement dispatch acknowledged by KoreSettlement gRPC!")
        print("   (acknowledgement only — settlement/credit NOT proven)")
        print(f"\nResponse:")
        print(result.stdout)

        try:
            response = json.loads(result.stdout)
            if isinstance(response, dict):
                response["dispatch_status"] = "NOT_EVIDENCED"
                response["canonicalEvidenceClass"] = "CONNECTOR_DISPATCH_RECORD"
                response["truthNote"] = (
                    "gRPC ProcessSettlement response is dispatch-level "
                    "evidence only — settlement and beneficiary credit are "
                    "NOT proven by this record"
                )
            return response
        except json.JSONDecodeError:
            print("⚠️  Could not parse JSON response, raw output:")
            print(result.stdout)
            return {
                "status": "ACKNOWLEDGED_UNPARSED",
                "raw_response": result.stdout,
                "dispatch_status": "NOT_EVIDENCED",
                "canonicalEvidenceClass": "CONNECTOR_DISPATCH_RECORD",
            }

    if definitive_refusal:
        detail = (result.stderr or "")[:300] or f"grpcurl rc={result.returncode}"
        _reject(guard, pid, inst, channel, detail)
        print("❌ Settlement dispatch REJECTED BY RAIL")
        print(f"Error: {result.stderr}")
        return {
            "status": "REJECTED",
            "error": result.stderr,
            "canonicalEvidenceClass": "RAIL_REJECTION",
        }

    # Ambiguous server-side outcome — never auto-resubmit.
    exc = RuntimeError(
        f"{pid}: ProcessSettlement returned rc={result.returncode} with no "
        "definitive refusal — outcome ambiguous; reconcile before resubmitting"
    )
    _indeterminate(guard, pid, inst, channel, exc)
    print("⚠️  Settlement dispatch outcome AMBIGUOUS")
    print(f"Error: {result.stderr}")
    return {
        "status": "INDETERMINATE",
        "error": result.stderr,
        "canonicalEvidenceClass": "DISPATCH_OUTCOME_UNKNOWN",
    }


def generate_post_payment_report(uetr, pid):
    """Generate comprehensive post-payment documentation"""

    print(f"\n📄 Generating Post-Payment Report")
    print(f"   UETR: {uetr}")
    print(f"   PID: {pid}")

    # W11 honesty fix: force_complete=True could mint completion evidence
    # for a payment whose settlement is only dispatch-acknowledged. Report
    # generation must reflect real state — never force completion.
    report_data = {"uetr": uetr, "pid": pid, "force_complete": False}

    payload_file = "/tmp/report_request.json"
    with open(payload_file, "w") as f:
        json.dump(report_data, f, indent=2, default=str)

    grpc_endpoint = "fabric-data.korenet-prod.svc.cluster.local:5001"

    import subprocess

    try:
        print(f"\n📡 Calling PostPaymentReportService.GeneratePostPaymentReport...")

        cmd = [
            "grpcurl",
            "-plaintext",
            "-proto",
            "/tmp/postpaymentreport.proto",
            "-d",
            f"@{payload_file}",
            grpc_endpoint,
            "postpaymentreport.PostPaymentReportService/GeneratePostPaymentReport",
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)

        if result.returncode == 0:
            print(f"✅ Post-payment report generated successfully!")
            print(f"\nResponse:")
            print(result.stdout)

            try:
                response = json.loads(result.stdout)
                return response
            except json.JSONDecodeError:
                print(f"⚠️  Could not parse JSON response, raw output:")
                print(result.stdout)
                return {"status": "COMPLETED", "raw_response": result.stdout}
        else:
            print(f"❌ Report generation failed!")
            print(f"Error: {result.stderr}")
            return {"status": "FAILED", "error": result.stderr}

    except subprocess.TimeoutExpired:
        print(f"❌ Report generation timed out after 180 seconds")
        return {"status": "TIMEOUT"}
    except Exception as e:
        print(f"❌ Exception during report generation: {e}")
        return {"status": "ERROR", "error": str(e)}


def submit_to_production_rail(payload):
    """Submit a REAL payment instruction to KoreNet /v1/payments/settle.

    W11-BIG-TICKETS: previously this function was syntactically broken
    (bad dedent) and its only caller passed ``{"status": "SETTLED"}`` —
    a fabricated settlement claim. It now carries the actual instruction,
    is guarded by PaymentGuard with a deterministic X-Idempotency-Key, and
    reports HTTP <400 as dispatch-level acknowledgement only.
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

    channel = "settle-rail"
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
    transfer_id = payload.get("transferId") or payload.get("koreId") or ""
    canonical = str(transfer_id) + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        # Deterministic key — same instruction retries present the same key.
        "X-Idempotency-Key": _stable_wire_key(channel),
    }

    try:
        response = requests.post(
            f"{api_base_url}/v1/payments/settle",
            json=payload,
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
        exc = RuntimeError(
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
    _end(
        guard, pid, inst, channel,
        f"payments-settle:{http_status}:"
        f"key:{result.get('paymentId') or result.get('payment_id') or result.get('id') or transfer_id}",
    )
    if isinstance(result, dict):
        result["dispatch_status"] = "NOT_EVIDENCED"
        result["canonicalEvidenceClass"] = "CONNECTOR_DISPATCH_RECORD"
        result["truthNote"] = (
            "HTTP <400 acknowledgement from /v1/payments/settle is "
            "dispatch-level evidence only — settlement and beneficiary "
            "credit are NOT proven by this record"
        )
    return result


def _settle_rail_body() -> dict:
    """Real payment instruction for the optional /v1/payments/settle leg.

    W11: the previous version posted ``{"status": "SETTLED"}`` — a
    fabricated settlement claim with no payment instruction.
    """
    return {
        "transferId": f"AWANPROP-1B-ZAR-{PAYMENT_IDENTITY['target_account_kore_id']}",
        "rail": PAYMENT_IDENTITY["settlement_rail"],
        "paymentScheme": "swift",
        "messageType": "pacs.008.001.08",
        "amount": PAYMENT_IDENTITY["amount"],
        "currency": PAYMENT_IDENTITY["target_currency"],
        "debtor": {
            "name": "Kore Collective Pty Ltd",
            "account": PAYMENT_IDENTITY["source_account_kore_id"],
        },
        "creditor": {
            "name": "Awanprop",
            "account": PAYMENT_IDENTITY["target_account_kore_id"],
        },
        "chargeBearer": "OUR",
        "reference": "FNB Awanprop 1B ZAR",
        "remittanceInformation": "AWANPROP-1B-ZAR/FNB",
        "dry_run": False,
    }


def main():
    """Main execution function"""

    print("=" * 80)
    print("FNB AWANPROP 1 BILLION ZAR PAYMENT EXECUTION")
    print("Cluster-based gRPC Execution")
    print("=" * 80)
    print(f"Execution Time: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"Executor: KoreNet Fabric Data gRPC Services")
    print("=" * 80)

    settlement_result = execute_settlement_via_grpcurl()

    result_file = f"/tmp/fnb_awanprop_1b_settlement_result_{int(time.time())}.json"
    with open(result_file, "w") as f:
        json.dump(
            {
                "settlement": settlement_result,
                "execution_timestamp": datetime.now(
                    timezone.utc, default=str
                ).isoformat(),
                "payment_details": {
                    "beneficiary": "Awanprop",
                    "account_number": "63099748130",
                    "branch_code": "200607",
                    "swift": "FIRNZAJJ",
                    "amount": 1000000000.00,
                    "currency": "ZAR",
                },
            },
            f,
            indent=2,
        )

    print(f"\n💾 Settlement result saved to: {result_file}")

    # W11 honesty fix: only a real gRPC acknowledgement proceeds to report
    # generation — INDETERMINATE/REJECTED/FAILED must not mint documents.
    if settlement_result.get("status") in [
        "ACKNOWLEDGED",
        "ACKNOWLEDGED_UNPARSED",
        "COMPLETED",
        "SETTLED",
        "PROCESSING",
    ]:
        uetr = settlement_result.get("swift_reference", generate_kore_id("UETR"))
        pid = settlement_result.get("settlement_kore_id", generate_kore_id("PID"))

        print(f"\n⏳ Waiting 10 seconds before generating documentation...")
        time.sleep(10)

        report_result = generate_post_payment_report(uetr, pid)

        with open(result_file, "r") as f:
            data = json.load(f)

        data["post_payment_report"] = report_result

        with open(result_file, "w") as f:
            json.dump(data, f, indent=2, default=str)

        print(f"\n💾 Complete result with documentation saved to: {result_file}")

        print("\n" + "=" * 80)
        print("EXECUTION SUMMARY")
        print("=" * 80)
        print(f"Settlement Status: {settlement_result.get('status', 'UNKNOWN')}")
        print(f"Report Status: {report_result.get('status', 'UNKNOWN')}")
        print(f"Result File: {result_file}")

        if report_result.get("consolidated_pdf_uri"):
            print(f"📄 Consolidated PDF: {report_result.get('consolidated_pdf_uri')}")

        print("=" * 80)
    else:
        print(
            f"\n❌ Settlement did not complete successfully, skipping report generation"
        )
        print(f"Settlement Status: {settlement_result.get('status')}")

    print(f"\n✅ Execution complete. Results in: {result_file}")

    # Submit the REAL payment instruction to the production settle rail.
    # W11: the previous version posted {"status": "SETTLED"} here — a
    # fabricated settlement claim. It now carries the actual instruction.
    # NOTE: this is a SECOND dispatch leg for the same R1B payment (the
    # gRPC ProcessSettlement leg already ran) — enable explicitly with
    # AWANPROP_SUBMIT_SETTLE_RAIL=1 to avoid double-dispatch.
    if (os.getenv("AWANPROP_SUBMIT_SETTLE_RAIL") or "").strip() == "1":
        try:
            rail_result = submit_to_production_rail(_settle_rail_body())
            print(f"Production rail dispatch result: {rail_result}")
        except _IDEM_SKIP_EXC as exc:
            print(f"Production rail dedupe skip (already dispatched): {exc}")
        except _IDEM_BLOCK_EXC as exc:
            print(f"Production rail fail-closed: {exc}")
        except Exception as e:
            print(f"Production rail submission failed: {e}")
            raise
    else:
        print(
            "ℹ️  Production settle-rail leg NOT dispatched "
            "(AWANPROP_SUBMIT_SETTLE_RAIL!=1) — ProcessSettlement gRPC is "
            "the primary dispatch; enabling the second rail fires the "
            "same payment via /v1/payments/settle"
        )

    return result_file


if __name__ == "__main__":
    try:
        result_file = main()
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
