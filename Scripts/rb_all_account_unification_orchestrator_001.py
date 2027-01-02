#!/usr/bin/env python3
"""RETIRED: PostgreSQL-era tool.

RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001 is retired fail-closed pending a reviewed port to
KoreNetProd (Azure SQL) is authoritative persistence (Epic #7978).
The original implementation is preserved at retired/pg-scripts/ for
provenance only and cannot run: the korenetprog PostgreSQL estate is
retired. The SQL/executor-native successor is registered in
Tools/runbook-executor (see scriptRunbookRegistry.ts).
"""

RUNBOOK_ID = "RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001"

raise RuntimeError(
    f"{RUNBOOK_ID} retired: KoreNetProd (Azure SQL) is authoritative; "
    "the PostgreSQL-era implementation cannot run (provenance only)"
)
