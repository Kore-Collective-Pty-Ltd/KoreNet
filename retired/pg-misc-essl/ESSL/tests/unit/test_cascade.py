<<<<<<< origin/main
"""Unit tests for cascade simulation engine (pure function tests)."""

from __future__ import annotations

import pytest
from services.simulation_service.app.workers.cascade import (
    _build_adjacency,
    _run_single_cascade,
)


class TestBuildAdjacency:
    def test_empty_edges(self) -> None:
        adj = _build_adjacency([])
        assert adj == {}

    def test_single_edge(self) -> None:
        edges = [
            {
                "source": "A",
                "target": "B",
                "strength": 0.8,
                "lag_time": 1,
                "substitutability": 0.3,
                "dependency_type": "credit",
            }
        ]
        adj = _build_adjacency(edges)
        assert "A" in adj
        assert len(adj["A"]) == 1
        assert adj["A"][0]["target"] == "B"

    def test_multiple_edges(self) -> None:
        edges = [
            {
                "source": "A",
                "target": "B",
                "strength": 0.8,
                "lag_time": 1,
                "substitutability": 0.3,
                "dependency_type": "credit",
            },
            {
                "source": "A",
                "target": "C",
                "strength": 0.6,
                "lag_time": 2,
                "substitutability": 0.5,
                "dependency_type": "supply",
            },
            {
                "source": "B",
                "target": "C",
                "strength": 0.7,
                "lag_time": 1,
                "substitutability": 0.2,
                "dependency_type": "energy",
            },
        ]
        adj = _build_adjacency(edges)
        assert len(adj["A"]) == 2
        assert len(adj["B"]) == 1


class TestRunSingleCascade:
    def _make_nodes(self) -> dict:
        return {
            "A": {
                "id": "A",
                "type": "reservoir",
                "name": "Node A",
                "buffer_capacity": 0.3,
                "failure_threshold": 0.8,
                "region": "test",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            },
            "B": {
                "id": "B",
                "type": "farm",
                "name": "Node B",
                "buffer_capacity": 0.2,
                "failure_threshold": 0.7,
                "region": "test",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            },
            "C": {
                "id": "C",
                "type": "bank",
                "name": "Node C",
                "buffer_capacity": 0.5,
                "failure_threshold": 0.9,
                "region": "test",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            },
        }

    def _make_edges(self) -> list:
        return [
            {
                "source": "A",
                "target": "B",
                "strength": 0.9,
                "lag_time": 1,
                "substitutability": 0.2,
                "dependency_type": "water",
            },
            {
                "source": "B",
                "target": "C",
                "strength": 0.7,
                "lag_time": 1,
                "substitutability": 0.3,
                "dependency_type": "supply",
            },
        ]

    def test_no_shocks(self) -> None:
        result = _run_single_cascade(self._make_nodes(), self._make_edges(), {}, 10)
        assert result["total_failures"] == 0
        assert result["failure_rate"] == 0.0

    def test_single_shock_below_threshold(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 0.5}, 10
        )
        assert result["total_failures"] == 0

    def test_single_shock_above_threshold(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 0.9}, 10
        )
        assert result["total_failures"] >= 1
        assert len(result["failure_timeline"]) >= 1
        assert result["failure_timeline"][0]["entity_id"] == "A"

    def test_cascade_propagation(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 1.0}, 20
        )
        assert result["total_failures"] >= 1
        assert result["total_entities"] == 3
        timeline_ids = [e["entity_id"] for e in result["failure_timeline"]]
        assert "A" in timeline_ids

    def test_result_structure(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 1.0}, 10
        )
        assert "total_steps" in result
        assert "failed_entities" in result
        assert "failure_timeline" in result
        assert "cascade_speed" in result
        assert "top_paths" in result
        assert "total_failures" in result
        assert "total_entities" in result
        assert "failure_rate" in result

    def test_empty_graph(self) -> None:
        result = _run_single_cascade({}, [], {}, 10)
        assert result["total_failures"] == 0
        assert result["total_entities"] == 0
