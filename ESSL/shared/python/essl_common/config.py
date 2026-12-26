"""Centralized configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_prefix": "", "case_sensitive": False}

    essl_env: str = Field(default="development")
    essl_log_level: str = Field(default="INFO")
    essl_log_format: str = Field(default="json")

    jwt_secret: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expiry_minutes: int = Field(default=60)

    sql_host: str = Field(default="localhost")
    sql_port: int = Field(default=1433)
    sql_user: str = Field(default="essl")
    sql_password: str = Field(default="")
    sql_db: str = Field(default="essl")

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
    def sql_dsn(self) -> str:
        return (
            f"mssql+aioodbc://{self.sql_user}:{self.sql_password}"
            f"@{self.sql_host}:{self.sql_port}/{self.sql_db}"
            "?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes"
        )

    @property
    def sql_dsn_sync(self) -> str:
        return (
            f"mssql+pyodbc://{self.sql_user}:{self.sql_password}"
            f"@{self.sql_host}:{self.sql_port}/{self.sql_db}"
            "?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes"
        )

    @property
    def is_production(self) -> bool:
        return self.essl_env == "production"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
