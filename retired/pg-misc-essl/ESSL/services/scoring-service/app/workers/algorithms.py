<<<<<<< origin/main
"""Core scoring algorithms: criticality, fragility, recommendations.

Criticality = degree_centrality * betweenness * (1/substitutability_mean) * impact_weight(type)
Fragility = (exposure * sensitivity) - buffers
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
from essl_common.logging import get_logger
from essl_common.models import IMPACT_WEIGHTS
from essl_common.neo4j_client import get_neo4j_driver

logger = get_logger("scoring-algorithms")

SENSITIVITY_BY_TYPE: dict[str, float] = {
    "bank": 1.4,
    "exchange": 1.3,
    "grid": 1.3,
    "reservoir": 1.2,
    "utility": 1.1,
    "government": 0.8,
    "insurer": 1.2,
    "datacenter": 1.1,
    "hospital": 1.0,
    "pipeline": 1.1,
    "port": 1.0,
    "supplier": 1.0,
    "corporation": 1.0,
    "farm": 0.9,
    "custom": 1.0,
}


async def _load_graph_for_scoring() -> tuple[
    dict[str, dict[str, Any]],
    list[dict[str, Any]],
]:
    driver = await get_neo4j_driver()
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    async with driver.session() as session:
        node_result = await session.run(
            """
            MATCH (e:Entity)
            RETURN e.id AS id, e.type AS type, e.name AS name,
                   e.buffer_capacity AS buffer_capacity,
                   e.failure_threshold AS failure_threshold
            """
        )
        async for record in node_result:
            nodes[record["id"]] = {
                "id": record["id"],
                "type": record["type"] or "custom",
                "name": record["name"] or "",
                "buffer_capacity": record["buffer_capacity"] or 0.5,
                "failure_threshold": record["failure_threshold"] or 1.0,
            }

        edge_result = await session.run(
            """
            MATCH (s:Entity)-[r:DEPENDS_ON]->(t:Entity)
            RETURN s.id AS source, t.id AS target,
                   r.strength AS strength,
                   r.substitutability AS substitutability,
                   r.dependency_type AS dependency_type
            """
        )
        async for record in edge_result:
            edges.append(
                {
                    "source": record["source"],
                    "target": record["target"],
                    "strength": record["strength"] or 0.5,
                    "substitutability": record["substitutability"] or 0.5,
                    "dependency_type": record["dependency_type"] or "custom",
                }
            )

    return nodes, edges


async def compute_criticality_scores() -> list[dict[str, Any]]:
    nodes, edges = await _load_graph_for_scoring()
    if not nodes:
        return []

    out_degree: dict[str, int] = defaultdict(int)
    in_degree: dict[str, int] = defaultdict(int)
    substitutabilities: dict[str, list[float]] = defaultdict(list)

    for edge in edges:
        out_degree[edge["source"]] += 1
        in_degree[edge["target"]] += 1
        substitutabilities[edge["source"]].append(edge["substitutability"])
        substitutabilities[edge["target"]].append(edge["substitutability"])

    total_nodes = len(nodes)
    max_degree = max(
        max(out_degree.values(), default=1),
        max(in_degree.values(), default=1),
        1,
    )

    betweenness_proxy = _compute_betweenness_proxy(nodes, edges)

    results: list[dict[str, Any]] = []
    for node_id, node in nodes.items():
        od = out_degree.get(node_id, 0)
        ind = in_degree.get(node_id, 0)
        degree_cent = (od + ind) / max(2 * max_degree, 1)

        btwn = betweenness_proxy.get(node_id, 0.01)

        subs = substitutabilities.get(node_id, [0.5])
        sub_mean = np.mean(subs) if subs else 0.5
        sub_factor = 1.0 / max(sub_mean, 0.1)

        impact_w = IMPACT_WEIGHTS.get(node["type"], 1.0)

        criticality = degree_cent * btwn * sub_factor * impact_w

        results.append(
            {
                "entity_id": node_id,
                "entity_name": node["name"],
                "entity_type": node["type"],
                "degree_centrality": round(degree_cent, 4),
                "betweenness_proxy": round(btwn, 4),
                "substitutability_mean": round(float(sub_mean), 4),
                "impact_weight": impact_w,
                "criticality_score": round(criticality, 4),
            }
        )

    results.sort(key=lambda x: x["criticality_score"], reverse=True)
    return results


def _compute_betweenness_proxy(
    nodes: dict[str, dict[str, Any]],
    edges: list[dict[str, Any]],
) -> dict[str, float]:
    adj: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        adj[edge["source"]].append(edge["target"])

    betweenness: dict[str, float] = defaultdict(float)
    node_ids = list(nodes.keys())

    sample_size = min(len(node_ids), 50)
    sampled = node_ids[:sample_size]

    for source in sampled:
        visited: set[str] = set()
        queue: list[str] = [source]
        visited.add(source)
        predecessors: dict[str, list[str]] = defaultdict(list)

        while queue:
            current = queue.pop(0)
            for neighbor in adj.get(current, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
                    predecessors[neighbor].append(current)

        for node_id in visited:
            if node_id != source:
                path = []
                current = node_id
                while current != source and predecessors.get(current):
                    path.append(current)
                    current = predecessors[current][0]
                for intermediate in path[1:]:
                    betweenness[intermediate] += 1.0

    max_btw = max(betweenness.values(), default=1.0)
    if max_btw > 0:
        for k in betweenness:
            betweenness[k] /= max_btw

    for node_id in nodes:
        if node_id not in betweenness:
            betweenness[node_id] = 0.01

    return dict(betweenness)


async def compute_fragility_scores(
    stress_multiplier: float = 1.0,
) -> list[dict[str, Any]]:
    nodes, edges = await _load_graph_for_scoring()
    if not nodes:
        return []

    inbound_strengths: dict[str, list[float]] = defaultdict(list)
    for edge in edges:
        inbound_strengths[edge["target"]].append(edge["strength"])

    results: list[dict[str, Any]] = []
    for node_id, node in nodes.items():
        strengths = inbound_strengths.get(node_id, [])
        exposure = sum(strengths) * stress_multiplier if strengths else 0.1

        sensitivity = SENSITIVITY_BY_TYPE.get(node["type"], 1.0)

        buffers = node["buffer_capacity"]

        fragility = (exposure * sensitivity) - buffers
        fragility = max(0, fragility)

        results.append(
            {
                "entity_id": node_id,
                "entity_name": node["name"],
                "entity_type": node["type"],
                "exposure": round(exposure, 4),
                "sensitivity": round(sensitivity, 4),
                "buffers": round(buffers, 4),
                "fragility_score": round(fragility, 4),
            }
        )

    results.sort(key=lambda x: x["fragility_score"], reverse=True)
    return results


async def generate_recommendations() -> list[dict[str, Any]]:
    fragility_scores = await compute_fragility_scores()
    criticality_scores = await compute_criticality_scores()

    crit_map = {c["entity_id"]: c for c in criticality_scores}
    recommendations: list[dict[str, Any]] = []

    rules: list[dict[str, Any]] = [
        {
            "types": ["bank", "exchange", "insurer"],
            "fragility_threshold": 0.5,
            "rec_type": "add_liquidity_lines",
            "desc": "Add emergency liquidity lines or credit facilities to absorb shocks",
            "rationale": "High fragility financial entity needs liquidity buffers to prevent cascade failures",
            "cost": "Medium ($500K-$5M facility fees)",
            "impact": "High - reduces failure probability by 30-50%",
        },
        {
            "types": ["supplier", "corporation", "farm"],
            "fragility_threshold": 0.3,
            "rec_type": "diversify_suppliers",
            "desc": "Diversify supply chain dependencies to reduce single-point-of-failure risk",
            "rationale": "Concentrated supply dependencies create cascade vulnerability",
            "cost": "Medium ($200K-$2M setup costs)",
            "impact": "High - reduces dependency strength by 40-60%",
        },
        {
            "types": ["grid", "utility", "pipeline"],
            "fragility_threshold": 0.4,
            "rec_type": "reinforce_grid_redundancy",
            "desc": "Add redundant infrastructure capacity and backup systems",
            "rationale": "Critical infrastructure needs N+1 redundancy to maintain service during stress",
            "cost": "High ($1M-$50M capital investment)",
            "impact": "Very High - prevents cascading infrastructure failures",
        },
        {
            "types": ["reservoir"],
            "fragility_threshold": 0.3,
            "rec_type": "add_reserves",
            "desc": "Increase water reserve capacity and implement conservation protocols",
            "rationale": "Water dependency creates cross-domain cascade risk during drought scenarios",
            "cost": "High ($5M-$100M infrastructure)",
            "impact": "High - extends resilience window by 2-6 months",
        },
        {
            "types": ["datacenter", "hospital"],
            "fragility_threshold": 0.4,
            "rec_type": "add_backup_systems",
            "desc": "Implement redundant power, cooling, and connectivity systems",
            "rationale": "Critical services require uninterrupted operation during ecosystem stress",
            "cost": "Medium-High ($500K-$10M)",
            "impact": "Very High - ensures continuity during grid/network failures",
        },
        {
            "types": ["government"],
            "fragility_threshold": 0.5,
            "rec_type": "compliance_risk_controls",
            "desc": "Strengthen regulatory compliance and risk monitoring frameworks",
            "rationale": "Government entities propagate regulatory risk across the ecosystem",
            "cost": "Low-Medium ($100K-$1M)",
            "impact": "Medium - reduces regulatory cascade risk by 20-40%",
        },
    ]

    for frag in fragility_scores:
        entity_type = frag["entity_type"]
        fragility = frag["fragility_score"]
        crit = crit_map.get(frag["entity_id"], {})
        criticality = crit.get("criticality_score", 0)

        for rule in rules:
            if (
                entity_type in rule["types"]
                and fragility >= rule["fragility_threshold"]
            ):
                priority = (
                    "critical"
                    if criticality > 0.5 and fragility > 0.7
                    else ("high" if criticality > 0.3 or fragility > 0.5 else "medium")
                )
                recommendations.append(
                    {
                        "entity_id": frag["entity_id"],
                        "entity_name": frag["entity_name"],
                        "entity_type": entity_type,
                        "recommendation_type": rule["rec_type"],
                        "description": rule["desc"],
                        "rationale": rule["rationale"],
                        "priority": priority,
                        "estimated_cost": rule["cost"],
                        "estimated_impact": rule["impact"],
                    }
                )

        if fragility > 0 and not any(
            r["entity_id"] == frag["entity_id"] for r in recommendations
        ):
            recommendations.append(
                {
                    "entity_id": frag["entity_id"],
                    "entity_name": frag["entity_name"],
                    "entity_type": entity_type,
                    "recommendation_type": "add_buffers",
                    "description": "Increase buffer capacity to improve resilience against stress propagation",
                    "rationale": f"Entity has fragility score of {fragility:.2f}, indicating vulnerability to cascade effects",
                    "priority": "high" if fragility > 0.5 else "medium",
                    "estimated_cost": "Variable - depends on entity type",
                    "estimated_impact": "Medium - reduces fragility by increasing buffer_capacity parameter",
                }
            )

    recommendations.sort(
        key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(
            x["priority"], 4
        )
    )
    return recommendations


async def generate_scorecard(
    project_id: str,
    scenario_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    criticality_scores = await compute_criticality_scores()
    fragility_scores = await compute_fragility_scores()
    recommendations = await generate_recommendations()

    total_entities = len(criticality_scores)
    critical_entities = sum(
        1 for c in criticality_scores if c["criticality_score"] > 0.5
    )
    high_frag = sum(1 for f in fragility_scores if f["fragility_score"] > 0.5)

    if fragility_scores:
        avg_fragility = np.mean([f["fragility_score"] for f in fragility_scores])
        overall_resilience = max(0, 1.0 - float(avg_fragility))
        overall_fragility = float(avg_fragility)
    else:
        overall_resilience = 1.0
        overall_fragility = 0.0

    return {
        "project_id": project_id,
        "overall_resilience": round(overall_resilience, 4),
        "overall_fragility": round(overall_fragility, 4),
        "total_entities": total_entities,
        "critical_entities": critical_entities,
        "high_fragility_entities": high_frag,
        "criticality_rankings": criticality_scores,
        "fragility_rankings": fragility_scores,
        "recommendations": recommendations,
    }
=======
"""Core scoring algorithms: criticality, fragility, recommendations.

