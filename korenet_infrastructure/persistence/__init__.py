"""
KoreNet Persistence Layer
PostgreSQL (Azure Flexible Server) -- no SQLite.

Architecture:
- Fabric DB: Shared ledger, audit trail
- Per-module DBs: Persistence, Onboarding, Topology, SWIFT
- Connection string from Azure Key Vault via KORENET_PG_CONNECTION_STRING
- In-memory backend for development/testing when PostgreSQL unavailable
"""

from .pg_database import (
    KoreNetPGDatabase,
    get_database,
)

__all__ = [
    "KoreNetPGDatabase",
    "get_database",
]
