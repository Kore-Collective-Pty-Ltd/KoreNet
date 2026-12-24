"""Persistence for the Enterprise Knowledge Graph.

Persists graph nodes + edges to PostgreSQL (`ekg` schema) with a bounded
in-memory fallback when no connection string is configured. On startup the
graph is loaded from the store; ingest saves back. EKG stores only its own
graph projection — never KoreNet domain state.
"""

from __future__ import annotations

import asyncio
import json
import asyncio
from datetime import datetime, timezone
from typing import Optional

from .config import Settings
from .events import EventPublisher
from .graph import Graph
from .models import Edge, EdgeType, Node, NodeType

_SCHEMA = "SELECT TOP (0) * FROM dbo.ekg_node; SELECT TOP (0) * FROM dbo.ekg_edge;"


class Repository:
    def __init__(self, settings: Settings, events: EventPublisher) -> None:
        self._settings = settings
        self._events = events
        self._pool = None

    @property
    def backend(self) -> str:
        return "sqlserver" if self._pool is not None else "in-memory"

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            return
        try:
            from . import omega_sql

            self._pool = await omega_sql.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA)
        except Exception as exc:
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "EKG_SQL_INIT_FAILED",
                "SQL Server graph schema is unavailable",
                severity="MEDIUM",
                context={"backend": "sqlserver"},
            )
            if self._pool is not None:
                await self._pool.close()
            self._pool = None
            raise

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def load_into(self, graph: Graph) -> int:
        if self._pool is None:
            return 0
        try:
            async with self._pool.acquire() as conn:
                node_rows = await conn.fetch(
                    "SELECT id,type,name,labels,properties,source FROM dbo.ekg_node"
                )
                edge_rows = await conn.fetch(
                    "SELECT id,type,source_id,target_id,weight,properties FROM dbo.ekg_edge"
                )
            for r in node_rows:
                graph.upsert_node(
                    Node(
                        id=r["id"],
                        type=(
                            NodeType(r["type"])
                            if r["type"] in NodeType._value2member_map_
                            else NodeType.UNKNOWN
                        ),
                        name=r["name"] or "",
                        labels=(
                            json.loads(r["labels"])
                            if isinstance(r["labels"], str)
                            else list(r["labels"])
                        ),
                        properties=(
                            json.loads(r["properties"])
                            if isinstance(r["properties"], str)
                            else dict(r["properties"])
                        ),
                        source=r["source"] or "projection",
                    )
                )
            for r in edge_rows:
                if (
                    graph.get_node(r["source_id"]) is None
                    or graph.get_node(r["target_id"]) is None
                ):
                    continue
                graph.upsert_edge(
                    Edge(
                        id=r["id"],
                        type=(
                            EdgeType(r["type"])
                            if r["type"] in EdgeType._value2member_map_
                            else EdgeType.RELATED_TO
                        ),
                        sourceId=r["source_id"],
                        targetId=r["target_id"],
                        weight=float(r["weight"]),
                        properties=(
                            json.loads(r["properties"])
                            if isinstance(r["properties"], str)
                            else dict(r["properties"])
                        ),
                    )
                )
            return len(node_rows) + len(edge_rows)
        except Exception as exc:
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "EKG_GRAPH_LOAD_FAILED",
                f"Failed to load graph: {exc}",
                severity="MEDIUM",
            )
            raise

    async def save_graph(self, graph: Graph, correlation_id: str) -> bool:
        if self._pool is None:
            return False
        try:
            async with self._pool.acquire() as conn:
                nodes = [
                    (
                        node.id,
                        node.type.value,
                        node.name,
                        json.dumps(node.labels),
                        json.dumps(node.properties, default=str),
                        node.source,
                    )
                    for node in graph.all_nodes()
                ]
                edges = [
                    (
                        edge.id,
                        edge.type.value,
                        edge.source_id,
                        edge.target_id,
                        edge.weight,
                        json.dumps(edge.properties, default=str),
                    )
                    for edge in graph.all_edges()
                ]

                def persist():
                    cursor = conn.connection.cursor()
                    conn.connection.timeout = 30
                    try:
                        cursor.execute(
                            "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;"
                        )
                        for identity, kind, name, labels, properties, source in nodes:
                            values = (kind, name, labels, properties, source, identity)
                            cursor.execute(
                                """UPDATE dbo.ekg_node WITH (UPDLOCK, HOLDLOCK)
                                SET type=?, name=?, labels=?, properties=?, source=?, updated_at=SYSUTCDATETIME()
                                WHERE id=?;
                                IF @@ROWCOUNT=0 INSERT dbo.ekg_node (type,name,labels,properties,source,id)
                                VALUES (?,?,?,?,?,?);""",
                                values + values,
                            )
                            while cursor.nextset():
                                pass
                        for identity, kind, source, target, weight, properties in edges:
                            values = (
                                kind,
                                source,
                                target,
                                weight,
                                properties,
                                identity,
                            )
                            cursor.execute(
                                """UPDATE dbo.ekg_edge WITH (UPDLOCK, HOLDLOCK)
                                SET type=?, source_id=?, target_id=?, weight=?, properties=? WHERE id=?;
                                IF @@ROWCOUNT=0 INSERT dbo.ekg_edge (type,source_id,target_id,weight,properties,id)
                                VALUES (?,?,?,?,?,?);""",
                                values + values,
                            )
                            while cursor.nextset():
                                pass
                        conn.connection.commit()
                    except BaseException:
                        conn.connection.rollback()
                        raise
                    finally:
                        cursor.close()

                await asyncio.to_thread(persist)
            return True
        except Exception as exc:
            self._events.route_error(
                correlation_id,
                "EKG_GRAPH_SAVE_FAILED",
                "Failed to persist SQL graph; transaction rolled back",
                severity="MEDIUM",
            )
            raise
