"""Centralized configuration loaded from environment variables."""

from __future__ import annotations

import os
<<<<<<< origin/main
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings

=======
import re
from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings

# PostgreSQL is retired (owner directive): ESSL persists to Azure SQL only.
DEFAULT_SQL_ODBC_DRIVER = "ODBC Driver 18 for SQL Server"

# Schemes / keyword shapes of retired PostgreSQL connection strings. They are
# rejected outright so a stale value can never silently repoint ESSL at PG.
_RETIRED_PG_CONNSTR = re.compile(r"(?i)^\s*(postgres(ql)?(\+\w+)?://|host\s*=\S*\s+\S)")

# ADO.NET keyword -> ODBC Driver 18 keyword.
_ADO_TO_ODBC_KEYS = {
    "server": "Server",
    "data source": "Server",
    "address": "Server",
    "addr": "Server",
    "network address": "Server",
    "database": "Database",
    "initial catalog": "Database",
    "user id": "UID",
    "userid": "UID",
    "user": "UID",
    "uid": "UID",
    "password": "PWD",
    "pwd": "PWD",
    "encrypt": "Encrypt",
    "trustservercertificate": "TrustServerCertificate",
    "trust server certificate": "TrustServerCertificate",
    "authentication": "Authentication",
    "connection timeout": "Connection Timeout",
    "connect timeout": "Connection Timeout",
    "hostnameincertificate": "HostNameInCertificate",
    "host name in certificate": "HostNameInCertificate",
}


def to_odbc_connection_string(raw: str, driver: str = DEFAULT_SQL_ODBC_DRIVER) -> str:
    """Normalise an Azure SQL connection string to ODBC Driver 18 form.

    Accepts an ODBC string (``Driver=...``; returned unchanged) or an ADO.NET
    string (``Server=tcp:x.database.windows.net,1433;Database=...;...``).
    Fails closed on empty input and on retired PostgreSQL URLs / libpq strings.
    """
    value = (raw or "").strip()
    if not value:
        raise RuntimeError(
            "KORENET_SQL_CONNECTION_STRING must be set; no default credentials are permitted"
        )
    if _RETIRED_PG_CONNSTR.match(value):
        raise RuntimeError(
            "PostgreSQL connection strings are not supported (PostgreSQL is retired); "
            "set KORENET_SQL_CONNECTION_STRING to an Azure SQL connection string"
        )
    if re.match(r"(?i)^\s*(driver|dsn)\s*=", value):
        return value

    parts: list[str] = [f"Driver={{{driver}}}"]
    for chunk in value.split(";"):
        if "=" not in chunk:
            continue
        key, _, val = chunk.partition("=")
        odbc_key = _ADO_TO_ODBC_KEYS.get(key.strip().lower())
        if odbc_key is None:
            continue
        val = val.strip()
        if odbc_key == "Authentication":
            # ADO "Active Directory Managed Identity" / "Active Directory MSI"
            # -> ODBC "ActiveDirectoryMsi"; other modes drop the spaces
            # ("Active Directory Service Principal" -> "ActiveDirectoryServicePrincipal").
            val = re.sub(r"\s+", "", val)
            if val.lower() in ("activedirectorymanagedidentity", "activedirectorymsi"):
                val = "ActiveDirectoryMsi"
        parts.append(f"{odbc_key}={val}")
    if not any(p.startswith("Server=") for p in parts):
        raise RuntimeError("Azure SQL connection string has no Server / Data Source")
    if not any(p.startswith("Encrypt=") for p in parts):
        parts.append("Encrypt=yes")
    return ";".join(parts)

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

class Settings(BaseSettings):
    model_config = {"env_prefix": "", "case_sensitive": False}

    essl_env: str = Field(default="development")
    essl_log_level: str = Field(default="INFO")
    essl_log_format: str = Field(default="json")

    jwt_secret: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expiry_minutes: int = Field(default=60)

<<<<<<< origin/main
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5432)
    postgres_user: str = Field(default="essl")
    postgres_password: str = Field(default="")
    postgres_db: str = Field(default="essl")
=======
    # Azure SQL (ADO.NET or ODBC form). Never defaulted: an unset value makes
    # sql_dsn / sql_dsn_sync fail closed instead of guessing credentials.
    sql_connection_string: str = Field(
        default="",
        validation_alias=AliasChoices(
            "KORENET_SQL_CONNECTION_STRING",
            "SQL_CONNECTION_STRING",
            "sql_connection_string",
        ),
    )
    sql_odbc_driver: str = Field(default=DEFAULT_SQL_ODBC_DRIVER)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    neo4j_uri: str = Field(default="bolt://localhost:7687")
    neo4j_user: str = Field(default="neo4j")
    neo4j_password: str = Field(default="")

    redis_url: str = Field(
        default="redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False/0"
    )

    kafka_bootstrap_servers: str = Field(default="localhost:9092")
    kafka_topic_signals: str = Field(default="essl.signals")
    kafka_topic_events: str = Field(default="essl.events")
    event_bus_type: str = Field(default="kafka")

    minio_endpoint: str = Field(default="localhost:9000")
    minio_access_key: str = Field(default="")
    minio_secret_key: str = Field(default="")
    minio_bucket: str = Field(default="essl-artifacts")
    minio_use_ssl: bool = Field(default=False)

    service_port: int = Field(default=8000)

    graph_service_url: str = Field(default="http://localhost:8001")
    ingestion_service_url: str = Field(default="http://localhost:8002")
    simulation_service_url: str = Field(default="http://localhost:8003")
    scoring_service_url: str = Field(default="http://localhost:8004")

    otel_exporter: str = Field(default="console")
    otel_service_name: str = Field(default="essl")

    monte_carlo_iterations: int = Field(default=200)
    cascade_max_steps: int = Field(default=50)

    azure_key_vault_url: str = Field(default="")
    azure_storage_account: str = Field(default="")
    azure_storage_container: str = Field(default="essl-artifacts")
    appinsights_connection_string: str = Field(default="")

    @property
<<<<<<< origin/main
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def postgres_dsn_sync(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )
=======
    def sql_odbc_connection_string(self) -> str:
        return to_odbc_connection_string(self.sql_connection_string, self.sql_odbc_driver)

    @property
    def sql_dsn(self) -> str:
        """Async SQLAlchemy URL (``mssql+aioodbc``) for Azure SQL."""
        return f"mssql+aioodbc:///?odbc_connect={quote_plus(self.sql_odbc_connection_string)}"

    @property
    def sql_dsn_sync(self) -> str:
        """Sync SQLAlchemy URL (``mssql+pyodbc``) for Azure SQL (alembic, tooling)."""
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(self.sql_odbc_connection_string)}"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    @property
    def is_production(self) -> bool:
        return self.essl_env == "production"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
