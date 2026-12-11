#!/usr/bin/env python3
"""
Server-side bank account registration via Fabric.Data gRPC service.
Registers Spartan Global Inc Barclays Elite Corporate Account.
"""

import grpc
import sys
import json
import os
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# W11-VAULT-PAIR — durable idempotency guard (provisioning dispatch leg)
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). This script
# performs bank-account REGISTRATION (provisioning — no money movement), but
# the grpcurl RegisterBankAccount call is still a state-changing dispatch and
# is claimed on (payment_id, instruction_hash) BEFORE dispatch and finished
# acknowledged|rejected|indeterminate AFTER. Duplicate -> fail closed;
# indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import json as _w11_json
import os as _w11_os
import re as _w11_re

_W11_SCRIPT = _w11_os.path.splitext(_w11_os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W11_UUID_VALUE = _w11_re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    if isinstance(obj, str):
        return _W11_UUID_VALUE.sub("<VOL-UUID>", obj)
    return obj


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def register_bank_account_grpc():
    """
    Register Spartan Global Barclays account via Fabric.Data gRPC service.
    """
    
    vault_id = os.getenv("VAULT_ID", "BARC-INSTITUTIONAL-7C2D4E6F")
    bank_name = os.getenv("BANK_NAME", "Barclays Plc London")
    swift_code = os.getenv("SWIFT_CODE", "BARCGB22")
    routing_number = os.getenv("ROUTING_NUMBER", "200000")
    iban = os.getenv("IBAN", "PENDING-ASSIGNMENT")
    account_number = os.getenv("ACCOUNT_NUMBER", "PENDING-ASSIGNMENT")
    authorized_signers_str = os.getenv("AUTHORIZED_SIGNERS", "Craig Ard,Spartan Global Inc")
    authorized_signers = [s.strip() for s in authorized_signers_str.split(",")]
    jurisdiction = os.getenv("JURISDICTION", "Barclays")
    
    if iban == "PENDING-ASSIGNMENT" or account_number == "PENDING-ASSIGNMENT":
        print("⚠️  WARNING: Account number and IBAN are pending assignment by Barclays")
        print("⚠️  Registration will proceed with placeholder values")
    
    print("=" * 70)
    print("Spartan Global Barclays Account Registration (gRPC)")
    print("=" * 70)
    print(f"Vault ID: {vault_id}")
    print(f"Bank: {bank_name}")
    print(f"SWIFT: {swift_code}")
    print(f"Account: {account_number}")
    print(f"IBAN: {iban}")
    print(f"Authorized Signers: {', '.join(authorized_signers)}")
    print(f"Jurisdiction: {jurisdiction}")
    print("=" * 70)
    
    endpoints = [
        "fabric-data.korenet.svc.cluster.local:50051",  # Internal cluster DNS
        "fabric-data.korenet:50051",  # Short cluster DNS
        "fabric-data:50051",  # Service name only
        "localhost:50051",  # Port-forwarded
        "api.korenet.cloud:50051",  # External (if exposed)
    ]
    
    for endpoint in endpoints:
        try:
            print(f"\nAttempting connection to: {endpoint}")
            
            channel = grpc.insecure_channel(endpoint)
            
            try:
                grpc.channel_ready_future(channel).result(timeout=5)
                print(f"✓ Connected to {endpoint}")
                
                print("\nNote: Python gRPC client requires compiled proto files.")
                print("Using alternative approach with grpcurl...")
                
                channel.close()
                return use_grpcurl_approach(endpoint, vault_id, bank_name, swift_code, 
                                           routing_number, iban, account_number, 
                                           authorized_signers, jurisdiction)
                
            except grpc.FutureTimeoutError:
                print(f"✗ Connection timeout to {endpoint}")
                channel.close()
                continue
                
        except Exception as e:
            print(f"✗ Failed to connect to {endpoint}: {e}")
            continue
    
    print("\n❌ Could not connect to Fabric.Data gRPC service on any endpoint")
    return False

def use_grpcurl_approach(endpoint, vault_id, bank_name, swift_code, routing_number, 
                         iban, account_number, authorized_signers, jurisdiction):
    """
    Use grpcurl to call the gRPC service directly.
    """
    import subprocess
    
    request_data = {
        "vault_id": vault_id,
        "bank_name": bank_name,
        "swift_code": swift_code,
        "routing_number": routing_number,
        "iban": iban,
        "account_number": account_number,
        "authorized_signers": authorized_signers,
        "jurisdiction": jurisdiction
    }
    
    request_json = json.dumps(request_data)
    
    print(f"\nCalling RegisterBankAccount via grpcurl...")
    print(f"Request: {request_json}")
    
    try:
        cmd = [
            "grpcurl",
            "-plaintext",
            "-d", request_json,
            endpoint,
            "fabricdata.FabricData/RegisterBankAccount"
        ]

        # W11-VAULT-PAIR guard: claim the stable
        # (payment_id, instruction) BEFORE the grpcurl dispatch.
        # Duplicate/indeterminate prior claims raise here — nothing is sent.
        _w11_rpc = "fabricdata.FabricData/RegisterBankAccount"
        _w11_pid = (
            f"{_W11_SCRIPT}:grpc:{_w11_rpc}:{endpoint}:"
            + _w11_hashlib.sha256(
                _w11_json.dumps(
                    {"rpc": _w11_rpc, "endpoint": endpoint, "body": _w11_stable(request_data)},
                    sort_keys=True,
                    default=str,
                ).encode("utf-8")
            ).hexdigest()[:20]
        )
        _w11_inst = {
            "rpc": _w11_rpc,
            "endpoint": endpoint,
            "body": _w11_stable(request_data),
        }
        _w11_g = _w11_claim(_w11_pid, _w11_inst, channel="w11-grpcurl")

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            # grpcurl absent — nothing was dispatched; safe to retry later.
            _w11_finish(
                _w11_g, _w11_pid, _w11_inst,
                _w11_idem.STATUS_REJECTED, detail="grpcurl not installed",
            )
            raise
        except subprocess.TimeoutExpired:
            _w11_finish(
                _w11_g, _w11_pid, _w11_inst,
                _w11_idem.STATUS_INDETERMINATE, detail="grpcurl timeout",
            )
            raise
        except Exception as _exc:
            _w11_finish(
                _w11_g, _w11_pid, _w11_inst,
                _w11_idem.STATUS_INDETERMINATE,
                detail=f"{type(_exc).__name__}: {_exc}",
            )
            raise

        # rc==0 -> RPC completed (acknowledged pending success-flag parse);
        # nonzero -> ambiguous transport/RPC failure, NEVER auto-resubmit.
        _w11_finish(
            _w11_g, _w11_pid, _w11_inst,
            _w11_idem.STATUS_ACKNOWLEDGED if result.returncode == 0
            else _w11_idem.STATUS_INDETERMINATE,
            detail=f"rc={result.returncode} stderr={result.stderr[:200]}",
        )

        if result.returncode == 0:
            print(f"\n✅ SUCCESS!")
            print(f"Response: {result.stdout}")
            
            try:
                response = json.loads(result.stdout)
                if response.get("success"):
                    pairing_id = response.get("pairing_id", "N/A")
                    print(f"\n✅ Bank account registered successfully!")
                    print(f"Pairing ID: {pairing_id}")
                    
                    save_registration_result(vault_id, bank_name, swift_code, account_number, 
                                            iban, authorized_signers, jurisdiction, pairing_id)
                    return True
                else:
                    error = response.get("error", "Unknown error")
                    print(f"\n❌ Registration failed: {error}")
                    # Definitive bank-side refusal — safe to retry corrected.
                    _w11_finish(
                        _w11_g, _w11_pid, _w11_inst,
                        _w11_idem.STATUS_REJECTED, detail=f"success=false: {error}",
                    )
                    return False
            except json.JSONDecodeError:
                print(f"Response (raw): {result.stdout}")
                # Unparseable ack — outcome ambiguous; do NOT auto-resubmit.
                _w11_finish(
                    _w11_g, _w11_pid, _w11_inst,
                    _w11_idem.STATUS_INDETERMINATE, detail="unparseable grpcurl response",
                )
                # W11 honesty: unparseable ack is NOT success — fail closed.
                print("Response could not be parsed — outcome UNCONFIRMED, not success")
                return False
        else:
            print(f"\n❌ grpcurl failed:")
            print(f"Error: {result.stderr}")
            return False
            
    except FileNotFoundError:
        print("\n❌ grpcurl not found. Please install grpcurl:")
        print("   go install github.com/fullstorydev/grpcurl/cmd/grpcurl@latest")
        return False
    except subprocess.TimeoutExpired:
        print("\n❌ grpcurl request timed out")
        return False
    except Exception as e:
        print(f"\n❌ Error calling grpcurl: {e}")
        return False

def save_registration_result(vault_id, bank_name, swift_code, account_number, 
                             iban, authorized_signers, jurisdiction, pairing_id):
    """Save registration result to JSON file."""
    result = {
        "registration_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "registration_method": "gRPC Fabric.Data",
        "vault_id": vault_id,
        "bank_name": bank_name,
        "swift_code": swift_code,
        "account_number": account_number,
        "iban": iban,
        "authorized_signers": authorized_signers,
        "jurisdiction": jurisdiction,
        "pairing_id": pairing_id
    }
    
    output_file = "/home/ubuntu/repos/KoreNet/docs/kyc/spartan_global/bank_account_pairing_result.json"
    
    try:
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2)
        print(f"\n✅ Registration result saved to: {output_file}")
    except Exception as e:
        print(f"\n⚠️  Could not save result file: {e}")

if __name__ == "__main__":
    success = register_bank_account_grpc()
    sys.exit(0 if success else 1)
