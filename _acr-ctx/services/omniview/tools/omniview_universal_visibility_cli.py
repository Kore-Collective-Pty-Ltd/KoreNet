#!/usr/bin/env python3
"""
OmniView Universal Visibility CLI

A command-line interface for managing universal transaction visibility operations.
Supports ingesting transactions, generating PDF reports, and querying visibility data.

Usage:
    python omniview_universal_visibility_cli.py ingest-all
    python omniview_universal_visibility_cli.py ingest --id <transaction_id>
    python omniview_universal_visibility_cli.py report --id <transaction_id> --out <file.pdf>
    python omniview_universal_visibility_cli.py list --skip 0 --take 100
    python omniview_universal_visibility_cli.py get --id <transaction_id>

Environment Variables:
    OMNIVIEW_API_URL: Base URL for OmniView API (default: https://api.korenet.cloud)
    OMNIVIEW_API_TOKEN: Bearer token for authentication (optional)
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Optional

try:
    import requests
except ImportError:
    print("Error: requests library is required. Install with: pip install requests")
    sys.exit(1)


# Configuration
API_BASE_URL = os.getenv("OMNIVIEW_API_URL", "https://api.korenet.cloud")
API_TOKEN = os.getenv("OMNIVIEW_API_TOKEN")


def get_headers() -> dict:
    """Get HTTP headers for API requests."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if API_TOKEN:
        headers["Authorization"] = f"Bearer {API_TOKEN}"
    return headers


def api_request(method: str, endpoint: str, data: Optional[dict] = None, stream: bool = False):
    """Make an API request with error handling."""
    url = f"{API_BASE_URL}{endpoint}"
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=get_headers(), timeout=120, stream=stream)
        elif method.upper() == "POST":
            response = requests.post(url, headers=get_headers(), json=data, timeout=120, stream=stream)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")
        
        response.raise_for_status()
        return response
    except requests.exceptions.ConnectionError:
        print(f"Error: Could not connect to {url}")
        print("Make sure the OmniView API is running and accessible.")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print(f"Error: Request to {url} timed out")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"Error: HTTP {e.response.status_code} - {e.response.text}")
        sys.exit(1)


def cmd_ingest_all(args):
    """Ingest all KoreNet transactions into OmniView."""
    print("Starting universal visibility ingestion for ALL transactions...")
    print("This may take a while depending on the number of transactions.")
    print()
    
    response = api_request("POST", "/api/universal-visibility/ingest-all")
    result = response.json()
    
    print("Ingestion completed!")
    print(f"  Total Processed: {result.get('totalProcessed', 0)}")
    print(f"  New Records: {result.get('newRecords', 0)}")
    print(f"  Updated Records: {result.get('updatedRecords', 0)}")
    print(f"  KRPT Events Raised: {result.get('krptEventsRaised', 0)}")
    print(f"  Ledger Anchors: {result.get('ledgerAnchors', 0)}")
    print(f"  Chain Anchors: {result.get('chainAnchors', 0)}")
    print(f"  Errors: {result.get('errors', 0)}")


def cmd_ingest(args):
    """Ingest specific transaction(s) into OmniView."""
    transaction_ids = args.id if isinstance(args.id, list) else [args.id]
    
    print(f"Ingesting {len(transaction_ids)} transaction(s)...")
    
    if len(transaction_ids) == 1:
        # Single transaction
        response = api_request("POST", f"/api/universal-visibility/ingest/{transaction_ids[0]}")
        result = response.json()
        
        print("Ingestion completed!")
        print(f"  Transaction ID: {result.get('transactionId')}")
        print(f"  Success: {result.get('success')}")
        print(f"  Is New: {result.get('isNew')}")
        print(f"  Visibility Record ID: {result.get('visibilityRecordId')}")
        print(f"  KRPT Published: {result.get('krptPublished')}")
        print(f"  Ledger Anchor Ref: {result.get('ledgerAnchorRef', 'N/A')}")
        print(f"  Chain Anchored: {result.get('chainAnchored')}")
        if result.get('error'):
            print(f"  Error: {result.get('error')}")
    else:
        # Multiple transactions
        response = api_request("POST", "/api/universal-visibility/ingest", {
            "transactionIds": transaction_ids
        })
        result = response.json()
        
        print("Ingestion completed!")
        print(f"  Total Processed: {result.get('totalProcessed', 0)}")
        print(f"  New Records: {result.get('newRecords', 0)}")
        print(f"  Updated Records: {result.get('updatedRecords', 0)}")
        print(f"  KRPT Events Raised: {result.get('krptEventsRaised', 0)}")


