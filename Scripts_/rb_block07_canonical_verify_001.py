#!/usr/bin/env python3
"""RB-BLOCK07-CANONICAL-VERIFY-001 — canonical Block 07 sealed-pack verification.

Retired PostgreSQL-era runbook. The original executor ran the full sealed-pack
verification against the canonical authority using information_schema column
checks. That binding no longer exists: KoreNetProd (Azure SQL) is authoritative.

This stub is provenance only — dispatch fails closed at import. Unblocking
requires a reviewed T-SQL port and re-registration.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.

RUNBOOK_ID = "RB-BLOCK07-CANONICAL-VERIFY-001"

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; "
    "this script is provenance only and cannot run."
)
