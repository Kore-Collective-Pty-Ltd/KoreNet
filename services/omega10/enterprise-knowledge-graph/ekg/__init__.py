"""KoreNet Omega 10 — Enterprise Knowledge Graph (EKG).

A read-only, fail-closed unified knowledge graph over KoreNet operational and
business entities: services, corridors, banks/counterparties, agents,
settlements, incidents, and the relationships between them. EKG projects
upstream observability into a queryable graph and exposes:

  * Node + neighbourhood retrieval
  * Depth-limited traversal and shortest-path finding
  * Type-filtered subgraphs
  * Deterministic semantic search (keyword + optional embeddings)
  * Master entity resolution (canonical de-duplication)

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * EKG is READ-ONLY. It stores projections of upstream truth; it never mutates
    settlement/ledger/cluster state and executes nothing.
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-enterprise-knowledge-graph"
