import asyncio
import sys
from pathlib import Path

import pytest

# This service has its own pytest rootdir; expose the repo-level test support.
_REPO_ROOT = str(Path(__file__).resolve().parents[4])
if _REPO_ROOT not in sys.path:
    sys.path.append(_REPO_ROOT)

from ekg.config import Settings
from ekg.graph import Graph
from ekg.models import Edge, EdgeType, Node, NodeType
from ekg.persistence import Repository


class Events:
    def __init__(self):
        self.errors = []

    def route_error(self, *arguments, **keywords):
        self.errors.append(arguments)


def test_sql_configuration(monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-setting")
    assert Settings().sql_connection_string == "nonsecret-setting"


def test_sql_graph_upsert_reload_and_atomic_failure(monkeypatch):
    import pyodbc

    from korenet_infrastructure.testing.azure_sql import disposable_database

    with disposable_database("KoreKnowledgeGraphSqlTest", monkeypatch) as db:
        dsn = db.dsn
        db.execute_file(Path(__file__).parents[1] / "sql" / "001_graph.sql", times=2)

        async def check():
            settings = Settings(sql_connection_string=dsn)
            events = Events()
            repository = Repository(settings, events)
            graph = Graph(settings)
            graph.upsert_node(
                Node(
                    id="source",
                    type=NodeType.UNKNOWN,
                    name="Original",
                    properties={"long": "x" * 10000},
                )
            )
            graph.upsert_node(Node(id="target", type=NodeType.UNKNOWN, name="Target"))
            graph.upsert_edge(
                Edge(
                    id="edge",
                    sourceId="source",
                    targetId="target",
                    type=EdgeType.RELATED_TO,
                )
            )
            await repository.start()
            try:
                assert await repository.save_graph(graph, "test")
                graph.upsert_node(
                    Node(
                        id="source",
                        type=NodeType.UNKNOWN,
                        name="Updated",
                        properties={"long": "x" * 10000},
                    )
                )
                assert await repository.save_graph(graph, "test")
                loaded = Graph(settings)
                assert await repository.load_into(loaded) == 3
                assert loaded.get_node("source").name == "Updated"
                assert len(loaded.get_node("source").properties["long"]) == 10000
                graph.upsert_node(
                    Node(id="source", type=NodeType.UNKNOWN, name="MustRollback")
                )
                graph.upsert_edge(
                    Edge(
                        id="bad-edge",
                        sourceId="source",
                        targetId="absent",
                        type=EdgeType.RELATED_TO,
                    )
                )
                with pytest.raises(pyodbc.Error):
                    await repository.save_graph(graph, "test")
                recovered = Graph(settings)
                assert await repository.load_into(recovered) == 3
                assert recovered.get_node("source").name == "Updated"
                assert events.errors
            finally:
                await repository.stop()

        asyncio.run(check())
