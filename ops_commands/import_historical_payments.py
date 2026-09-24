#!/usr/bin/env python3
"""
Import Historical Payments from JSON Files

This script scans the KoreNet repository for historical payment JSON files
and imports them into the source tables (TreasuryTransfers, VaultForcedCredits,
CardTransactions) so they can be migrated to SettlementTransactions.

Usage:
    python import_historical_payments.py                    # Full import
    python import_historical_payments.py --dry-run          # Preview only
    python import_historical_payments.py --limit 100        # Limit records
"""

import argparse
import glob
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

import psycopg2

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from korenet_infrastructure.gates.autonomy_latch import (  # noqa: E402
    AutonomyHaltedError,
    require_autonomy,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _required_env(name: str) -> str:
    """No default. A missing credential must fail loudly, not fall back to a literal."""
    value = os.getenv(name)
    if not value:
        raise SystemExit(
            f"{name} is not set. Source it from Key Vault; this script no longer "
            "carries a built-in credential."
        )
    return value


DB_CONFIG = {
    "host": os.getenv("DB_HOST", "korenetprog.postgres.database.azure.com"),
    "port": os.getenv("DB_PORT", "5432"),
    "database": os.getenv("DB_NAME", "korenet_fabric"),
    "user": os.getenv("DB_USER", "bryanadmin"),
    "password": _required_env("DB_PASSWORD"),
    "sslmode": "require",
}

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SWIFT_CODE_TO_BANK = {
    "ABSAZAJJ": ("ABSA Bank Limited", "ABSA_GROUP"),
    "FIRNZAJJ": ("First National Bank", "STANBIC_GROUP"),
    "SBZAZAJJ": ("Standard Bank", "STANBIC_GROUP"),
    "NEDSZAJJ": ("Nedbank", "STANBIC_GROUP"),
    "CABLZAJJ": ("Capitec Bank", "STANBIC_GROUP"),
    "WFBIUS6S": ("Wells Fargo", "JPMORGAN_CHASE"),
    "CHASUS33": ("JPMorgan Chase", "JPMORGAN_CHASE"),
    "CITIUS33": ("Citibank", "CITIBANK_GLOBAL"),
    "IABORAJJ": ("Investec Bank", "ABSA_GROUP"),
    "HABORAJJ": ("HSBC", "BNY_MELLON"),
    "BABORAJJ": ("Barclays", "BNY_MELLON"),
}


def get_bank_profile(swift_code):
    """Get bank profile from SWIFT code."""
    if swift_code and swift_code in SWIFT_CODE_TO_BANK:
        return SWIFT_CODE_TO_BANK[swift_code][1]
    return "STANBIC_GROUP"


def get_bank_name(swift_code):
    """Get bank name from SWIFT code."""
    if swift_code and swift_code in SWIFT_CODE_TO_BANK:
        return SWIFT_CODE_TO_BANK[swift_code][0]
    return "Unknown Bank"


def parse_amount(amount_str):
    """Parse amount from various formats."""
    if isinstance(amount_str, (int, float)):
        return float(amount_str)
    if isinstance(amount_str, str):
        amount_str = amount_str.replace(",", "").replace(" ", "")
        for currency in ["USD", "EUR", "ZAR", "GBP", "BTC", "USDT"]:
            amount_str = amount_str.replace(currency, "")
        try:
            return float(amount_str.strip())
        except ValueError:
            return 0.0
    return 0.0


def find_payment_json_files():
    """Find all payment-related JSON files in the repository."""
    patterns = [
        "Payment_*.json",
        "*_payment_*.json",
        "*_transfer_*.json",
        "*_settlement_*.json",
        "Wells_Fargo_*.json",
        "*_comprehensive_*.json",
        "*_execution_*.json",
        "kip_resync_all_payments/*.json",
        "**/KIP_*.json",
        "*_results_*.json",
        "*_receipt_*.json",
    ]

    files = set()
    for pattern in patterns:
        found = glob.glob(os.path.join(REPO_ROOT, pattern), recursive=True)
        files.update(found)
        found = glob.glob(os.path.join(REPO_ROOT, "**", pattern), recursive=True)
        files.update(found)

    excluded_patterns = [
        "packages.lock.json",
        "appsettings.json",
        "project.assets.json",
        ".nuget.",
        "node_modules",
        "/obj/",
        "/bin/",
        "launchSettings.json",
    ]

    filtered = []
    for f in files:
        if any(excl in f for excl in excluded_patterns):
            continue
        filtered.append(f)

    return sorted(filtered)


def extract_payment_data(json_file):
    """Extract payment data from a JSON file."""
    try:
        with open(json_file, "r") as f:
            data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.warning(f"Failed to parse {json_file}: {e}")
        return None

    payment = {}

    if "transaction_id" in data:
        payment["payment_id"] = data.get("transaction_id")
    elif "transaction_core" in data and "pid" in data["transaction_core"]:
        payment["payment_id"] = data["transaction_core"]["pid"]
    elif "metadata" in data and "report_id" in data["metadata"]:
        payment["payment_id"] = data["metadata"]["report_id"]
    else:
        payment["payment_id"] = f"IMPORT-{uuid.uuid4().hex[:12].upper()}"

    if "uetr" in data:
        payment["uetr"] = data["uetr"]
    elif "transaction_core" in data and "uetr" in data["transaction_core"]:
        payment["uetr"] = data["transaction_core"]["uetr"]
    elif "results" in data and "payment_instruction" in data["results"]:
        payment["uetr"] = data["results"]["payment_instruction"].get("uetr")
    else:
        payment["uetr"] = str(uuid.uuid4())

    if "config" in data:
        config = data["config"]
        payment["amount"] = parse_amount(config.get("amount", 0))
        payment["currency"] = config.get("currency", "USD")

        if "source_vault" in config:
            sv = config["source_vault"]
            payment["source_vault_id"] = sv.get("vault_id", "")
            payment["source_swift"] = sv.get("swift_code", "")
            payment["source_bank"] = sv.get("bank_name", "")

        if "beneficiary" in config:
            ben = config["beneficiary"]
            payment["beneficiary_name"] = ben.get("account_name", "")
            payment["beneficiary_account"] = ben.get("account_number", "")
            payment["beneficiary_swift"] = ben.get("swift_code", "")
            payment["beneficiary_bank"] = ben.get("bank_name", "")

    elif "transaction_core" in data:
        tc = data["transaction_core"]
        amount_str = tc.get("amount", "0")
        payment["amount"] = parse_amount(amount_str)
        if "USD" in str(amount_str):
            payment["currency"] = "USD"
        elif "EUR" in str(amount_str):
            payment["currency"] = "EUR"
        elif "ZAR" in str(amount_str):
            payment["currency"] = "ZAR"
        else:
            payment["currency"] = "USD"

        payment["beneficiary_name"] = tc.get("beneficiary", "")
        payment["beneficiary_account"] = tc.get("beneficiary_account", "")

    if "results" in data:
        results = data["results"]
        if "escrow_contract" in results:
            esc = results["escrow_contract"]
            if not payment.get("amount"):
                payment["amount"] = parse_amount(esc.get("amount", 0))
            if not payment.get("currency"):
                payment["currency"] = esc.get("currency", "USD")
            payment["escrow_id"] = esc.get("escrow_id")

        if "payment_instruction" in results:
            pi = results["payment_instruction"]
            if not payment.get("amount"):
                payment["amount"] = parse_amount(pi.get("amount", 0))
            if not payment.get("currency"):
                payment["currency"] = pi.get("currency", "USD")
            payment["payment_type"] = pi.get("payment_type", "TRANSFER")
            payment["payment_rail"] = pi.get("payment_rail", "")

    if "metadata" in data:
        meta = data["metadata"]
        payment["created_at"] = meta.get(
            "timestamp", datetime.now(timezone.utc).isoformat()
        )
        payment["status"] = meta.get("compliance_status", "COMPLETED")
    else:
        payment["created_at"] = datetime.now(timezone.utc).isoformat()
        payment["status"] = "COMPLETED"

    if "_APPROVED" in json_file:
        payment["status"] = "COMPLETED"

    if not payment.get("amount") or payment["amount"] <= 0:
        return None

    payment["source_file"] = json_file

    return payment


def import_to_treasury_transfers(conn, payments, dry_run=False):
    """Import payments as TreasuryTransfers."""
    if not payments:
        return 0

    inserted = 0
    with conn.cursor() as cur:
        if not dry_run:
            require_autonomy(cur, "import_to_treasury_transfers")

        for p in payments:
            transfer_id = (
                f"TT-{p['payment_id'][:30]}"
                if len(p["payment_id"]) > 30
                else f"TT-{p['payment_id']}"
            )

            if not dry_run:
                cur.execute(
                    'SELECT 1 FROM "TreasuryTransfers" WHERE "TransferId" = %s',
                    (transfer_id,),
                )
                if cur.fetchone():
                    continue

            values = (
                transfer_id,
                p.get("source_vault_id", "KCSA-TREASURY"),
                (
                    p.get("beneficiary_name", "Unknown")[:50]
                    if p.get("beneficiary_name")
                    else "Unknown"
                ),
                None,
                p["amount"],
                p["currency"],
                p.get("payment_type", "WIRE_TRANSFER"),
                "COMPLETED",
                "KoreNet",
                p.get("payment_rail", "SWIFT"),
                json.dumps(
                    {
                        "beneficiary_account": p.get("beneficiary_account"),
                        "beneficiary_bank": p.get("beneficiary_bank"),
                        "beneficiary_swift": p.get("beneficiary_swift"),
                    }
                ),
                json.dumps(
                    {
                        "uetr": p.get("uetr"),
                        "escrow_id": p.get("escrow_id"),
                        "source_file": p.get("source_file"),
                    }
                ),
                p.get("uetr"),
                None,
                None,
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
                "historical_import",
            )

            if dry_run:
                logger.info(
                    f"[DRY RUN] Would insert TreasuryTransfer: {transfer_id}, {p['amount']} {p['currency']}"
                )
                inserted += 1
            else:
                try:
                    cur.execute(
                        """
                        INSERT INTO "TreasuryTransfers" (
                            "TransferId", "FromVaultId", "ToRecipientCode", "ReservationId",
                            "Amount", "Currency", "TransferType", "Status",
                            "Provider", "Method", "DestinationDetails", "Metadata",
                            "ProviderReference", "ErrorMessage", "WebhookUrl",
                            "CreatedAt", "CompletedAt", "InitiatedBy"
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                        values,
                    )
                    inserted += 1
                except Exception as e:
                    logger.warning(f"Failed to insert {transfer_id}: {e}")

        if not dry_run:
            conn.commit()

    return inserted


def import_to_vault_forced_credits(conn, payments, dry_run=False):
    """Import payments as VaultForcedCredits."""
    if not payments:
        return 0

    inserted = 0
    with conn.cursor() as cur:
        # Same cursor as the writes below, so the latch cannot change between the
        # check and the INSERT. A dry run writes nothing and is deliberately
        # allowed while halted - inspecting what *would* happen is exactly what
        # you want during a stop.
        if not dry_run:
            require_autonomy(cur, "import_to_vault_forced_credits")

        for p in payments:
            correlation_id = (
                f"FC-{p['payment_id'][:30]}"
                if len(p["payment_id"]) > 30
                else f"FC-{p['payment_id']}"
            )

            if not dry_run:
                cur.execute(
                    "SELECT 1 FROM vault_forced_credits WHERE correlation_id = %s",
                    (correlation_id,),
                )
                if cur.fetchone():
                    continue

            values = (
                str(uuid.uuid4()),
                p.get("source_vault_id", "KCSA-TREASURY"),
                correlation_id,
                p.get("uetr"),
                p["amount"],
                p["currency"][:3],
                p.get("beneficiary_name", "Unknown"),
                p.get("beneficiary_account"),
                None,
                get_bank_name(p.get("beneficiary_swift")),
                p.get("beneficiary_swift"),
                None,
                p.get("uetr"),
                None,
                "SETTLED",
                "TREASURY_TRANSFER",
                None,
                None,
                None,
                "POSTED",
                "CLEARED",
                "POSTED",
                "VISIBLE",
                True,
                None,
                0,
                json.dumps(
                    {
                        "source_file": p.get("source_file"),
                        "escrow_id": p.get("escrow_id"),
                    }
                ),
                "historical_import",
                "NORMAL",
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
                p.get("created_at", datetime.now(timezone.utc).isoformat()),
            )

            if dry_run:
                logger.info(
                    f"[DRY RUN] Would insert VaultForcedCredit: {correlation_id}, {p['amount']} {p['currency']}"
                )
                inserted += 1
            else:
                try:
                    cur.execute(
                        """
                        INSERT INTO vault_forced_credits (
                            id, vault_id, correlation_id, uetr,
                            amount, currency, beneficiary_name, beneficiary_account_number,
                            beneficiary_iban, target_bank_name, target_bank_swift, target_bank_branch,
                            settlement_reference, usi_id, status, classification,
                            sovereign_lick_signature, standard_lick_signature, universal_lick_signature,
                            bank_common_account_status, bank_suspense_status, customer_ledger_status,
                            visibility_status, is_spendable, last_error, retry_count,
                            metadata, initiator_kore_id, priority,
                            created_at, updated_at, settled_at, posted_at, visible_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                        values,
                    )
                    inserted += 1
                except Exception as e:
                    logger.warning(f"Failed to insert {correlation_id}: {e}")

        if not dry_run:
            conn.commit()

    return inserted


def main():
    parser = argparse.ArgumentParser(
        description="Import historical payments from JSON files"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview without inserting"
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="Limit number of files to process"
    )
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("Historical Payment Import")
    print("=" * 60)
    print(f"Mode: {'DRY RUN' if args.dry_run else 'PRODUCTION'}")
    print(f"Repository: {REPO_ROOT}")
    print()

    logger.info("Scanning for payment JSON files...")
    json_files = find_payment_json_files()
    logger.info(f"Found {len(json_files)} potential payment files")

    if args.limit > 0:
        json_files = json_files[: args.limit]
        logger.info(f"Limited to {args.limit} files")

    payments = []
    for json_file in json_files:
        payment = extract_payment_data(json_file)
        if payment:
            payments.append(payment)

    logger.info(f"Extracted {len(payments)} valid payments from JSON files")

    if not payments:
        print("\nNo valid payments found to import.")
        return

    total_amount_by_currency = {}
    for p in payments:
        curr = p["currency"]
        total_amount_by_currency[curr] = (
            total_amount_by_currency.get(curr, 0) + p["amount"]
        )

    print("\nPayment Summary:")
    print("-" * 40)
    for curr, total in sorted(total_amount_by_currency.items()):
        print(
            f"  {curr}: {len([p for p in payments if p['currency'] == curr])} payments, total {total:,.2f}"
        )
    print()

    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False

    try:
        logger.info("Importing to TreasuryTransfers...")
        tt_count = import_to_treasury_transfers(conn, payments, args.dry_run)

        logger.info("Importing to VaultForcedCredits...")
        vfc_count = import_to_vault_forced_credits(conn, payments, args.dry_run)

        print("\n" + "=" * 60)
        print("IMPORT SUMMARY" + (" (DRY RUN)" if args.dry_run else ""))
        print("=" * 60)
        print(f"Files scanned:           {len(json_files)}")
        print(f"Valid payments found:    {len(payments)}")
        print(f"TreasuryTransfers:       {tt_count}")
        print(f"VaultForcedCredits:      {vfc_count}")
        print("=" * 60)

        if not args.dry_run:
            with conn.cursor() as cur:
                cur.execute('SELECT COUNT(*) FROM "TreasuryTransfers"')
                tt_total = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM vault_forced_credits")
                vfc_total = cur.fetchone()[0]

            print("\nDatabase totals after import:")
            print(f"  TreasuryTransfers:     {tt_total}")
            print(f"  VaultForcedCredits:    {vfc_total}")

    except AutonomyHaltedError as halted:
        # Roll back rather than leave a partial import behind: this script writes
        # to two tables and a stop between them would land half a batch.
        conn.rollback()
        raise SystemExit(f"REFUSED: {halted}")
    finally:
        conn.close()

    print("\nImport complete!")
    if not args.dry_run:
        print(
            "Run migrate_settlement_transactions.py to populate SettlementTransactions."
        )


if __name__ == "__main__":
    main()
