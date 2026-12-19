<<<<<<< origin/main
"""Unit tests for shared models and schemas."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from essl_common.models import (
    IMPACT_WEIGHTS,
    DependencyCreate,
    DependencyType,
    EntityCreate,
    EntityType,
    HealthResponse,
    RunStatus,
    ScenarioCreate,
    Severity,
    SignalCreate,
    SignalType,
)


class TestEntityType:
    def test_all_types_defined(self) -> None:
        expected = {
            "bank",
            "exchange",
            "insurer",
            "corporation",
            "supplier",
            "datacenter",
            "hospital",
            "grid",
            "utility",
            "reservoir",
            "pipeline",
            "port",
            "farm",
            "government",
            "custom",
        }
        actual = {t.value for t in EntityType}
        assert actual == expected

    def test_impact_weights_cover_all_types(self) -> None:
        for entity_type in EntityType:
            assert (
                entity_type.value in IMPACT_WEIGHTS
            ), f"Missing impact weight for {entity_type.value}"


class TestEntityCreate:
    def test_valid_entity(self) -> None:
        entity = EntityCreate(
            type=EntityType.BANK,
            name="Test Bank",
            region="Southern Africa",
            buffer_capacity=0.5,
            failure_threshold=0.8,
        )
        assert entity.type == EntityType.BANK
        assert entity.name == "Test Bank"
        assert entity.buffer_capacity == 0.5

    def test_defaults(self) -> None:
        entity = EntityCreate(type=EntityType.CUSTOM, name="Test")
        assert entity.buffer_capacity == 0.5
        assert entity.failure_threshold == 1.0
        assert entity.metadata == {}


class TestDependencyCreate:
    def test_valid_dependency(self) -> None:
        dep = DependencyCreate(
            source_entity_id=str(uuid.uuid4()),
            target_entity_id=str(uuid.uuid4()),
            dependency_type="credit_exposure",
            strength=0.8,
            lag_time=2,
            substitutability=0.3,
        )
        assert dep.strength == 0.8
        assert dep.lag_time == 2

    def test_defaults(self) -> None:
        dep = DependencyCreate(
            source_entity_id=str(uuid.uuid4()),
            target_entity_id=str(uuid.uuid4()),
            dependency_type="supply_reliance",
        )
        assert dep.strength == 0.5
        assert dep.lag_time == 1
        assert dep.substitutability == 0.5


class TestSignalCreate:
    def test_valid_signal(self) -> None:
        signal = SignalCreate(
            signal_type=SignalType.MARKET,
            timestamp=datetime.now(timezone.utc),
            value=-0.5,
            unit="z-score",
        )
        assert signal.signal_type == SignalType.MARKET
        assert signal.confidence == 1.0

    def test_confidence_default(self) -> None:
        signal = SignalCreate(
            signal_type=SignalType.CLIMATE,
            timestamp=datetime.now(timezone.utc),
            value=0.3,
        )
        assert signal.confidence == 1.0


class TestScenarioCreate:
    def test_valid_scenario(self) -> None:
        scenario = ScenarioCreate(
            name="Test Scenario",
            description="A test",
            params={"initial_shocks": {"abc": 0.5}},
        )
        assert scenario.name == "Test Scenario"
        assert "initial_shocks" in scenario.params


class TestHealthResponse:
    def test_health_response(self) -> None:
        health = HealthResponse(
            status="ok",
            service="test-service",
            dependencies={"postgres": "ok", "redis": "ok"},
        )
        assert health.status == "ok"
        assert health.dependencies["postgres"] == "ok"
=======
"""Unit tests for shared models and schemas."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from essl_common.models import (
    IMPACT_WEIGHTS,
    DependencyCreate,
    DependencyType,
    EntityCreate,
    EntityType,
    HealthResponse,
    RunStatus,
    ScenarioCreate,
    Severity,
    SignalCreate,
    SignalType,
)


class TestEntityType:
    def test_all_types_defined(self) -> None:
        expected = {
            "bank",
            "exchange",
            "insurer",
            "corporation",
            "supplier",
            "datacenter",
            "hospital",
            "grid",
            "utility",
            "reservoir",
            "pipeline",
            "port",
            "farm",
            "government",
            "custom",
        }
        actual = {t.value for t in EntityType}
        assert actual == expected

    def test_impact_weights_cover_all_types(self) -> None:
        for entity_type in EntityType:
            assert (
                entity_type.value in IMPACT_WEIGHTS
            ), f"Missing impact weight for {entity_type.value}"


class TestEntityCreate:
    def test_valid_entity(self) -> None:
        entity = EntityCreate(
            type=EntityType.BANK,
            name="Test Bank",
            region="Southern Africa",
            buffer_capacity=0.5,
            failure_threshold=0.8,
        )
        assert entity.type == EntityType.BANK
        assert entity.name == "Test Bank"
        assert entity.buffer_capacity == 0.5

    def test_defaults(self) -> None:
        entity = EntityCreate(type=EntityType.CUSTOM, name="Test")
        assert entity.buffer_capacity == 0.5
        assert entity.failure_threshold == 1.0
        assert entity.metadata == {}


class TestDependencyCreate:
    def test_valid_dependency(self) -> None:
        dep = DependencyCreate(
            source_entity_id=str(uuid.uuid4()),
            target_entity_id=str(uuid.uuid4()),
            dependency_type="credit_exposure",
            strength=0.8,
            lag_time=2,
            substitutability=0.3,
        )
        assert dep.strength == 0.8
        assert dep.lag_time == 2

    def test_defaults(self) -> None:
        dep = DependencyCreate(
            source_entity_id=str(uuid.uuid4()),
            target_entity_id=str(uuid.uuid4()),
            dependency_type="supply_reliance",
        )
        assert dep.strength == 0.5
        assert dep.lag_time == 1
        assert dep.substitutability == 0.5


class TestSignalCreate:
    def test_valid_signal(self) -> None:
        signal = SignalCreate(
            signal_type=SignalType.MARKET,
            timestamp=datetime.now(timezone.utc),
            value=-0.5,
            unit="z-score",
        )
        assert signal.signal_type == SignalType.MARKET
        assert signal.confidence == 1.0

    def test_confidence_default(self) -> None:
        signal = SignalCreate(
            signal_type=SignalType.CLIMATE,
            timestamp=datetime.now(timezone.utc),
            value=0.3,
        )
        assert signal.confidence == 1.0


class TestScenarioCreate:
    def test_valid_scenario(self) -> None:
        scenario = ScenarioCreate(
            name="Test Scenario",
            description="A test",
            params={"initial_shocks": {"abc": 0.5}},
        )
        assert scenario.name == "Test Scenario"
        assert "initial_shocks" in scenario.params


class TestHealthResponse:
    def test_health_response(self) -> None:
        health = HealthResponse(
            status="ok",
            service="test-service",
            dependencies={"sql": "ok", "redis": "ok"},
        )
        assert health.status == "ok"
        assert health.dependencies["sql"] == "ok"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
