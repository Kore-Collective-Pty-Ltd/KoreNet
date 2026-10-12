import asyncio
from contextlib import closing
from pathlib import Path
import os

import pytest

from ekg.config import Settings
from ekg.graph import Graph
from ekg.models import Node, Edge, NodeType, EdgeType
from ekg.persistence import Repository


class Events:
    def __init__(self):
        self.errors = []

    def route_error(self, *arguments, **keywords):
        self.errors.append(arguments)


def test_sql_configuration(monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-setting")
    assert Settings().sql_connection_string == "nonsecret-setting"


def test_sql_graph_upsert_reload_and_atomic_failure():
    if os.getenv("KORENET_RUN_LOCALDB_TESTS") != "true":
        pytest.skip("Enable isolated SQL Server graph checks explicitly")
    import pyodbc

    database = "KoreKnowledgeGraphSqlTest"
    master_dsn = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;"
    with closing(pyodbc.connect(master_dsn, autocommit=True)) as master:
        assert master.execute("SELECT DB_ID(?)", (database,)).fetchone()[0] is None
        master.execute("CREATE DATABASE [KoreKnowledgeGraphSqlTest]")
        try:
            dsn = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE={database};Trusted_Connection=yes;"
            migration = (Path(__file__).parents[1] / "sql" / "001_graph.sql").read_text()
            with closing(pyodbc.connect(dsn, autocommit=True)) as connection:
                connection.execute(migration)
                connection.execute(migration)

            async def check():
                settings = Settings(sql_connection_string=dsn)
                events = Events()
                repository = Repository(settings, events)
                graph = Graph(settings)
                graph.upsert_node(Node(id="source", type=NodeType.UNKNOWN, name="Original", properties={"long": "x" * 10000}))
                graph.upsert_node(Node(id="target", type=NodeType.UNKNOWN, name="Target"))
                graph.upsert_edge(Edge(id="edge", sourceId="source", targetId="target", type=EdgeType.RELATED_TO))
                await repository.start()
                try:
                    assert await repository.save_graph(graph, "test")
                    graph.upsert_node(Node(id="source", type=NodeType.UNKNOWN, name="Updated", properties={"long": "x" * 10000}))
                    assert await repository.save_graph(graph, "test")
                    loaded = Graph(settings)
                    assert await repository.load_into(loaded) == 3
                    assert loaded.get_node("source").name == "Updated"
                    assert len(loaded.get_node("source").properties["long"]) == 10000
                    graph.upsert_node(Node(id="source", type=NodeType.UNKNOWN, name="MustRollback"))
                    graph.upsert_edge(Edge(id="bad-edge", sourceId="source", targetId="absent", type=EdgeType.RELATED_TO))
                    with pytest.raises(pyodbc.Error):
                        await repository.save_graph(graph, "test")
                    recovered = Graph(settings)
                    assert await repository.load_into(recovered) == 3
                    assert recovered.get_node("source").name == "Updated"
                    assert events.errors
                finally:
                    await repository.stop()

            asyncio.run(check())
        finally:
            master.execute("ALTER DATABASE [KoreKnowledgeGraphSqlTest] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            master.execute("DROP DATABASE [KoreKnowledgeGraphSqlTest]")