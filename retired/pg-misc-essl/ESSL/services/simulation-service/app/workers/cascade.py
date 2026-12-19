<<<<<<< origin/main
"""Core cascade simulation and Monte Carlo engine.

Implements:
- Stepwise network contagion with time lags
- Node failure when stress >= failure_threshold
- Stress accumulation from upstream failed nodes weighted by edge strength and lag_time
- Monte Carlo randomization of shock parameters
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any

import numpy as np
from essl_common.logging import get_logger
from essl_common.neo4j_client import get_neo4j_driver

logger = get_logger("cascade-engine")


async def _load_graph_data() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    driver = await get_neo4j_driver()
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    async with driver.session() as session:
        node_result = await session.run(
            """
            MATCH (e:Entity)
            RETURN e.id AS id, e.type AS type, e.name AS name,
                   e.buffer_capacity AS buffer_capacity,
                   e.failure_threshold AS failure_threshold,
                   e.region AS region
            """
        )
        async for record in node_result:
            nodes[record["id"]] = {
                "id": record["id"],
                "type": record["type"],
                "name": record["name"],
                "buffer_capacity": record["buffer_capacity"] or 0.5,
                "failure_threshold": record["failure_threshold"] or 1.0,
                "region": record["region"] or "",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            }

        edge_result = await session.run(
            """
            MATCH (s:Entity)-[r:DEPENDS_ON]->(t:Entity)
            RETURN s.id AS source, t.id AS target,
                   r.dependency_type AS dependency_type,
                   r.strength AS strength,
                   r.lag_time AS lag_time,
                   r.substitutability AS substitutability
            """
        )
        async for record in edge_result:
            edges.append(
                {
                    "source": record["source"],
                    "target": record["target"],
                    "dependency_type": record["dependency_type"],
                    "strength": record["strength"] or 0.5,
                    "lag_time": record["lag_time"] or 1,
                    "substitutability": record["substitutability"] or 0.5,
                }
            )

    return nodes, edges


def _build_adjacency(
    edges: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    adj: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for edge in edges:
        adj[edge["source"]].append(edge)
    return adj


def _run_single_cascade(
    nodes_template: dict[str, dict[str, Any]],
    edges: list[dict[str, Any]],
    initial_shocks: dict[str, float],
    max_steps: int,
) -> dict[str, Any]:
    import copy

    nodes = copy.deepcopy(nodes_template)
    adj = _build_adjacency(edges)

    for entity_id, shock in initial_shocks.items():
        if entity_id in nodes:
            nodes[entity_id]["stress"] = shock

    failure_timeline: list[dict[str, Any]] = []
    failed_set: set[str] = set()
    failure_paths: list[list[str]] = []

    for entity_id, node in nodes.items():
        if node["stress"] >= node["failure_threshold"]:
            node["failed"] = True
            node["failed_at_step"] = 0
            failed_set.add(entity_id)
            failure_timeline.append(
                {
                    "step": 0,
                    "entity_id": entity_id,
                    "entity_name": node["name"],
                    "entity_type": node["type"],
                    "stress": node["stress"],
                    "threshold": node["failure_threshold"],
                    "cause": "initial_shock",
                }
            )

    for step in range(1, max_steps + 1):
        new_failures: list[str] = []

        for failed_id in list(failed_set):
            if failed_id not in adj:
                continue
            for edge in adj[failed_id]:
                target_id = edge["target"]
                if target_id not in nodes or nodes[target_id]["failed"]:
                    continue

                if edge["lag_time"] > 0:
                    source_node = nodes[failed_id]
                    steps_since_failure = step - source_node["failed_at_step"]
                    if steps_since_failure < edge["lag_time"]:
                        continue

                stress_transfer = edge["strength"] * (
                    1 - edge["substitutability"] * 0.5
                )
                buffer_reduction = nodes[target_id]["buffer_capacity"] * 0.1
                net_stress = max(0, stress_transfer - buffer_reduction)
                nodes[target_id]["stress"] += net_stress

                if (
                    nodes[target_id]["stress"] >= nodes[target_id]["failure_threshold"]
                    and not nodes[target_id]["failed"]
                ):
                    nodes[target_id]["failed"] = True
                    nodes[target_id]["failed_at_step"] = step
                    new_failures.append(target_id)
                    failure_timeline.append(
                        {
                            "step": step,
                            "entity_id": target_id,
                            "entity_name": nodes[target_id]["name"],
                            "entity_type": nodes[target_id]["type"],
                            "stress": nodes[target_id]["stress"],
                            "threshold": nodes[target_id]["failure_threshold"],
                            "cause": f"cascade_from_{failed_id}",
                            "edge_strength": edge["strength"],
                            "dependency_type": edge["dependency_type"],
                        }
                    )
                    failure_paths.append([failed_id, target_id])

        failed_set.update(new_failures)

        if not new_failures:
            break

    total_entities = len(nodes)
    total_failures = len(failed_set)
    last_step = max((ft["step"] for ft in failure_timeline), default=0)
    cascade_speed = total_failures / max(last_step, 1) if total_failures > 0 else 0.0

    failed_entities = []
    for eid in failed_set:
        node = nodes[eid]
        failed_entities.append(
            {
                "entity_id": eid,
                "entity_name": node["name"],
                "entity_type": node["type"],
                "stress": node["stress"],
                "failed_at_step": node["failed_at_step"],
            }
        )
    failed_entities.sort(key=lambda x: x["failed_at_step"])

    top_paths = failure_paths[:20]

    return {
        "total_steps": last_step,
        "failed_entities": failed_entities,
        "failure_timeline": failure_timeline,
        "cascade_speed": round(cascade_speed, 4),
        "top_paths": top_paths,
        "total_failures": total_failures,
        "total_entities": total_entities,
        "failure_rate": round(total_failures / max(total_entities, 1), 4),
    }


async def run_cascade_simulation(
    project_id: str,
    initial_shocks: dict[str, float],
    max_steps: int = 50,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    nodes, edges = await _load_graph_data()

    if not nodes:
        return {
            "total_steps": 0,
            "failed_entities": [],
            "failure_timeline": [],
            "cascade_speed": 0.0,
            "top_paths": [],
            "total_failures": 0,
            "total_entities": 0,
            "failure_rate": 0.0,
        }

    result = _run_single_cascade(nodes, edges, initial_shocks, max_steps)
    logger.info(
        "Cascade simulation completed",
        project_id=project_id,
        total_failures=result["total_failures"],
        total_entities=result["total_entities"],
    )
    return result


async def run_monte_carlo_simulation(
    project_id: str,
    initial_shocks: dict[str, float],
    shock_ranges: dict[str, list[float]],
    iterations: int = 200,
    max_steps: int = 50,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    nodes, edges = await _load_graph_data()

    if not nodes:
        return {
            "iterations": iterations,
            "p50_failures": 0.0,
            "p95_failures": 0.0,
            "p99_failures": 0.0,
            "mean_failures": 0.0,
            "std_failures": 0.0,
            "min_failures": 0,
            "max_failures": 0,
            "p50_cascade_speed": 0.0,
            "p95_cascade_speed": 0.0,
            "failure_distribution": {},
            "most_vulnerable": [],
            "confidence_interval_95": [0.0, 0.0],
        }

    all_failures: list[int] = []
    all_speeds: list[float] = []
    entity_failure_count: dict[str, int] = defaultdict(int)

    for i in range(iterations):
        iter_shocks = dict(initial_shocks)

        for entity_id, shock_range in shock_ranges.items():
            if len(shock_range) >= 2:
                min_shock, max_shock = shock_range[0], shock_range[1]
                iter_shocks[entity_id] = random.uniform(min_shock, max_shock)

        for entity_id in iter_shocks:
            noise = random.gauss(0, 0.05)
            iter_shocks[entity_id] = max(0, min(2.0, iter_shocks[entity_id] + noise))

        result = _run_single_cascade(nodes, edges, iter_shocks, max_steps)

        all_failures.append(result["total_failures"])
        all_speeds.append(result["cascade_speed"])

        for fe in result["failed_entities"]:
            entity_failure_count[fe["entity_id"]] += 1

    failures_arr = np.array(all_failures, dtype=np.float64)
    speeds_arr = np.array(all_speeds, dtype=np.float64)

    mean_f = float(np.mean(failures_arr))
    std_f = float(np.std(failures_arr))
    ci_lower = mean_f - 1.96 * std_f / np.sqrt(iterations)
    ci_upper = mean_f + 1.96 * std_f / np.sqrt(iterations)

    failure_dist: dict[str, int] = {}
    for count in all_failures:
        bucket = str(count)
        failure_dist[bucket] = failure_dist.get(bucket, 0) + 1

    most_vulnerable = sorted(
        [
            {
                "entity_id": eid,
                "entity_name": nodes[eid]["name"] if eid in nodes else eid,
                "entity_type": nodes[eid]["type"] if eid in nodes else "unknown",
                "failure_frequency": count / iterations,
                "failure_count": count,
            }
            for eid, count in entity_failure_count.items()
        ],
        key=lambda x: x["failure_frequency"],
        reverse=True,
    )[:20]

    mc_result = {
        "iterations": iterations,
        "p50_failures": float(np.percentile(failures_arr, 50)),
        "p95_failures": float(np.percentile(failures_arr, 95)),
        "p99_failures": float(np.percentile(failures_arr, 99)),
        "mean_failures": round(mean_f, 2),
        "std_failures": round(std_f, 2),
        "min_failures": int(np.min(failures_arr)),
        "max_failures": int(np.max(failures_arr)),
        "p50_cascade_speed": round(float(np.percentile(speeds_arr, 50)), 4),
        "p95_cascade_speed": round(float(np.percentile(speeds_arr, 95)), 4),
        "failure_distribution": failure_dist,
        "most_vulnerable": most_vulnerable,
        "confidence_interval_95": [round(ci_lower, 2), round(ci_upper, 2)],
    }

    logger.info(
        "Monte Carlo simulation completed",
        project_id=project_id,
        iterations=iterations,
        mean_failures=mc_result["mean_failures"],
        p95_failures=mc_result["p95_failures"],
    )
    return mc_result
=======
"""Core cascade simulation and Monte Carlo engine.

