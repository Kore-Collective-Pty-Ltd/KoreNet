#!/usr/bin/env python3
"""
Historical Payments & Instruments Importer
Scans workspace root JSON files and upserts records into TreasuryTransfers (PostgreSQL).
Uses ThreadPoolExecutor(max_workers=10) for parallel processing.

Usage:
    python import_historical_payments_instruments.py [--dry-run] [--dir PATH]
"""

import argparse
import glob
import json
import logging
import os
import re
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Optional

import psycopg2
from psycopg2.extras import execute_values

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# ── Configuration ──────────────────────────────────────────────────────────────

MAX_WORKERS = 10

SKIP_FILES = {
    "__azurite_db_blob__.json",
    "__azurite_db_blob_extent__.json",
    "dotnet-tools.json",
    "bic_directory_raw.json",
    "accounts_to_pair.json",
}

# Filename-pattern → TransferType
TYPE_PATTERNS = [
    (re.compile(r"ncd", re.I),                          "NCD_INSTRUMENT"),
    (re.compile(r"btc|bitcoin|crypto", re.I),           "BTC_TRANSFER"),
    (re.compile(r"surety.?bond", re.I),                 "SURETY_BOND"),
    (re.compile(r"escrow", re.I),                       "ESCROW_SETTLEMENT"),
    (re.compile(r"complete.?workflow|e2e", re.I),       "WORKFLOW"),
    (re.compile(r"api.?transfer.?result", re.I),        "PAYMENT"),
]

DEFAULT_TYPE = "PAYMENT"

# ── DB helpers ──────────────────────────────────────────────────────────────────

def parse_connection_string(cs: str) -> dict:
    """Parse .NET style 'Key=Val;Key=Val' connection string into psycopg2 kwargs."""
    mapping = {
        "host": "host",
        "server": "host",
        "port": "port",
        "database": "dbname",
        "initial catalog": "dbname",
        "username": "user",
        "user id": "user",
        "password": "password",
    }
    kwargs = {}
    for part in cs.split(";"):
        part = part.strip()
        if "=" not in part:
            continue
        key, _, val = part.partition("=")
        norm = key.strip().lower()
        if norm in mapping:
            kwargs[mapping[norm]] = val.strip()
    return kwargs


def get_connection(conn_str: str):
    kwargs = parse_connection_string(conn_str)
    return psycopg2.connect(**kwargs)


# ── Type detection ──────────────────────────────────────────────────────────────

def detect_type(filename: str) -> str:
    base = os.path.basename(filename).lower()
    for pattern, transfer_type in TYPE_PATTERNS:
        if pattern.search(base):
            return transfer_type
    return DEFAULT_TYPE


# ── Field extraction per type ───────────────────────────────────────────────────

def _safe_str(val, max_len: int) -> Optional[str]:
    if val is None:
        return None
    s = str(val)
    return s[:max_len]


def _parse_amount_str(s: str):
    """Parse '200000000.00 USD' → (200000000.0, 'USD')"""
    m = re.match(r"([\d,.]+)\s*([A-Z]{3})?", s.strip())
    if not m:
        return None, None
    amount = float(m.group(1).replace(",", ""))
    currency = m.group(2) or "USD"
    return amount, currency


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _make_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def extract_payment(data: dict, filename: str) -> Optional[dict]:
    """Standard payment / API transfer result."""
    # Try flat payment schema first
    kore_id = data.get("kore_id") or data.get("payment_id") or data.get("workflow_id")
    if not kore_id:
        txn = data.get("transaction_summary", {})
        kore_id = txn.get("kore_id") or txn.get("payment_id")

    if not kore_id:
        kore_id = _make_id("PAY")

    amount = data.get("amount")
    currency = data.get("currency", "USD")

    # API transfer results have nested steps
    if not amount:
        steps = data.get("steps", {})
        ti = steps.get("transfer_initiation", {})
        amount = ti.get("amount")
        if not currency or currency == "USD":
            currency = ti.get("currency", "USD")

    source_vault = data.get("source_vault", "UNKNOWN-VAULT")
    to_code = (
        data.get("account")
        or data.get("beneficiary_account")
        or data.get("bank", "UNKNOWN")
    )
    status = (
        data.get("node_desk_status")
        or data.get("overall_status")
        or data.get("status")
        or "IMPORTED"
    )
    provider = data.get("bank") or data.get("swift") or data.get("provider")
    provider_ref = data.get("uetr") or data.get("trn") or data.get("payment_id")
    timestamp = data.get("timestamp") or data.get("sweep_timestamp") or _now_utc()

    return {
        "TransferId": _safe_str(kore_id, 50),
        "FromVaultId": _safe_str(source_vault, 50),
        "ToRecipientCode": _safe_str(to_code, 50),
        "Amount": float(amount) if amount is not None else 0.0,
        "Currency": _safe_str(currency, 10),
        "TransferType": "PAYMENT",
        "Status": _safe_str(status, 50),
        "Provider": _safe_str(provider, 100),
        "Method": "SWIFT",
        "DestinationDetails": None,
        "Metadata": json.dumps({"source_file": os.path.basename(filename)}),
        "ProviderReference": _safe_str(provider_ref, 200),
        "CreatedAt": timestamp,
        "CompletedAt": timestamp if status in ("FINAL", "SUCCESS", "COMPLETED") else None,
        "InitiatedBy": _safe_str(data.get("operator") or data.get("initiated_by"), 100),
        "ReservationId": None,
        "ErrorMessage": None,
        "WebhookUrl": None,
    }