Criticality = degree_centrality * betweenness * (1/substitutability_mean) * impact_weight(type)
Fragility = (exposure * sensitivity) - buffers
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
from essl_common.logging import get_logger
from essl_common.models import IMPACT_WEIGHTS
from essl_common.neo4j_client import get_neo4j_driver

logger = get_logger("scoring-algorithms")

SENSITIVITY_BY_TYPE: dict[str, float] = {
    "bank": 1.4,
    "exchange": 1.3,
    "grid": 1.3,
    "reservoir": 1.2,
    "utility": 1.1,
    "government": 0.8,
    "insurer": 1.2,
    "datacenter": 1.1,
    "hospital": 1.0,
    "pipeline": 1.1,
    "port": 1.0,
    "supplier": 1.0,
    "corporation": 1.0,
    "farm": 0.9,
    "custom": 1.0,
}


async def _load_graph_for_scoring() -> tuple[
    dict[str, dict[str, Any]],
    list[dict[str, Any]],
]:
    driver = await get_neo4j_driver()
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    async with driver.session() as session:
        node_result = await session.run(
            """
            MATCH (e:Entity)
            RETURN e.id AS id, e.type AS type, e.name AS name,
                   e.buffer_capacity AS buffer_capacity,
                   e.failure_threshold AS failure_threshold
            """
        )
        async for record in node_result:
            nodes[record["id"]] = {
                "id": record["id"],
                "type": record["type"] or "custom",
                "name": record["name"] or "",
                "buffer_capacity": record["buffer_capacity"] or 0.5,
                "failure_threshold": record["failure_threshold"] or 1.0,
            }

        edge_result = await session.run(
            """
            MATCH (s:Entity)-[r:DEPENDS_ON]->(t:Entity)
            RETURN s.id AS source, t.id AS target,
                   r.strength AS strength,
                   r.substitutability AS substitutability,
                   r.dependency_type AS dependency_type
            """
        )
        async for record in edge_result:
            edges.append(
                {
                    "source": record["source"],
                    "target": record["target"],
                    "strength": record["strength"] or 0.5,
                    "substitutability": record["substitutability"] or 0.5,
                    "dependency_type": record["dependency_type"] or "custom",
                }
            )

    return nodes, edges


