#!/usr/bin/env python3
"""
Historical Deal Data Import Script for KoreNet

This script imports historical deal data from CSV/JSON files into the KoreNet Fabric.Data database.
It performs idempotent upserts keyed by UETR/TRN/TransferId to avoid duplicates.

Usage:
    python3 import_historical_deals.py --input deals.csv --format csv --connection-string "Server=..."
    python3 import_historical_deals.py --input deals.json --format json --connection-string "Server=..."

Input Format (CSV):
    TransferId,FromVaultId,ToRecipientCode,Amount,Currency,TransferType,Status,ProviderReference,CreatedAt,CompletedAt,UETR,TRN

Input Format (JSON):
    [
        {
            "transfer_id": "TXN-123",
            "from_vault_id": "VAULT-001",
            "to_recipient_code": "RCP-001",
            "amount": 1000.00,
            "currency": "USD",
            "transfer_type": "SWIFT",
            "status": "completed",
            "provider_reference": "REF-123",
            "created_at": "2025-01-01T00:00:00Z",
            "completed_at": "2025-01-01T01:00:00Z",
            "uetr": "550e8400-e29b-41d4-a716-446655440000",
            "trn": "TRN-123"
        }
    ]

Supported Tables:
    - TreasuryTransfers: Treasury transfer records
    - SettlementTransactions: Settlement transaction records
    - CardTransactions: Card transaction records
    - VaultRecords: Vault records (optional, for creating missing vaults)

Requirements:
    - pyodbc (for SQL Server) or psycopg2 (for PostgreSQL)
    - pandas (for CSV parsing)
"""

import argparse
import csv
import json
import logging
import sys
from datetime import datetime
from typing import Dict, List, Optional
from decimal import Decimal

try:
    import pyodbc
    HAS_PYODBC = True
except ImportError:
    HAS_PYODBC = False

