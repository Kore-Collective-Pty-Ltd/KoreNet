"""RETIRED compatibility shim — PostgreSQL persistence layer is gone.

Epic #7978: Postgres is retired; Azure SQL / SQL Server is the only
relational backend. This module survives only so that legacy import paths
(``from korenet_infrastructure.persistence.pg_database import
KoreNetPGDatabase, get_database``) keep resolving while callers migrate.

All names below delegate to :mod:`korenet_infrastructure.persistence.sql_database`
(the Azure SQL implementation, ``KoreNetSqlDatabase``). There is no the retired driver
code path, no ``KORENET_PG_*`` / ``POSTGRES_*`` env-var read, and no
PostgreSQL DDL left in this file — importing it cannot reach a Postgres
driver or a Postgres server.

New code must import from ``sql_database`` directly.
"""

from __future__ import annotations

from korenet_infrastructure.persistence.sql_database import (
    DB_AUTH,
    DB_CRM,
    DB_ENTITIES,
    DB_FABRIC,
    DB_FX,
    DB_MONITORING,
    DB_ONBOARDING,
    DB_PERSISTENCE,
    DB_SWIFT,
    DB_TOPOLOGY,
    KoreNetSqlDatabase,
    get_database,
)

# Back-compat alias: the retired class name resolves to the Azure SQL
# implementation. ``is_pg``/``backend`` callers should migrate to
# ``is_sql``/``KoreNetSqlDatabase``; the alias exists so stale imports do not
# explode, not to keep a Postgres backend alive.
KoreNetPGDatabase = KoreNetSqlDatabase

# ``backend`` used to return the retired provider when live; the SQL twin reports
# "azure_sql". Introspection helpers kept for parity with the old module
# surface.
PG_CONNECTION_STRING = ""  # retired: never populated; SQL envs own resolution

__all__ = [
    "KoreNetPGDatabase",
    "KoreNetSqlDatabase",
    "get_database",
    "PG_CONNECTION_STRING",
    "DB_FABRIC",
    "DB_PERSISTENCE",
    "DB_ONBOARDING",
    "DB_TOPOLOGY",
    "DB_SWIFT",
    "DB_MONITORING",
    "DB_FX",
    "DB_AUTH",
    "DB_CRM",
    "DB_ENTITIES",
]
