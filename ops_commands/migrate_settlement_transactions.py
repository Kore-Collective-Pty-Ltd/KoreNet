#!/usr/bin/env python3
"""
Settlement Transactions Migration Script
-----------------------------------------
This script populates the SettlementTransactions table from all available
historical data sources in the KoreNet database:

1. TreasuryTransfers - Treasury transfer operations
2. VaultForcedCredits - Forced credit operations
3. CardTransactions - Card-based transactions
4. StagedTransactions - Staged/committed transactions

The script connects directly to the PostgreSQL database and performs
the migration with proper deduplication and error handling.

Usage:
    python migrate_settlement_transactions.py                    # Full migration
    python migrate_settlement_transactions.py --dry-run          # Preview only
    python migrate_settlement_transactions.py --source treasury  # Single source
    python migrate_settlement_transactions.py --limit 1000       # Limit records
"""

import os
import sys
import json
import uuid
import argparse
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
import psycopg2
from psycopg2.extras import RealDictCursor, execute_batch

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Bank profile mapping based on SWIFT codes and bank names
BANK_PROFILE_MAPPING = {
    # JPMorgan Chase
    'CHASUS': 'JPMORGAN_CHASE',
    'JPMORGAN': 'JPMORGAN_CHASE',
    'JP MORGAN': 'JPMORGAN_CHASE',
    'CHASE': 'JPMORGAN_CHASE',
    # BNY Mellon
    'IRVTUS': 'BNY_MELLON',
    'BNY': 'BNY_MELLON',
    'MELLON': 'BNY_MELLON',
    'BANK OF NEW YORK': 'BNY_MELLON',
    # ABSA Group
    'ABSAZAJJ': 'ABSA_GROUP',
    'ABSA': 'ABSA_GROUP',
    # Citibank
    'CITIUS': 'CITIBANK_GLOBAL',
    'CITIBANK': 'CITIBANK_GLOBAL',
    'CITI': 'CITIBANK_GLOBAL',
    # Stanbic Group
    'SBICKE': 'STANBIC_GROUP',
    'STANBIC': 'STANBIC_GROUP',
    # Standard Bank
    'SBZAZAJJ': 'STANBIC_GROUP',
    'STANDARD BANK': 'STANBIC_GROUP',
    # Investec
    'IVESZAJJ': 'ABSA_GROUP',  # Map to ABSA for South African banks
    'INVESTEC': 'ABSA_GROUP',
    # First National Bank
    'FIRNZAJJ': 'ABSA_GROUP',
    'FNB': 'ABSA_GROUP',
    'FIRST NATIONAL': 'ABSA_GROUP',
    # Nedbank
    'NEDSZAJJ': 'ABSA_GROUP',
    'NEDBANK': 'ABSA_GROUP',
    # Capitec
    'CABLZAJJ': 'ABSA_GROUP',
    'CAPITEC': 'ABSA_GROUP',
    # Emirates NBD
    'EBILAEAD': 'CITIBANK_GLOBAL',
    'EMIRATES': 'CITIBANK_GLOBAL',
    # Bank of China
    'BKCHCNBJ': 'CITIBANK_GLOBAL',
    'BOC': 'CITIBANK_GLOBAL',
    'BANK OF CHINA': 'CITIBANK_GLOBAL',
    # Wells Fargo
    'WFBIUS': 'JPMORGAN_CHASE',
    'WELLS FARGO': 'JPMORGAN_CHASE',
}


@dataclass
class MigrationStats:
    """Statistics for migration run"""
    source: str
    total_found: int = 0
    migrated: int = 0
    skipped_duplicates: int = 0
    skipped_zero_amount: int = 0
    errors: int = 0
    error_details: List[str] = field(default_factory=list)


@dataclass
class SettlementRecord:
    """Normalized settlement transaction record"""
    payment_id: str
    status: str
    gl_posted: bool
    amount: float
    currency: str
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    bank_name: Optional[str] = None
    bank_swift: Optional[str] = None
    vault_id: Optional[str] = None
    settlement_reference: Optional[str] = None
    uetr: Optional[str] = None
    account_number: Optional[str] = None
    branch_code: Optional[str] = None
    gl_account: Optional[str] = None
    description: Optional[str] = None
    metadata: Optional[str] = None
    created_at: Optional[datetime] = None
    settled_at: Optional[datetime] = None
    posted_at: Optional[datetime] = None
    reconciled_at: Optional[datetime] = None
    source_table: str = ""
    source_id: str = ""


