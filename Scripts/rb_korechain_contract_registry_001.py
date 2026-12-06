#!/usr/bin/env python3
"""RB-KORECHAIN-CONTRACT-REGISTRY-001 — repoint contract/registry references after KoreChain reset.

Retired PostgreSQL-era runbook. The original executor performed compare-and-swap
registry updates keyed on information_schema columns. That binding no longer
exists: KoreNetProd (Azure SQL) is authoritative.

This stub is provenance only — dispatch fails closed at import. Unblocking
requires a reviewed T-SQL port and re-registration.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.

RUNBOOK_ID = "RB-KORECHAIN-CONTRACT-REGISTRY-001"

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; "
    "this script is provenance only and cannot run."
)
