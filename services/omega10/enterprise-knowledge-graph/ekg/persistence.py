"""Persistence for the Enterprise Knowledge Graph.

Persists graph nodes + edges to PostgreSQL (`ekg` schema) with a bounded
in-memory fallback when no connection string is configured. On startup the
graph is loaded from the store; ingest saves back. EKG stores only its own
graph projection — never KoreNet domain state.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from .config import Settings
from .events import EventPublisher
from .graph import Graph
from .models import Edge, EdgeType, Node, NodeType

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS ekg;

CREATE TABLE IF NOT EXISTS ekg.node (
    id           TEXT PRIMARY KEY,
    type         TEXT NOT NULL,
    name         TEXT,
    labels       JSONB NOT NULL DEFAULT '[]'::jsonb,
    properties   JSONB NOT NULL DEFAULT '{}'::jsonb,
    source       TEXT,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_ekg_node_type ON ekg.node (type);
CREATE INDEX IF NOT EXISTS ix_ekg_node_name ON ekg.node (lower(name));

CREATE TABLE IF NOT EXISTS ekg.edge (
    id           TEXT PRIMARY KEY,
    type         TEXT NOT NULL,
    source_id    TEXT NOT NULL,
    target_id    TEXT NOT NULL,
    weight       DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    properties   JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_ekg_edge_source ON ekg.edge (source_id);
CREATE INDEX IF NOT EXISTS ix_ekg_edge_target ON ekg.edge (target_id);
CREATE INDEX IF NOT EXISTS ix_ekg_edge_type ON ekg.edge (type);
"""


class Repository:
    def __init__(self, settings: Settings, events: EventPublisher) -> None:
        self._settings = settings
        self._events = events
        self._pool = None

    @property
    def backend(self) -> str:
        return "postgres" if self._pool is not None else "in-memory"

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            return
        try:
            import asyncpg  # type: ignore

            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA)
        except Exception as exc:
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "EKG_PG_INIT_FAILED",
                f"PostgreSQL init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def load_into(self, graph: Graph) -> int:
        if self._pool is None:
            return 0
        try:
            async with self._pool.acquire() as conn:
                node_rows = await conn.fetch("SELECT * FROM ekg.node")
                edge_rows = await conn.fetch("SELECT * FROM ekg.edge")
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
            return 0

    async def save_graph(self, graph: Graph, correlation_id: str) -> bool:
        if self._pool is None:
            return False
        try:
            async with self._pool.acquire() as conn:
                async with conn.transaction():
                    await conn.executemany(
                        """
                        INSERT INTO ekg.node (id, type, name, labels, properties, source, updated_at)
                        VALUES ($1,$2,$3,$4,$5,$6, now())
                        ON CONFLICT (id) DO UPDATE SET
                          type=EXCLUDED.type, name=EXCLUDED.name, labels=EXCLUDED.labels,
                          properties=EXCLUDED.properties, source=EXCLUDED.source, updated_at=now()
                        """,
                        [
                            (
                                n.id,
                                n.type.value,
                                n.name,
                                json.dumps(n.labels),
                                json.dumps(n.properties, default=str),
                                n.source,
                            )
                            for n in graph.all_nodes()
                        ],
                    )
                    await conn.executemany(
                        """
                        INSERT INTO ekg.edge (id, type, source_id, target_id, weight, properties)
                        VALUES ($1,$2,$3,$4,$5,$6)
                        ON CONFLICT (id) DO UPDATE SET
                          type=EXCLUDED.type, source_id=EXCLUDED.source_id,
                          target_id=EXCLUDED.target_id, weight=EXCLUDED.weight,
                          properties=EXCLUDED.properties
                        """,
                        [
                            (
                                e.id,
                                e.type.value,
                                e.source_id,
                                e.target_id,
                                e.weight,
                                json.dumps(e.properties, default=str),
                            )
                            for e in graph.all_edges()
                        ],
                    )
            return True
        except Exception as exc:
            self._events.route_error(
                correlation_id,
                "EKG_GRAPH_SAVE_FAILED",
                f"Failed to persist graph: {exc}",
                severity="MEDIUM",
            )
            return False