def get_db_connection():
    """Get database connection from environment or defaults"""
    # Try to get connection string from environment
    conn_string = os.environ.get('POSTGRES_CONNECTION_STRING')
    
    if conn_string:
        return psycopg2.connect(conn_string)
    
    # Fall back to individual parameters
    host = os.environ.get('POSTGRES_HOST', 'korenetprog.postgres.database.azure.com')
    port = os.environ.get('POSTGRES_PORT', '5432')
    database = os.environ.get('POSTGRES_DATABASE', 'korenet_fabric')
    user = os.environ.get('POSTGRES_USER', 'bryanadmin')
    password = os.environ.get('POSTGRES_PASSWORD', 'S!exy1!@#12345')
    
    return psycopg2.connect(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        sslmode='require'
    )


def infer_bank_profile(bank_name: Optional[str], bank_swift: Optional[str]) -> str:
    """Infer bank profile from bank name or SWIFT code"""
    if bank_swift:
        # Check first 6 characters of SWIFT code
        swift_prefix = bank_swift[:6].upper() if len(bank_swift) >= 6 else bank_swift.upper()
        for key, profile in BANK_PROFILE_MAPPING.items():
            if key in swift_prefix:
                return profile
    
    if bank_name:
        bank_upper = bank_name.upper()
        for key, profile in BANK_PROFILE_MAPPING.items():
            if key in bank_upper:
                return profile
    
    # Default to JPMORGAN_CHASE for unknown banks
    return 'JPMORGAN_CHASE'


