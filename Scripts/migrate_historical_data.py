#!/usr/bin/env python3
"""
Historical Data Migration Script
Migrates all historical payment/transaction data to Azure Service Bus (PostgreSQL retired — Azure SQL is the persistence target)
"""

import glob
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# Data sources
DATA_SOURCES = [
    REPO_ROOT + "/*.json",
    "/home/ubuntu/repos/sentinel-ecosystem/*.json",
    "/home/ubuntu/repos/PayLockx/*.json",
    "/home/ubuntu/repos/ConotrolCenter/*.json",
]

# Exclude patterns (node_modules, obj, etc.)
EXCLUDE_PATTERNS = [
    "node_modules",
    "obj",
    "bin",
    "package.json",
    "package-lock.json",
    "tsconfig",
    "appsettings",
]


def is_transaction_file(filepath):
    """Check if file is a transaction/payment file"""
    filename = os.path.basename(filepath).lower()
    # Exclude config files
    for pattern in EXCLUDE_PATTERNS:
        if pattern in filename:
            return False
    return True


def extract_transaction_data(filepath):
    """Extract transaction data from JSON file"""
    try:
        with open(filepath, "r") as f:
            data = json.load(f)

        # Extract key fields
        transaction = {
            "source_file": filepath,
            "filename": os.path.basename(filepath),
            "file_hash": hashlib.sha256(
                json.dumps(data, sort_keys=True).encode()
            ).hexdigest()[:16],
            "imported_at": datetime.now(timezone.utc).isoformat(),
        }

        # Extract common transaction fields
        if isinstance(data, dict):
            transaction["transaction_id"] = (
                data.get("transaction_id") or data.get("txn_id") or data.get("id")
            )
            transaction["uetr"] = data.get("uetr") or data.get("UETR")
            transaction["kore_id"] = data.get("kore_id") or data.get("KoreID")
            transaction["escrow_id"] = data.get("escrow_id")
            transaction["amount"] = data.get("amount") or (
                data.get("config", {}).get("amount")
                if isinstance(data.get("config"), dict)
                else None
            )
            transaction["currency"] = data.get("currency") or (
                data.get("config", {}).get("currency")
                if isinstance(data.get("config"), dict)
                else None
            )
            transaction["status"] = data.get("status") or data.get("state")
            transaction["beneficiary"] = data.get("beneficiary") or data.get(
                "recipient"
            )
            transaction["source_vault"] = data.get("source_vault") or data.get("vault")
            transaction["timestamp"] = (
                data.get("timestamp")
                or data.get("created_at")
                or data.get("execution_time")
            )
            transaction["raw_data"] = data

        return transaction
    except Exception as e:
        return {"error": str(e), "filepath": filepath}


def collect_all_transactions():
    """Collect all transactions from all data sources"""
    all_transactions = []
    processed_files = 0
    errors = []

    for pattern in DATA_SOURCES:
        files = glob.glob(pattern)
        for filepath in files:
            if is_transaction_file(filepath):
                transaction = extract_transaction_data(filepath)
                if "error" in transaction:
                    errors.append(transaction)
                else:
                    all_transactions.append(transaction)
                processed_files += 1

    return all_transactions, processed_files, errors


def generate_service_bus_messages(transactions):
    """Generate Service Bus messages for each transaction"""
    messages = {"settlements": [], "transactions": [], "audit": [], "notifications": []}

    for txn in transactions:
        if txn.get("transaction_id") or txn.get("uetr"):
            # Settlement message
            messages["settlements"].append(
                {
                    "messageId": txn.get("transaction_id") or str(uuid.uuid4()),
                    "correlationId": txn.get("uetr") or str(uuid.uuid4()),
                    "body": {
                        "type": "HISTORICAL_SETTLEMENT",
                        "transaction_id": txn.get("transaction_id"),
                        "uetr": txn.get("uetr"),
                        "kore_id": txn.get("kore_id"),
                        "amount": txn.get("amount"),
                        "currency": txn.get("currency"),
                        "status": txn.get("status") or "HISTORICAL",
                        "source_file": txn.get("filename"),
                        "imported_at": txn.get("imported_at"),
                    },
                }
            )

            # Transaction message
            messages["transactions"].append(
                {
                    "messageId": f"TXN-{txn.get('file_hash')}",
                    "body": {"type": "HISTORICAL_TRANSACTION", "data": txn},
                }
            )

            # Audit message
            messages["audit"].append(
                {
                    "messageId": f"AUDIT-{txn.get('file_hash')}",
                    "body": {
                        "type": "HISTORICAL_AUDIT",
                        "action": "IMPORT",
                        "source": txn.get("filename"),
                        "timestamp": txn.get("imported_at"),
                    },
                }
            )

    return messages


def main():
    print("=" * 60)
    print("HISTORICAL DATA MIGRATION")
    print("=" * 60)
    print(f"Started at: {datetime.now(timezone.utc).isoformat()}")
    print()

    # Collect all transactions
    print("Collecting transactions from all data sources...")
    transactions, processed_files, errors = collect_all_transactions()

    print(f"Processed files: {processed_files}")
    print(f"Valid transactions: {len(transactions)}")
    print(f"Errors: {len(errors)}")
    print()

    # Generate Service Bus messages
    print("Generating Service Bus messages...")
    messages = generate_service_bus_messages(transactions)

    for queue, msgs in messages.items():
        print(f"  {queue}: {len(msgs)} messages")

    # Save migration summary
    summary = {
        "migration_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "processed_files": processed_files,
        "valid_transactions": len(transactions),
        "errors": len(errors),
        "service_bus_messages": {k: len(v) for k, v in messages.items()},
        "transactions": transactions[:10],  # Sample
        "error_details": errors[:10],  # Sample
    }

    output_file = REPO_ROOT + "/historical_migration_summary.json"
    with open(output_file, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print()
    print(f"Migration summary saved to: {output_file}")
    print()

    # Print transaction summary
    print("=" * 60)
    print("TRANSACTION SUMMARY")
    print("=" * 60)

    # Count by type
    amounts = []
    currencies = {}
    for txn in transactions:
        if txn.get("amount"):
            try:
                amounts.append(float(txn["amount"]))
            except:
                pass
        if txn.get("currency"):
            currencies[txn["currency"]] = currencies.get(txn["currency"], 0) + 1

    print(f"Total transactions with amounts: {len(amounts)}")
    if amounts:
        print(f"Total value: {sum(amounts):,.2f}")
    print(f"Currencies: {currencies}")

    return summary


if __name__ == "__main__":
    main()