Implements:
- Stepwise network contagion with time lags
- Node failure when stress >= failure_threshold
- Stress accumulation from upstream failed nodes weighted by edge strength and lag_time
- Monte Carlo randomization of shock parameters
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any

import numpy as np
from essl_common.logging import get_logger
from essl_common.neo4j_client import get_neo4j_driver

logger = get_logger("cascade-engine")


async def _load_graph_data() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    driver = await get_neo4j_driver()
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    async with driver.session() as session:
        node_result = await session.run(
            """
            MATCH (e:Entity)
            RETURN e.id AS id, e.type AS type, e.name AS name,
                   e.buffer_capacity AS buffer_capacity,
                   e.failure_threshold AS failure_threshold,
                   e.region AS region
            """
        )
        async for record in node_result:
            nodes[record["id"]] = {
                "id": record["id"],
                "type": record["type"],
                "name": record["name"],
                "buffer_capacity": record["buffer_capacity"] or 0.5,
                "failure_threshold": record["failure_threshold"] or 1.0,
                "region": record["region"] or "",
                "stress": 0.0,
                "failed": False,
                "failed_at_step": -1,
            }

        edge_result = await session.run(
            """
            MATCH (s:Entity)-[r:DEPENDS_ON]->(t:Entity)
            RETURN s.id AS source, t.id AS target,
                   r.dependency_type AS dependency_type,
                   r.strength AS strength,
                   r.lag_time AS lag_time,
                   r.substitutability AS substitutability
            """
        )
        async for record in edge_result:
            edges.append(
                {
                    "source": record["source"],
                    "target": record["target"],
                    "dependency_type": record["dependency_type"],
                    "strength": record["strength"] or 0.5,
                    "lag_time": record["lag_time"] or 1,
                    "substitutability": record["substitutability"] or 0.5,
                }
            )

    return nodes, edges


