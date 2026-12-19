<<<<<<< origin/main
"""Neo4j graph database client for ESSL."""

from __future__ import annotations

from typing import Any

from essl_common.config import get_settings
from essl_common.logging import get_logger
from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession

logger = get_logger("neo4j")

_driver: AsyncDriver | None = None


async def get_neo4j_driver() -> AsyncDriver:
    global _driver
    if _driver is None:
        settings = get_settings()
        _driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        logger.info("Neo4j driver initialized", uri=settings.neo4j_uri)
    return _driver


async def get_neo4j_session() -> AsyncSession:
    driver = await get_neo4j_driver()
    return driver.session()


async def close_neo4j() -> None:
    global _driver
    if _driver is not None:
        await _driver.close()
        _driver = None


async def check_neo4j_health() -> bool:
    try:
        driver = await get_neo4j_driver()
        async with driver.session() as session:
            result = await session.run("RETURN 1 AS n")
            record = await result.single()
            return record is not None and record["n"] == 1
    except Exception:
        return False


async def sync_entity_to_graph(
    entity_id: str,
    entity_type: str,
    name: str,
    region: str | None,
    buffer_capacity: float,
    failure_threshold: float,
    metadata: dict[str, Any] | None = None,
) -> None:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        await session.run(
            """
            MERGE (e:Entity {id: $id})
            SET e.type = $type,
                e.name = $name,
                e.region = $region,
                e.buffer_capacity = $buffer_capacity,
                e.failure_threshold = $failure_threshold,
                e.resilience_score = 0.0,
                e.metadata = $metadata
            """,
            id=entity_id,
            type=entity_type,
            name=name,
            region=region or "",
            buffer_capacity=buffer_capacity,
            failure_threshold=failure_threshold,
            metadata=str(metadata or {}),
        )


async def sync_dependency_to_graph(
    source_id: str,
    target_id: str,
    dependency_type: str,
    strength: float,
    lag_time: int,
    substitutability: float,
    metadata: dict[str, Any] | None = None,
) -> None:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        await session.run(
            """
            MATCH (s:Entity {id: $source_id})
            MATCH (t:Entity {id: $target_id})
            MERGE (s)-[r:DEPENDS_ON]->(t)
            SET r.dependency_type = $dep_type,
                r.strength = $strength,
                r.lag_time = $lag_time,
                r.substitutability = $substitutability,
                r.metadata = $metadata
            """,
            source_id=source_id,
            target_id=target_id,
            dep_type=dependency_type,
            strength=strength,
            lag_time=lag_time,
            substitutability=substitutability,
            metadata=str(metadata or {}),
        )


async def get_entity_neighbors(
    entity_id: str, direction: str = "both"
) -> list[dict[str, Any]]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        if direction == "inbound":
            query = """
                MATCH (n:Entity)-[r:DEPENDS_ON]->(e:Entity {id: $id})
                RETURN n, r, 'inbound' as direction
            """
        elif direction == "outbound":
            query = """
                MATCH (e:Entity {id: $id})-[r:DEPENDS_ON]->(n:Entity)
                RETURN n, r, 'outbound' as direction
            """
        else:
            query = """
                MATCH (e:Entity {id: $id})-[r:DEPENDS_ON]-(n:Entity)
                RETURN n, r,
                    CASE WHEN startNode(r) = e THEN 'outbound' ELSE 'inbound' END as direction
            """
        result = await session.run(query, id=entity_id)
        neighbors: list[dict[str, Any]] = []
        async for record in result:
            node = record["n"]
            rel = record["r"]
            neighbors.append(
                {
                    "entity": dict(node),
                    "relationship": dict(rel),
                    "direction": record["direction"],
                }
            )
        return neighbors


async def compute_centrality() -> list[dict[str, Any]]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (e:Entity)
            OPTIONAL MATCH (e)-[r_out:DEPENDS_ON]->()
            OPTIONAL MATCH ()-[r_in:DEPENDS_ON]->(e)
            WITH e,
                 count(DISTINCT r_out) AS out_degree,
                 count(DISTINCT r_in) AS in_degree
            RETURN e.id AS id, e.name AS name, e.type AS type,
                   out_degree, in_degree, (out_degree + in_degree) AS total_degree
            ORDER BY total_degree DESC
            """
        )
        centralities: list[dict[str, Any]] = []
        async for record in result:
            centralities.append(dict(record))
        return centralities


async def find_shortest_path(source_id: str, target_id: str) -> list[dict[str, Any]]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH path = shortestPath(
                (s:Entity {id: $source_id})-[*..15]-(t:Entity {id: $target_id})
            )
            RETURN [n IN nodes(path) | n {.*}] AS nodes,
                   [r IN relationships(path) | r {.*}] AS relationships,
                   length(path) AS path_length
            """,
            source_id=source_id,
            target_id=target_id,
        )
        paths: list[dict[str, Any]] = []
        async for record in result:
            paths.append(
                {
                    "nodes": record["nodes"],
                    "relationships": record["relationships"],
                    "path_length": record["path_length"],
                }
            )
        return paths
=======
"""Neo4j graph database client for ESSL."""

