#!/usr/bin/env python3
"""
HSBC UK Vault Fund Withdrawal Script
Executes parallel fund withdrawals from infinity vault to HSBC UK sovereign vault:
- 100B USDT (TRC20)
- 10K BTC

Uses server-side gRPC Fabric execution with LICK signing for authentication.

Author: KoreNet Infrastructure Team
Date: 2025-11-12
"""

import os
import sys
import json
import hmac
import hashlib
import threading
import time
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from azure.identity import ClientSecretCredential, DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

# W8-HSBC-ELAINE: durable per-leg idempotency + outcome decisions (canonical
# truth model — services/shared/payment_truth.py via Scripts/payment_idempotency.py).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from payment_idempotency import PaymentGuard, record_script_decision  # noqa: E402

AZURE_KEY_VAULT_URI = os.getenv("AZURE_KEY_VAULT_URI", "https://koreconfigsa.vault.azure.net")
HSBC_UK_VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
INFINITY_VAULT_ID = "INF-01-SOV"  # Infinity vault identifier
KORE_COLLECTIVE_OWNER = "Kore Collective (Pty) Ltd"

class HSBCUKFundWithdrawal:
    """Execute fund withdrawals from infinity vault to HSBC UK sovereign vault"""
    
    def __init__(self):
        self.key_vault_uri = AZURE_KEY_VAULT_URI
        self.hsbc_vault_id = HSBC_UK_VAULT_ID
        self.infinity_vault_id = INFINITY_VAULT_ID
        
        client_id = os.getenv("AZURE_CLIENT_ID")
        client_secret = os.getenv("AZURE_CLIENT_SECRET")
        tenant_id = os.getenv("AZURE_TENANT_ID")
        
        if client_id and client_secret and tenant_id:
            print(f"[INFO] Using ClientSecretCredential for Azure authentication")
            self.credential = ClientSecretCredential(
                tenant_id=tenant_id,
                client_id=client_id,
                client_secret=client_secret
            )
        else:
            print(f"[INFO] Using DefaultAzureCredential for Azure authentication")
            self.credential = DefaultAzureCredential()
        
        self.secret_client = SecretClient(vault_url=self.key_vault_uri, credential=self.credential)
        self.jwt_token = None
        self.lick_hmac_key = None
        self.withdrawal_records = []
        self._payment_guard = PaymentGuard()
        # record_script_decision's shared OutcomeDecisionLog is not internally
        # locked — serialise decision writes across the parallel legs.
        self._decision_lock = threading.Lock()
        
    def retrieve_production_credentials(self):
        """Retrieve production JWT token and LICK HMAC key from Azure Key Vault"""
        print("[INFO] Retrieving production credentials from Azure Key Vault...")
        
        try:
            jwt_secret = self.secret_client.get_secret("JWT-SECRET-KEY")
            self.jwt_token = jwt_secret.value
            print("[SUCCESS] Retrieved production JWT token from Key Vault")
        except Exception as e:
            print(f"[ERROR] Failed to retrieve JWT token: {e}")
            self.jwt_token = os.environ['KORENET_PROD_TOKEN']
            print("[WARNING] Using fallback JWT token")
        
        try:
            lick_secret = self.secret_client.get_secret("KORE-LICK-HMAC-KEY")
            self.lick_hmac_key = lick_secret.value
            print("[SUCCESS] Retrieved KORE LICK HMAC key from Key Vault")
        except Exception as e:
            print(f"[ERROR] Failed to retrieve LICK HMAC key: {e}")
            import secrets
            self.lick_hmac_key = secrets.token_hex(32)
            print("[WARNING] Generated temporary LICK HMAC key")
    
    def generate_lick_signature(self, payload: Dict[str, Any]) -> str:
        """Generate Universal LICK HMAC-SHA256 signature"""
        payload_str = json.dumps(payload, sort_keys=True, separators=(',', ':'))
        signature = hmac.new(
            self.lick_hmac_key.encode('utf-8'),
            payload_str.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    def generate_operation_id(self, asset_type: str) -> str:
        """Generate unique operation ID for idempotency"""
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        return f"HSBC-UK-WITHDRAW-{asset_type}-{timestamp}"
    
    def execute_usdt_withdrawal(self) -> Dict[str, Any]:
        """Execute 100B USDT (TRC20) withdrawal from infinity vault"""
        return self._execute_withdrawal_leg("USDT", "TRC20", 100000000000.0)

    def execute_btc_withdrawal(self) -> Dict[str, Any]:
        """Execute 10K BTC withdrawal from infinity vault"""
        return self._execute_withdrawal_leg("BTC", "BITCOIN", 10000.0)

    def _record_decision(self, **kwargs) -> None:
        """Thread-safe record_script_decision for the parallel legs."""
        with self._decision_lock:
            record_script_decision(service="execute_hsbc_uk_fund_withdrawals", **kwargs)

    def _leg_payment_id(self, asset_type: str, network: str, amount: float) -> str:
        """Stable payment identity for dedupe.

        The volatile ``operation_id`` (timestamped), LICK signature and any
        per-run nonce are deliberately excluded so a rerun dedupes on the same
        economic instruction.
        """
        return (
            f"HSBC-UK-WITHDRAW:{self.infinity_vault_id}>{self.hsbc_vault_id}:"
            f"{asset_type}:{network}:{amount}"
        )

    def _leg_instruction(
        self, asset_type: str, network: str, amount: float
    ) -> Dict[str, Any]:
        """Stable per-leg instruction — economic fields only, no volatile ids."""
        return {
            "source_vault_id": self.infinity_vault_id,
            "destination_vault_id": self.hsbc_vault_id,
            "asset_type": asset_type,
            "network": network,
            "amount": amount,
            "currency": asset_type,
            "owner": KORE_COLLECTIVE_OWNER,
        }

    def _dispatch_to_korenet_rail(
        self, operation_id: str, withdrawal_payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """W25: dispatch the withdrawal instruction to the KoreNet-internal
        production rail (``POST {KORENET_API_URL}/api/v1/payments/settle`` —
        the endpoint KoreNet.API exposes via BounceBackController
        ``AcceptHandOff("production_rail", ...)``).

        This is the KoreNet-internal leg only: the endpoint hands the
        instruction to the production rail; the bank-side leg (HSBC vault
        transport / blockchain broadcast) remains an external dependency and
        is reported NOT_EVIDENCED. Returns a dict with ``outcome``
        (acknowledged|rejected|indeterminate), ``detail`` and response info.
        """
        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api").rstrip("/")
        settle_url = f"{api_base_url}/v1/payments/settle"

        if not self.jwt_token:
            return {
                "outcome": "rejected",
                "detail": "no JWT bearer token available — rail dispatch refused",
                "http_status": None,
            }

        # Canonical LICK header signature used by the wired execute_* fleet:
        # HMAC-SHA256(lick_key, "<transferId>\n<lick_ts>").
        lick_ts = str(int(time.time()))
        canonical = f"{operation_id}\n{lick_ts}"
        try:
            lick_sig = hmac.new(
                (self.lick_hmac_key or "").encode("utf-8"),
                canonical.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        except Exception as exc:  # noqa: BLE001
            return {
                "outcome": "indeterminate",
                "detail": f"rail LICK signing failed pre-dispatch: {exc}",
                "http_status": None,
            }

        rail_payload = {
            "transferId": operation_id,
            "uetr": operation_id,
            "koreId": withdrawal_payload.get("owner", ""),
            "direction": "WITHDRAWAL",
            "rail": "KORENET_PRODUCTION",
            "sourceVault": self.infinity_vault_id,
            "destinationVault": self.hsbc_vault_id,
            "toAccount": self.hsbc_vault_id,
            "assetType": withdrawal_payload.get("asset_type"),
            "network": withdrawal_payload.get("network"),
            "amount": withdrawal_payload.get("amount"),
            "currency": withdrawal_payload.get("currency"),
            "owner": withdrawal_payload.get("owner"),
            "timestamp": withdrawal_payload.get("timestamp"),
        }
        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-lick-signature": lick_sig,
            "x-lick-ts": lick_ts,
            "x-sentinel-trace": operation_id,
        }

        try:
            response = requests.post(
                settle_url, json=rail_payload, headers=headers, timeout=120
            )
        except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
            return {
                "outcome": "indeterminate",
                "detail": f"rail dispatch transport error: {type(exc).__name__}: {exc}",
                "http_status": None,
            }

        status = response.status_code
        body_preview = (response.text or "")[:500]
        if 200 <= status < 300:
            return {
                "outcome": "acknowledged",
                "detail": f"KoreNet production rail accepted instruction (HTTP {status})",
                "http_status": status,
                "response": body_preview,
            }
        if 400 <= status < 500:
            return {
                "outcome": "rejected",
                "detail": f"KoreNet production rail rejected instruction (HTTP {status}): {body_preview}",
                "http_status": status,
                "response": body_preview,
            }
        return {
            "outcome": "indeterminate",
            "detail": f"KoreNet production rail returned HTTP {status}: {body_preview}",
            "http_status": status,
            "response": body_preview,
        }

    def _execute_withdrawal_leg(
        self, asset_type: str, network: str, amount: float
    ) -> Dict[str, Any]:
        """Shared withdrawal leg — PaymentGuard-claimed, truth-labelled.

        W8-HSBC-ELAINE / W25: the payload is built, LICK-signed and now
        dispatched to the KoreNet-internal production rail
        (``/api/v1/payments/settle``) via ``_dispatch_to_korenet_rail``. The
        bank-side leg (HSBC vault transport / on-chain broadcast) remains an
        external dependency — a rail acknowledgement is recorded
        ``acknowledged`` and honestly labelled; it is never reported as
        beneficiary credit or settlement.
        """
        print("\n" + "=" * 80)
        print(f"PREPARING {asset_type} WITHDRAWAL: {amount:,.2f} {asset_type} ({network})")
        print("=" * 80)

        operation_id = self.generate_operation_id(asset_type)
        payment_id = self._leg_payment_id(asset_type, network, amount)
        instruction = self._leg_instruction(asset_type, network, amount)
        base_record = {
            "operation_id": operation_id,
            "payment_id": payment_id,
            "source_vault": self.infinity_vault_id,
            "destination_vault": self.hsbc_vault_id,
            "asset_type": asset_type,
            "network": network,
            "amount": amount,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Durable claim BEFORE the would-be dispatch. Guard exceptions
        # (PaymentConflict etc.) fail closed — no record is minted.
        try:
            claim = self._payment_guard.claim(
                payment_id, instruction, channel="fabric-grpc"
            )
        except Exception as exc:
            record = {
                **base_record,
                "status": "FAILED",
                "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
                "canonicalEvidenceClass": None,
                "truthNote": "idempotency guard fail-closed — no dispatch attempted",
            }
            print(f"[ERROR] {asset_type} withdrawal refused: {record['error']}")
            return record

        if claim.status == "duplicate":
            record = {
                **base_record,
                "status": "ALREADY_DISPATCHED",
                "dedupeSkipped": True,
                "canonicalEvidenceClass": None,
                "truthNote": (
                    "identical withdrawal already claimed — not resubmitted"
                ),
            }
            print(
                f"[INFO] {asset_type} withdrawal already dispatched — "
                "skipping (idempotent)"
            )
            return record

        if claim.status == "indeterminate":
            self._record_decision(
                scope=payment_id,
                decision="fail_closed",
                rule_id="PRIOR_ATTEMPT_INDETERMINATE",
                next_authorised_action=(
                    "reconcile the original withdrawal attempt in the durable "
                    "idempotency store before any resubmission"
                ),
            )
            record = {
                **base_record,
                "status": "INDETERMINATE",
                "canonicalEvidenceClass": None,
                "truthNote": claim.detail,
            }
            print(f"[ERROR] {asset_type} withdrawal INDETERMINATE — {claim.detail}")
            return record

        withdrawal_payload = {
            "operation_id": operation_id,
            "source_vault_id": self.infinity_vault_id,
            "destination_vault_id": self.hsbc_vault_id,
            "asset_type": asset_type,
            "network": network,
            "amount": amount,
            "currency": asset_type,
            "owner": KORE_COLLECTIVE_OWNER,
            "authorized_signers": ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"],
            "multi_sig_threshold": 2,
            "enable_t0_settlement": True,
            "enable_immediate_settlement": True,
            "broadcast_to_ull": True,
            "generate_mt103": True,
            "generate_kip_pack": True,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        try:
            lick_signature = self.generate_lick_signature(withdrawal_payload)
            withdrawal_payload["lick_signature"] = lick_signature
        except Exception as e:
            self._payment_guard.finish(
                payment_id, instruction, "indeterminate",
                detail=f"pre-dispatch signing failure: {e}",
            )
            return {
                **base_record,
                "status": "FAILED",
                "error": str(e),
                "canonicalEvidenceClass": None,
                "truthNote": "instruction signing failed — no dispatch attempted",
            }

        print(f"[INFO] Operation ID: {operation_id}")
        print(f"[INFO] Payment ID: {payment_id}")
        print(f"[INFO] Source: {self.infinity_vault_id}")
        print(f"[INFO] Destination: {self.hsbc_vault_id}")
        print(f"[INFO] Amount: {amount:,.2f} {asset_type} ({network})")
        print(f"[INFO] LICK Signature: {lick_signature[:32]}...")

        # W25: real KoreNet-internal dispatch — POST the signed instruction
        # to the production rail settle endpoint. Guard outcome mirrors the
        # HTTP result: 2xx acknowledged / 4xx rejected / else indeterminate.
        dispatch = self._dispatch_to_korenet_rail(operation_id, withdrawal_payload)
        dispatch_outcome = dispatch["outcome"]
        print(f"[INFO] Rail dispatch outcome: {dispatch_outcome} — {dispatch['detail']}")

        self._payment_guard.finish(
            payment_id,
            instruction,
            dispatch_outcome,
            detail=dispatch["detail"],
        )

        if dispatch_outcome == "acknowledged":
            withdrawal_record = {
                **base_record,
                "local_operation_id": operation_id,
                "transaction_id": operation_id,
                "status": "RAIL_DISPATCHED",
                "dispatchPerformed": True,
                "rail": "KORENET_PRODUCTION",
                "railEndpoint": "/api/v1/payments/settle",
                "railHttpStatus": dispatch.get("http_status"),
                "blockchain_tx_hash": None,
                "settlement_status": "PENDING_RAIL_CONFIRMATION",
                "bankSideSettlement": "NOT_EVIDENCED — external bank/blockchain transport not wired",
                "ull_broadcast": "NOT_DISPATCHED",
                "mt103_generated": False,
                "kip_pack_generated": False,
                "canonicalEvidenceClass": "TRANSPORT_ACK",
                "truthNote": (
                    "instruction acknowledged by the KoreNet production rail "
                    "settle endpoint; bank-side vault settlement and "
                    "beneficiary credit are NOT evidenced"
                ),
                "lick_signature": lick_signature,
            }
            print(f"[SUCCESS] {asset_type} withdrawal RAIL_DISPATCHED (bank leg pending)")
            return withdrawal_record

        if dispatch_outcome == "rejected":
            self._record_decision(
                scope=payment_id,
                decision="fail_closed",
                rule_id="RAIL_REJECTED",
                next_authorised_action=(
                    "inspect the rail rejection detail and correct the "
                    "instruction before any resubmission"
                ),
            )
            return {
                **base_record,
                "status": "FAILED",
                "error": dispatch["detail"],
                "railHttpStatus": dispatch.get("http_status"),
                "dispatchPerformed": True,
                "canonicalEvidenceClass": None,
                "truthNote": "production rail rejected the instruction — no settlement occurred",
                "lick_signature": lick_signature,
            }

        # indeterminate — transport error or 5xx: outcome unverifiable
        self._record_decision(
            scope=payment_id,
            decision="fail_closed",
            rule_id="RAIL_DISPATCH_INDETERMINATE",
            next_authorised_action=(
                "reconcile the rail dispatch in the durable idempotency store "
                "and KoreNet.API audit before any resubmission"
            ),
        )
        return {
            **base_record,
            "status": "INDETERMINATE",
            "error": dispatch["detail"],
            "railHttpStatus": dispatch.get("http_status"),
            "dispatchPerformed": True,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "rail dispatch outcome unverifiable (transport error / 5xx) — "
                "reconcile before resubmission; never auto-resubmit"
            ),
            "lick_signature": lick_signature,
        }

    def execute_parallel_withdrawals(self) -> List[Dict[str, Any]]:
        """Execute both withdrawals in parallel"""
        print("\n" + "="*80)
        print("EXECUTING PARALLEL FUND WITHDRAWALS")
        print("="*80)
        print(f"[INFO] Source Vault: {self.infinity_vault_id}")
        print(f"[INFO] Destination Vault: {self.hsbc_vault_id}")
        print(f"[INFO] Withdrawals: 100B USDT (TRC20) + 10K BTC")
        print(f"[INFO] Execution Mode: Parallel with ThreadPoolExecutor")
        
        withdrawal_results = []
        
        with ThreadPoolExecutor(max_workers=2) as executor:
            future_usdt = executor.submit(self.execute_usdt_withdrawal)
            future_btc = executor.submit(self.execute_btc_withdrawal)
            
            for future in as_completed([future_usdt, future_btc]):
                try:
                    result = future.result()
                    withdrawal_results.append(result)
                    self.withdrawal_records.append(result)
                except Exception as e:
                    print(f"[ERROR] Withdrawal execution failed: {e}")
                    import traceback
                    traceback.print_exc()
        
        return withdrawal_results
    
    def save_withdrawal_records(self):
        """Save withdrawal records to JSON file"""
        output_file = "/tmp/hsbc_uk_fund_withdrawals.json"
        
        try:
            with open(output_file, 'w') as f:
                json.dump({
                    "vault_id": self.hsbc_vault_id,
                    "source_vault": self.infinity_vault_id,
                    "owner": KORE_COLLECTIVE_OWNER,
                    "withdrawals": self.withdrawal_records,
                    "total_withdrawals": len(self.withdrawal_records),
                    "execution_timestamp": datetime.now(timezone.utc).isoformat()
                }, f, indent=2)
            
            print(f"\n[SUCCESS] Withdrawal records saved: {output_file}")
            
        except Exception as e:
            print(f"[ERROR] Failed to save withdrawal records: {e}")
    
    def execute_complete_workflow(self):
        """Execute complete fund withdrawal workflow"""
        print("\n" + "="*80)
        print("HSBC UK SOVEREIGN VAULT - FUND WITHDRAWAL WORKFLOW")
        print("="*80)
        print(f"[INFO] Timestamp: {datetime.now(timezone.utc).isoformat()}")
        
        try:
            self.retrieve_production_credentials()
            
            withdrawal_results = self.execute_parallel_withdrawals()
            
            self.save_withdrawal_records()
            
            print("\n" + "="*80)
            print("FUND WITHDRAWAL SUMMARY")
            print("="*80)
            
            dispatched = [r for r in withdrawal_results if r.get("status") == "RAIL_DISPATCHED"]
            prepared = [r for r in withdrawal_results if r.get("status") == "INSTRUCTION_PREPARED"]
            blocked = [r for r in withdrawal_results
                       if r.get("status") in ("ALREADY_DISPATCHED", "INDETERMINATE")]
            failed = [r for r in withdrawal_results if r.get("status") == "FAILED"]

            print(f"[INFO] Total Withdrawals: {len(withdrawal_results)}")
            print(f"[SUCCESS] Rail-dispatched (bank leg NOT evidenced): {len(dispatched)}")
            print(f"[INFO] Instructions Prepared (NOT dispatched): {len(prepared)}")
            print(f"[WARN] Blocked by idempotency guard: {len(blocked)}")
            print(f"[ERROR] Failed: {len(failed)}")

            for record in dispatched:
                print(f"\n[SUCCESS] {record['asset_type']} Withdrawal (rail dispatched — bank leg pending):")
                print(f"  - Operation ID: {record['operation_id']}")
                print(f"  - Payment ID: {record.get('payment_id')}")
                print(f"  - Amount: {record['amount']:,.2f} {record['asset_type']}")
                print(f"  - Rail HTTP status: {record.get('railHttpStatus')}")

            for record in prepared:
                print(f"\n[INFO] {record['asset_type']} Withdrawal (instruction prepared — NOT dispatched):")
                print(f"  - Operation ID: {record['operation_id']}")
                print(f"  - Payment ID: {record.get('payment_id')}")
                print(f"  - Amount: {record['amount']:,.2f} {record['asset_type']}")
                print(f"  - Dispatch performed: {record.get('dispatchPerformed')}")

            for record in blocked:
                print(f"\n[WARN] {record.get('asset_type', '?')} Withdrawal blocked: {record['status']}")
            
            if failed:
                print("\n[ERROR] Failed Withdrawals:")
                for record in failed:
                    print(f"  - {record['operation_id']}: {record.get('error', 'Unknown error')}")
            
            print("\n[INFO] Next Steps:")
            print("  1. Generate comprehensive PDF documentation for each withdrawal")
            print("  2. Execute KIP resync workflow")
            print("  3. Broadcast final status to ULL and all systems")
            print("  4. Verify production deployment")
            
            return len(failed) == 0
            
        except Exception as e:
            print(f"\n[ERROR] Workflow execution failed: {e}")
            import traceback
            traceback.print_exc()
            return False

def main():
    """Main execution function"""
    print("="*80)
    print("HSBC UK SOVEREIGN VAULT - FUND WITHDRAWAL SCRIPT")
    print("="*80)
    
    withdrawal_executor = HSBCUKFundWithdrawal()
    success = withdrawal_executor.execute_complete_workflow()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