def _build_adjacency(
    edges: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    adj: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for edge in edges:
        adj[edge["source"]].append(edge)
    return adj


def _run_single_cascade(
    nodes_template: dict[str, dict[str, Any]],
    edges: list[dict[str, Any]],
    initial_shocks: dict[str, float],
    max_steps: int,
) -> dict[str, Any]:
    import copy

    nodes = copy.deepcopy(nodes_template)
    adj = _build_adjacency(edges)

    for entity_id, shock in initial_shocks.items():
        if entity_id in nodes:
            nodes[entity_id]["stress"] = shock

    failure_timeline: list[dict[str, Any]] = []
    failed_set: set[str] = set()
    failure_paths: list[list[str]] = []

    for entity_id, node in nodes.items():
        if node["stress"] >= node["failure_threshold"]:
            node["failed"] = True
            node["failed_at_step"] = 0
            failed_set.add(entity_id)
            failure_timeline.append(
                {
                    "step": 0,
                    "entity_id": entity_id,
                    "entity_name": node["name"],
                    "entity_type": node["type"],
                    "stress": node["stress"],
                    "threshold": node["failure_threshold"],
                    "cause": "initial_shock",
                }
            )

    for step in range(1, max_steps + 1):
        new_failures: list[str] = []

        for failed_id in list(failed_set):
            if failed_id not in adj:
                continue
            for edge in adj[failed_id]:
                target_id = edge["target"]
                if target_id not in nodes or nodes[target_id]["failed"]:
                    continue

                if edge["lag_time"] > 0:
                    source_node = nodes[failed_id]
                    steps_since_failure = step - source_node["failed_at_step"]
                    if steps_since_failure < edge["lag_time"]:
                        continue

                stress_transfer = edge["strength"] * (
                    1 - edge["substitutability"] * 0.5
                )
                buffer_reduction = nodes[target_id]["buffer_capacity"] * 0.1
                net_stress = max(0, stress_transfer - buffer_reduction)
                nodes[target_id]["stress"] += net_stress

                if (
                    nodes[target_id]["stress"] >= nodes[target_id]["failure_threshold"]
                    and not nodes[target_id]["failed"]
                ):
                    nodes[target_id]["failed"] = True
                    nodes[target_id]["failed_at_step"] = step
                    new_failures.append(target_id)
                    failure_timeline.append(
                        {
                            "step": step,
                            "entity_id": target_id,
                            "entity_name": nodes[target_id]["name"],
                            "entity_type": nodes[target_id]["type"],
                            "stress": nodes[target_id]["stress"],
                            "threshold": nodes[target_id]["failure_threshold"],
                            "cause": f"cascade_from_{failed_id}",
                            "edge_strength": edge["strength"],
                            "dependency_type": edge["dependency_type"],
                        }
                    )
                    failure_paths.append([failed_id, target_id])

        failed_set.update(new_failures)

        if not new_failures:
            break

    total_entities = len(nodes)
    total_failures = len(failed_set)
    last_step = max((ft["step"] for ft in failure_timeline), default=0)
    cascade_speed = total_failures / max(last_step, 1) if total_failures > 0 else 0.0

    failed_entities = []
    for eid in failed_set:
        node = nodes[eid]
        failed_entities.append(
            {
                "entity_id": eid,
                "entity_name": node["name"],
                "entity_type": node["type"],
                "stress": node["stress"],
                "failed_at_step": node["failed_at_step"],
            }
        )
    failed_entities.sort(key=lambda x: x["failed_at_step"])

    top_paths = failure_paths[:20]

    return {
        "total_steps": last_step,
        "failed_entities": failed_entities,
        "failure_timeline": failure_timeline,
        "cascade_speed": round(cascade_speed, 4),
        "top_paths": top_paths,
        "total_failures": total_failures,
        "total_entities": total_entities,
        "failure_rate": round(total_failures / max(total_entities, 1), 4),
    }


async def run_cascade_simulation(
    project_id: str,
    initial_shocks: dict[str, float],
    max_steps: int = 50,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    nodes, edges = await _load_graph_data()

    if not nodes:
        return {
            "total_steps": 0,
            "failed_entities": [],
            "failure_timeline": [],
            "cascade_speed": 0.0,
            "top_paths": [],
            "total_failures": 0,
            "total_entities": 0,
            "failure_rate": 0.0,
        }

    result = _run_single_cascade(nodes, edges, initial_shocks, max_steps)
    logger.info(
        "Cascade simulation completed",
        project_id=project_id,
        total_failures=result["total_failures"],
        total_entities=result["total_entities"],
    )
    return result


async def run_monte_carlo_simulation(
    project_id: str,
    initial_shocks: dict[str, float],
    shock_ranges: dict[str, list[float]],
    iterations: int = 200,
    max_steps: int = 50,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    nodes, edges = await _load_graph_data()

    if not nodes:
        return {
            "iterations": iterations,
            "p50_failures": 0.0,
            "p95_failures": 0.0,
            "p99_failures": 0.0,
            "mean_failures": 0.0,
            "std_failures": 0.0,
            "min_failures": 0,
            "max_failures": 0,
            "p50_cascade_speed": 0.0,
            "p95_cascade_speed": 0.0,
            "failure_distribution": {},
            "most_vulnerable": [],
            "confidence_interval_95": [0.0, 0.0],
        }

    all_failures: list[int] = []
    all_speeds: list[float] = []
    entity_failure_count: dict[str, int] = defaultdict(int)

    for i in range(iterations):
        iter_shocks = dict(initial_shocks)

        for entity_id, shock_range in shock_ranges.items():
            if len(shock_range) >= 2:
                min_shock, max_shock = shock_range[0], shock_range[1]
                iter_shocks[entity_id] = random.uniform(min_shock, max_shock)

        for entity_id in iter_shocks:
            noise = random.gauss(0, 0.05)
            iter_shocks[entity_id] = max(0, min(2.0, iter_shocks[entity_id] + noise))

        result = _run_single_cascade(nodes, edges, iter_shocks, max_steps)

        all_failures.append(result["total_failures"])
        all_speeds.append(result["cascade_speed"])

        for fe in result["failed_entities"]:
            entity_failure_count[fe["entity_id"]] += 1

    failures_arr = np.array(all_failures, dtype=np.float64)
    speeds_arr = np.array(all_speeds, dtype=np.float64)

    mean_f = float(np.mean(failures_arr))
    std_f = float(np.std(failures_arr))
    ci_lower = mean_f - 1.96 * std_f / np.sqrt(iterations)
    ci_upper = mean_f + 1.96 * std_f / np.sqrt(iterations)

    failure_dist: dict[str, int] = {}
    for count in all_failures:
        bucket = str(count)
        failure_dist[bucket] = failure_dist.get(bucket, 0) + 1

    most_vulnerable = sorted(
        [
            {
                "entity_id": eid,
                "entity_name": nodes[eid]["name"] if eid in nodes else eid,
                "entity_type": nodes[eid]["type"] if eid in nodes else "unknown",
                "failure_frequency": count / iterations,
                "failure_count": count,
            }
            for eid, count in entity_failure_count.items()
        ],
        key=lambda x: x["failure_frequency"],
        reverse=True,
    )[:20]

    mc_result = {
        "iterations": iterations,
        "p50_failures": float(np.percentile(failures_arr, 50)),
        "p95_failures": float(np.percentile(failures_arr, 95)),
        "p99_failures": float(np.percentile(failures_arr, 99)),
        "mean_failures": round(mean_f, 2),
        "std_failures": round(std_f, 2),
        "min_failures": int(np.min(failures_arr)),
        "max_failures": int(np.max(failures_arr)),
        "p50_cascade_speed": round(float(np.percentile(speeds_arr, 50)), 4),
        "p95_cascade_speed": round(float(np.percentile(speeds_arr, 95)), 4),
        "failure_distribution": failure_dist,
        "most_vulnerable": most_vulnerable,
        "confidence_interval_95": [round(ci_lower, 2), round(ci_upper, 2)],
    }

    logger.info(
        "Monte Carlo simulation completed",
        project_id=project_id,
        iterations=iterations,
        mean_failures=mc_result["mean_failures"],
        p95_failures=mc_result["p95_failures"],
    )
    return mc_result
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
