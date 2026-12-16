#!/usr/bin/env python3
"""RB-KORENET-DATA-PRESERVE-001 — pre-reset preservation of chain-coupled KoreNet data.

Retired PostgreSQL-era runbook. The original executor exported every
chain-coupled record (contract addresses, chain ids, tx hashes, wallet
pairings, anchors) plus integrity digests of vault/ledger tables from the
retired PostgreSQL store ahead of RB-KORECHAIN-GENESIS-RESET-001. The PostgreSQL
source no longer exists; KoreNetProd (Azure SQL) is authoritative.

This stub is provenance only — dispatch fails closed at import. Any future
preservation runbook must target KoreNetProd via a reviewed T-SQL port.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.

RUNBOOK_ID = "RB-KORENET-DATA-PRESERVE-001"

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; "
    "this script is provenance only and cannot run."
)
