#!/usr/bin/env python3
"""RB-KORENET-OMEGAFINAL-MIGRATION-001 — OmegaFinal ledger structure migration.

Retired PostgreSQL-era runbook. The original executor transformed preserved
PostgreSQL records into OmegaFinal structures (vault_pair, double_entry_journal,
bank_confirmation, instrument_binding, authority_record, corridor_route,
evidence_anchor) per config/blockchain/omegafinal-ledger-target.v1.json. The
PostgreSQL source no longer exists; KoreNetProd (Azure SQL) is authoritative.

This stub is provenance only — dispatch fails closed at import. Any future
migration runbook must source from KoreNetProd via a reviewed T-SQL port.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.

RUNBOOK_ID = "RB-KORENET-OMEGAFINAL-MIGRATION-001"

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; "
    "this script is provenance only and cannot run."
)
