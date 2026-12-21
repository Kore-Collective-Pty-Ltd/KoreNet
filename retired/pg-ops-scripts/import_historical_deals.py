#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED â€” this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Historical Deal Data Import Script for KoreNet

This script imports historical deal data from CSV/JSON files into the KoreNet Fabric.Data database.
It archives the exact source before parsing, then upserts a TreasuryTransfers
projection keyed by TransferId. All original fields and recorded claims remain
in that archive; validation does not independently certify those claims.
Use a restricted-access archive directory with backups and appropriate retention.

Usage:
    python3 import_historical_deals.py --input deals.csv --format csv --connection-string "service=korenet_fabric"
    python3 import_historical_deals.py --input deals.json --format json --connection-string "service=korenet_fabric"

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

Supported Table:
    - TreasuryTransfers: mapped transfer fields only; unmapped fields remain in the source archive

Dry runs write source/outcome evidence but never access the database. A partial
import returns failure and records unresolved row numbers; it must not be treated
as a complete database migration or replayed as new financial activity.

Requirements:
    - psycopg2 (for PostgreSQL)
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)


import argparse
import csv
import hashlib
import io
import json
import logging
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

from korenet_infrastructure.gates.autonomy_latch import require_autonomy

try:
    import psycopg2
    from psycopg2.extras import execute_values

    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class HistoricalDealImporter:
    """Import historical deal data into KoreNet Fabric.Data database"""

    def __init__(
        self,
        connection_string: str,
        db_type: str = "postgres",
        *,
        archive_dir=None,
        dry_run=False,
    ):
        """
        Initialize the importer

        Args:
            connection_string: Database connection string
            db_type: Database type ('postgres')
        """
        self.connection_string = connection_string
        self.db_type = db_type.lower()
        if self.db_type != "postgres":
            raise ValueError("Only PostgreSQL is supported")
        self.connection = None
        self.archive_dir = Path(archive_dir) if archive_dir is not None else None
        self.dry_run = dry_run
        self.last_import_report = None
        self.stats = {
            "total_records": 0,
            "inserted": 0,
            "updated": 0,
            "skipped": 0,
            "errors": 0,
        }

    def connect(self):
        """Establish database connection"""
        try:
            if not HAS_PSYCOPG2:
                raise ImportError(
                    "psycopg2 is required for PostgreSQL. Install with: pip install psycopg2-binary"
                )
            self.connection = psycopg2.connect(self.connection_string)
            logger.info("Connected to PostgreSQL database")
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
        required_fields = [
            "transfer_id",
            "from_vault_id",
            "to_recipient_code",
            "amount",
            "currency",
            "transfer_type",
            "status",
            "created_at",
        ]

        for field in required_fields:
            if (
                field not in record
                or record[field] is None
                or str(record[field]).strip() == ""
            ):
                logger.warning(
                    f"Missing required field '{field}' in record: {record.get('transfer_id', 'UNKNOWN')}"
                )
                return False

        try:
            amount = Decimal(str(record["amount"]))
            if not amount.is_finite():
                logger.warning("Non-finite historical amount requires mapping review")
                return False
        except (ValueError, TypeError, InvalidOperation):
            logger.warning("Historical amount cannot be represented as a decimal")
            return False

        return True

    def upsert_treasury_transfer(self, record: Dict) -> bool:
        require_autonomy(cursor, "import_historical_deals")
        """
        Upsert a treasury transfer record (idempotent)
        
        Args:
            record: Dictionary containing transfer data
            
        Returns:
            True if successful, False otherwise
        """
        if not self.validate_treasury_transfer(record):
            self.stats["skipped"] += 1
            return False
        if self.dry_run:
            return True

        try:
            cursor = self.connection.cursor()

            cursor.execute(
                'SELECT COUNT(*) FROM "TreasuryTransfers" WHERE "TransferId" = %s',
                (record["transfer_id"],),
            )

            exists = cursor.fetchone()[0] > 0

            if exists:
                cursor.execute(
                    """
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
                    """,
                    (
                        record["from_vault_id"],
                        record["to_recipient_code"],
                        record["amount"],
                        record["currency"],
                        record["transfer_type"],
                        record["status"],
                        record.get("provider_reference"),
                        record["created_at"],
                        record.get("completed_at"),
                        record["transfer_id"],
                    ),
                )
                logger.debug(f"Updated transfer: {record['transfer_id']}")
            else:
                cursor.execute(
                    """
                        INSERT INTO "TreasuryTransfers" 
                        ("TransferId", "FromVaultId", "ToRecipientCode", "Amount", "Currency", 
                         "TransferType", "Status", "ProviderReference", "CreatedAt", "CompletedAt")
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record["transfer_id"],
                        record["from_vault_id"],
                        record["to_recipient_code"],
                        record["amount"],
                        record["currency"],
                        record["transfer_type"],
                        record["status"],
                        record.get("provider_reference"),
                        record["created_at"],
                        record.get("completed_at"),
                    ),
                )
                logger.debug(f"Inserted transfer: {record['transfer_id']}")

            self.connection.commit()
            self.stats["updated" if exists else "inserted"] += 1
            return True

        except Exception as e:
            logger.error(
                f"Failed to upsert transfer {record.get('transfer_id', 'UNKNOWN')}: {e}"
            )
            self.connection.rollback()
            self.stats["errors"] += 1
            return False

    @staticmethod
    def _write_evidence(path: Path, content: bytes):
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as destination:
            destination.write(content)
            destination.flush()
            os.fsync(destination.fileno())

    @staticmethod
    def _unique_object(pairs):
        record = {}
        for key, value in pairs:
            if key in record:
                raise ValueError("Duplicate JSON keys require mapping review")
            record[key] = value
        return record

    def _import_file(self, filepath: str, source_format: str) -> bool:
        self.last_import_report = None
        try:
            source_path = Path(filepath)
            source = source_path.read_bytes()
            digest = hashlib.sha256(source).hexdigest()
            archive_dir = (
                self.archive_dir or source_path.parent / ".historical-import-archive"
            )
            archive_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            archive = archive_dir / f"{digest}.source"
            if not archive.exists():
                self._write_evidence(archive, source)
            if archive.read_bytes() != source:
                raise ValueError("Archived source differs from supplied bytes")
        except Exception as error:
            self.stats["errors"] += 1
            logger.error(
                "Source preservation failed (%s); no records imported",
                type(error).__name__,
            )
            return False

        report = {
            "sourceSha256": digest,
            "sourceArchive": str(archive),
            "format": source_format,
            "dryRun": self.dry_run,
            "correlationId": str(uuid4()),
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "sourceFilename": source_path.name,
            "scope": "TreasuryTransfers projection only; all original fields and rejected records remain in the source archive. Recorded statuses are not independently verified.",
            "rows": [],
            "success": False,
        }
        try:
            text = source.decode("utf-8-sig")
            if source_format == "json":
                records = json.loads(
                    text,
                    parse_float=Decimal,
                    parse_constant=Decimal,
                    object_pairs_hook=self._unique_object,
                )
                if not isinstance(records, list):
                    raise ValueError("JSON input must be an array")
            else:
                reader = csv.DictReader(io.StringIO(text, newline=""))
                headers = reader.fieldnames or []
                aliases = {
                    name.replace("_", ""): name
                    for name in (
                        "transfer_id",
                        "from_vault_id",
                        "to_recipient_code",
                        "amount",
                        "currency",
                        "transfer_type",
                        "status",
                        "provider_reference",
                        "created_at",
                        "completed_at",
                        "uetr",
                        "trn",
                    )
                }
                mapped = [
                    aliases.get(
                        header.lower().replace(" ", "").replace("_", ""), header
                    )
                    for header in headers
                ]
                if not headers or len(set(mapped)) != len(mapped):
                    raise ValueError("Missing or ambiguous CSV headers")
                records = []
                for row in reader:
                    if None in row:
                        raise ValueError("CSV row has more values than headers")
                    records.append(
                        dict(zip(mapped, (row[header] for header in headers)))
                    )

            for ordinal, record in enumerate(records, 1):
                self.stats["total_records"] += 1
                try:
                    if not isinstance(record, dict):
                        raise ValueError("Record must be an object")
                    accepted = self.upsert_treasury_transfer(record)
                    outcome = (
                        "validated_only"
                        if self.dry_run and accepted
                        else "imported" if accepted else "not_imported"
                    )
                except Exception as error:
                    self.stats["errors"] += 1
                    outcome = "not_imported"
                    logger.error(
                        "Historical source row %s requires review (%s)",
                        ordinal,
                        type(error).__name__,
                    )
                report["rows"].append({"sourceRow": ordinal, "outcome": outcome})
            report["success"] = bool(records) and all(
                row["outcome"] != "not_imported" for row in report["rows"]
            )
        except Exception as error:
            self.stats["errors"] += 1
            report["errorType"] = type(error).__name__
            logger.error(
                "Historical source parsing failed (%s); original source retained",
                type(error).__name__,
            )

        try:
            report["completedAtUtc"] = datetime.now(timezone.utc).isoformat()
            report_path = archive_dir / f"{digest}.{report['correlationId']}.json"
            self._write_evidence(
                report_path, (json.dumps(report, indent=2) + "\n").encode("utf-8")
            )
            self.last_import_report = report
        except Exception as error:
            self.stats["errors"] += 1
            logger.error(
                "Import outcome evidence could not be persisted (%s)",
                type(error).__name__,
            )
            return False
        return report["success"]

    def import_from_csv(self, filepath: str) -> bool:
        return self._import_file(filepath, "csv")

    def import_from_json(self, filepath: str) -> bool:
        return self._import_file(filepath, "json")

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
        description="Import historical deal data into KoreNet Fabric.Data database"
    )
    parser.add_argument(
        "--input", required=True, help="Path to input file (CSV or JSON)"
    )
    parser.add_argument(
        "--format", choices=["csv", "json"], required=True, help="Input file format"
    )
    parser.add_argument(
        "--connection-string", required=True, help="Database connection string"
    )
    parser.add_argument(
        "--db-type",
        choices=["postgres"],
        default="postgres",
        help="Database type (PostgreSQL only)",
    )
    parser.add_argument(
        "--archive-dir",
        help="Restricted-access source archive directory (default: .historical-import-archive beside the input)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Validate records without importing"
    )

    args = parser.parse_args()

    if args.dry_run:
        logger.info("DRY RUN MODE - No data will be imported")

    importer = HistoricalDealImporter(
        args.connection_string,
        args.db_type,
        archive_dir=args.archive_dir,
        dry_run=args.dry_run,
    )

    try:
        if not args.dry_run:
            importer.connect()

        if args.format == "csv":
            success = importer.import_from_csv(args.input)
        else:
            success = importer.import_from_json(args.input)

        importer.print_stats()

        if not args.dry_run:
            importer.close()

        if success:
            logger.info(
                "Validation completed"
                if args.dry_run
                else "Historical projection import completed; source preserved for reconciliation"
            )
            return 0
        else:
            logger.error("Import completed with errors")
            return 1

    except Exception as e:
        logger.error(f"Import failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
