<<<<<<< origin/main
"""Graph query and analytics router."""

from __future__ import annotations

from typing import Any

from essl_common.auth import get_current_user
from essl_common.logging import get_logger
from essl_common.neo4j_client import (
    compute_centrality,
    find_shortest_path,
    get_entity_neighbors,
    get_neo4j_driver,
)
from essl_common.redis_client import cache_get, cache_set
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

logger = get_logger("graph")
router = APIRouter()


class CentralityResult(BaseModel):
    id: str
    name: str
    type: str
    out_degree: int
    in_degree: int
    total_degree: int


class PathResult(BaseModel):
    nodes: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    path_length: int


class NeighborResult(BaseModel):
    entity: dict[str, Any]
    relationship: dict[str, Any]
    direction: str


class GraphStats(BaseModel):
    total_nodes: int
    total_relationships: int
    node_types: dict[str, int]
    relationship_types: dict[str, int]


@router.get("/centrality", response_model=list[CentralityResult])
async def get_centrality(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[CentralityResult]:
    cached = await cache_get("graph:centrality")
    if cached:
        return [CentralityResult(**c) for c in cached]

    results = await compute_centrality()
    centralities = [
        CentralityResult(
            id=r["id"],
            name=r["name"],
            type=r["type"],
            out_degree=r["out_degree"],
            in_degree=r["in_degree"],
            total_degree=r["total_degree"],
        )
        for r in results
    ]
    await cache_set("graph:centrality", [c.model_dump() for c in centralities], ttl=60)
    return centralities


@router.get("/neighbors/{entity_id}", response_model=list[NeighborResult])
async def get_neighbors(
    entity_id: str,
    direction: str = Query(default="both", regex="^(inbound|outbound|both)$"),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[NeighborResult]:
    results = await get_entity_neighbors(entity_id, direction)
    return [NeighborResult(**r) for r in results]


@router.get("/path", response_model=list[PathResult])
async def get_path(
    source_id: str,
    target_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[PathResult]:
    results = await find_shortest_path(source_id, target_id)
    return [PathResult(**r) for r in results]


@router.get("/stats", response_model=GraphStats)
async def get_graph_stats(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> GraphStats:
    cached = await cache_get("graph:stats")
    if cached:
        return GraphStats(**cached)

    driver = await get_neo4j_driver()
    async with driver.session() as session:
        node_result = await session.run("MATCH (n:Entity) RETURN count(n) AS count")
        node_record = await node_result.single()
        total_nodes = node_record["count"] if node_record else 0

        rel_result = await session.run(
            "MATCH ()-[r:DEPENDS_ON]->() RETURN count(r) AS count"
        )
        rel_record = await rel_result.single()
        total_rels = rel_record["count"] if rel_record else 0

        type_result = await session.run(
            "MATCH (n:Entity) RETURN n.type AS type, count(n) AS count"
        )
        node_types: dict[str, int] = {}
        async for record in type_result:
            node_types[record["type"]] = record["count"]

        rel_type_result = await session.run(
            "MATCH ()-[r:DEPENDS_ON]->() RETURN r.dependency_type AS type, count(r) AS count"
        )
        rel_types: dict[str, int] = {}
        async for record in rel_type_result:
            rel_types[record["type"]] = record["count"]

    stats = GraphStats(
        total_nodes=total_nodes,
        total_relationships=total_rels,
        node_types=node_types,
        relationship_types=rel_types,
    )
    await cache_set("graph:stats", stats.model_dump(), ttl=30)
    return stats


@router.get("/subgraph")
async def get_subgraph(
    entity_id: str,
    depth: int = Query(default=2, ge=1, le=5),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH path = (e:Entity {id: $id})-[*1..$depth]-(connected:Entity)
            WITH collect(DISTINCT connected) + collect(DISTINCT e) AS allNodes,
                 collect(DISTINCT relationships(path)) AS allRels
            UNWIND allNodes AS node
            WITH collect(DISTINCT node {.*}) AS nodes, allRels
            UNWIND allRels AS relList
            UNWIND relList AS rel
            WITH nodes, collect(DISTINCT {
                source: startNode(rel).id,
                target: endNode(rel).id,
                type: rel.dependency_type,
                strength: rel.strength
            }) AS edges
            RETURN nodes, edges
            """,
            id=entity_id,
            depth=depth,
        )
        record = await result.single()
        if record is None:
            return {"nodes": [], "edges": []}
        return {"nodes": record["nodes"], "edges": record["edges"]}
=======
"""Graph query and analytics router."""

from __future__ import annotations

from typing import Any

from essl_common.auth import get_current_user
from essl_common.logging import get_logger
from essl_common.neo4j_client import (
    compute_centrality,
    find_shortest_path,
    get_entity_neighbors,
    get_neo4j_driver,
)
from essl_common.redis_client import cache_get, cache_set
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

logger = get_logger("graph")
router = APIRouter()


class CentralityResult(BaseModel):
    id: str
    name: str
    type: str
    out_degree: int
    in_degree: int
    total_degree: int


class PathResult(BaseModel):
    nodes: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    path_length: int


class NeighborResult(BaseModel):
    entity: dict[str, Any]
    relationship: dict[str, Any]
    direction: str


class GraphStats(BaseModel):
    total_nodes: int
    total_relationships: int
    node_types: dict[str, int]
    relationship_types: dict[str, int]


@router.get("/centrality", response_model=list[CentralityResult])
async def get_centrality(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[CentralityResult]:
    cached = await cache_get("graph:centrality")
    if cached:
        return [CentralityResult(**c) for c in cached]

    results = await compute_centrality()
    centralities = [
        CentralityResult(
            id=r["id"],
            name=r["name"],
            type=r["type"],
            out_degree=r["out_degree"],
            in_degree=r["in_degree"],
            total_degree=r["total_degree"],
        )
        for r in results
    ]
    await cache_set("graph:centrality", [c.model_dump() for c in centralities], ttl=60)
    return centralities


@router.get("/neighbors/{entity_id}", response_model=list[NeighborResult])
async def get_neighbors(
    entity_id: str,
    direction: str = Query(default="both", regex="^(inbound|outbound|both)$"),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[NeighborResult]:
    results = await get_entity_neighbors(entity_id, direction)
    return [NeighborResult(**r) for r in results]


@router.get("/path", response_model=list[PathResult])
async def get_path(
    source_id: str,
    target_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[PathResult]:
    results = await find_shortest_path(source_id, target_id)
    return [PathResult(**r) for r in results]


@router.get("/stats", response_model=GraphStats)
async def get_graph_stats(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> GraphStats:
    cached = await cache_get("graph:stats")
    if cached:
        return GraphStats(**cached)

    driver = await get_neo4j_driver()
    async with driver.session() as session:
        node_result = await session.run("MATCH (n:Entity) RETURN count(n) AS count")
        node_record = await node_result.single()
        total_nodes = node_record["count"] if node_record else 0

        rel_result = await session.run(
            "MATCH ()-[r:DEPENDS_ON]->() RETURN count(r) AS count"
        )
        rel_record = await rel_result.single()
        total_rels = rel_record["count"] if rel_record else 0

        type_result = await session.run(
            "MATCH (n:Entity) RETURN n.type AS type, count(n) AS count"
        )
        node_types: dict[str, int] = {}
        async for record in type_result:
            node_types[record["type"]] = record["count"]

        rel_type_result = await session.run(
            "MATCH ()-[r:DEPENDS_ON]->() RETURN r.dependency_type AS type, count(r) AS count"
        )
        rel_types: dict[str, int] = {}
        async for record in rel_type_result:
            rel_types[record["type"]] = record["count"]

    stats = GraphStats(
        total_nodes=total_nodes,
        total_relationships=total_rels,
        node_types=node_types,
        relationship_types=rel_types,
    )
    await cache_set("graph:stats", stats.model_dump(), ttl=30)
    return stats


@router.get("/subgraph")
async def get_subgraph(
    entity_id: str,
    depth: int = Query(default=2, ge=1, le=5),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH path = (e:Entity {id: $id})-[*1..$depth]-(connected:Entity)
            WITH collect(DISTINCT connected) + collect(DISTINCT e) AS allNodes,
                 collect(DISTINCT relationships(path)) AS allRels
            UNWIND allNodes AS node
            WITH collect(DISTINCT node {.*}) AS nodes, allRels
            UNWIND allRels AS relList
            UNWIND relList AS rel
            WITH nodes, collect(DISTINCT {
                source: startNode(rel).id,
                target: endNode(rel).id,
                type: rel.dependency_type,
                strength: rel.strength
            }) AS edges
            RETURN nodes, edges
            """,
            id=entity_id,
            depth=depth,
        )
        record = await result.single()
        if record is None:
            return {"nodes": [], "edges": []}
        return {"nodes": record["nodes"], "edges": record["edges"]}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