def extract_ncd(data: dict, filename: str) -> Optional[dict]:
    kore_id = data.get("instrument_kore_id") or data.get("kore_id") or _make_id("NCD")
    ncd = data.get("ncd_summary", {})
    amount = ncd.get("principal") or data.get("amount", 0.0)
    currency = ncd.get("currency") or data.get("currency", "USD")
    issuer = data.get("issuer", {})
    provider = issuer.get("bank_name") or issuer.get("swift_code")
    timestamp = data.get("started_at") or data.get("completed_at") or _now_utc()
    status = data.get("status", "ISSUED")
    escrow_id = data.get("escrow_id")

    return {
        "TransferId": _safe_str(kore_id, 50),
        "FromVaultId": _safe_str(data.get("source_vault", "NCD-VAULT"), 50),
        "ToRecipientCode": _safe_str(issuer.get("bank_name", "ISSUER"), 50),
        "Amount": float(amount),
        "Currency": _safe_str(currency, 10),
        "TransferType": "NCD_INSTRUMENT",
        "Status": _safe_str(status, 50),
        "Provider": _safe_str(provider, 100),
        "Method": "NCD_ISSUANCE",
        "DestinationDetails": json.dumps(issuer) if issuer else None,
        "Metadata": json.dumps({"source_file": os.path.basename(filename)}),
        "ProviderReference": _safe_str(data.get("uetr"), 200),
        "CreatedAt": timestamp,
        "CompletedAt": data.get("completed_at"),
        "InitiatedBy": None,
        "ReservationId": _safe_str(escrow_id, 50),
        "ErrorMessage": None,
        "WebhookUrl": None,
    }


def extract_btc(data: dict, filename: str) -> Optional[dict]:
    txn = data.get("transaction_summary", {})
    kore_id = txn.get("kore_id") or data.get("kore_id") or _make_id("BTC")
    details = data.get("transfer_details", {})
    amount = details.get("amount_btc") or details.get("amount") or data.get("amount", 0.0)
    usd_eq = details.get("usd_equivalent")
    src = data.get("source_details", {})
    dst = data.get("destination_details", {})
    source_vault = src.get("vault_id", "CRYPTO-VAULT")
    to_code = dst.get("bitcoin_address") or dst.get("exchange") or dst.get("address") or "CRYPTO-DEST"
    timestamp = txn.get("timestamp") or _now_utc()
    status = txn.get("status", "IMPORTED")

    return {
        "TransferId": _safe_str(kore_id, 50),
        "FromVaultId": _safe_str(source_vault, 50),
        "ToRecipientCode": _safe_str(to_code, 50),
        "Amount": float(amount),
        "Currency": "BTC",
        "TransferType": "BTC_TRANSFER",
        "Status": _safe_str(status, 50),
        "Provider": _safe_str(dst.get("exchange"), 100),
        "Method": "CRYPTO",
        "DestinationDetails": json.dumps(dst) if dst else None,
        "Metadata": json.dumps({
            "source_file": os.path.basename(filename),
            "usd_equivalent": usd_eq,
        }),
        "ProviderReference": _safe_str(txn.get("operator"), 200),
        "CreatedAt": timestamp,
        "CompletedAt": timestamp if "COMPLETE" in str(status).upper() else None,
        "InitiatedBy": _safe_str(txn.get("operator"), 100),
        "ReservationId": None,
        "ErrorMessage": None,
        "WebhookUrl": None,
    }