def cmd_report(args):
    """Generate a PDF report for a transaction."""
    transaction_id = args.id
    output_file = args.out or f"TransactionReport-{transaction_id}.pdf"
    
    print(f"Generating PDF report for transaction {transaction_id}...")
    
    response = api_request("GET", f"/api/reports/transaction/{transaction_id}/pdf", stream=True)
    
    with open(output_file, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    
    print(f"Report saved to: {output_file}")


def cmd_report_data(args):
    """Get report data (JSON) for a transaction."""
    transaction_id = args.id
    
    print(f"Fetching report data for transaction {transaction_id}...")
    
    response = api_request("GET", f"/api/reports/transaction/{transaction_id}/data")
    result = response.json()
    
    if args.out:
        with open(args.out, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"Report data saved to: {args.out}")
    else:
        print(json.dumps(result, indent=2, default=str))


def cmd_batch_report(args):
    """Generate batch PDF reports as ZIP."""
    transaction_ids = args.ids.split(',') if args.ids else None
    from_date = args.from_date
    to_date = args.to_date
    output_file = args.out or f"TransactionReports-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}.zip"
    
    print("Generating batch PDF reports...")
    
    data = {}
    if transaction_ids:
        data["transactionIds"] = transaction_ids
    if from_date:
        data["fromDate"] = from_date
    if to_date:
        data["toDate"] = to_date
    
    response = api_request("POST", "/api/reports/transactions/pdf-batch", data, stream=True)
    
    with open(output_file, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    
    print(f"Batch reports saved to: {output_file}")


def cmd_list(args):
    """List transactions with pagination."""
    skip = args.skip or 0
    take = args.take or 100
    
    print(f"Fetching transactions (skip={skip}, take={take})...")
    
    response = api_request("GET", f"/api/universal-visibility/transactions?skip={skip}&take={take}")
    result = response.json()
    
    print(f"Total transactions: {result.get('total', 0)}")
    print(f"Showing {result.get('take', 0)} transactions (skip={result.get('skip', 0)})")
    print()
    
    transactions = result.get('transactions', [])
    if not transactions:
        print("No transactions found.")
        return
    
    for tx in transactions:
        print(f"  ID: {tx.get('id')}")
        print(f"    KoreID: {tx.get('koreId', 'N/A')}")
        print(f"    Amount: {tx.get('amount', 0)} {tx.get('currency', 'N/A')}")
        print(f"    Status: {tx.get('status', 'N/A')}")
        print(f"    Direction: {tx.get('direction', 'N/A')}")
        print(f"    Created: {tx.get('createdAtUtc', 'N/A')}")
        print()


def cmd_get(args):
    """Get a single transaction by ID."""
    transaction_id = args.id
    
    print(f"Fetching transaction {transaction_id}...")
    
    response = api_request("GET", f"/api/universal-visibility/transactions/{transaction_id}")
    result = response.json()
    
    print(json.dumps(result, indent=2, default=str))


def cmd_lick_levels(args):
    """List all LICK authentication levels."""
    print("Fetching LICK levels...")
    
    response = api_request("GET", "/api/lick/levels")
    result = response.json()
    
    print("LICK Authentication Levels:")
    print()
    for level in result:
        print(f"  {level.get('value'):2d}. {level.get('displayName')}")


def cmd_lick_determine(args):
    """Determine LICK level for a transaction."""
    amount = args.amount
    currency = args.currency
    tx_type = args.type or "payment"
    
    print(f"Determining LICK level for {amount} {currency} ({tx_type})...")
    
    response = api_request("POST", f"/api/lick/determine-level?amount={amount}&currency={currency}&transactionType={tx_type}")
    result = response.json()
    
    print(f"Recommended LICK Level: {result.get('displayName')}")
    print(f"  Level Value: {result.get('level')}")
    print(f"  Level Name: {result.get('name')}")


def main():
    parser = argparse.ArgumentParser(
        description="OmniView Universal Visibility CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s ingest-all                              # Ingest all transactions
  %(prog)s ingest --id abc123                      # Ingest single transaction
  %(prog)s report --id abc123 --out report.pdf    # Generate PDF report
  %(prog)s list --skip 0 --take 50                # List transactions
  %(prog)s lick-levels                             # List LICK levels
  %(prog)s lick-determine --amount 1000000 --currency USD  # Determine LICK level

Environment Variables:
  OMNIVIEW_API_URL    Base URL for OmniView API (default: https://api.korenet.cloud)
  OMNIVIEW_API_TOKEN  Bearer token for authentication
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # ingest-all command
    parser_ingest_all = subparsers.add_parser("ingest-all", help="Ingest ALL KoreNet transactions")
    parser_ingest_all.set_defaults(func=cmd_ingest_all)
    
    # ingest command
    parser_ingest = subparsers.add_parser("ingest", help="Ingest specific transaction(s)")
    parser_ingest.add_argument("--id", required=True, nargs='+', help="Transaction ID(s)")
    parser_ingest.set_defaults(func=cmd_ingest)
    
    # report command
    parser_report = subparsers.add_parser("report", help="Generate PDF report for a transaction")
    parser_report.add_argument("--id", required=True, help="Transaction ID")
    parser_report.add_argument("--out", help="Output file path (default: TransactionReport-{id}.pdf)")
    parser_report.set_defaults(func=cmd_report)
    
    # report-data command
    parser_report_data = subparsers.add_parser("report-data", help="Get report data (JSON) for a transaction")
    parser_report_data.add_argument("--id", required=True, help="Transaction ID")
    parser_report_data.add_argument("--out", help="Output file path (prints to stdout if not specified)")
    parser_report_data.set_defaults(func=cmd_report_data)
    
    # batch-report command
    parser_batch = subparsers.add_parser("batch-report", help="Generate batch PDF reports as ZIP")
    parser_batch.add_argument("--ids", help="Comma-separated transaction IDs")
    parser_batch.add_argument("--from-date", help="Start date (ISO format)")
    parser_batch.add_argument("--to-date", help="End date (ISO format)")
    parser_batch.add_argument("--out", help="Output file path (default: TransactionReports-{timestamp}.zip)")
    parser_batch.set_defaults(func=cmd_batch_report)
    
    # list command
    parser_list = subparsers.add_parser("list", help="List transactions with pagination")
    parser_list.add_argument("--skip", type=int, default=0, help="Number of records to skip")
    parser_list.add_argument("--take", type=int, default=100, help="Number of records to take")
    parser_list.set_defaults(func=cmd_list)
    
    # get command
    parser_get = subparsers.add_parser("get", help="Get a single transaction by ID")
    parser_get.add_argument("--id", required=True, help="Transaction ID")
    parser_get.set_defaults(func=cmd_get)
    
    # lick-levels command
    parser_lick_levels = subparsers.add_parser("lick-levels", help="List all LICK authentication levels")
    parser_lick_levels.set_defaults(func=cmd_lick_levels)
    
    # lick-determine command
    parser_lick_determine = subparsers.add_parser("lick-determine", help="Determine LICK level for a transaction")
    parser_lick_determine.add_argument("--amount", type=float, required=True, help="Transaction amount")
    parser_lick_determine.add_argument("--currency", required=True, help="Currency code (e.g., USD, EUR, ZAR)")
    parser_lick_determine.add_argument("--type", help="Transaction type (default: payment)")
    parser_lick_determine.set_defaults(func=cmd_lick_determine)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    print(f"OmniView Universal Visibility CLI")
    print(f"API URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("-" * 60)
    print()
    
    args.func(args)


if __name__ == "__main__":
    main()
