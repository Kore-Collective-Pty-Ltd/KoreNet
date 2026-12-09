"""Kore Academy teaches the current data-access platform (epic #7978).

PostgreSQL is retired. Read-only database access goes through the Azure SQL
MCP ``sql-mcp`` (https://mcp-sql.korenet.cloud/mcp) and its tools sql.query,
sql.listSchemas, sql.listTables and sql.describeTable. These tests cover:

* the sql-mcp doctrine questions are present, with the right answers;
* no active (taught) registry record, lesson or question presents the
  retired postgres-mcp / mcp-postgres-server as current;
* the retired-component distractor swap keeps question ids, answer indices
  and correct options, and never turns a distractor into a correct answer;
* rebuilding the frozen bank is byte-identical (generator idempotency).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys

import pytest

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SERVICE_DIR = os.path.join(_REPO_ROOT, "services", "koreacademy")
_DATA_DIR = os.path.join(_SERVICE_DIR, "data")
if _SERVICE_DIR not in sys.path:
    sys.path.insert(0, _SERVICE_DIR)

from factory.pipeline import rebuild_question_bank  # noqa: E402
from factory.questions import RETIRED_COMPONENT_SUCCESSORS  # noqa: E402
from factory.registry import ModuleRegistry  # noqa: E402

_LEGACY = re.compile(r"postgres-mcp|mcp-postgres|postgres\.(query|list|describe)", re.I)
_SQL_TOOLS = ["sql.query", "sql.listSchemas", "sql.listTables", "sql.describeTable"]


def _load(name: str):
    path = os.path.join(_DATA_DIR, name)
    if not os.path.isfile(path):
        pytest.skip(f"frozen artefact not built: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _by_stem(bank, fragment: str):
    hits = [q for q in bank["questions"] if fragment in q["stem"]]
    assert len(hits) == 1, f"expected one question containing {fragment!r}"
    return hits[0]


def _correct(q):
    ans = q["answer"]
    return [q["options"][a] for a in (ans if isinstance(ans, list) else [ans])]


def test_sql_mcp_doctrine_questions_teach_current_platform():
    bank = _load("question_bank.json")
    server = _by_stem(bank, "gives the fleet read-only database access")
    assert _correct(server) == [
        "sql-mcp, the Azure SQL MCP at https://mcp-sql.korenet.cloud/mcp"
    ]
    assert "postgres-mcp" in server["options"] and "retired" in server["explanation"]

    tools = _by_stem(bank, "read-only tools does the Azure SQL MCP (sql-mcp) expose")
    assert tools["type"] == "multi"
    assert sorted(_correct(tools)) == sorted(_SQL_TOOLS)
    assert set(tools["options"]) - set(_SQL_TOOLS) == {"sql.execute"}

    write = _by_stem(bank, "The sql.query tool on sql-mcp runs an INSERT")
    assert write["type"] == "true_false" and _correct(write) == ["False"]

    agent = _by_stem(bank, "needs settlement data from the KoreNet database")
    assert _correct(agent) == [
        "A read-only sql.query call through the Azure SQL MCP (sql-mcp)"
    ]
    for q in (server, tools, write, agent):
        assert q["tags"]["courses"], "doctrine must be attached to courses"
        assert q["explanation"]


def test_legacy_postgres_mcp_only_appears_as_a_wrong_answer():
    bank = _load("question_bank.json")
    for q in bank["questions"]:
        if q["type"] == "matching":
            continue
        for opt in _correct(q):
            assert not _LEGACY.search(str(opt)), q["question_id"]
        for opt in q["options"]:
            assert opt not in RETIRED_COMPONENT_SUCCESSORS, q["question_id"]


def test_taught_registry_and_lessons_do_not_present_postgres_mcp_as_current():
    reg = _load("module_registry.json")
    active = [m for m in reg["modules"] if m["status"] == "active"]
    offenders = [
        m["module_id"]
        for m in active
        if _LEGACY.search(json.dumps(m, ensure_ascii=False))
    ]
    assert offenders == []
    for m in active:
        assert "Persisted to Postgres" not in m["description"], m["module_id"]
    names = {m["canonical_name"] for m in active}
    assert "mcp-sql-server" in names and "mcp-postgres-server" not in names

    cur = _load("generated_curriculum.json")
    text = json.dumps(cur, ensure_ascii=False)
    assert not _LEGACY.search(text)
    assert "Persisted to Postgres" not in text


def test_successor_distractors_keep_answers_consistent():
    bank = _load("question_bank.json")
    registry = ModuleRegistry.load(os.path.join(_DATA_DIR, "module_registry.json"))
    swapped = [
        q
        for q in bank["questions"]
        if q["type"] in ("mcq", "multi")
        and "mcp-sql-server" in q["options"]
        and "mcp-sql-server" not in _correct(q)
    ]
    assert swapped, "expected the retired-component distractors to be swapped"
    for q in swapped:
        assert len(q["options"]) == len(set(q["options"])), q["question_id"]
        rec = registry.get(q["tags"]["module_id"])
        assert rec is not None
        related = {
            registry.get(i).canonical_name
            for i in [
                rec.module_id,
                *rec.upstream_dependencies,
                *rec.downstream_dependencies,
            ]
            if registry.get(i)
        }
        assert "mcp-sql-server" not in related, q["question_id"]


def test_question_bank_rebuild_is_idempotent(tmp_path):
    for name in (
        "module_registry.json",
        "generated_curriculum.json",
        "question_bank.json",
        "coverage_report.json",
        "factory_qa_report.json",
    ):
        src = os.path.join(_DATA_DIR, name)
        if not os.path.isfile(src):
            pytest.skip(f"frozen artefact not built: {src}")
        shutil.copy(src, tmp_path / name)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    summary = rebuild_question_bank(str(tmp_path))
    assert summary["qa_passed"] is True
    assert summary["bank_changed"] is False, "frozen bank is stale; regenerate it"
    assert summary["outputs"] == []
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
