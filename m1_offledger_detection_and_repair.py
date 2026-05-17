#!/usr/bin/env python3
"""
KoreNet M1 Off-Ledger Detection and Repair System

Identifies transactions classified by AccountGuard as M1 but flagged Off-Ledger,
anchors them correctly, unblocks the Guard, and forces SWIFT posting.

Author: KoreNet Infrastructure Team
Version: 1.0.0
Date: 2025-11-14
"""

import os
import sys
import json
import logging
import argparse
import hashlib
import hmac
import base64
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, asdict
from enum import Enum
import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RepairStatus(Enum):
    """Status of repair operations"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class M1ExclusionRules:
    """Rules for excluding transactions from M1 repair"""
    bank_codes: Set[str] = None
    bank_countries: Set[str] = None
    bank_name_patterns: Set[str] = None
    transaction_ids: Set[str] = None

    def __post_init__(self):
        if self.bank_codes is None:
            self.bank_codes = {"HSBCHKHH"}
        if self.bank_countries is None:
            self.bank_countries = {"HK"}
        if self.bank_name_patterns is None:
            self.bank_name_patterns = {"HSBC Hong Kong"}
        if self.transaction_ids is None:
            self.transaction_ids = set()


@dataclass
class M1TransactionRecord:
    """M1 Transaction record from KoreLedger and AccountGuard"""
    transaction_id: str
    payment_id: str
    classification: str
    uetr: Optional[str]
    trn: Optional[str]
    amount: float
    currency: str
    status: str
    settled: bool
    posted: bool
    bank_visible: bool
    guard_block: bool
    ledger_anchor_hash: Optional[str]
    receiving_bank_code: Optional[str]
    receiving_bank_country: Optional[str]
    receiving_bank_name: Optional[str]
    receiving_account_number: Optional[str]
    receiving_account_name: Optional[str]
    sending_bank_code: Optional[str]
    vault_id: Optional[str]
    created_at: datetime
    settled_at: Optional[datetime]
    posted_at: Optional[datetime]
    metadata: Dict[str, Any]

    def is_excluded(self, exclusions: M1ExclusionRules) -> bool:
        """Check if transaction matches exclusion rules"""
        if self.receiving_bank_code in exclusions.bank_codes:
            return True
        if self.receiving_bank_country in exclusions.bank_countries:
            return True
        if self.receiving_bank_name:
            for pattern in exclusions.bank_name_patterns:
                if pattern.lower() in self.receiving_bank_name.lower():
                    return True
        if self.transaction_id in exclusions.transaction_ids:
            return True
        return False

    def is_m1_offledger(self) -> bool:
        """Check if transaction is M1 off-ledger case"""
        return (
            self.classification == 'M1' and
            self.ledger_anchor_hash is None and
            self.guard_block is True and
            self.settled is True and
            self.posted is False
        )


@dataclass
class M1RepairResult:
    """Result of M1 repair operation for a single transaction"""
    transaction_id: str
    payment_id: str
    classification: str
    status: RepairStatus
    anchor_hash_generated: Optional[str]
    guard_unblocked: bool
    swift_messages_regenerated: List[str]
    swift_messages_transmitted: bool
    bank_visible: bool
    bank_ack_received: bool
    posted: bool
    errors: List[str]
    timestamp: datetime


class KoreNetM1APIClient:
    """Client for KoreNet API operations with M1-specific methods"""

    def __init__(self, base_url: str, token: str, lick_hmac_key: Optional[bytes] = None):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.lick_hmac_key = lick_hmac_key
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        })

    def _generate_lick_signature(self, body: str, timestamp: str) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        if not self.lick_hmac_key:
            raise ValueError("LICK HMAC key not configured")
        message = f"{body}{timestamp}"
        signature = hmac.new(
            self.lick_hmac_key,
            message.encode('utf-8'),
            hashlib.sha256
        ).digest()
        return base64.b64encode(signature).decode('utf-8')

    def _make_lick_request(self, method: str, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Make authenticated request with LICK signature"""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(payload, separators=(',', ':'))

        headers = {
            'Authorization': f'Bearer {self.token}',
            'Content-Type': 'application/json',
            'x-sentinel-trace': str(uuid.uuid4()),
            'idempotency-key': str(uuid.uuid4())
        }

        if self.lick_hmac_key:
            signature = self._generate_lick_signature(body_compact, timestamp)
            headers['x-lick-ts'] = timestamp
            headers['x-lick-sig'] = signature

        url = f"{self.base_url}{endpoint}"

        if method.upper() == 'GET':
            response = self.session.get(url, params=payload, headers=headers, timeout=30)
        elif method.upper() == 'POST':
            response = self.session.post(url, json=payload, headers=headers, timeout=30)
        elif method.upper() == 'PUT':
            response = self.session.put(url, json=payload, headers=headers, timeout=30)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        response.raise_for_status()
        return response.json()

    def get_m1_transactions(self, time_window_hours: Optional[int] = None) -> List[Dict[str, Any]]:
        """Fetch M1 transactions from KoreLedger and AccountGuard"""
        try:
            params = {
                'classification': 'M1',
                'include_metadata': 'true',
                'include_guard_status': 'true'
            }

            if time_window_hours:
                cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
                params['from_date'] = cutoff.isoformat()

            response = self.session.get(
                f'{self.base_url}/api/v1/ledger/transactions',
                params=params,
                timeout=60
            )
            response.raise_for_status()
            return response.json().get('transactions', [])
        except Exception as e:
            logger.error(f"Failed to fetch M1 transactions: {e}")
            return []

    def generate_ledger_anchor_hash(self, transaction_id: str) -> Optional[str]:
        """Generate ledger anchor hash for transaction"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'operation': 'generate_anchor_hash'
            }
            result = self._make_lick_request('POST', '/api/v1/ledger/generate-anchor', payload)
            return result.get('anchor_hash')
        except Exception as e:
            logger.error(f"Failed to generate anchor hash for {transaction_id}: {e}")
            return None

    def persist_anchor_hash(self, transaction_id: str, anchor_hash: str) -> bool:
        """Persist anchor hash to KoreLedger, KoreTreasury, and KoreVault"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'anchor_hash': anchor_hash,
                'persist_to': ['KoreLedger', 'KoreTreasury', 'KoreVault']
            }
            result = self._make_lick_request('POST', '/api/v1/ledger/persist-anchor', payload)
            return result.get('success', False)
        except Exception as e:
            logger.error(f"Failed to persist anchor hash for {transaction_id}: {e}")
            return False

    def unblock_account_guard(self, transaction_id: str, reason: str = "Correct anchoring completed") -> bool:
        """Unblock transaction in AccountGuard"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'action': 'unblock',
                'reason': reason,
                'audit_entry': True
            }
            result = self._make_lick_request('POST', '/api/v1/guard/unblock', payload)
            return result.get('success', False)
        except Exception as e:
            logger.error(f"Failed to unblock AccountGuard for {transaction_id}: {e}")
            return False

    def regenerate_swift_messages(self, transaction_id: str) -> Dict[str, bool]:
        """Regenerate SWIFT message bundle (MT103, MT910, PACS.002, CAMT.053)"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'message_types': ['MT103', 'MT910', 'PACS.002', 'CAMT.053'],
                'validate_schema': True,
                'include_uetr': True
            }
            result = self._make_lick_request('POST', '/api/v1/swift/regenerate-messages', payload)
            return result.get('messages_generated', {})
        except Exception as e:
            logger.error(f"Failed to regenerate SWIFT messages for {transaction_id}: {e}")
            return {}

    def transmit_swift_messages(self, transaction_id: str) -> bool:
        """Transmit SWIFT messages via SWIFT/GPI Adapter and BankBridge"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'adapters': ['SWIFT_GPI', 'BankBridge'],
                'rebroadcast_uetr': True
            }
            result = self._make_lick_request('POST', '/api/v1/swift/transmit', payload)
            return result.get('transmitted', False)
        except Exception as e:
            logger.error(f"Failed to transmit SWIFT messages for {transaction_id}: {e}")
            return False

    def check_bank_confirmation(self, transaction_id: str) -> Dict[str, Any]:
        """Query BankBridge for ACK and visibility status"""
        try:
            response = self.session.get(
                f'{self.base_url}/api/v1/bankbridge/confirmation/{transaction_id}',
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to check bank confirmation for {transaction_id}: {e}")
            return {}

    def update_posting_status(self, transaction_id: str, posted: bool, bank_visible: bool) -> bool:
        """Update Posted and BankVisible status"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'posted': posted,
                'bank_visible': bank_visible
            }
            result = self._make_lick_request('PUT', '/api/v1/ledger/update-status', payload)
            return result.get('success', False)
        except Exception as e:
            logger.error(f"Failed to update posting status for {transaction_id}: {e}")
            return False