def migrate_treasury_transfers(conn, dry_run: bool = False, limit: Optional[int] = None) -> MigrationStats:
    """Migrate TreasuryTransfers to SettlementTransactions"""
    stats = MigrationStats(source='TreasuryTransfers')
    
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # Check if table exists
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'TreasuryTransfers'
            )
        """)
        if not cur.fetchone()['exists']:
            logger.warning("TreasuryTransfers table does not exist")
            return stats
        
        # Fetch treasury transfers
        query = """
            SELECT 
                "TransferId" as transfer_id,
                "FromVaultId" as from_vault_id,
                "ToRecipientCode" as to_recipient_code,
                "Amount" as amount,
                "Currency" as currency,
                "TransferType" as transfer_type,
                "Status" as status,
                "Provider" as provider,
                "Method" as method,
                "ProviderReference" as provider_reference,
                "ErrorMessage" as error_message,
                "CreatedAt" as created_at,
                "CompletedAt" as completed_at,
                "InitiatedBy" as initiated_by,
                "Metadata" as metadata
            FROM "TreasuryTransfers"
            ORDER BY "CreatedAt" ASC
        """
        if limit:
            query += f" LIMIT {limit}"
        
        cur.execute(query)
        transfers = cur.fetchall()
        stats.total_found = len(transfers)
        logger.info(f"Found {stats.total_found} treasury transfers")
        
        records_to_insert = []
        for transfer in transfers:
            # Skip zero amount
            if not transfer['amount'] or float(transfer['amount']) <= 0:
                stats.skipped_zero_amount += 1
                continue
            
            # Check for duplicates
            cur.execute("""
                SELECT 1 FROM settlement_transactions 
                WHERE payment_id = %s
            """, (f"TT-{transfer['transfer_id']}",))
            
            if cur.fetchone():
                stats.skipped_duplicates += 1
                continue
            
            # Map status
            status_map = {
                'completed': 'SETTLED',
                'processing': 'SUBMITTED',
                'pending': 'INITIATED',
                'failed': 'FAILED',
                'cancelled': 'FAILED'
            }
            mapped_status = status_map.get(transfer['status'].lower(), 'INITIATED') if transfer['status'] else 'INITIATED'
            
            record = SettlementRecord(
                payment_id=f"TT-{transfer['transfer_id']}",
                status=mapped_status,
                gl_posted=mapped_status == 'SETTLED',
                amount=float(transfer['amount']),
                currency=transfer['currency'] or 'USD',
                vault_id=transfer['from_vault_id'],
                settlement_reference=transfer['provider_reference'],
                description=f"Treasury Transfer: {transfer['transfer_type']} via {transfer['provider'] or 'internal'}",
                metadata=json.dumps({
                    'source': 'TreasuryTransfers',
                    'transfer_type': transfer['transfer_type'],
                    'provider': transfer['provider'],
                    'method': transfer['method'],
                    'to_recipient': transfer['to_recipient_code'],
                    'initiated_by': transfer['initiated_by'],
                    'original_metadata': transfer['metadata']
                }),
                created_at=transfer['created_at'],
                settled_at=transfer['completed_at'],
                posted_at=transfer['completed_at'] if mapped_status == 'SETTLED' else None,
                source_table='TreasuryTransfers',
                source_id=transfer['transfer_id']
            )
            records_to_insert.append(record)
        
        if not dry_run and records_to_insert:
            insert_settlement_records(conn, records_to_insert, stats)
        else:
            stats.migrated = len(records_to_insert)
    
    return stats


def migrate_vault_forced_credits(conn, dry_run: bool = False, limit: Optional[int] = None) -> MigrationStats:
    """Migrate VaultForcedCredits to SettlementTransactions"""
    stats = MigrationStats(source='VaultForcedCredits')
    
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # Check if table exists
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'vault_forced_credits'
            )
        """)
        if not cur.fetchone()['exists']:
            logger.warning("vault_forced_credits table does not exist")
            return stats
        
        # Fetch forced credits
        query = """
            SELECT 
                id,
                vault_id,
                correlation_id,
                uetr,
                amount,
                currency,
                beneficiary_name,
                beneficiary_account_number,
                target_bank_name,
                target_bank_swift,
                target_bank_branch,
                settlement_reference,
                status,
                classification,
                visibility_status,
                is_spendable,
                last_error,
                metadata,
                created_at,
                settled_at,
                posted_at
            FROM vault_forced_credits
            ORDER BY created_at ASC
        """
        if limit:
            query += f" LIMIT {limit}"
        
        cur.execute(query)
        credits = cur.fetchall()
        stats.total_found = len(credits)
        logger.info(f"Found {stats.total_found} vault forced credits")
        
        records_to_insert = []
        for credit in credits:
            # Skip zero amount
            if not credit['amount'] or float(credit['amount']) <= 0:
                stats.skipped_zero_amount += 1
                continue
            
            # Check for duplicates
            cur.execute("""
                SELECT 1 FROM settlement_transactions 
                WHERE payment_id = %s
            """, (f"VFC-{credit['id']}",))
            
            if cur.fetchone():
                stats.skipped_duplicates += 1
                continue
            
            # Map status
            status_map = {
                'completed': 'SETTLED',
                'settled': 'SETTLED',
                'posted': 'SETTLED',
                'pending': 'INITIATED',
                'processing': 'SUBMITTED',
                'failed': 'FAILED',
                'blocked': 'BLOCKED_COMPLIANCE'
            }
            mapped_status = status_map.get(credit['status'].lower(), 'INITIATED') if credit['status'] else 'INITIATED'
            
            record = SettlementRecord(
                payment_id=f"VFC-{credit['id']}",
                status=mapped_status,
                gl_posted=credit['is_spendable'] or mapped_status == 'SETTLED',
                amount=float(credit['amount']),
                currency=credit['currency'] or 'USD',
                customer_name=credit['beneficiary_name'],
                bank_name=credit['target_bank_name'],
                bank_swift=credit['target_bank_swift'],
                vault_id=credit['vault_id'],
                settlement_reference=credit['settlement_reference'],
                uetr=credit['uetr'],
                account_number=credit['beneficiary_account_number'],
                branch_code=credit['target_bank_branch'],
                description=f"Forced Credit: {credit['classification'] or 'standard'}",
                metadata=json.dumps({
                    'source': 'VaultForcedCredits',
                    'correlation_id': credit['correlation_id'],
                    'classification': credit['classification'],
                    'visibility_status': credit['visibility_status'],
                    'original_metadata': credit['metadata']
                }),
                created_at=credit['created_at'],
                settled_at=credit['settled_at'],
                posted_at=credit['posted_at'],
                source_table='vault_forced_credits',
                source_id=str(credit['id'])
            )
            records_to_insert.append(record)
        
        if not dry_run and records_to_insert:
            insert_settlement_records(conn, records_to_insert, stats)
        else:
            stats.migrated = len(records_to_insert)
    
    return stats