async def compute_criticality_scores() -> list[dict[str, Any]]:
    nodes, edges = await _load_graph_for_scoring()
    if not nodes:
        return []

    out_degree: dict[str, int] = defaultdict(int)
    in_degree: dict[str, int] = defaultdict(int)
    substitutabilities: dict[str, list[float]] = defaultdict(list)

    for edge in edges:
        out_degree[edge["source"]] += 1
        in_degree[edge["target"]] += 1
        substitutabilities[edge["source"]].append(edge["substitutability"])
        substitutabilities[edge["target"]].append(edge["substitutability"])

    total_nodes = len(nodes)
    max_degree = max(
        max(out_degree.values(), default=1),
        max(in_degree.values(), default=1),
        1,
    )

    betweenness_proxy = _compute_betweenness_proxy(nodes, edges)

    results: list[dict[str, Any]] = []
    for node_id, node in nodes.items():
        od = out_degree.get(node_id, 0)
        ind = in_degree.get(node_id, 0)
        degree_cent = (od + ind) / max(2 * max_degree, 1)

        btwn = betweenness_proxy.get(node_id, 0.01)

        subs = substitutabilities.get(node_id, [0.5])
        sub_mean = np.mean(subs) if subs else 0.5
        sub_factor = 1.0 / max(sub_mean, 0.1)

        impact_w = IMPACT_WEIGHTS.get(node["type"], 1.0)

        criticality = degree_cent * btwn * sub_factor * impact_w

        results.append(
            {
                "entity_id": node_id,
                "entity_name": node["name"],
                "entity_type": node["type"],
                "degree_centrality": round(degree_cent, 4),
                "betweenness_proxy": round(btwn, 4),
                "substitutability_mean": round(float(sub_mean), 4),
                "impact_weight": impact_w,
                "criticality_score": round(criticality, 4),
            }
        )

    results.sort(key=lambda x: x["criticality_score"], reverse=True)
    return results