def extract_surety_bond(data: dict, filename: str) -> Optional[dict]:
    kore_id = data.get("kore_id") or data.get("bond_id") or _make_id("BOND")
    amount = data.get("bond_amount", 0.0)
    currency = data.get("currency", "USD")
    beneficiary = data.get("beneficiary", {})
    issuer = data.get("issuer", {})
    to_code = beneficiary.get("full_name") or beneficiary.get("name") or "BENEFICIARY"
    provider = issuer.get("name") or issuer.get("bank_name")
    timestamp = data.get("timestamp") or _now_utc()
    status = data.get("node_desk_status") or data.get("status", "ACTIVE")

    return {
        "TransferId": _safe_str(kore_id, 50),
        "FromVaultId": _safe_str(issuer.get("name", "SURETY-VAULT"), 50),
        "ToRecipientCode": _safe_str(to_code, 50),
        "Amount": float(amount),
        "Currency": _safe_str(currency, 10),
        "TransferType": "SURETY_BOND",
        "Status": _safe_str(status, 50),
        "Provider": _safe_str(provider, 100),
        "Method": "BOND_ISSUANCE",
        "DestinationDetails": json.dumps(beneficiary) if beneficiary else None,
        "Metadata": json.dumps({"source_file": os.path.basename(filename), "bond_type": data.get("bond_type")}),
        "ProviderReference": _safe_str(data.get("bond_id"), 200),
        "CreatedAt": timestamp,
        "CompletedAt": timestamp if str(status).upper() in ("ACTIVE", "FINAL") else None,
        "InitiatedBy": None,
        "ReservationId": None,
        "ErrorMessage": None,
        "WebhookUrl": None,
    }


def extract_escrow(data: dict, filename: str) -> Optional[dict]:
    meta = data.get("document_metadata", {})
    req = data.get("settlement_request", {})
    kore_id = meta.get("reference_number") or data.get("kore_id") or _make_id("ESC")
    amount = req.get("amount") or data.get("amount", 0.0)
    currency = req.get("currency") or data.get("currency", "USD")
    source_vault = req.get("source_vault", "ESCROW-VAULT")
    to_code = req.get("beneficiary_account") or req.get("beneficiary") or "ESCROW-DEST"
    timestamp = meta.get("generation_timestamp") or _now_utc()
    status = data.get("status", "SETTLEMENT_COMPLETE")

    return {
        "TransferId": _safe_str(kore_id, 50),
        "FromVaultId": _safe_str(source_vault, 50),
        "ToRecipientCode": _safe_str(to_code, 50),
        "Amount": float(amount),
        "Currency": _safe_str(currency, 10),
        "TransferType": "ESCROW_SETTLEMENT",
        "Status": _safe_str(status, 50),
        "Provider": _safe_str(data.get("provider"), 100),
        "Method": "ESCROW",
        "DestinationDetails": None,
        "Metadata": json.dumps({"source_file": os.path.basename(filename)}),
        "ProviderReference": None,
        "CreatedAt": timestamp,
        "CompletedAt": timestamp,
        "InitiatedBy": None,
        "ReservationId": None,
        "ErrorMessage": None,
        "WebhookUrl": None,
    }


def extract_workflow(data: dict, filename: str) -> Optional[dict]:
    ids = data.get("transaction_identifiers", {})
    txn = data.get("transaction_summary", {})
    kore_id = ids.get("kore_id") or ids.get("trn") or txn.get("kore_id") or _make_id("WF")
    amount_str = txn.get("amount", "0 USD")
    if isinstance(amount_str, (int, float)):
        amount, currency = float(amount_str), txn.get("currency", "USD")
    else:
        amount, currency = _parse_amount_str(str(amount_str))
    source = txn.get("source", "WORKFLOW-VAULT")
    status = txn.get("status", "TRANSACTION_COMPLETE")
    timestamp = txn.get("timestamp") or _now_utc()

    return {
        "TransferId": _safe_str(kore_id, 50),
        "FromVaultId": _safe_str(source, 50),
        "ToRecipientCode": _safe_str(ids.get("uetr", "WORKFLOW-DEST"), 50),
        "Amount": float(amount or 0),
        "Currency": _safe_str(currency, 10),
        "TransferType": "WORKFLOW",
        "Status": _safe_str(status, 50),
        "Provider": None,
        "Method": "WORKFLOW",
        "DestinationDetails": None,
        "Metadata": json.dumps({"source_file": os.path.basename(filename)}),
        "ProviderReference": _safe_str(ids.get("uetr") or ids.get("trn"), 200),
        "CreatedAt": timestamp,
        "CompletedAt": timestamp if "COMPLETE" in str(status).upper() else None,
        "InitiatedBy": None,
        "ReservationId": None,
        "ErrorMessage": None,
        "WebhookUrl": None,
    }


EXTRACTORS = {
    "PAYMENT":          extract_payment,
    "NCD_INSTRUMENT":   extract_ncd,
    "BTC_TRANSFER":     extract_btc,
    "SURETY_BOND":      extract_surety_bond,
    "ESCROW_SETTLEMENT": extract_escrow,
    "WORKFLOW":         extract_workflow,
}

# ── Upsert ──────────────────────────────────────────────────────────────────────

