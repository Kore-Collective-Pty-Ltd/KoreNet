#!/usr/bin/env python3
"""
KoreNet Transaction Realignment - API Trigger Script
=====================================================
Purpose: Trigger realignment processing via KoreNet API endpoints
Author: KoreNet Operations Team
Version: 1.0.0
"""

import os
import sys
import json
import time
import requests
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple


API_BASE_URL = os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')
API_TOKEN = os.getenv('KORENET_PROD_TOKEN')

REQUEST_TIMEOUT = 120  # seconds
POLL_INTERVAL = 5  # seconds
MAX_POLL_ATTEMPTS = 60  # 5 minutes total


class KoreNetRealignmentClient:
    """Client for KoreNet realignment API operations"""
    
    def __init__(self, base_url: str, token: str, dry_run: bool = True):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.dry_run = dry_run
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
            'User-Agent': 'KoreNet-Realignment/1.0'
        })
    
    def trigger_settlement_realignment(self, transaction_ids: List[str]) -> Dict:
        """
        Trigger realignment for settlement transactions
        
        Args:
            transaction_ids: List of transaction IDs to realign
            
        Returns:
            API response dictionary
        """
        endpoint = f"{self.base_url}/settlement/realign"
        
        payload = {
            'transactionIds': transaction_ids,
            'dryRun': self.dry_run,
            'productionMode': not self.dry_run,
            'requestedAt': datetime.now(timezone.utc).isoformat() + 'Z',
            'requestedBy': 'realignment-script'
        }
        
        print(f"{'[DRY RUN] ' if self.dry_run else ''}Triggering settlement realignment for {len(transaction_ids)} transactions...")
        
        try:
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=REQUEST_TIMEOUT
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error triggering settlement realignment: {e}")
            if hasattr(e.response, 'text'):
                print(f"Response: {e.response.text}")
            return {'success': False, 'error': str(e)}
    
    def trigger_staged_realignment(self, transaction_ids: List[str]) -> Dict:
        """
        Trigger realignment for staged transactions
        
        Args:
            transaction_ids: List of staged transaction IDs
            
        Returns:
            API response dictionary
        """
        endpoint = f"{self.base_url}/vault/staged-transactions/realign"
        
        payload = {
            'transactionIds': transaction_ids,
            'action': 'abort_expired',  # or 'commit_ready'
            'dryRun': self.dry_run,
            'productionMode': not self.dry_run
        }
        
        print(f"{'[DRY RUN] ' if self.dry_run else ''}Triggering staged transaction realignment for {len(transaction_ids)} transactions...")
        
        try:
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=REQUEST_TIMEOUT
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error triggering staged realignment: {e}")
            if hasattr(e.response, 'text'):
                print(f"Response: {e.response.text}")
            return {'success': False, 'error': str(e)}
    
    def trigger_card_realignment(self, transaction_ids: List[str]) -> Dict:
        """
        Trigger realignment for card transactions
        
        Args:
            transaction_ids: List of card transaction IDs
            
        Returns:
            API response dictionary
        """
        endpoint = f"{self.base_url}/card/transactions/realign"
        
        payload = {
            'transactionIds': transaction_ids,
            'dryRun': self.dry_run,
            'productionMode': not self.dry_run
        }
        
        print(f"{'[DRY RUN] ' if self.dry_run else ''}Triggering card transaction realignment for {len(transaction_ids)} transactions...")
        
        try:
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=REQUEST_TIMEOUT
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error triggering card realignment: {e}")
            if hasattr(e.response, 'text'):
                print(f"Response: {e.response.text}")
            return {'success': False, 'error': str(e)}
    
    def check_realignment_status(self, job_id: str) -> Dict:
        """
        Check status of realignment job
        
        Args:
            job_id: Realignment job ID
            
        Returns:
            Status dictionary
        """
        endpoint = f"{self.base_url}/settlement/realign/status/{job_id}"
        
        try:
            response = self.session.get(endpoint, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error checking realignment status: {e}")
            return {'success': False, 'error': str(e)}
    
    def broadcast_completion(self, transaction_id: str, uetr: str) -> Dict:
        """
        Broadcast transaction completion to ULL
        
        Args:
            transaction_id: Transaction ID
            uetr: UETR for the transaction
            
        Returns:
            Broadcast response
        """
        endpoint = f"{self.base_url}/settlement/broadcast"
        
        payload = {
            'transactionId': transaction_id,
            'uetr': uetr,
            'broadcastType': 'REALIGNMENT_COMPLETION',
            'targets': [
                'KoreNetwork',
                'KorePulse',
                'KoreGuard',
                'KoreRouter',
                'KoreSettlement',
                'BALKC'
            ],
            'completionStatus': 'REALIGNED',
            'productionMode': not self.dry_run
        }
        
        try:
            response = self.session.post(
                endpoint,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error broadcasting completion: {e}")
            return {'success': False, 'error': str(e)}


def _sql_connection_string() -> Optional[str]:
    """Resolve an Azure SQL connection string, fail-closed.

    Mirrors Scripts/_sql_env.py: first non-empty wins, Postgres env vars are
    never consulted.
    """
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
    ):
        value = (os.environ.get(var) or "").strip()
        if value:
            return value

    server = (os.environ.get("SQL_SERVER") or "").strip()
    database = (os.environ.get("SQL_DATABASE") or "").strip()
    if server and database:
        parts = [f"Server={server}", f"Database={database}"]
        user = (os.environ.get("SQL_USER") or os.environ.get("SQL_USERNAME") or "").strip()
        password = (os.environ.get("SQL_PASSWORD") or "").strip()
        if user:
            parts.append(f"User Id={user}")
        if password:
            parts.append(f"Password={password}")
        parts.append("Encrypt=yes")
        return ";".join(parts)
    return None


def get_pending_transactions_from_db() -> Tuple[List[str], List[str], List[str]]:
    """
    Query Azure SQL for pending realignment transactions

    Returns:
        Tuple of (settlement_ids, staged_ids, card_ids)
    """
    try:
        import pyodbc
    except ImportError:
        print("Warning: pyodbc not installed. Cannot query database directly.")
        print("Install with: pip install pyodbc")
        return [], [], []

    conn_str = _sql_connection_string()
    if not conn_str:
        print("Warning: no SQL connection string resolvable "
              "(KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING / "
              "ConnectionStrings__* / SQL_SERVER+SQL_DATABASE).")
        return [], [], []

    try:
        with pyodbc.connect(conn_str) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                SELECT TOP 100 CAST(id AS NVARCHAR(64))
                FROM settlement_transactions
                WHERE realignment_status = 'pending_realignment'
                ORDER BY realignment_requested_at ASC
            """)
            settlement_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute("""
                SELECT TOP 100 CAST("Id" AS NVARCHAR(64))
                FROM "StagedTransactions"
                WHERE "State" = 0
                AND "PreparedAt" >= DATEADD(day, -180, SYSUTCDATETIME())
            """)
            staged_ids = [row[0] for row in cursor.fetchall()]

            cursor.execute("""
                SELECT TOP 100 CAST(id AS NVARCHAR(64))
                FROM card_transactions
                WHERE settlement_status IN ('PENDING', 'FAILED')
                AND created_at >= DATEADD(day, -180, SYSUTCDATETIME())
            """)
            card_ids = [row[0] for row in cursor.fetchall()]

            cursor.close()

        return settlement_ids, staged_ids, card_ids

    except Exception as e:
        print(f"Error querying database: {e}")
        return [], [], []


def main():
    """Main execution function"""
    
    dry_run = True
    if len(sys.argv) > 1 and sys.argv[1] == 'apply':
        dry_run = False
        print("=" * 60)
        print("PRODUCTION MODE - Changes will be applied")
        print("=" * 60)
    else:
        print("=" * 60)
        print("DRY RUN MODE - No changes will be applied")
        print("Use 'apply' argument to run in production mode")
        print("=" * 60)
    
    print()
    
    if not API_TOKEN:
        print("Error: KORENET_PROD_TOKEN environment variable not set")
        print("Export your KoreNet API token:")
        print("  export KORENET_PROD_TOKEN='your-token-here'")
        sys.exit(1)
    
    client = KoreNetRealignmentClient(API_BASE_URL, API_TOKEN, dry_run)
    
    print("Querying database for pending transactions...")
    settlement_ids, staged_ids, card_ids = get_pending_transactions_from_db()
    
    print(f"Found {len(settlement_ids)} settlement transactions")
    print(f"Found {len(staged_ids)} staged transactions")
    print(f"Found {len(card_ids)} card transactions")
    print()
    
    results = {
        'settlement': {'success': 0, 'failed': 0},
        'staged': {'success': 0, 'failed': 0},
        'card': {'success': 0, 'failed': 0}
    }
    
    if settlement_ids:
        print("Processing settlement transactions...")
        batch_size = 50
        for i in range(0, len(settlement_ids), batch_size):
            batch = settlement_ids[i:i+batch_size]
            result = client.trigger_settlement_realignment(batch)
            
            if result.get('success'):
                results['settlement']['success'] += len(batch)
                print(f"  ✓ Batch {i//batch_size + 1}: {len(batch)} transactions queued")
            else:
                results['settlement']['failed'] += len(batch)
                print(f"  ✗ Batch {i//batch_size + 1}: Failed - {result.get('error', 'Unknown error')}")
            
            time.sleep(1)  # Rate limiting
        print()
    
    if staged_ids:
        print("Processing staged transactions...")
        batch_size = 50
        for i in range(0, len(staged_ids), batch_size):
            batch = staged_ids[i:i+batch_size]
            result = client.trigger_staged_realignment(batch)
            
            if result.get('success'):
                results['staged']['success'] += len(batch)
                print(f"  ✓ Batch {i//batch_size + 1}: {len(batch)} transactions queued")
            else:
                results['staged']['failed'] += len(batch)
                print(f"  ✗ Batch {i//batch_size + 1}: Failed - {result.get('error', 'Unknown error')}")
            
            time.sleep(1)  # Rate limiting
        print()
    
    if card_ids:
        print("Processing card transactions...")
        batch_size = 50
        for i in range(0, len(card_ids), batch_size):
            batch = card_ids[i:i+batch_size]
            result = client.trigger_card_realignment(batch)
            
            if result.get('success'):
                results['card']['success'] += len(batch)
                print(f"  ✓ Batch {i//batch_size + 1}: {len(batch)} transactions queued")
            else:
                results['card']['failed'] += len(batch)
                print(f"  ✗ Batch {i//batch_size + 1}: Failed - {result.get('error', 'Unknown error')}")
            
            time.sleep(1)  # Rate limiting
        print()
    
    print("=" * 60)
    print("REALIGNMENT SUMMARY")
    print("=" * 60)
    print(f"Settlement Transactions:")
    print(f"  Success: {results['settlement']['success']}")
    print(f"  Failed:  {results['settlement']['failed']}")
    print(f"Staged Transactions:")
    print(f"  Success: {results['staged']['success']}")
    print(f"  Failed:  {results['staged']['failed']}")
    print(f"Card Transactions:")
    print(f"  Success: {results['card']['success']}")
    print(f"  Failed:  {results['card']['failed']}")
    print("=" * 60)
    
    total_failed = sum(r['failed'] for r in results.values())
    sys.exit(0 if total_failed == 0 else 1)

if __name__ == '__main__':
    main()
