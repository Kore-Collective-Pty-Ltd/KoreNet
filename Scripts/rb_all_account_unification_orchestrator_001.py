#!/usr/bin/env python3
"""RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001 — global fabric account unification.

Retired PostgreSQL-era runbook. The original executor orchestrated
/api/Unify/orchestrator/execute across every onboarded account and verified
accounts_synced coverage against public.linked_bank_accounts. That binding no
longer exists: KoreNetProd (Azure SQL) is authoritative.

This stub is provenance only — dispatch fails closed at import. Unblocking
requires a reviewed T-SQL port of the coverage query and re-registration.
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.

RUNBOOK_ID = "RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001"

raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; "
    "this script is provenance only and cannot run."
)