UPSERT_SQL = """
INSERT INTO "TreasuryTransfers" (
    "TransferId", "FromVaultId", "ToRecipientCode", "Amount", "Currency",
    "TransferType", "Status", "Provider", "Method", "DestinationDetails",
    "Metadata", "ProviderReference", "CreatedAt", "CompletedAt",
    "InitiatedBy", "ReservationId", "ErrorMessage", "WebhookUrl"
)
VALUES %s
ON CONFLICT ("TransferId") DO UPDATE SET
    "Status"            = EXCLUDED."Status",
    "Metadata"          = EXCLUDED."Metadata",
    "CompletedAt"       = COALESCE(EXCLUDED."CompletedAt", "TreasuryTransfers"."CompletedAt"),
    "ErrorMessage"      = EXCLUDED."ErrorMessage",
    "ProviderReference" = COALESCE(EXCLUDED."ProviderReference", "TreasuryTransfers"."ProviderReference")
"""

COLUMNS = [
    "TransferId", "FromVaultId", "ToRecipientCode", "Amount", "Currency",
    "TransferType", "Status", "Provider", "Method", "DestinationDetails",
    "Metadata", "ProviderReference", "CreatedAt", "CompletedAt",
    "InitiatedBy", "ReservationId", "ErrorMessage", "WebhookUrl",
]


def upsert_record(conn, record: dict, dry_run: bool) -> str:
    row = tuple(record[c] for c in COLUMNS)
    if dry_run:
        return f"[DRY-RUN] Would upsert: {record['TransferId']}"
    with conn.cursor() as cur:
        execute_values(cur, UPSERT_SQL, [row])
    conn.commit()
    return f"Upserted: {record['TransferId']}"


# ── Per-file worker ─────────────────────────────────────────────────────────────

def process_file(filepath: str, conn_str: str, dry_run: bool) -> dict:
    filename = os.path.basename(filepath)
    result = {"file": filename, "status": None, "error": None, "transfer_id": None}

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        result["status"] = "SKIP_PARSE_ERROR"
        result["error"] = str(e)
        return result

    transfer_type = detect_type(filepath)
    extractor = EXTRACTORS.get(transfer_type, extract_payment)

    try:
        record = extractor(data, filepath)
    except Exception as e:
        result["status"] = "SKIP_EXTRACT_ERROR"
        result["error"] = f"{type(e).__name__}: {e}"
        return result

    if record is None:
        result["status"] = "SKIP_NO_RECORD"
        return result

    result["transfer_id"] = record.get("TransferId")

    try:
        if dry_run:
            result["status"] = "DRY_RUN"
            return result
        conn = get_connection(conn_str)
        upsert_record(conn, record, dry_run=False)
        conn.close()
        result["status"] = "UPSERTED"
    except Exception as e:
        result["status"] = "DB_ERROR"
        result["error"] = str(e)

    return result


# ── Main ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Import historical KoreNet payments into TreasuryTransfers")
    parser.add_argument("--dry-run", action="store_true", help="Parse files but do not write to DB")
    parser.add_argument("--dir", default=".", help="Directory to scan for JSON files (default: current dir)")
    parser.add_argument("--workers", type=int, default=MAX_WORKERS, help="Parallel workers (default: 10)")
    args = parser.parse_args()

    conn_str = os.getenv(
        "DATABASE_CONNECTION_STRING",
        "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=koreops;Username=${DB_USERNAME};Password=${DB_PASSWORD};SSL Mode=Require"
    )

    scan_dir = os.path.abspath(args.dir)
    all_json = glob.glob(os.path.join(scan_dir, "*.json"))
    json_files = [
        f for f in all_json
        if os.path.basename(f) not in SKIP_FILES
    ]

    log.info(f"Found {len(json_files)} JSON files to process (workers={args.workers}, dry_run={args.dry_run})")

    counters = {"UPSERTED": 0, "DRY_RUN": 0, "SKIP_PARSE_ERROR": 0, "SKIP_EXTRACT_ERROR": 0, "SKIP_NO_RECORD": 0, "DB_ERROR": 0}

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(process_file, f, conn_str, args.dry_run): f
            for f in json_files
        }
        for i, future in enumerate(as_completed(futures), 1):
            res = future.result()
            status = res.get("status", "UNKNOWN")
            counters[status] = counters.get(status, 0) + 1
            if res.get("error"):
                log.warning(f"[{i}/{len(json_files)}] {res['file']} -> {status}: {res['error']}")
            else:
                log.info(f"[{i}/{len(json_files)}] {res['file']} -> {status} ({res.get('transfer_id', '')})")

    log.info("=" * 60)
    log.info("Import complete:")
    for k, v in counters.items():
        if v:
            log.info(f"  {k}: {v}")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
