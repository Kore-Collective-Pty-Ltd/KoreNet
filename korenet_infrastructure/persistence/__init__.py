"""
KoreNet Persistence Layer
PostgreSQL (Azure Flexible Server) + SQLite fallback.

Architecture:
- Fabric DB: Shared ledger, audit trail
- Per-module DBs: Persistence, Onboarding, Topology, SWIFT
- Connection string from Azure Key Vault via KORENET_PG_CONNECTION_STRING
"""

from .database import KoreNetDatabase
from .pg_database import (
    KoreNetPGDatabase,
    get_database,
)

__all__ = [
    "KoreNetDatabase",
    "KoreNetPGDatabase",
    "get_database",
]
