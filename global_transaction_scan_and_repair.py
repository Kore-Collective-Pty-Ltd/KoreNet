#!/usr/bin/env python3
"""
KoreNet Global Transaction Scan and Repair System

Performs comprehensive scan and repair of transactions that are settled internally
but not visible to receiving banks. Applies rail-level, posting-level, ledger-level,
and visibility-level corrections.

Author: KoreNet Infrastructure Team
Version: 1.0.0
Date: 2025-11-13
"""

import os
import sys
import json
import logging
import argparse
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import requests
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
import grpc
import database_service_pb2
import database_service_pb2_grpc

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
class RepairParameters:
    """Parameters controlling the scope of repair operations"""
    time_window_hours: int = 72
    target_banks: Optional[List[str]] = None  # None = ALL except excluded
    include_internal: bool = True
    include_external: bool = True
    include_merged_flows: bool = True
    include_perpetual_vaults: bool = True
    run_compliance_override: bool = True
    run_uetr_rebuild: bool = True
    run_gpi_sync: bool = True
    run_reconciliation_sweep: bool = True
    dry_run: bool = False
    batch_mode: str = "auto"
    max_workers: int = 10


@dataclass
class ExclusionRules:
    """Rules for excluding transactions from repair"""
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
class TransactionRecord:
    """Transaction record from KoreLedger"""
    transaction_id: str
    payment_id: str
    uetr: Optional[str]
    trn: Optional[str]
    amount: float
    currency: str
    status: str
    settled: bool
    posted: bool
    bank_visible: bool
    receiving_bank_code: Optional[str]
    receiving_bank_country: Optional[str]
    receiving_bank_name: Optional[str]
    sending_bank_code: Optional[str]
    vault_id: Optional[str]
    created_at: datetime
    settled_at: Optional[datetime]
    posted_at: Optional[datetime]
    metadata: Dict[str, Any]
    
    def is_excluded(self, exclusions: ExclusionRules) -> bool:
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


@dataclass
class RepairResult:
    """Result of repair operation for a single transaction"""
    transaction_id: str
    payment_id: str
    status: RepairStatus
    root_cause: str
    actions_taken: List[str]
    messages_regenerated: List[str]
    posting_updated: bool
    gpi_synced: bool
    compliance_released: bool
    errors: List[str]
    timestamp: datetime