=======
"""Unit tests for cascade simulation engine (pure function tests)."""

from __future__ import annotations

import pytest
from services.simulation_service.app.workers.cascade import (
    _build_adjacency,
    _run_single_cascade,
)


class TestBuildAdjacency:
    def test_empty_edges(self) -> None:
        adj = _build_adjacency([])
        assert adj == {}

    def test_single_edge(self) -> None:
        edges = [
            {
                "source": "A",
                "target": "B",
                "strength": 0.8,
                "lag_time": 1,
                "substitutability": 0.3,
                "dependency_type": "credit",
            }
        ]
        adj = _build_adjacency(edges)
        assert "A" in adj
        assert len(adj["A"]) == 1
        assert adj["A"][0]["target"] == "B"

    def test_multiple_edges(self) -> None:
        edges = [
            {
                "source": "A",
                "target": "B",
                "strength": 0.8,
                "lag_time": 1,
                "substitutability": 0.3,
                "dependency_type": "credit",
            },
            {
                "source": "A",
                "target": "C",
                "strength": 0.6,
                "lag_time": 2,
                "substitutability": 0.5,
                "dependency_type": "supply",
            },
            {
                "source": "B",
                "target": "C",
                "strength": 0.7,
                "lag_time": 1,
                "substitutability": 0.2,
                "dependency_type": "energy",
            },
        ]
        adj = _build_adjacency(edges)
        assert len(adj["A"]) == 2
        assert len(adj["B"]) == 1


class TestRunSingleCascade:
    def _make_nodes(self) -> dict:
        return {
            "A": {
                "id": "A",
                "type": "reservoir",
                "name": "Node A",
                "buffer_capacity": 0.3,
                "failure_threshold": 0.8,
                "region": "test",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            },
            "B": {
                "id": "B",
                "type": "farm",
                "name": "Node B",
                "buffer_capacity": 0.2,
                "failure_threshold": 0.7,
                "region": "test",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            },
            "C": {
                "id": "C",
                "type": "bank",
                "name": "Node C",
                "buffer_capacity": 0.5,
                "failure_threshold": 0.9,
                "region": "test",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            },
        }

    def _make_edges(self) -> list:
        return [
            {
                "source": "A",
                "target": "B",
                "strength": 0.9,
                "lag_time": 1,
                "substitutability": 0.2,
                "dependency_type": "water",
            },
            {
                "source": "B",
                "target": "C",
                "strength": 0.7,
                "lag_time": 1,
                "substitutability": 0.3,
                "dependency_type": "supply",
            },
        ]

    def test_no_shocks(self) -> None:
        result = _run_single_cascade(self._make_nodes(), self._make_edges(), {}, 10)
        assert result["total_failures"] == 0
        assert result["failure_rate"] == 0.0

    def test_single_shock_below_threshold(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 0.5}, 10
        )
        assert result["total_failures"] == 0

    def test_single_shock_above_threshold(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 0.9}, 10
        )
        assert result["total_failures"] >= 1
        assert len(result["failure_timeline"]) >= 1
        assert result["failure_timeline"][0]["entity_id"] == "A"

    def test_cascade_propagation(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 1.0}, 20
        )
        assert result["total_failures"] >= 1
        assert result["total_entities"] == 3
        timeline_ids = [e["entity_id"] for e in result["failure_timeline"]]
        assert "A" in timeline_ids

    def test_result_structure(self) -> None:
        result = _run_single_cascade(
            self._make_nodes(), self._make_edges(), {"A": 1.0}, 10
        )
        assert "total_steps" in result
        assert "failed_entities" in result
        assert "failure_timeline" in result
        assert "cascade_speed" in result
        assert "top_paths" in result
        assert "total_failures" in result
        assert "total_entities" in result
        assert "failure_rate" in result

    def test_empty_graph(self) -> None:
        result = _run_single_cascade({}, [], {}, 10)
        assert result["total_failures"] == 0
        assert result["total_entities"] == 0
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
