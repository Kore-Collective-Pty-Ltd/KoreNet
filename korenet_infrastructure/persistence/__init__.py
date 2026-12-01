"""
KoreNet Persistence Layer
Azure SQL (KoreNetProd) -- no PostgreSQL, no SQLite.

Architecture:
- Single consolidated Azure SQL database (KoreNetProd)
- Per-domain schemas: fabric, persistence, onboarding, topology,
  swift, auth, crm, entities, ...
- Connection string via KORENET_SQL_CONNECTION_STRING /
  AZURE_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING
- In-memory backend for development/testing when Azure SQL unavailable
"""

from .sql_database import (
    KoreNetSqlDatabase,
    get_database,
)

__all__ = [
    "KoreNetSqlDatabase",
    "get_database",
]
