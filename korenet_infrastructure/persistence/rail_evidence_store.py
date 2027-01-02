"""Compatibility entry point for the canonical Azure SQL evidence store."""

from .sql_database import KoreNetSqlDatabase


class RailEvidenceSqlStore(KoreNetSqlDatabase):
    """Use the existing monitoring schema and its fail-closed connection policy."""

    def __init__(
        self, schema: str = "monitoring", *, connection_string: str = ""
    ) -> None:
        super().__init__(connection_string=connection_string, database=schema)
