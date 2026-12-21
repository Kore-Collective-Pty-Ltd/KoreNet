"""NCD /ready must not queue behind the registry lock (kubelet probes every 5s)."""

from __future__ import annotations

import ast
import json
import logging
import os
import threading
import time
from pathlib import Path

from flask import Flask, jsonify

APP = Path(__file__).resolve().parents[1] / "services" / "ncd-portal" / "app.py"
NAMES = {"_ready_registry_count", "ready"}
ASSIGNS = {"_READY_CACHE_SECONDS", "_READY_STALE_SECONDS", "_READY_LOCK_WAIT_SECONDS"}


def _build(tmp_path, load):
    tree = ast.parse(APP.read_text(encoding="utf-8"))
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in NAMES:
            node.decorator_list = []
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in ASSIGNS for t in node.targets
        ):
            nodes.append(node)
    assert {n.name for n in nodes if isinstance(n, ast.FunctionDef)} == NAMES
    app = Flask(__name__)
    ns = {
        "os": os,
        "time": time,
        "json": json,
        "logging": logging,
        "threading": threading,
        "jsonify": jsonify,
        "_APP_READY": True,
        "_PACKS_DIR": str(tmp_path),
        "_registry_lock": threading.Lock(),
        "_load_registry": load,
        "_ready_cache": {"count": None, "at": 0.0},
        "_ready_cache_lock": threading.Lock(),
        "_migration_report": {"ok": True},
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP), "exec"), ns)
    app.add_url_rule("/ready", "ready", ns["ready"])
    return app.test_client(), ns


def test_ready_reports_registry_and_caches_the_count(tmp_path):
    calls = []
    client, _ = _build(
        tmp_path, lambda: calls.append(1) or [{"ncd_id": "A"}, {"ncd_id": "B"}]
    )
    for _ in range(3):
        response = client.get("/ready")
        assert response.status_code == 200
        assert response.json == {
            "status": "ready",
            "service": "ncd-portal",
            "registry_instruments": 2,
            "migration_ok": True,
        }
    assert len(calls) == 1


def test_ready_does_not_wait_for_a_held_registry_lock_when_a_recent_count_exists(
    tmp_path,
):
    client, ns = _build(tmp_path, lambda: [{"ncd_id": "A"}])
    assert client.get("/ready").status_code == 200
    ns["_ready_cache"]["at"] -= ns["_READY_CACHE_SECONDS"] + 1
    ns["_registry_lock"].acquire()
    try:
        started = time.monotonic()
        response = client.get("/ready")
        assert time.monotonic() - started < 1
    finally:
        ns["_registry_lock"].release()
    assert response.status_code == 200
    assert response.json["registry_instruments"] == 1


def test_ready_fails_closed_when_the_registry_cannot_be_read(tmp_path):
    def broken():
        raise RuntimeError("sql unavailable")

    client, _ = _build(tmp_path, broken)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json["reason"] == "registry_unavailable"


def test_ready_fails_closed_without_a_count_when_the_lock_stays_held(tmp_path):
    client, ns = _build(tmp_path, lambda: [{"ncd_id": "A"}])
    ns["_READY_LOCK_WAIT_SECONDS"] = 0.2
    ns["_registry_lock"].acquire()
    try:
        response = client.get("/ready")
    finally:
        ns["_registry_lock"].release()
    assert response.status_code == 503