def _compute_betweenness_proxy(
    nodes: dict[str, dict[str, Any]],
    edges: list[dict[str, Any]],
) -> dict[str, float]:
    adj: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        adj[edge["source"]].append(edge["target"])

    betweenness: dict[str, float] = defaultdict(float)
    node_ids = list(nodes.keys())

    sample_size = min(len(node_ids), 50)
    sampled = node_ids[:sample_size]

    for source in sampled:
        visited: set[str] = set()
        queue: list[str] = [source]
        visited.add(source)
        predecessors: dict[str, list[str]] = defaultdict(list)

        while queue:
            current = queue.pop(0)
            for neighbor in adj.get(current, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
                    predecessors[neighbor].append(current)

        for node_id in visited:
            if node_id != source:
                path = []
                current = node_id
                while current != source and predecessors.get(current):
                    path.append(current)
                    current = predecessors[current][0]
                for intermediate in path[1:]:
                    betweenness[intermediate] += 1.0

    max_btw = max(betweenness.values(), default=1.0)
    if max_btw > 0:
        for k in betweenness:
            betweenness[k] /= max_btw

    for node_id in nodes:
        if node_id not in betweenness:
            betweenness[node_id] = 0.01

    return dict(betweenness)


async def compute_fragility_scores(
    stress_multiplier: float = 1.0,
) -> list[dict[str, Any]]:
    nodes, edges = await _load_graph_for_scoring()
    if not nodes:
        return []

    inbound_strengths: dict[str, list[float]] = defaultdict(list)
    for edge in edges:
        inbound_strengths[edge["target"]].append(edge["strength"])

    results: list[dict[str, Any]] = []
    for node_id, node in nodes.items():
        strengths = inbound_strengths.get(node_id, [])
        exposure = sum(strengths) * stress_multiplier if strengths else 0.1

        sensitivity = SENSITIVITY_BY_TYPE.get(node["type"], 1.0)

        buffers = node["buffer_capacity"]

        fragility = (exposure * sensitivity) - buffers
        fragility = max(0, fragility)

        results.append(
            {
                "entity_id": node_id,
                "entity_name": node["name"],
                "entity_type": node["type"],
                "exposure": round(exposure, 4),
                "sensitivity": round(sensitivity, 4),
                "buffers": round(buffers, 4),
                "fragility_score": round(fragility, 4),
            }
        )

    results.sort(key=lambda x: x["fragility_score"], reverse=True)
    return results


async def generate_recommendations() -> list[dict[str, Any]]:
    fragility_scores = await compute_fragility_scores()
    criticality_scores = await compute_criticality_scores()

    crit_map = {c["entity_id"]: c for c in criticality_scores}
    recommendations: list[dict[str, Any]] = []

    rules: list[dict[str, Any]] = [
        {
            "types": ["bank", "exchange", "insurer"],
            "fragility_threshold": 0.5,
            "rec_type": "add_liquidity_lines",
            "desc": "Add emergency liquidity lines or credit facilities to absorb shocks",
            "rationale": "High fragility financial entity needs liquidity buffers to prevent cascade failures",
            "cost": "Medium ($500K-$5M facility fees)",
            "impact": "High - reduces failure probability by 30-50%",
        },
        {
            "types": ["supplier", "corporation", "farm"],
            "fragility_threshold": 0.3,
            "rec_type": "diversify_suppliers",
            "desc": "Diversify supply chain dependencies to reduce single-point-of-failure risk",
            "rationale": "Concentrated supply dependencies create cascade vulnerability",
            "cost": "Medium ($200K-$2M setup costs)",
            "impact": "High - reduces dependency strength by 40-60%",
        },
        {
            "types": ["grid", "utility", "pipeline"],
            "fragility_threshold": 0.4,
            "rec_type": "reinforce_grid_redundancy",
            "desc": "Add redundant infrastructure capacity and backup systems",
            "rationale": "Critical infrastructure needs N+1 redundancy to maintain service during stress",
            "cost": "High ($1M-$50M capital investment)",
            "impact": "Very High - prevents cascading infrastructure failures",
        },
        {
            "types": ["reservoir"],
            "fragility_threshold": 0.3,
            "rec_type": "add_reserves",
            "desc": "Increase water reserve capacity and implement conservation protocols",
            "rationale": "Water dependency creates cross-domain cascade risk during drought scenarios",
            "cost": "High ($5M-$100M infrastructure)",
            "impact": "High - extends resilience window by 2-6 months",
        },
        {
            "types": ["datacenter", "hospital"],
            "fragility_threshold": 0.4,
            "rec_type": "add_backup_systems",
            "desc": "Implement redundant power, cooling, and connectivity systems",
            "rationale": "Critical services require uninterrupted operation during ecosystem stress",
            "cost": "Medium-High ($500K-$10M)",
            "impact": "Very High - ensures continuity during grid/network failures",
        },
        {
            "types": ["government"],
            "fragility_threshold": 0.5,
            "rec_type": "compliance_risk_controls",
            "desc": "Strengthen regulatory compliance and risk monitoring frameworks",
            "rationale": "Government entities propagate regulatory risk across the ecosystem",
            "cost": "Low-Medium ($100K-$1M)",
            "impact": "Medium - reduces regulatory cascade risk by 20-40%",
        },
    ]

    for frag in fragility_scores:
        entity_type = frag["entity_type"]
        fragility = frag["fragility_score"]
        crit = crit_map.get(frag["entity_id"], {})
        criticality = crit.get("criticality_score", 0)

        for rule in rules:
            if (
                entity_type in rule["types"]
                and fragility >= rule["fragility_threshold"]
            ):
                priority = (
                    "critical"
                    if criticality > 0.5 and fragility > 0.7
                    else ("high" if criticality > 0.3 or fragility > 0.5 else "medium")
                )
                recommendations.append(
                    {
                        "entity_id": frag["entity_id"],
                        "entity_name": frag["entity_name"],
                        "entity_type": entity_type,
                        "recommendation_type": rule["rec_type"],
                        "description": rule["desc"],
                        "rationale": rule["rationale"],
                        "priority": priority,
                        "estimated_cost": rule["cost"],
                        "estimated_impact": rule["impact"],
                    }
                )

        if fragility > 0 and not any(
            r["entity_id"] == frag["entity_id"] for r in recommendations
        ):
            recommendations.append(
                {
                    "entity_id": frag["entity_id"],
                    "entity_name": frag["entity_name"],
                    "entity_type": entity_type,
                    "recommendation_type": "add_buffers",
                    "description": "Increase buffer capacity to improve resilience against stress propagation",
                    "rationale": f"Entity has fragility score of {fragility:.2f}, indicating vulnerability to cascade effects",
                    "priority": "high" if fragility > 0.5 else "medium",
                    "estimated_cost": "Variable - depends on entity type",
                    "estimated_impact": "Medium - reduces fragility by increasing buffer_capacity parameter",
                }
            )

    recommendations.sort(
        key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(
            x["priority"], 4
        )
    )
    return recommendations


async def generate_scorecard(
    project_id: str,
    scenario_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    criticality_scores = await compute_criticality_scores()
    fragility_scores = await compute_fragility_scores()
    recommendations = await generate_recommendations()

    total_entities = len(criticality_scores)
    critical_entities = sum(
        1 for c in criticality_scores if c["criticality_score"] > 0.5
    )
    high_frag = sum(1 for f in fragility_scores if f["fragility_score"] > 0.5)

    if fragility_scores:
        avg_fragility = np.mean([f["fragility_score"] for f in fragility_scores])
        overall_resilience = max(0, 1.0 - float(avg_fragility))
        overall_fragility = float(avg_fragility)
    else:
        overall_resilience = 1.0
        overall_fragility = 0.0

    return {
        "project_id": project_id,
        "overall_resilience": round(overall_resilience, 4),
        "overall_fragility": round(overall_fragility, 4),
        "total_entities": total_entities,
        "critical_entities": critical_entities,
        "high_fragility_entities": high_frag,
        "criticality_rankings": criticality_scores,
        "fragility_rankings": fragility_scores,
        "recommendations": recommendations,
    }
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
