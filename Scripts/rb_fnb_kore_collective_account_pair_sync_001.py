#!/usr/bin/env python3
"""RB-FNB-KORE-COLLECTIVE-ACCOUNT-PAIR-SYNC-001 — FNB/Kore Collective account pair sync.

Retired PostgreSQL-era runbook. The original executor performed a fixed-scope
transactional sync pairing vault PAIR-FNB-KC-63193789155 with linked bank
account 63193789155 (FIRNZAJJ) using row locking and upsert semantics that have
no KoreNetProd (Azure SQL) equivalent yet.

This stub is provenance only — dispatch fails closed at import. Unblocking
requires a reviewed T-SQL port (UPDLOCK/HOLDLOCK or MERGE) and re-registration.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.

RUNBOOK_ID = "RB-FNB-KORE-COLLECTIVE-ACCOUNT-PAIR-SYNC-001"
PAIRING_ID = "PAIR-FNB-KC-63193789155"

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; "
    "this script is provenance only and cannot run."
)