class M1OffLedgerRepairSystem:
    """Main system for M1 off-ledger detection and repair"""

    def __init__(self, exclusions: M1ExclusionRules, api_client: KoreNetM1APIClient,
                 dry_run: bool = False, time_window_hours: Optional[int] = None):
        self.exclusions = exclusions
        self.api = api_client
        self.dry_run = dry_run
        self.time_window_hours = time_window_hours
        self.results: List[M1RepairResult] = []
        self.stats = {
            'total_scanned': 0,
            'total_excluded': 0,
            'total_m1_offledger': 0,
            'anchors_generated': 0,
            'guards_unblocked': 0,
            'swift_transmitted': 0,
            'bank_visible': 0,
            'total_repaired': 0,
            'total_failed': 0,
            'manual_review_required': 0
        }

    def run(self) -> Dict[str, Any]:
        """Execute the complete M1 off-ledger repair workflow"""
        logger.info("=" * 100)
        logger.info("KoreNet M1 Off-Ledger Detection and Repair System")
        logger.info("=" * 100)
        logger.info(f"Mode: {'DRY RUN' if self.dry_run else 'LIVE EXECUTION'}")
        time_window_str = "ALL HISTORICAL" if not self.time_window_hours else f"{self.time_window_hours} hours"
        logger.info(f"Time Window: {time_window_str}")

        logger.info("Exclusions: HSBC HK (code: HSBCHKHH, country: HK)")
        logger.info("=" * 100)

        logger.info("\n[STEP 1/6] Detecting Off-Ledger M1 Cases...")
        m1_transactions = self.detect_m1_offledger()

        logger.info("\n[STEP 2/6] Anchor Correction - Generating ledger anchor hashes...")
        self.anchor_correction(m1_transactions)

        logger.info("\n[STEP 3/6] Unblocking Account Guard...")
        self.unblock_guards(m1_transactions)

        logger.info("\n[STEP 4/6] SWIFT Visibility Repair - Regenerating messages...")
        self.swift_visibility_repair(m1_transactions)

        logger.info("\n[STEP 5/6] Bank Confirmation - Checking ACK status...")
        self.bank_confirmation(m1_transactions)

        logger.info("\n[STEP 6/6] Generating Output Report...")
        summary = self.generate_report()

        return summary

    def detect_m1_offledger(self) -> List[M1TransactionRecord]:
        """Step 1: Detect Off-Ledger M1 Cases"""
        raw_transactions = self.api.get_m1_transactions(self.time_window_hours)
        self.stats['total_scanned'] = len(raw_transactions)

        logger.info(f"Fetched {len(raw_transactions)} M1 transactions from KoreLedger")

        m1_offledger = []
        for raw in raw_transactions:
            try:
                tx = M1TransactionRecord(
                    transaction_id=raw.get('id', raw.get('transaction_id', '')),
                    payment_id=raw.get('payment_id', ''),
                    classification=raw.get('classification', ''),
                    uetr=raw.get('uetr'),
                    trn=raw.get('trn'),
                    amount=float(raw.get('amount', 0)),
                    currency=raw.get('currency', 'USD'),
                    status=raw.get('status', ''),
                    settled=raw.get('settled', False),
                    posted=raw.get('posted', False),
                    bank_visible=raw.get('bank_visible', False),
                    guard_block=raw.get('guard_block', False),
                    ledger_anchor_hash=raw.get('ledger_anchor_hash'),
                    receiving_bank_code=raw.get('receiving_bank_code'),
                    receiving_bank_country=raw.get('receiving_bank_country'),
                    receiving_bank_name=raw.get('receiving_bank_name'),
                    receiving_account_number=raw.get('receiving_account_number'),
                    receiving_account_name=raw.get('receiving_account_name'),
                    sending_bank_code=raw.get('sending_bank_code'),
                    vault_id=raw.get('vault_id'),
                    created_at=datetime.fromisoformat(raw.get('created_at', datetime.now(timezone.utc).isoformat())),
                    settled_at=datetime.fromisoformat(raw['settled_at']) if raw.get('settled_at') else None,
                    posted_at=datetime.fromisoformat(raw['posted_at']) if raw.get('posted_at') else None,
                    metadata=raw.get('metadata', {})
                )

                if tx.is_excluded(self.exclusions):
                    self.stats['total_excluded'] += 1
                    logger.debug(f"Excluded transaction {tx.transaction_id} (matches exclusion rules)")
                    continue

                if tx.is_m1_offledger():
                    m1_offledger.append(tx)
                    self.stats['total_m1_offledger'] += 1
                    logger.info(
                        f"Found M1 off-ledger: {tx.transaction_id} | "
                        f"Amount: {tx.amount} {tx.currency} | "
                        f"Bank: {tx.receiving_bank_name or 'N/A'} ({tx.receiving_bank_code or 'N/A'})"
                    )

            except Exception as e:
                logger.error(f"Failed to parse transaction: {e}")
                continue

        logger.info("\nDetection complete:")
        logger.info(f"  - Total scanned: {self.stats['total_scanned']}")
        logger.info(f"  - Excluded (HSBC HK): {self.stats['total_excluded']}")
        logger.info(f"  - M1 off-ledger cases: {self.stats['total_m1_offledger']}")

        return m1_offledger

    def anchor_correction(self, transactions: List[M1TransactionRecord]):
        """Step 2: Anchor Correction"""
        for tx in transactions:
            try:
                logger.info(f"Generating anchor hash for {tx.transaction_id}...")

                if self.dry_run:
                    logger.info("  [DRY RUN] Would generate anchor hash for {tx.transaction_id}")
                    tx.metadata['anchor_hash_generated'] = 'DRY_RUN_HASH'
                    continue

                anchor_hash = self.api.generate_ledger_anchor_hash(tx.transaction_id)

                if anchor_hash:
                    logger.info("  Generated anchor hash: {anchor_hash[:16]}...")

                    if self.api.persist_anchor_hash(tx.transaction_id, anchor_hash):
                        tx.ledger_anchor_hash = anchor_hash
                        tx.metadata['anchor_hash_generated'] = anchor_hash
                        self.stats['anchors_generated'] += 1
                        logger.info("  ✅ Anchor hash persisted successfully")
                    else:
                        logger.error("  ❌ Failed to persist anchor hash")
                        tx.metadata['anchor_error'] = 'Failed to persist'
                else:
                    logger.error("  ❌ Failed to generate anchor hash")
                    tx.metadata['anchor_error'] = 'Failed to generate'

            except Exception as e:
                logger.error(f"Anchor correction failed for {tx.transaction_id}: {e}")
                tx.metadata['anchor_error'] = str(e)

    def unblock_guards(self, transactions: List[M1TransactionRecord]):
        """Step 3: Unblock Account Guard"""
        for tx in transactions:
            try:
                if not tx.metadata.get('anchor_hash_generated'):
                    logger.warning(f"Skipping guard unblock for {tx.transaction_id} (no anchor hash)")
                    continue

                logger.info(f"Unblocking AccountGuard for {tx.transaction_id}...")

                if self.dry_run:
                    logger.info("  [DRY RUN] Would unblock guard for {tx.transaction_id}")
                    tx.metadata['guard_unblocked'] = True
                    continue

                if self.api.unblock_account_guard(tx.transaction_id):
                    tx.guard_block = False
                    tx.metadata['guard_unblocked'] = True
                    self.stats['guards_unblocked'] += 1
                    logger.info("  ✅ AccountGuard unblocked successfully")
                else:
                    logger.error("  ❌ Failed to unblock AccountGuard")
                    tx.metadata['guard_unblock_error'] = 'Failed to unblock'

            except Exception as e:
                logger.error(f"Guard unblock failed for {tx.transaction_id}: {e}")
                tx.metadata['guard_unblock_error'] = str(e)

    def swift_visibility_repair(self, transactions: List[M1TransactionRecord]):
        """Step 4: SWIFT Visibility Repair"""
        for tx in transactions:
            try:
                if not tx.metadata.get('guard_unblocked'):
                    logger.warning(f"Skipping SWIFT repair for {tx.transaction_id} (guard not unblocked)")
                    continue

                logger.info(f"Regenerating SWIFT messages for {tx.transaction_id}...")

                if self.dry_run:
                    logger.info("  [DRY RUN] Would regenerate SWIFT messages for {tx.transaction_id}")
                    tx.metadata['swift_messages'] = ['MT103', 'MT910', 'PACS.002', 'CAMT.053']
                    tx.metadata['swift_transmitted'] = True
                    continue

                messages = self.api.regenerate_swift_messages(tx.transaction_id)

                if messages:
                    generated = [msg for msg, success in messages.items() if success]
                    logger.info("  Generated messages: {', '.join(generated)}")
                    tx.metadata['swift_messages'] = generated

                    if self.api.transmit_swift_messages(tx.transaction_id):
                        tx.metadata['swift_transmitted'] = True
                        self.stats['swift_transmitted'] += 1
                        logger.info("  ✅ SWIFT messages transmitted successfully")
                    else:
                        logger.error("  ❌ Failed to transmit SWIFT messages")
                        tx.metadata['swift_transmission_error'] = 'Failed to transmit'
                else:
                    logger.error("  ❌ Failed to regenerate SWIFT messages")
                    tx.metadata['swift_generation_error'] = 'Failed to generate'

            except Exception as e:
                logger.error(f"SWIFT visibility repair failed for {tx.transaction_id}: {e}")
                tx.metadata['swift_error'] = str(e)

    def bank_confirmation(self, transactions: List[M1TransactionRecord]):
        """Step 5: Bank Confirmation"""
        for tx in transactions:
            try:
                if not tx.metadata.get('swift_transmitted'):
                    logger.warning(f"Skipping bank confirmation for {tx.transaction_id} (SWIFT not transmitted)")
                    continue

                logger.info(f"Checking bank confirmation for {tx.transaction_id}...")

                if self.dry_run:
                    logger.info("  [DRY RUN] Would check bank confirmation for {tx.transaction_id}")
                    tx.metadata['bank_ack'] = True
                    tx.metadata['bank_visible'] = True
                    continue

                confirmation = self.api.check_bank_confirmation(tx.transaction_id)

                ack_received = confirmation.get('ack_received', False)
                bank_visible = confirmation.get('bank_visible', False)

                if ack_received or bank_visible:
                    if self.api.update_posting_status(tx.transaction_id, True, bank_visible):
                        tx.posted = True
                        tx.bank_visible = bank_visible
                        tx.metadata['bank_ack'] = ack_received
                        tx.metadata['bank_visible'] = bank_visible
                        self.stats['bank_visible'] += 1
                        self.stats['total_repaired'] += 1
                        logger.info(f"  ✅ Bank confirmation received (ACK: {ack_received}, Visible: {bank_visible})")
                    else:
                        logger.error("  ❌ Failed to update posting status")
                        tx.metadata['status_update_error'] = 'Failed to update'
                else:
                    logger.warning("  ⏳ Bank confirmation pending")
                    tx.metadata['bank_confirmation_pending'] = True
                    self.stats['manual_review_required'] += 1

            except Exception as e:
                logger.error(f"Bank confirmation check failed for {tx.transaction_id}: {e}")
                tx.metadata['confirmation_error'] = str(e)

    def generate_report(self) -> Dict[str, Any]:
        """Step 6: Generate Output Report"""
        timestamp = datetime.now(timezone.utc).isoformat()

        detailed_results = []
        for tx in [t for t in self.results if hasattr(t, 'transaction_id')]:
            detailed_results.append(asdict(tx))

        transactions_processed = []
        for tx in [t for t in self.results if isinstance(t, M1TransactionRecord)]:
            result = M1RepairResult(
                transaction_id=tx.transaction_id,
                payment_id=tx.payment_id,
                classification=tx.classification,
                status=RepairStatus.COMPLETED if tx.metadata.get('bank_visible') else RepairStatus.IN_PROGRESS,
                anchor_hash_generated=tx.metadata.get('anchor_hash_generated'),
                guard_unblocked=tx.metadata.get('guard_unblocked', False),
                swift_messages_regenerated=tx.metadata.get('swift_messages', []),
                swift_messages_transmitted=tx.metadata.get('swift_transmitted', False),
                bank_visible=tx.bank_visible,
                bank_ack_received=tx.metadata.get('bank_ack', False),
                posted=tx.posted,
                errors=[
                    tx.metadata.get('anchor_error'),
                    tx.metadata.get('guard_unblock_error'),
                    tx.metadata.get('swift_error'),
                    tx.metadata.get('confirmation_error')
                ],
                timestamp=datetime.now(timezone.utc)
            )
            transactions_processed.append(asdict(result))

        summary = {
            'execution_timestamp': timestamp,
            'mode': 'dry_run' if self.dry_run else 'live',
            'time_window': 'all_historical' if not self.time_window_hours else f'{self.time_window_hours}_hours',
            'exclusion_rules': {
                'bank_codes': list(self.exclusions.bank_codes),
                'bank_countries': list(self.exclusions.bank_countries),
                'bank_name_patterns': list(self.exclusions.bank_name_patterns),
                'transaction_ids_count': len(self.exclusions.transaction_ids)
            },
            'statistics': self.stats,
            'transactions': transactions_processed
        }

        output_file = f"m1_offledger_repair_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(summary, f, indent=2, default=str)

        logger.info(f"\n{'=' * 100}")
        logger.info("M1 OFF-LEDGER REPAIR SUMMARY")
        logger.info(f"{'=' * 100}")
        logger.info(f"Total Scanned: {self.stats['total_scanned']}")
        logger.info(f"Total Excluded (HSBC HK): {self.stats['total_excluded']}")
        logger.info(f"M1 Off-Ledger Cases Found: {self.stats['total_m1_offledger']}")
        logger.info(f"Anchor Hashes Generated: {self.stats['anchors_generated']}")
        logger.info(f"Guard Blocks Lifted: {self.stats['guards_unblocked']}")
        logger.info(f"SWIFT Messages Transmitted: {self.stats['swift_transmitted']}")
        logger.info(f"Bank Visibility Confirmed: {self.stats['bank_visible']}")
        logger.info(f"Total Repaired: {self.stats['total_repaired']}")
        logger.info(f"Manual Review Required: {self.stats['manual_review_required']}")
        logger.info(f"\nReport saved to: {output_file}")
        logger.info(f"{'=' * 100}\n")

        return summary