def migrate_card_transactions(conn, dry_run: bool = False, limit: Optional[int] = None) -> MigrationStats:
    """Migrate CardTransactions to SettlementTransactions"""
    stats = MigrationStats(source='CardTransactions')
    
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # Check if table exists
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'card_transactions'
            )
        """)
        if not cur.fetchone()['exists']:
            logger.warning("card_transactions table does not exist")
            return stats
        
        # Fetch card transactions
        query = """
            SELECT 
                id,
                card_id,
                vault_id,
                transaction_type,
                amount,
                currency,
                settlement_type,
                settlement_id,
                settlement_status,
                reference,
                merchant_name,
                merchant_category,
                transaction_status,
                created_at,
                settled_at,
                audit_trail
            FROM card_transactions
            ORDER BY created_at ASC
        """
        if limit:
            query += f" LIMIT {limit}"
        
        cur.execute(query)
        transactions = cur.fetchall()
        stats.total_found = len(transactions)
        logger.info(f"Found {stats.total_found} card transactions")
        
        records_to_insert = []
        for tx in transactions:
            # Skip zero amount
            if not tx['amount'] or float(tx['amount']) <= 0:
                stats.skipped_zero_amount += 1
                continue
            
            # Check for duplicates
            cur.execute("""
                SELECT 1 FROM settlement_transactions 
                WHERE payment_id = %s
            """, (f"CT-{tx['id']}",))
            
            if cur.fetchone():
                stats.skipped_duplicates += 1
                continue
            
            # Map status
            status_map = {
                'settled': 'SETTLED',
                'approved': 'SETTLED',
                'pending': 'INITIATED',
                'declined': 'FAILED',
                'reversed': 'FAILED'
            }
            tx_status = tx['transaction_status'].lower() if tx['transaction_status'] else 'pending'
            mapped_status = status_map.get(tx_status, 'INITIATED')
            
            record = SettlementRecord(
                payment_id=f"CT-{tx['id']}",
                status=mapped_status,
                gl_posted=mapped_status == 'SETTLED',
                amount=float(tx['amount']),
                currency=tx['currency'] or 'USD',
                customer_name=tx['merchant_name'],
                vault_id=tx['vault_id'],
                settlement_reference=tx['settlement_id'],
                description=f"Card {tx['transaction_type']}: {tx['merchant_name'] or 'Unknown'} ({tx['merchant_category'] or 'N/A'})",
                metadata=json.dumps({
                    'source': 'CardTransactions',
                    'card_id': tx['card_id'],
                    'transaction_type': tx['transaction_type'],
                    'settlement_type': tx['settlement_type'],
                    'merchant_category': tx['merchant_category'],
                    'reference': tx['reference'],
                    'audit_trail': tx['audit_trail']
                }),
                created_at=tx['created_at'],
                settled_at=tx['settled_at'],
                posted_at=tx['settled_at'] if mapped_status == 'SETTLED' else None,
                source_table='card_transactions',
                source_id=tx['id']
            )
            records_to_insert.append(record)
        
        if not dry_run and records_to_insert:
            insert_settlement_records(conn, records_to_insert, stats)
        else:
            stats.migrated = len(records_to_insert)
    
    return stats


def migrate_staged_transactions(conn, dry_run: bool = False, limit: Optional[int] = None) -> MigrationStats:
    """Migrate StagedTransactions (committed only) to SettlementTransactions"""
    stats = MigrationStats(source='StagedTransactions')
    
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # Check if table exists
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'StagedTransactions'
            )
        """)
        if not cur.fetchone()['exists']:
            logger.warning("StagedTransactions table does not exist")
            return stats
        
        # Fetch committed staged transactions only
        query = """
            SELECT 
                "Id" as id,
                "VaultId" as vault_id,
                "Type" as type,
                "Amount" as amount,
                "Currency" as currency,
                "State" as state,
                "PreparedAt" as prepared_at,
                "PreparedBy" as prepared_by,
                "MetadataJson" as metadata_json
            FROM "StagedTransactions"
            WHERE "State" = 1  -- Committed state
            ORDER BY "PreparedAt" ASC
        """
        if limit:
            query += f" LIMIT {limit}"
        
        cur.execute(query)
        transactions = cur.fetchall()
        stats.total_found = len(transactions)
        logger.info(f"Found {stats.total_found} committed staged transactions")
        
        records_to_insert = []
        for tx in transactions:
            # Skip zero amount
            if not tx['amount'] or float(tx['amount']) <= 0:
                stats.skipped_zero_amount += 1
                continue
            
            # Check for duplicates
            cur.execute("""
                SELECT 1 FROM settlement_transactions 
                WHERE payment_id = %s
            """, (f"ST-{tx['id']}",))
            
            if cur.fetchone():
                stats.skipped_duplicates += 1
                continue
            
            record = SettlementRecord(
                payment_id=f"ST-{tx['id']}",
                status='SETTLED',  # Committed = Settled
                gl_posted=True,
                amount=float(tx['amount']),
                currency=tx['currency'] or 'USD',
                vault_id=tx['vault_id'],
                description=f"Staged Transaction: {tx['type']}",
                metadata=json.dumps({
                    'source': 'StagedTransactions',
                    'type': tx['type'],
                    'prepared_by': tx['prepared_by'],
                    'original_metadata': tx['metadata_json']
                }),
                created_at=tx['prepared_at'].replace(tzinfo=None) if tx['prepared_at'] else datetime.now(timezone.utc),
                settled_at=tx['prepared_at'].replace(tzinfo=None) if tx['prepared_at'] else datetime.now(timezone.utc),
                posted_at=tx['prepared_at'].replace(tzinfo=None) if tx['prepared_at'] else datetime.now(timezone.utc),
                source_table='StagedTransactions',
                source_id=str(tx['id'])
            )
            records_to_insert.append(record)
        
        if not dry_run and records_to_insert:
            insert_settlement_records(conn, records_to_insert, stats)
        else:
            stats.migrated = len(records_to_insert)
    
    return stats