from __future__ import annotations

from typing import Any

from essl_common.config import get_settings
from essl_common.logging import get_logger
from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession

logger = get_logger("neo4j")

_driver: AsyncDriver | None = None


async def get_neo4j_driver() -> AsyncDriver:
    global _driver
    if _driver is None:
        settings = get_settings()
        _driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
        logger.info("Neo4j driver initialized", uri=settings.neo4j_uri)
    return _driver


async def get_neo4j_session() -> AsyncSession:
    driver = await get_neo4j_driver()
    return driver.session()


async def close_neo4j() -> None:
    global _driver
    if _driver is not None:
        await _driver.close()
        _driver = None


async def check_neo4j_health() -> bool:
    try:
        driver = await get_neo4j_driver()
        async with driver.session() as session:
            result = await session.run("RETURN 1 AS n")
            record = await result.single()
            return record is not None and record["n"] == 1
    except Exception:
        return False


async def sync_entity_to_graph(
    entity_id: str,
    entity_type: str,
    name: str,
    region: str | None,
    buffer_capacity: float,
    failure_threshold: float,
    metadata: dict[str, Any] | None = None,
) -> None:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        await session.run(
            """
            MERGE (e:Entity {id: $id})
            SET e.type = $type,
                e.name = $name,
                e.region = $region,
                e.buffer_capacity = $buffer_capacity,
                e.failure_threshold = $failure_threshold,
                e.resilience_score = 0.0,
                e.metadata = $metadata
            """,
            id=entity_id,
            type=entity_type,
            name=name,
            region=region or "",
            buffer_capacity=buffer_capacity,
            failure_threshold=failure_threshold,
            metadata=str(metadata or {}),
        )


async def sync_dependency_to_graph(
    source_id: str,
    target_id: str,
    dependency_type: str,
    strength: float,
    lag_time: int,
    substitutability: float,
    metadata: dict[str, Any] | None = None,
) -> None:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        await session.run(
            """
            MATCH (s:Entity {id: $source_id})
            MATCH (t:Entity {id: $target_id})
            MERGE (s)-[r:DEPENDS_ON]->(t)
            SET r.dependency_type = $dep_type,
                r.strength = $strength,
                r.lag_time = $lag_time,
                r.substitutability = $substitutability,
                r.metadata = $metadata
            """,
            source_id=source_id,
            target_id=target_id,
            dep_type=dependency_type,
            strength=strength,
            lag_time=lag_time,
            substitutability=substitutability,
            metadata=str(metadata or {}),
        )


async def get_entity_neighbors(
    entity_id: str, direction: str = "both"
) -> list[dict[str, Any]]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        if direction == "inbound":
            query = """
                MATCH (n:Entity)-[r:DEPENDS_ON]->(e:Entity {id: $id})
                RETURN n, r, 'inbound' as direction
            """
        elif direction == "outbound":
            query = """
                MATCH (e:Entity {id: $id})-[r:DEPENDS_ON]->(n:Entity)
                RETURN n, r, 'outbound' as direction
            """
        else:
            query = """
                MATCH (e:Entity {id: $id})-[r:DEPENDS_ON]-(n:Entity)
                RETURN n, r,
                    CASE WHEN startNode(r) = e THEN 'outbound' ELSE 'inbound' END as direction
            """
        result = await session.run(query, id=entity_id)
        neighbors: list[dict[str, Any]] = []
        async for record in result:
            node = record["n"]
            rel = record["r"]
            neighbors.append(
                {
                    "entity": dict(node),
                    "relationship": dict(rel),
                    "direction": record["direction"],
                }
            )
        return neighbors


async def compute_centrality() -> list[dict[str, Any]]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH (e:Entity)
            OPTIONAL MATCH (e)-[r_out:DEPENDS_ON]->()
            OPTIONAL MATCH ()-[r_in:DEPENDS_ON]->(e)
            WITH e,
                 count(DISTINCT r_out) AS out_degree,
                 count(DISTINCT r_in) AS in_degree
            RETURN e.id AS id, e.name AS name, e.type AS type,
                   out_degree, in_degree, (out_degree + in_degree) AS total_degree
            ORDER BY total_degree DESC
            """
        )
        centralities: list[dict[str, Any]] = []
        async for record in result:
            centralities.append(dict(record))
        return centralities


async def find_shortest_path(source_id: str, target_id: str) -> list[dict[str, Any]]:
    driver = await get_neo4j_driver()
    async with driver.session() as session:
        result = await session.run(
            """
            MATCH path = shortestPath(
                (s:Entity {id: $source_id})-[*..15]-(t:Entity {id: $target_id})
            )
            RETURN [n IN nodes(path) | n {.*}] AS nodes,
                   [r IN relationships(path) | r {.*}] AS relationships,
                   length(path) AS path_length
            """,
            source_id=source_id,
            target_id=target_id,
        )
        paths: list[dict[str, Any]] = []
        async for record in result:
            paths.append(
                {
                    "nodes": record["nodes"],
                    "relationships": record["relationships"],
                    "path_length": record["path_length"],
                }
            )
        return paths
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
