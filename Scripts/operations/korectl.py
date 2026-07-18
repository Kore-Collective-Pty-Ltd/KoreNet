#!/usr/bin/env python3
"""
korectl - KoreNet Control CLI (Production Implementation)
Military-grade settlement orchestration with full API integration
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import argparse
import requests
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from uuid import uuid4

KORENET_API = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
KORENET_TOKEN = os.getenv("KORENET_PROD_TOKEN")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
KUBE_NAMESPACE = os.getenv("KUBE_NAMESPACE", "korenet")


class KoreCtlError(Exception):
    """Base exception for korectl operations"""

    pass


class LICKAuthenticator:
    """LICK HMAC-SHA256 Authentication"""

    def __init__(self, secret_key: str):
        self.secret_key = (
            secret_key.encode() if isinstance(secret_key, str) else secret_key
        )

    def generate_signature(self, body: str, timestamp: str) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        message = f"{body}{timestamp}".encode()
        signature = hmac.new(self.secret_key, message, hashlib.sha256).hexdigest()
        return signature

    def get_headers(self, body: Dict[str, Any]) -> Dict[str, str]:
        """Generate LICK authentication headers"""
        timestamp = str(int(time.time()))
        body_str = json.dumps(body, separators=(",", ":"))
        signature = self.generate_signature(body_str, timestamp)

        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid4()),
            "x-krpt-route": "korectl-cli",
            "idempotency_key": str(uuid4()),
            "audit_tags": "korectl,production,settlement",
        }


class KoreNetAPI:
    """KoreNet API Client with military-grade security"""

    def __init__(self, base_url: str, token: str, lick_key: str):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.lick_auth = LICKAuthenticator(lick_key) if lick_key else None
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "korectl/7.7.7",
            }
        )

    def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        use_lick: bool = True,
    ) -> Dict[str, Any]:
        """Make authenticated API request"""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        headers = dict(self.session.headers)
        if use_lick and self.lick_auth and data:
            lick_headers = self.lick_auth.get_headers(data)
            headers.update(lick_headers)

        try:
            if method.upper() == "GET":
                response = self.session.get(url, headers=headers, timeout=30)
            elif method.upper() == "POST":
                response = self.session.post(
                    url, json=data, headers=headers, timeout=60
                )
            elif method.upper() == "PUT":
                response = self.session.put(url, json=data, headers=headers, timeout=60)
            else:
                raise KoreCtlError(f"Unsupported HTTP method: {method}")

            response.raise_for_status()
            return response.json() if response.content else {}

        except requests.exceptions.RequestException as e:
            raise KoreCtlError(f"API request failed: {str(e)}")

    def resubmit_settlement(
        self, settlement_file: str, koreids: List[str], mode: str, idempotency_key: str
    ) -> Dict[str, Any]:
        """Resubmit settlement transactions"""
        with open(settlement_file, "r") as f:
            settlement_data = json.load(f)

        filtered_transactions = [
            tx
            for tx in settlement_data.get("transactions", [])
            if tx.get("koreid") in koreids
        ]

        if not filtered_transactions:
            raise KoreCtlError(f"No transactions found for KoreIDs: {koreids}")

        payload = {
            "settlement_id": settlement_data.get("settlement_id"),
            "mode": mode,
            "idempotency_key": idempotency_key,
            "transactions": filtered_transactions,
            "compliance": settlement_data.get("compliance", {}),
            "settlement_config": settlement_data.get("settlement_config", {}),
        }

        return self._make_request("POST", "/settlement/resubmit", payload)

    def reconcile_settlement(
        self, settlement_file: str, external_acks_file: Optional[str] = None
    ) -> Dict[str, Any]:
        """Reconcile settlement with external ACKs"""
        with open(settlement_file, "r") as f:
            settlement_data = json.load(f)

        external_acks = []
        if external_acks_file and os.path.exists(external_acks_file):
            with open(external_acks_file, "r") as f:
                external_acks = json.load(f)

        payload = {
            "settlement_id": settlement_data.get("settlement_id"),
            "transactions": settlement_data.get("transactions", []),
            "external_acks": external_acks,
            "reconciliation_mode": "comprehensive",
        }

        return self._make_request("POST", "/settlement/reconcile", payload)

    def lock_vault(
        self, vault_id: str, reason: str, koreids: List[str]
    ) -> Dict[str, Any]:
        """Emergency vault lock"""
        payload = {
            "vault_id": vault_id,
            "reason": reason,
            "koreids": koreids,
            "lock_type": "emergency",
            "authorized_by": "korectl-cli",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        return self._make_request("POST", "/vault/emergency-lock", payload)

    def get_transaction_status(self, koreid: str) -> Dict[str, Any]:
        """Get transaction status"""
        return self._make_request(
            "GET", f"/transaction/status/{koreid}", use_lick=False
        )

    def create_settlement(self, settlement_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create new settlement transaction"""
        return self._make_request("POST", "/settlement/create", settlement_data)

    def get_vault_balance(self, vault_id: str) -> Dict[str, Any]:
        """Get vault balance"""
        return self._make_request("GET", f"/vault/{vault_id}/balance", use_lick=False)

    def sync_with_ull(self, settlement_id: str) -> Dict[str, Any]:
        """Sync settlement with Universal Ledger Layer"""
        payload = {
            "settlement_id": settlement_id,
            "sync_targets": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement",
            ],
            "broadcast_mode": "comprehensive",
        }

        return self._make_request("POST", "/ull/sync", payload)

    def trigger_escrow_release(
        self, settlement_id: str, koreids: List[str]
    ) -> Dict[str, Any]:
        """Trigger escrow smart contract release"""
        payload = {
            "settlement_id": settlement_id,
            "koreids": koreids,
            "escrow_action": "release",
            "authorized_by": "korectl-cli",
        }

        return self._make_request("POST", "/escrow/trigger-release", payload)

    def orchestrate_payment(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Orchestrate payment through PaymentsOrchestrationService"""
        payload = {
            "payment_request": payment_data,
            "orchestration_mode": "comprehensive",
            "validation_level": "military_grade",
            "compliance_checks": ["AML", "KYC", "sanctions"],
            "routing_strategy": "optimal",
        }

        return self._make_request("POST", "/orchestration/payment", payload)

    def orchestrate_vault_operation(
        self, vault_operation: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Orchestrate vault operation through VaultsOrchestrationService"""
        payload = {
            "vault_operation": vault_operation,
            "orchestration_mode": "secure",
            "multi_sig_required": True,
            "audit_trail": True,
        }

        return self._make_request("POST", "/orchestration/vault", payload)

    def orchestrate_blockchain_tx(
        self, blockchain_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Orchestrate blockchain transaction through BlockchainOrchestrationService"""
        payload = {
            "blockchain_request": blockchain_data,
            "orchestration_mode": "comprehensive",
            "consensus_required": True,
            "smart_contract_validation": True,
        }

        return self._make_request("POST", "/orchestration/blockchain", payload)


def cmd_resubmit(args, api: KoreNetAPI):
    """Resubmit command handler"""
    print(f"Resubmitting KoreIDs: {args.koreids}")
    print(f"Mode: {args.mode}")
    print(f"Settlement file: {args.file}")
    print(f"Idempotency key: {args.idempotency_key}")

    koreids = args.koreids.split(",")
    result = api.resubmit_settlement(
        args.file, koreids, args.mode, args.idempotency_key
    )

    print(json.dumps(result, indent=2))
    return 0


def cmd_reconcile(args, api: KoreNetAPI):
    """Reconcile command handler"""
    print(f"Reconciling settlement file: {args.file}")
    if args.external_acks:
        print(f"External ACKs: {args.external_acks}")

    result = api.reconcile_settlement(args.file, args.external_acks)

    print(json.dumps(result, indent=2))
    return 0


def cmd_vault_lock(args, api: KoreNetAPI):
    """Vault lock command handler"""
    print(f"Locking vault: {args.vault_id}")
    print(f"Reason: {args.reason}")
    print(f"KoreIDs: {args.koreids}")

    koreids = args.koreids.split(",") if args.koreids else []
    result = api.lock_vault(args.vault_id, args.reason, koreids)

    print(json.dumps(result, indent=2))
    return 0


def cmd_status(args, api: KoreNetAPI):
    """Status command handler"""
    print(f"Getting status for KoreID: {args.koreid}")

    result = api.get_transaction_status(args.koreid)

    print(json.dumps(result, indent=2))
    return 0


def cmd_sync_ull(args, api: KoreNetAPI):
    """Sync with ULL command handler"""
    print(f"Syncing settlement with ULL: {args.settlement_id}")

    result = api.sync_with_ull(args.settlement_id)

    print(json.dumps(result, indent=2))
    return 0


def cmd_escrow_release(args, api: KoreNetAPI):
    """Escrow release command handler"""
    print(f"Triggering escrow release for settlement: {args.settlement_id}")
    print(f"KoreIDs: {args.koreids}")

    koreids = args.koreids.split(",")
    result = api.trigger_escrow_release(args.settlement_id, koreids)

    print(json.dumps(result, indent=2))
    return 0


def cmd_orchestrate_payment(args, api: KoreNetAPI):
    """Orchestrate payment command handler"""
    print(f"Orchestrating payment from file: {args.file}")

    with open(args.file, "r") as f:
        payment_data = json.load(f)

    result = api.orchestrate_payment(payment_data)

    print(json.dumps(result, indent=2))
    return 0


def cmd_orchestrate_vault(args, api: KoreNetAPI):
    """Orchestrate vault operation command handler"""
    print(f"Orchestrating vault operation from file: {args.file}")

    with open(args.file, "r") as f:
        vault_operation = json.load(f)

    result = api.orchestrate_vault_operation(vault_operation)

    print(json.dumps(result, indent=2))
    return 0


def cmd_orchestrate_blockchain(args, api: KoreNetAPI):
    """Orchestrate blockchain transaction command handler"""
    print(f"Orchestrating blockchain transaction from file: {args.file}")

    with open(args.file, "r") as f:
        blockchain_data = json.load(f)

    result = api.orchestrate_blockchain_tx(blockchain_data)

    print(json.dumps(result, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="korectl - KoreNet Control CLI (Production)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    resubmit_parser = subparsers.add_parser("resubmit", help="Resubmit transactions")
    resubmit_parser.add_argument("--file", required=True, help="Settlement JSON file")
    resubmit_parser.add_argument(
        "--koreids", required=True, help="Comma-separated KoreIDs"
    )
    resubmit_parser.add_argument(
        "--mode", required=True, choices=["prod-dryrun", "prod"], help="Processing mode"
    )
    resubmit_parser.add_argument(
        "--idempotency-key", required=True, help="Idempotency key"
    )

    reconcile_parser = subparsers.add_parser("reconcile", help="Reconcile settlement")
    reconcile_parser.add_argument("--file", required=True, help="Settlement JSON file")
    reconcile_parser.add_argument("--external-acks", help="External ACKs JSON file")

    vault_parser = subparsers.add_parser("vault", help="Vault operations")
    vault_subparsers = vault_parser.add_subparsers(dest="vault_command")

    lock_parser = vault_subparsers.add_parser("lock", help="Lock vault")
    lock_parser.add_argument("--vault-id", required=True, help="Vault ID")
    lock_parser.add_argument("--reason", required=True, help="Lock reason")
    lock_parser.add_argument("--koreids", help="Comma-separated KoreIDs")

    status_parser = subparsers.add_parser("status", help="Get transaction status")
    status_parser.add_argument("--koreid", required=True, help="KoreID")

    ull_parser = subparsers.add_parser(
        "sync-ull", help="Sync with Universal Ledger Layer"
    )
    ull_parser.add_argument("--settlement-id", required=True, help="Settlement ID")

    escrow_parser = subparsers.add_parser(
        "escrow-release", help="Trigger escrow release"
    )
    escrow_parser.add_argument("--settlement-id", required=True, help="Settlement ID")
    escrow_parser.add_argument(
        "--koreids", required=True, help="Comma-separated KoreIDs"
    )

    orchestrate_parser = subparsers.add_parser(
        "orchestrate", help="Orchestration operations"
    )
    orchestrate_subparsers = orchestrate_parser.add_subparsers(
        dest="orchestrate_command"
    )

    payment_orch_parser = orchestrate_subparsers.add_parser(
        "payment", help="Orchestrate payment"
    )
    payment_orch_parser.add_argument(
        "--file", required=True, help="Payment data JSON file"
    )

    vault_orch_parser = orchestrate_subparsers.add_parser(
        "vault", help="Orchestrate vault operation"
    )
    vault_orch_parser.add_argument(
        "--file", required=True, help="Vault operation JSON file"
    )

    blockchain_orch_parser = orchestrate_subparsers.add_parser(
        "blockchain", help="Orchestrate blockchain transaction"
    )
    blockchain_orch_parser.add_argument(
        "--file", required=True, help="Blockchain data JSON file"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    if not KORENET_TOKEN:
        print("ERROR: KORENET_PROD_TOKEN environment variable not set")
        return 1

    if not LICK_HMAC_KEY:
        print("WARNING: KORE_LICK_HMAC_KEY not set, LICK authentication disabled")

    api = KoreNetAPI(KORENET_API, KORENET_TOKEN, LICK_HMAC_KEY)

    try:
        if args.command == "resubmit":
            return cmd_resubmit(args, api)
        elif args.command == "reconcile":
            return cmd_reconcile(args, api)
        elif args.command == "vault":
            if args.vault_command == "lock":
                return cmd_vault_lock(args, api)
        elif args.command == "status":
            return cmd_status(args, api)
        elif args.command == "sync-ull":
            return cmd_sync_ull(args, api)
        elif args.command == "escrow-release":
            return cmd_escrow_release(args, api)
        elif args.command == "orchestrate":
            if args.orchestrate_command == "payment":
                return cmd_orchestrate_payment(args, api)
            elif args.orchestrate_command == "vault":
                return cmd_orchestrate_vault(args, api)
            elif args.orchestrate_command == "blockchain":
                return cmd_orchestrate_blockchain(args, api)
        else:
            print(f"Unknown command: {args.command}")
            return 1

    except KoreCtlError as e:
        print(f"ERROR: {str(e)}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"FATAL: {str(e)}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
