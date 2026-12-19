<<<<<<< origin/main
#!/usr/bin/env python3
"""
Import all financial records into PostgreSQL financial_ssot.

Requires PostgreSQL (no JSON fallbacks). Resolves DSN from env or korenet-secrets via kubectl.

Usage:
  python Scripts/import_financial_ssot_to_postgres.py
  python Scripts/import_financial_ssot_to_postgres.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

# line-buffer stdout for long imports
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Tools"))

from financial_ssot import (
    count_by_type,
    ensure_schema,
    record_from_isin_registry,
    records_from_corporate_ncds,
    records_from_ncd_portal_snapshot,
    records_from_vault_por,
    require_postgres,
    upsert_many,
)

ISIN_REGISTRY = REPO_ROOT / "registries" / "isin_registry.json"
CORPORATE_MANIFEST = REPO_ROOT / "corporate_ncds" / "manifest.json"
CORPORATE_DIR = REPO_ROOT / "corporate_ncds"
PORTAL_SNAPSHOT = REPO_ROOT / "_full_ncd_registry.json"
VAULT_POR = (
    REPO_ROOT / "frontend" / "public" / "comprehensive_vault_proof_of_reserves.json"
)


def collect_all_records() -> list[dict]:
    records: list[dict] = []

    if ISIN_REGISTRY.exists():
        data = json.loads(ISIN_REGISTRY.read_text(encoding="utf-8"))
        for isin, rec in (data.get("isins") or {}).items():
            records.append(
                record_from_isin_registry(isin, rec, source_path=str(ISIN_REGISTRY))
            )

    if CORPORATE_MANIFEST.exists():
        records.extend(records_from_corporate_ncds(CORPORATE_MANIFEST, CORPORATE_DIR))

    if PORTAL_SNAPSHOT.exists():
        records.extend(records_from_ncd_portal_snapshot(PORTAL_SNAPSHOT))

    if VAULT_POR.exists():
        records.extend(records_from_vault_por(VAULT_POR))

    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Import financial SSOT to PostgreSQL")
    parser.add_argument("--dry-run", action="store_true", help="Count only, no writes")
    args = parser.parse_args()

    records = collect_all_records()
    preview = Counter(r["record_type"] for r in records)
    print("Records to import by type:")
    for t, c in sorted(preview.items()):
        print(f"  {t:<20} {c}")
    print(f"\n  Bonds:          {preview.get('BOND', 0)}")
    print(f"  Treasury Bills: {preview.get('TREASURY_BILL', 0)}")
    print(f"  Total:          {len(records)}")

    if args.dry_run:
        print("\nDry run - no database writes.")
        return 0

    dsn = require_postgres()
    print(f"\nPostgreSQL DSN resolved (database=korenet_crm).")

    ensure_schema()
    n = upsert_many(records, dry_run=False)
    print(f"Upserted {n} records into financial_ssot.")

    counts = count_by_type()
    print("\nPostgreSQL financial_ssot counts:")
    for t, c in sorted(counts.items()):
        print(f"  {t:<20} {c}")

    print("\nSSOT active: all generators must read/write financial_ssot only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""
Import all financial records into PostgreSQL financial_ssot.

Requires PostgreSQL (no JSON fallbacks). Resolves DSN from env or korenet-secrets via kubectl.

Usage:
  python Scripts/import_financial_ssot_to_postgres.py
  python Scripts/import_financial_ssot_to_postgres.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

# line-buffer stdout for long imports
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Tools"))

from financial_ssot import (
    count_by_type,
    ensure_schema,
    record_from_isin_registry,
    records_from_corporate_ncds,
    records_from_ncd_portal_snapshot,
    records_from_vault_por,
    require_postgres,
    upsert_many,
)

ISIN_REGISTRY = REPO_ROOT / "registries" / "isin_registry.json"
CORPORATE_MANIFEST = REPO_ROOT / "corporate_ncds" / "manifest.json"
CORPORATE_DIR = REPO_ROOT / "corporate_ncds"
PORTAL_SNAPSHOT = REPO_ROOT / "_full_ncd_registry.json"
VAULT_POR = (
    REPO_ROOT / "frontend" / "public" / "comprehensive_vault_proof_of_reserves.json"
)


def collect_all_records() -> list[dict]:
    records: list[dict] = []

    if ISIN_REGISTRY.exists():
        data = json.loads(ISIN_REGISTRY.read_text(encoding="utf-8"))
        for isin, rec in (data.get("isins") or {}).items():
            records.append(
                record_from_isin_registry(isin, rec, source_path=str(ISIN_REGISTRY))
            )

    if CORPORATE_MANIFEST.exists():
        records.extend(records_from_corporate_ncds(CORPORATE_MANIFEST, CORPORATE_DIR))

    if PORTAL_SNAPSHOT.exists():
        records.extend(records_from_ncd_portal_snapshot(PORTAL_SNAPSHOT))

    if VAULT_POR.exists():
        records.extend(records_from_vault_por(VAULT_POR))

    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Import financial SSOT to PostgreSQL")
    parser.add_argument("--dry-run", action="store_true", help="Count only, no writes")
    args = parser.parse_args()

    records = collect_all_records()
    preview = Counter(r["record_type"] for r in records)
    print("Records to import by type:")
    for t, c in sorted(preview.items()):
        print(f"  {t:<20} {c}")
    print(f"\n  Bonds:          {preview.get('BOND', 0)}")
    print(f"  Treasury Bills: {preview.get('TREASURY_BILL', 0)}")
    print(f"  Total:          {len(records)}")

    if args.dry_run:
        print("\nDry run - no database writes.")
        return 0

    dsn = require_postgres()
    print(f"\nPostgreSQL DSN resolved (database=korenet_crm).")

    ensure_schema()
    n = upsert_many(records, dry_run=False)
    print(f"Upserted {n} records into financial_ssot.")

    counts = count_by_type()
    print("\nPostgreSQL financial_ssot counts:")
    for t, c in sorted(counts.items()):
        print(f"  {t:<20} {c}")

    print("\nSSOT active: all generators must read/write financial_ssot only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