def fetch_azure_lick_hmac_key() -> Optional[bytes]:
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        vault_name = os.getenv('AZURE_KEYVAULT_NAME', 'koreconfigsa')
        secret_name = os.getenv('LICK_SECRET_NAME', 'KORE-LICK-HMAC-KEY')

        logger.info(f"Fetching LICK HMAC key from Azure Key Vault {vault_name}...")
        kv_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value

        try:
            hmac_key_bytes = base64.b64decode(secret_value)
            logger.info(f"✅ Retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, base64 decoded)")
            return hmac_key_bytes
        except Exception:
            hmac_key_bytes = secret_value.encode('utf-8')
            logger.info(f"✅ Retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, UTF-8 encoded)")
            return hmac_key_bytes

    except Exception as e:
        logger.warning(f"Failed to fetch LICK HMAC key from Azure Key Vault: {e}")
        logger.warning("Continuing without LICK authentication...")
        return None


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='KoreNet M1 Off-Ledger Detection and Repair System'
    )
    parser.add_argument(
        '--time-window',
        type=int,
        help='Time window in hours (default: all historical transactions)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run in dry-run mode (no changes)'
    )
    parser.add_argument(
        '--exclude-txids',
        nargs='+',
        help='Additional transaction IDs to exclude'
    )
    parser.add_argument(
        '--api-url',
        default=os.getenv('KORENET_API_URL', 'https://api.korenet.cloud'),
        help='KoreNet API base URL'
    )

    args = parser.parse_args()

    api_token = os.getenv('KORENET_API_TOKEN') or os.getenv('JWT_BEARER')
    if not api_token:
        logger.error("KORENET_API_TOKEN or JWT_BEARER environment variable required")
        sys.exit(1)

    lick_hmac_key = fetch_azure_lick_hmac_key()

    exclusions = M1ExclusionRules()
    if args.exclude_txids:
        exclusions.transaction_ids.update(args.exclude_txids)

    api_client = KoreNetM1APIClient(args.api_url, api_token, lick_hmac_key)

    repair_system = M1OffLedgerRepairSystem(
        exclusions=exclusions,
        api_client=api_client,
        dry_run=args.dry_run,
        time_window_hours=args.time_window
    )

    try:
        repair_system.run()
        logger.info("M1 off-ledger repair operation completed successfully")
        sys.exit(0)
    except Exception as e:
        logger.error(f"M1 off-ledger repair operation failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