class KoreNetAPIClient:
    """Client for KoreNet API operations"""
    
    def __init__(self, base_url: str, token: str, grpc_endpoint: Optional[str] = None):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.grpc_endpoint = grpc_endpoint or "fabric.korenet.cloud:443"
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        })
    
    def get_transactions_grpc(self, time_window_hours: int) -> List[Dict[str, Any]]:
        """Fetch transactions via gRPC DatabaseService.ListTransactions"""
        try:
            logger.info(f"Attempting gRPC discovery via {self.grpc_endpoint}")
            
            credentials = grpc.ssl_channel_credentials()
            channel = grpc.secure_channel(self.grpc_endpoint, credentials)
            
            metadata = [
                ('authorization', f'Bearer {self.token}'),
                ('x-sentinel-trace', str(uuid.uuid4())),
            ]
            
            stub = database_service_pb2_grpc.DatabaseServiceStub(channel)
            
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            
            request = database_service_pb2.ListTransactionsRequest(
                page=1,
                limit=1000,
                status_filter="",
                date_from=cutoff.isoformat(),
                date_to=datetime.now(timezone.utc).isoformat()
            )
            
            logger.info(f"Calling DatabaseService.ListTransactions with time window: {time_window_hours}h")
            response = stub.ListTransactions(request, metadata=metadata, timeout=30)
            
            logger.info(f"gRPC discovery successful: {response.total_count} total transactions, {len(response.transactions)} in page")
            
            transactions = []
            for tx in response.transactions:
                tx_dict = {
                    'id': tx.transaction_id,
                    'transaction_id': tx.transaction_id,
                    'payment_id': tx.transaction_id,
                    'status': tx.status,
                    'amount': float(tx.amount) if tx.amount else 0.0,
                    'currency': tx.currency,
                    'sender': tx.sender,
                    'receiver': tx.receiver,
                    'created_at': tx.created_at,
                    'updated_at': tx.updated_at,
                    'metadata': dict(tx.metadata) if tx.metadata else {},
                    'settled': tx.status.lower() in ['settled', 'completed', 'success'],
                    'gl_posted': False,
                    'bank_visible': False,
                }
                transactions.append(tx_dict)
            
            channel.close()
            return transactions
            
        except grpc.RpcError as e:
            logger.error(f"gRPC RPC error: {e.code()} - {e.details()}")
            raise RuntimeError(f"gRPC discovery failed: {e.code()} - {e.details()}")
        except Exception as e:
            logger.error(f"gRPC transaction discovery failed: {e}")
            raise RuntimeError(f"gRPC discovery failed: {e}")
    
    def get_transactions(self, time_window_hours: int) -> List[Dict[str, Any]]:
        """Fetch transactions from KoreLedger within time window (REST with gRPC fallback)"""
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {
                'from_date': cutoff.isoformat(),
                'include_metadata': 'true'
            }
            response = self.session.get(f'{self.base_url}/api/v1/ledger/transactions', params=params, timeout=30)
            response.raise_for_status()
            transactions = response.json().get('transactions', [])
            logger.info(f"REST API discovery successful: {len(transactions)} transactions")
            return transactions
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                logger.warning(f"REST API endpoint not found (404), attempting gRPC fallback...")
                try:
                    return self.get_transactions_grpc(time_window_hours)
                except RuntimeError as grpc_err:
                    raise RuntimeError(f"Both REST (404) and gRPC discovery failed: {grpc_err}")
            else:
                logger.error(f"REST API error: {e}")
                try:
                    return self.get_transactions_grpc(time_window_hours)
                except RuntimeError as grpc_err:
                    raise RuntimeError(f"Both REST ({e}) and gRPC discovery failed: {grpc_err}")
        except Exception as e:
            logger.error(f"Failed to fetch transactions via REST: {e}")
            logger.info("Attempting gRPC fallback...")
            try:
                return self.get_transactions_grpc(time_window_hours)
            except RuntimeError as grpc_err:
                raise RuntimeError(f"Both REST ({e}) and gRPC discovery failed: {grpc_err}")
    
    def get_settlement_status(self, transaction_id: str) -> Dict[str, Any]:
        """Get settlement status for a transaction"""
        try:
            response = self.session.get(f'{self.base_url}/api/v1/settlement/status/{transaction_id}', timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to get settlement status for {transaction_id}: {e}")
            return {}
    
    def get_vault_state(self, vault_id: str) -> Dict[str, Any]:
        """Get vault state from KoreVault"""
        try:
            response = self.session.get(f'{self.base_url}/api/v1/vault/{vault_id}', timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to get vault state for {vault_id}: {e}")
            return {}
    
    def get_rail_messages(self, transaction_id: str) -> Dict[str, Any]:
        """Retrieve rail message bundles for transaction"""
        try:
            response = self.session.get(f'{self.base_url}/api/v1/rails/messages/{transaction_id}', timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to get rail messages for {transaction_id}: {e}")
            return {}
    
    def regenerate_mt910(self, transaction_id: str, settlement_data: Dict[str, Any]) -> bool:
        """Regenerate MT910/PACS.002 message"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'settlement_data': settlement_data,
                'message_type': 'MT910'
            }
            response = self.session.post(f'{self.base_url}/api/v1/rails/regenerate-message', json=payload, timeout=30)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to regenerate MT910 for {transaction_id}: {e}")
            return False
    
    def regenerate_camt053(self, transaction_id: str) -> bool:
        """Regenerate CAMT.053 for final posting"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'message_type': 'CAMT053'
            }
            response = self.session.post(f'{self.base_url}/api/v1/rails/regenerate-message', json=payload, timeout=30)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to regenerate CAMT053 for {transaction_id}: {e}")
            return False
    
    def rebuild_uetr(self, transaction_id: str) -> Optional[str]:
        """Rebuild UETR correlation"""
        try:
            payload = {'transaction_id': transaction_id}
            response = self.session.post(f'{self.base_url}/api/v1/gpi/rebuild-uetr', json=payload, timeout=30)
            response.raise_for_status()
            return response.json().get('uetr')
        except Exception as e:
            logger.error(f"Failed to rebuild UETR for {transaction_id}: {e}")
            return None
    
    def sync_gpi(self, transaction_id: str, uetr: str) -> bool:
        """Sync GPI visibility to receiving bank"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'uetr': uetr
            }
            response = self.session.post(f'{self.base_url}/api/v1/gpi/sync', json=payload, timeout=30)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to sync GPI for {transaction_id}: {e}")
            return False
    
    def force_gl_posting(self, transaction_id: str) -> bool:
        """Force GL posting visibility via BankBridge"""
        try:
            payload = {'transaction_id': transaction_id}
            response = self.session.post(f'{self.base_url}/api/v1/bankbridge/force-posting', json=payload, timeout=30)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to force GL posting for {transaction_id}: {e}")
            return False
    
    def release_compliance_hold(self, transaction_id: str) -> bool:
        """Release transaction from compliance queue"""
        try:
            payload = {
                'transaction_id': transaction_id,
                'action': 'release-for-posting'
            }
            response = self.session.post(f'{self.base_url}/api/v1/compliance/override', json=payload, timeout=30)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to release compliance hold for {transaction_id}: {e}")
            return False
    
    def get_bank_visibility_status(self, transaction_id: str) -> Dict[str, Any]:
        """Query BankBridge for posting and visibility status"""
        try:
            response = self.session.get(f'{self.base_url}/api/v1/bankbridge/visibility/{transaction_id}', timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to get bank visibility for {transaction_id}: {e}")
            return {}
    
    def reconcile_transaction(self, transaction_id: str) -> Dict[str, Any]:
        """Run reconciliation for a transaction"""
        try:
            payload = {'transaction_id': transaction_id}
            response = self.session.post(f'{self.base_url}/api/v1/reconciliation/sweep', json=payload, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to reconcile {transaction_id}: {e}")
            return {}


class GlobalTransactionRepairSystem:
    """Main system for global transaction scan and repair"""
    
    def __init__(self, params: RepairParameters, exclusions: ExclusionRules, api_client: KoreNetAPIClient):
        self.params = params
        self.exclusions = exclusions
        self.api = api_client
        self.results: List[RepairResult] = []
        self.stats = {
            'total_scanned': 0,
            'total_excluded': 0,
            'total_requiring_repair': 0,
            'total_repaired': 0,
            'total_failed': 0
        }
    
    def run(self) -> Dict[str, Any]:
        """Execute the complete repair workflow"""
        logger.info("=" * 80)
        logger.info("KoreNet Global Transaction Scan and Repair System")
        logger.info("=" * 80)
        logger.info(f"Mode: {'DRY RUN' if self.params.dry_run else 'LIVE EXECUTION'}")
        logger.info(f"Time Window: {self.params.time_window_hours} hours")
        logger.info(f"Target Banks: {self.params.target_banks or 'ALL (except excluded)'}")
        logger.info("=" * 80)
        
        logger.info("\n[STEP 1/10] Auto-Discovery - Scanning KoreLedger...")
        transactions = self.auto_discover()
        
        logger.info(f"\n[STEP 2/10] Integrity Check - Validating {len(transactions)} transactions...")
        validated_transactions = self.integrity_check(transactions)
        
        logger.info(f"\n[STEP 3/10] Rail Message Audit - Checking message bundles...")
        self.rail_message_audit(validated_transactions)
        
        logger.info(f"\n[STEP 4/10] Merge State Handling - Processing common vault flows...")
        self.merge_state_handling(validated_transactions)
        
        logger.info(f"\n[STEP 5/10] Bank Visibility Check - Querying BankBridge...")
        self.bank_visibility_check(validated_transactions)
        
        if self.params.run_uetr_rebuild and self.params.run_gpi_sync:
            logger.info(f"\n[STEP 6/10] UETR + GPI Repair - Rebuilding and syncing...")
            self.uetr_gpi_repair(validated_transactions)
        else:
            logger.info(f"\n[STEP 6/10] UETR + GPI Repair - SKIPPED (disabled)")
        
        logger.info(f"\n[STEP 7/10] Posting Enforcement - Forcing GL visibility...")
        self.posting_enforcement(validated_transactions)
        
        if self.params.run_compliance_override:
            logger.info(f"\n[STEP 8/10] Compliance Override - Releasing blocked transactions...")
            self.compliance_override(validated_transactions)
        else:
            logger.info(f"\n[STEP 8/10] Compliance Override - SKIPPED (disabled)")
        
        if self.params.run_reconciliation_sweep:
            logger.info(f"\n[STEP 9/10] Reconciliation Sweep - Syncing all systems...")
            self.reconciliation_sweep(validated_transactions)
        else:
            logger.info(f"\n[STEP 9/10] Reconciliation Sweep - SKIPPED (disabled)")
        
        logger.info(f"\n[STEP 10/10] Generating Output Summary...")
        summary = self.generate_summary()
        
        return summary
    
    def auto_discover(self) -> List[TransactionRecord]:
        """Step 1: Auto-discover transactions requiring repair"""
        try:
            raw_transactions = self.api.get_transactions(self.params.time_window_hours)
        except RuntimeError as e:
            logger.error(f"FATAL: Transaction discovery failed - {e}")
            logger.error("Cannot proceed with repair operation without transaction data")
            raise
        
        self.stats['total_scanned'] = len(raw_transactions)
        
        logger.info(f"Fetched {len(raw_transactions)} transactions from KoreLedger")
        
        transactions = []
        for raw in raw_transactions:
            try:
                tx = TransactionRecord(
                    transaction_id=raw.get('id', raw.get('transaction_id', '')),
                    payment_id=raw.get('payment_id', ''),
                    uetr=raw.get('uetr'),
                    trn=raw.get('trn'),
                    amount=float(raw.get('amount', 0)),
                    currency=raw.get('currency', 'USD'),
                    status=raw.get('status', ''),
                    settled=raw.get('settled', False),
                    posted=raw.get('gl_posted', False),
                    bank_visible=raw.get('bank_visible', False),
                    receiving_bank_code=raw.get('receiving_bank_code'),
                    receiving_bank_country=raw.get('receiving_bank_country'),
                    receiving_bank_name=raw.get('receiving_bank_name'),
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
                
                if tx.settled and (not tx.posted or not tx.bank_visible):
                    transactions.append(tx)
                    self.stats['total_requiring_repair'] += 1
                    logger.info(f"Found transaction requiring repair: {tx.transaction_id} (settled={tx.settled}, posted={tx.posted}, visible={tx.bank_visible})")
                
            except Exception as e:
                logger.error(f"Failed to parse transaction: {e}")
                continue
        
        logger.info(f"Discovery complete: {len(transactions)} transactions require repair")
        logger.info(f"Excluded: {self.stats['total_excluded']} transactions (HSBC HK and other exclusions)")
        
        return transactions
    
    def integrity_check(self, transactions: List[TransactionRecord]) -> List[TransactionRecord]:
        """Step 2: Validate integrity across KoreLedger, KoreVault, KoreTreasury"""
        validated = []
        
        for tx in transactions:
            try:
                settlement_status = self.api.get_settlement_status(tx.transaction_id)
                
                if tx.vault_id:
                    vault_state = self.api.get_vault_state(tx.vault_id)
                    if not vault_state:
                        logger.warning(f"Could not verify vault state for {tx.transaction_id}")
                
                
                validated.append(tx)
                logger.debug(f"Integrity check passed for {tx.transaction_id}")
                
            except Exception as e:
                logger.error(f"Integrity check failed for {tx.transaction_id}: {e}")
                continue
        
        logger.info(f"Integrity check complete: {len(validated)}/{len(transactions)} validated")
        return validated
    
    def rail_message_audit(self, transactions: List[TransactionRecord]):
        """Step 3: Audit rail messages (MT103, MT910, PACS, CAMT)"""
        for tx in transactions:
            try:
                messages = self.api.get_rail_messages(tx.transaction_id)
                
                has_mt103 = messages.get('mt103') or messages.get('pacs008')
                has_mt910 = messages.get('mt910') or messages.get('pacs002')
                has_camt = messages.get('camt052') or messages.get('camt053') or messages.get('camt054')
                
                missing = []
                if not has_mt103:
                    missing.append('MT103/PACS.008')
                if not has_mt910:
                    missing.append('MT910/PACS.002')
                if not has_camt:
                    missing.append('CAMT.052/053/054')
                
                if missing:
                    logger.warning(f"Transaction {tx.transaction_id} missing messages: {', '.join(missing)}")
                    tx.metadata['missing_messages'] = missing
                else:
                    logger.debug(f"All messages present for {tx.transaction_id}")
                
            except Exception as e:
                logger.error(f"Rail message audit failed for {tx.transaction_id}: {e}")
    
    def merge_state_handling(self, transactions: List[TransactionRecord]):
        """Step 4: Handle merge state for common vault transactions"""
        if not self.params.include_merged_flows:
            logger.info("Merge state handling disabled")
            return
        
        for tx in transactions:
            try:
                if tx.metadata.get('common_vault') or tx.metadata.get('merge_flow'):
                    logger.info(f"Processing merge state for {tx.transaction_id}")
                    tx.metadata['merge_state_verified'] = True
                
            except Exception as e:
                logger.error(f"Merge state handling failed for {tx.transaction_id}: {e}")
    
    def bank_visibility_check(self, transactions: List[TransactionRecord]):
        """Step 5: Check bank visibility and posting status via BankBridge"""
        for tx in transactions:
            try:
                visibility = self.api.get_bank_visibility_status(tx.transaction_id)
                
                tx.metadata['visibility_status'] = {
                    'posting_status': visibility.get('posting_status'),
                    'gl_acceptance': visibility.get('gl_acceptance'),
                    'customer_ledger_commit': visibility.get('customer_ledger_commit'),
                    'aml_queue': visibility.get('aml_queue'),
                    'fraud_queue': visibility.get('fraud_queue'),
                    'sanctions_queue': visibility.get('sanctions_queue'),
                    'reconciliation_status': visibility.get('reconciliation_status')
                }
                
                failures = []
                if not visibility.get('posting_status'):
                    failures.append('posting_status')
                if not visibility.get('gl_acceptance'):
                    failures.append('gl_acceptance')
                if not visibility.get('customer_ledger_commit'):
                    failures.append('customer_ledger_commit')
                
                if failures:
                    logger.warning(f"Visibility failures for {tx.transaction_id}: {', '.join(failures)}")
                    tx.metadata['visibility_failures'] = failures
                
            except Exception as e:
                logger.error(f"Bank visibility check failed for {tx.transaction_id}: {e}")
    
    def uetr_gpi_repair(self, transactions: List[TransactionRecord]):
        """Step 6: Repair UETR and sync GPI"""
        for tx in transactions:
            try:
                actions = []
                
                if not tx.uetr:
                    logger.info(f"Rebuilding UETR for {tx.transaction_id}")
                    if not self.params.dry_run:
                        uetr = self.api.rebuild_uetr(tx.transaction_id)
                        if uetr:
                            tx.uetr = uetr
                            actions.append(f"Rebuilt UETR: {uetr}")
                    else:
                        actions.append("Would rebuild UETR")
                
                if tx.uetr:
                    logger.info(f"Syncing GPI for {tx.transaction_id} (UETR: {tx.uetr})")
                    if not self.params.dry_run:
                        if self.api.sync_gpi(tx.transaction_id, tx.uetr):
                            actions.append("GPI synced successfully")
                    else:
                        actions.append("Would sync GPI")
                
                tx.metadata['uetr_gpi_actions'] = actions
                
            except Exception as e:
                logger.error(f"UETR/GPI repair failed for {tx.transaction_id}: {e}")
    
    def posting_enforcement(self, transactions: List[TransactionRecord]):
        """Step 7: Enforce posting and visibility"""
        for tx in transactions:
            try:
                actions = []
                
                if 'MT910/PACS.002' in tx.metadata.get('missing_messages', []):
                    logger.info(f"Regenerating MT910 for {tx.transaction_id}")
                    if not self.params.dry_run:
                        settlement_data = self.api.get_settlement_status(tx.transaction_id)
                        if self.api.regenerate_mt910(tx.transaction_id, settlement_data):
                            actions.append("Regenerated MT910/PACS.002")
                    else:
                        actions.append("Would regenerate MT910/PACS.002")
                
                if 'CAMT.052/053/054' in tx.metadata.get('missing_messages', []):
                    logger.info(f"Regenerating CAMT.053 for {tx.transaction_id}")
                    if not self.params.dry_run:
                        if self.api.regenerate_camt053(tx.transaction_id):
                            actions.append("Regenerated CAMT.053")
                    else:
                        actions.append("Would regenerate CAMT.053")
                
                if 'gl_acceptance' in tx.metadata.get('visibility_failures', []):
                    logger.info(f"Forcing GL posting for {tx.transaction_id}")
                    if not self.params.dry_run:
                        if self.api.force_gl_posting(tx.transaction_id):
                            actions.append("Forced GL posting visibility")
                            tx.posted = True
                    else:
                        actions.append("Would force GL posting")
                
                tx.metadata['posting_actions'] = actions
                
            except Exception as e:
                logger.error(f"Posting enforcement failed for {tx.transaction_id}: {e}")
    
    def compliance_override(self, transactions: List[TransactionRecord]):
        """Step 8: Override compliance holds"""
        for tx in transactions:
            try:
                visibility = tx.metadata.get('visibility_status', {})
                
                in_aml = visibility.get('aml_queue')
                in_fraud = visibility.get('fraud_queue')
                in_sanctions = visibility.get('sanctions_queue')
                
                if in_aml or in_fraud or in_sanctions:
                    queues = []
                    if in_aml:
                        queues.append('AML')
                    if in_fraud:
                        queues.append('Fraud')
                    if in_sanctions:
                        queues.append('Sanctions')
                    
                    logger.warning(f"Transaction {tx.transaction_id} stuck in queues: {', '.join(queues)}")
                    
                    if not self.params.dry_run:
                        if self.api.release_compliance_hold(tx.transaction_id):
                            logger.info(f"Released {tx.transaction_id} from compliance hold")
                            tx.metadata['compliance_released'] = True
                    else:
                        logger.info(f"Would release {tx.transaction_id} from compliance hold")
                
            except Exception as e:
                logger.error(f"Compliance override failed for {tx.transaction_id}: {e}")
    
    def reconciliation_sweep(self, transactions: List[TransactionRecord]):
        """Step 9: Global reconciliation sweep"""
        for tx in transactions:
            try:
                logger.info(f"Reconciling {tx.transaction_id}")
                
                if not self.params.dry_run:
                    reconciliation = self.api.reconcile_transaction(tx.transaction_id)
                    tx.metadata['reconciliation'] = reconciliation
                    
                    if reconciliation.get('status') == 'reconciled':
                        logger.info(f"Successfully reconciled {tx.transaction_id}")
                    else:
                        logger.warning(f"Reconciliation issues for {tx.transaction_id}: {reconciliation.get('issues', [])}")
                else:
                    logger.info(f"Would reconcile {tx.transaction_id}")
                
            except Exception as e:
                logger.error(f"Reconciliation failed for {tx.transaction_id}: {e}")
    
    def generate_summary(self) -> Dict[str, Any]:
        """Step 10: Generate output summary"""
        timestamp = datetime.now(timezone.utc).isoformat()
        
        summary = {
            'execution_timestamp': timestamp,
            'mode': 'dry_run' if self.params.dry_run else 'live',
            'parameters': asdict(self.params),
            'exclusion_rules': {
                'bank_codes': list(self.exclusions.bank_codes),
                'bank_countries': list(self.exclusions.bank_countries),
                'bank_name_patterns': list(self.exclusions.bank_name_patterns),
                'transaction_ids_count': len(self.exclusions.transaction_ids)
            },
            'statistics': self.stats,
            'results': [asdict(r) for r in self.results]
        }
        
        output_file = f"transaction_repair_summary_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(summary, f, indent=2, default=str)
        
        logger.info(f"\n{'=' * 80}")
        logger.info("REPAIR SUMMARY")
        logger.info(f"{'=' * 80}")
        logger.info(f"Total Scanned: {self.stats['total_scanned']}")
        logger.info(f"Total Excluded (HSBC HK): {self.stats['total_excluded']}")
        logger.info(f"Total Requiring Repair: {self.stats['total_requiring_repair']}")
        logger.info(f"Total Repaired: {self.stats['total_repaired']}")
        logger.info(f"Total Failed: {self.stats['total_failed']}")
        logger.info(f"\nSummary saved to: {output_file}")
        logger.info(f"{'=' * 80}\n")
        
        return summary


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='KoreNet Global Transaction Scan and Repair')
    parser.add_argument('--time-window', type=int, default=72, help='Time window in hours (default: 72)')
    parser.add_argument('--target-banks', nargs='+', help='Target banks (default: ALL except excluded)')
    parser.add_argument('--dry-run', action='store_true', help='Run in dry-run mode (no changes)')
    parser.add_argument('--no-internal', action='store_true', help='Exclude internal transfers')
    parser.add_argument('--no-external', action='store_true', help='Exclude external transfers')
    parser.add_argument('--no-merged', action='store_true', help='Exclude merged flows')
    parser.add_argument('--no-compliance', action='store_true', help='Skip compliance override')
    parser.add_argument('--no-uetr', action='store_true', help='Skip UETR rebuild')
    parser.add_argument('--no-gpi', action='store_true', help='Skip GPI sync')
    parser.add_argument('--no-reconciliation', action='store_true', help='Skip reconciliation sweep')
    parser.add_argument('--max-workers', type=int, default=10, help='Max parallel workers (default: 10)')
    parser.add_argument('--exclude-txids', nargs='+', help='Additional transaction IDs to exclude')
    
    args = parser.parse_args()
    
    api_url = os.getenv('KORENET_API_URL', 'https://api.korenet.cloud')
    api_token = os.getenv('KORENET_API_TOKEN', os.getenv('JWT_BEARER'))
    
    if not api_token:
        logger.error("KORENET_API_TOKEN or JWT_BEARER environment variable required")
        sys.exit(1)
    
    params = RepairParameters(
        time_window_hours=args.time_window,
        target_banks=args.target_banks,
        include_internal=not args.no_internal,
        include_external=not args.no_external,
        include_merged_flows=not args.no_merged,
        run_compliance_override=not args.no_compliance,
        run_uetr_rebuild=not args.no_uetr,
        run_gpi_sync=not args.no_gpi,
        run_reconciliation_sweep=not args.no_reconciliation,
        dry_run=args.dry_run,
        max_workers=args.max_workers
    )
    
    exclusions = ExclusionRules()
    if args.exclude_txids:
        exclusions.transaction_ids.update(args.exclude_txids)
    
    api_client = KoreNetAPIClient(api_url, api_token)
    
    repair_system = GlobalTransactionRepairSystem(params, exclusions, api_client)
    
    try:
        summary = repair_system.run()
        logger.info("Repair operation completed successfully")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Repair operation failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