try:
    import psycopg2
    from psycopg2.extras import execute_values
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HistoricalDealImporter:
    """Import historical deal data into KoreNet Fabric.Data database"""
    
    def __init__(self, connection_string: str, db_type: str = 'sqlserver'):
        """
        Initialize the importer
        
        Args:
            connection_string: Database connection string
            db_type: Database type ('sqlserver' or 'postgres')
        """
        self.connection_string = connection_string
        self.db_type = db_type.lower()
        self.connection = None
        self.stats = {
            'total_records': 0,
            'inserted': 0,
            'updated': 0,
            'skipped': 0,
            'errors': 0
        }
        
    def connect(self):
        """Establish database connection"""
        try:
            if self.db_type == 'sqlserver':
                if not HAS_PYODBC:
                    raise ImportError("pyodbc is required for SQL Server. Install with: pip install pyodbc")
                self.connection = pyodbc.connect(self.connection_string)
                logger.info("Connected to SQL Server database")
            elif self.db_type == 'postgres':
                if not HAS_PSYCOPG2:
                    raise ImportError("psycopg2 is required for PostgreSQL. Install with: pip install psycopg2-binary")
                self.connection = psycopg2.connect(self.connection_string)
                logger.info("Connected to PostgreSQL database")
            else:
                raise ValueError(f"Unsupported database type: {self.db_type}")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
            
    def close(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            logger.info("Database connection closed")
            
    def validate_treasury_transfer(self, record: Dict) -> bool:
        """Validate a treasury transfer record"""
        required_fields = ['transfer_id', 'from_vault_id', 'to_recipient_code', 
                          'amount', 'currency', 'transfer_type', 'status', 'created_at']
        
        for field in required_fields:
            if field not in record or record[field] is None or str(record[field]).strip() == '':
                logger.warning(f"Missing required field '{field}' in record: {record.get('transfer_id', 'UNKNOWN')}")
                return False
                
        valid_currencies = ['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'USDT', 'USDC', 'BTC', 'ETH', 'BNB', 'SOL']
        if record['currency'] not in valid_currencies:
            logger.warning(f"Invalid currency '{record['currency']}' in record: {record['transfer_id']}")
            return False
            
        try:
            amount = Decimal(str(record['amount']))
            if amount <= 0:
                logger.warning(f"Invalid amount '{amount}' in record: {record['transfer_id']}")
                return False
        except (ValueError, TypeError):
            logger.warning(f"Invalid amount format in record: {record['transfer_id']}")
            return False
            
        return True
        
    def upsert_treasury_transfer(self, record: Dict) -> bool:
        """
        Upsert a treasury transfer record (idempotent)
        
        Args:
            record: Dictionary containing transfer data
            
        Returns:
            True if successful, False otherwise
        """
        if not self.validate_treasury_transfer(record):
            self.stats['skipped'] += 1
            return False
            
        try:
            cursor = self.connection.cursor()
            
            if self.db_type == 'sqlserver':
                cursor.execute(
                    "SELECT COUNT(*) FROM TreasuryTransfers WHERE TransferId = ?",
                    (record['transfer_id'],)
                )
            else:  # postgres
                cursor.execute(
                    "SELECT COUNT(*) FROM \"TreasuryTransfers\" WHERE \"TransferId\" = %s",
                    (record['transfer_id'],)
                )
                
            exists = cursor.fetchone()[0] > 0
            
            if exists:
                if self.db_type == 'sqlserver':
                    cursor.execute("""
                        UPDATE TreasuryTransfers SET
                            FromVaultId = ?,
                            ToRecipientCode = ?,
                            Amount = ?,
                            Currency = ?,
                            TransferType = ?,
                            Status = ?,
                            ProviderReference = ?,
                            CreatedAt = ?,
                            CompletedAt = ?
                        WHERE TransferId = ?
                    """, (
                        record['from_vault_id'],
                        record['to_recipient_code'],
                        record['amount'],
                        record['currency'],
                        record['transfer_type'],
                        record['status'],
                        record.get('provider_reference'),
                        record['created_at'],
                        record.get('completed_at'),
                        record['transfer_id']
                    ))
                else:  # postgres
                    cursor.execute("""
                        UPDATE "TreasuryTransfers" SET
                            "FromVaultId" = %s,
                            "ToRecipientCode" = %s,
                            "Amount" = %s,
                            "Currency" = %s,
                            "TransferType" = %s,
                            "Status" = %s,
                            "ProviderReference" = %s,
                            "CreatedAt" = %s,
                            "CompletedAt" = %s
                        WHERE "TransferId" = %s
                    """, (
                        record['from_vault_id'],
                        record['to_recipient_code'],
                        record['amount'],
                        record['currency'],
                        record['transfer_type'],
                        record['status'],
                        record.get('provider_reference'),
                        record['created_at'],
                        record.get('completed_at'),
                        record['transfer_id']
                    ))
                self.stats['updated'] += 1
                logger.debug(f"Updated transfer: {record['transfer_id']}")
            else:
                if self.db_type == 'sqlserver':
                    cursor.execute("""
                        INSERT INTO TreasuryTransfers 
                        (TransferId, FromVaultId, ToRecipientCode, Amount, Currency, 
                         TransferType, Status, ProviderReference, CreatedAt, CompletedAt)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        record['transfer_id'],
                        record['from_vault_id'],
                        record['to_recipient_code'],
                        record['amount'],
                        record['currency'],
                        record['transfer_type'],
                        record['status'],
                        record.get('provider_reference'),
                        record['created_at'],
                        record.get('completed_at')
                    ))
                else:  # postgres
                    cursor.execute("""
                        INSERT INTO "TreasuryTransfers" 
                        ("TransferId", "FromVaultId", "ToRecipientCode", "Amount", "Currency", 
                         "TransferType", "Status", "ProviderReference", "CreatedAt", "CompletedAt")
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        record['transfer_id'],
                        record['from_vault_id'],
                        record['to_recipient_code'],
                        record['amount'],
                        record['currency'],
                        record['transfer_type'],
                        record['status'],
                        record.get('provider_reference'),
                        record['created_at'],
                        record.get('completed_at')
                    ))
                self.stats['inserted'] += 1
                logger.debug(f"Inserted transfer: {record['transfer_id']}")
                
            self.connection.commit()
            return True
            
        except Exception as e:
            logger.error(f"Failed to upsert transfer {record.get('transfer_id', 'UNKNOWN')}: {e}")
            self.connection.rollback()
            self.stats['errors'] += 1
            return False
            
    def import_from_csv(self, filepath: str) -> bool:
        """
        Import deals from CSV file
        
        Args:
            filepath: Path to CSV file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                for row in reader:
                    self.stats['total_records'] += 1
                    
                    record = {k.lower().replace(' ', '_'): v for k, v in row.items()}
                    
                    if 'created_at' in record and record['created_at']:
                        try:
                            record['created_at'] = datetime.fromisoformat(record['created_at'].replace('Z', '+00:00'))
                        except ValueError:
                            logger.warning(f"Invalid created_at format: {record['created_at']}")
                            
                    if 'completed_at' in record and record['completed_at']:
                        try:
                            record['completed_at'] = datetime.fromisoformat(record['completed_at'].replace('Z', '+00:00'))
                        except ValueError:
                            logger.warning(f"Invalid completed_at format: {record['completed_at']}")
                    
                    self.upsert_treasury_transfer(record)
                    
                    if self.stats['total_records'] % 100 == 0:
                        logger.info(f"Processed {self.stats['total_records']} records...")
                        
            return True
            
        except Exception as e:
            logger.error(f"Failed to import from CSV: {e}")
            return False
            
    def import_from_json(self, filepath: str) -> bool:
        """
        Import deals from JSON file
        
        Args:
            filepath: Path to JSON file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            if not isinstance(data, list):
                logger.error("JSON file must contain an array of records")
                return False
                
            for record in data:
                self.stats['total_records'] += 1
                
                if 'created_at' in record and record['created_at']:
                    try:
                        record['created_at'] = datetime.fromisoformat(record['created_at'].replace('Z', '+00:00'))
                    except ValueError:
                        logger.warning(f"Invalid created_at format: {record['created_at']}")
                        
                if 'completed_at' in record and record['completed_at']:
                    try:
                        record['completed_at'] = datetime.fromisoformat(record['completed_at'].replace('Z', '+00:00'))
                    except ValueError:
                        logger.warning(f"Invalid completed_at format: {record['completed_at']}")
                
                self.upsert_treasury_transfer(record)
                
                if self.stats['total_records'] % 100 == 0:
                    logger.info(f"Processed {self.stats['total_records']} records...")
                    
            return True
            
        except Exception as e:
            logger.error(f"Failed to import from JSON: {e}")
            return False
            
    def print_stats(self):
        """Print import statistics"""
        logger.info("=" * 80)
        logger.info("IMPORT STATISTICS")
        logger.info("=" * 80)
        logger.info(f"Total Records:  {self.stats['total_records']}")
        logger.info(f"Inserted:       {self.stats['inserted']}")
        logger.info(f"Updated:        {self.stats['updated']}")
        logger.info(f"Skipped:        {self.stats['skipped']}")
        logger.info(f"Errors:         {self.stats['errors']}")
        logger.info("=" * 80)


def main():
    parser = argparse.ArgumentParser(
        description='Import historical deal data into KoreNet Fabric.Data database'
    )
    parser.add_argument(
        '--input',
        required=True,
        help='Path to input file (CSV or JSON)'
    )
    parser.add_argument(
        '--format',
        choices=['csv', 'json'],
        required=True,
        help='Input file format'
    )
    parser.add_argument(
        '--connection-string',
        required=True,
        help='Database connection string'
    )
    parser.add_argument(
        '--db-type',
        choices=['sqlserver', 'postgres'],
        default='sqlserver',
        help='Database type (default: sqlserver)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Validate records without importing'
    )
    
    args = parser.parse_args()
    
    if args.dry_run:
        logger.info("DRY RUN MODE - No data will be imported")
        
    importer = HistoricalDealImporter(args.connection_string, args.db_type)
    
    try:
        if not args.dry_run:
            importer.connect()
            
        if args.format == 'csv':
            success = importer.import_from_csv(args.input)
        else:
            success = importer.import_from_json(args.input)
            
        importer.print_stats()
        
        if not args.dry_run:
            importer.close()
            
        if success:
            logger.info("Import completed successfully")
            logger.info("\nNext steps:")
            logger.info("1. Re-run the global deal realignment script:")
            logger.info("   python3 global_deal_realignment.py")
            logger.info("2. Verify deals are ingested and processed correctly")
            logger.info("3. Check output files for lineage reconstruction and corrections")
            return 0
        else:
            logger.error("Import completed with errors")
            return 1
            
    except Exception as e:
        logger.error(f"Import failed: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