def insert_settlement_records(conn, records: List[SettlementRecord], stats: MigrationStats):
    """Insert settlement records into the database"""
    with conn.cursor() as cur:
        insert_query = """
            INSERT INTO settlement_transactions (
                id, payment_id, status, gl_posted, amount, currency,
                customer_id, customer_name, bank_name, bank_swift,
                vault_id, settlement_reference, uetr, account_number,
                branch_code, gl_account, description, metadata,
                created_at, settled_at, posted_at, reconciled_at,
                retry_count
            ) VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                0
            )
            ON CONFLICT (payment_id) DO NOTHING
        """
        
        batch_data = []
        for record in records:
            try:
                batch_data.append((
                    str(uuid.uuid4()),
                    record.payment_id,
                    record.status,
                    record.gl_posted,
                    record.amount,
                    record.currency,
                    record.customer_id,
                    record.customer_name,
                    record.bank_name,
                    record.bank_swift,
                    record.vault_id,
                    record.settlement_reference,
                    record.uetr,
                    record.account_number,
                    record.branch_code,
                    record.gl_account,
                    record.description,
                    record.metadata,
                    record.created_at or datetime.now(timezone.utc),
                    record.settled_at,
                    record.posted_at,
                    record.reconciled_at
                ))
            except Exception as e:
                stats.errors += 1
                stats.error_details.append(f"Record {record.payment_id}: {str(e)}")
        
        try:
            execute_batch(cur, insert_query, batch_data, page_size=100)
            conn.commit()
            stats.migrated = len(batch_data) - stats.errors
            logger.info(f"Inserted {stats.migrated} records from {stats.source}")
        except Exception as e:
            conn.rollback()
            stats.errors = len(batch_data)
            stats.error_details.append(f"Batch insert failed: {str(e)}")
            logger.error(f"Failed to insert batch: {e}")


