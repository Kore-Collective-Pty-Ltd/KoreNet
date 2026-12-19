<<<<<<< origin/main
"""Unit tests for configuration."""

from __future__ import annotations

import os

import pytest
from essl_common.config import Settings


class TestSettings:
    def test_default_values(self) -> None:
        settings = Settings()
        assert settings.service_name == "essl"
        assert settings.environment == "development"
        assert settings.postgres_host == "localhost"
        assert settings.postgres_port == 5432
        assert settings.postgres_db == "essl"
        assert settings.neo4j_uri == "bolt://localhost:7687"
        assert settings.redis_host == "localhost"
        assert settings.redis_port == 6379

    def test_postgres_dsn(self) -> None:
        settings = Settings()
        dsn = settings.postgres_dsn
        assert "postgresql+asyncpg" in dsn
        assert "localhost" in dsn
        assert "5432" in dsn

    def test_postgres_dsn_sync(self) -> None:
        settings = Settings()
        dsn = settings.postgres_dsn_sync
        assert "postgresql://" in dsn
        assert "localhost" in dsn

    def test_is_production(self) -> None:
        settings = Settings()
        assert settings.is_production is False

        settings_prod = Settings(environment="production")
        assert settings_prod.is_production is True

    def test_service_ports(self) -> None:
        settings = Settings()
        assert settings.api_gateway_port == 8000
        assert settings.graph_service_port == 8001
        assert settings.ingestion_service_port == 8002
        assert settings.simulation_service_port == 8003
        assert settings.scoring_service_port == 8004
=======
"""Unit tests for configuration."""

from __future__ import annotations

import os

import pytest
from essl_common.config import Settings


class TestSettings:
    def test_default_values(self) -> None:
        settings = Settings()
        assert settings.service_name == "essl"
        assert settings.environment == "development"
        assert settings.postgres_host == "localhost"
        assert settings.postgres_port == 5432
        assert settings.postgres_db == "essl"
        assert settings.neo4j_uri == "bolt://localhost:7687"
        assert settings.redis_host == "localhost"
        assert settings.redis_port == 6379

    def test_postgres_dsn(self) -> None:
        settings = Settings()
        dsn = settings.postgres_dsn
        assert "postgresql+asyncpg" in dsn
        assert "localhost" in dsn
        assert "5432" in dsn

    def test_postgres_dsn_sync(self) -> None:
        settings = Settings()
        dsn = settings.postgres_dsn_sync
        assert "postgresql://" in dsn
        assert "localhost" in dsn

    def test_is_production(self) -> None:
        settings = Settings()
        assert settings.is_production is False

        settings_prod = Settings(environment="production")
        assert settings_prod.is_production is True

    def test_service_ports(self) -> None:
        settings = Settings()
        assert settings.api_gateway_port == 8000
        assert settings.graph_service_port == 8001
        assert settings.ingestion_service_port == 8002
        assert settings.simulation_service_port == 8003
        assert settings.scoring_service_port == 8004
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