def run_migration(
    dry_run: bool = False,
    sources: Optional[List[str]] = None,
    limit: Optional[int] = None
) -> Dict[str, MigrationStats]:
    """Run the full migration"""
    
    all_sources = ['treasury', 'forced_credits', 'card', 'staged']
    if sources:
        sources = [s.lower() for s in sources]
    else:
        sources = all_sources
    
    results = {}
    
    try:
        conn = get_db_connection()
        logger.info(f"Connected to database (dry_run={dry_run})")
        
        # Verify settlement_transactions table exists
        with conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'settlement_transactions'
                )
            """)
            if not cur.fetchone()[0]:
                logger.error("settlement_transactions table does not exist!")
                return results
        
        # Run migrations for each source
        if 'treasury' in sources:
            logger.info("Migrating TreasuryTransfers...")
            results['treasury'] = migrate_treasury_transfers(conn, dry_run, limit)
        
        if 'forced_credits' in sources:
            logger.info("Migrating VaultForcedCredits...")
            results['forced_credits'] = migrate_vault_forced_credits(conn, dry_run, limit)
        
        if 'card' in sources:
            logger.info("Migrating CardTransactions...")
            results['card'] = migrate_card_transactions(conn, dry_run, limit)
        
        if 'staged' in sources:
            logger.info("Migrating StagedTransactions...")
            results['staged'] = migrate_staged_transactions(conn, dry_run, limit)
        
        conn.close()
        
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        raise
    
    return results


def print_summary(results: Dict[str, MigrationStats], dry_run: bool):
    """Print migration summary"""
    print("\n" + "=" * 60)
    print(f"MIGRATION SUMMARY {'(DRY RUN)' if dry_run else ''}")
    print("=" * 60)
    
    total_found = 0
    total_migrated = 0
    total_skipped_dup = 0
    total_skipped_zero = 0
    total_errors = 0
    
    for source, stats in results.items():
        print(f"\n{stats.source}:")
        print(f"  Found:              {stats.total_found}")
        print(f"  Migrated:           {stats.migrated}")
        print(f"  Skipped (duplicate): {stats.skipped_duplicates}")
        print(f"  Skipped (zero amt):  {stats.skipped_zero_amount}")
        print(f"  Errors:             {stats.errors}")
        
        if stats.error_details:
            print(f"  Error details:")
            for err in stats.error_details[:5]:
                print(f"    - {err}")
            if len(stats.error_details) > 5:
                print(f"    ... and {len(stats.error_details) - 5} more")
        
        total_found += stats.total_found
        total_migrated += stats.migrated
        total_skipped_dup += stats.skipped_duplicates
        total_skipped_zero += stats.skipped_zero_amount
        total_errors += stats.errors
    
    print("\n" + "-" * 60)
    print("TOTALS:")
    print(f"  Total Found:        {total_found}")
    print(f"  Total Migrated:     {total_migrated}")
    print(f"  Total Skipped:      {total_skipped_dup + total_skipped_zero}")
    print(f"  Total Errors:       {total_errors}")
    print("=" * 60)
    
    return {
        'total_found': total_found,
        'total_migrated': total_migrated,
        'total_skipped': total_skipped_dup + total_skipped_zero,
        'total_errors': total_errors,
        'dry_run': dry_run
    }


def main():
    parser = argparse.ArgumentParser(
        description='Migrate historical transactions to SettlementTransactions table'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Preview migration without making changes'
    )
    parser.add_argument(
        '--source',
        choices=['treasury', 'forced_credits', 'card', 'staged', 'all'],
        default='all',
        help='Data source to migrate (default: all)'
    )
    parser.add_argument(
        '--limit',
        type=int,
        help='Limit number of records per source'
    )
    parser.add_argument(
        '--output',
        type=str,
        help='Output file for migration summary (JSON)'
    )
    
    args = parser.parse_args()
    
    sources = None if args.source == 'all' else [args.source]
    
    print(f"\nStarting Settlement Transactions Migration")
    print(f"Mode: {'DRY RUN' if args.dry_run else 'PRODUCTION'}")
    print(f"Sources: {args.source}")
    if args.limit:
        print(f"Limit: {args.limit} records per source")
    print()
    
    try:
        results = run_migration(
            dry_run=args.dry_run,
            sources=sources,
            limit=args.limit
        )
        
        summary = print_summary(results, args.dry_run)
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump({
                    'summary': summary,
                    'details': {k: asdict(v) for k, v in results.items()},
                    'timestamp': datetime.now(timezone.utc).isoformat()
                }, f, indent=2, default=str)
            print(f"\nSummary saved to: {args.output}")
        
        return 0 if summary['total_errors'] == 0 else 1
        
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
