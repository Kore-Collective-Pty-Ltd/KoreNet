"""Tests for the Mission Control aggregation desk."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from consoles import mission_control as desk  # noqa: E402
from flask import Flask  # noqa: E402


def _client():
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    desk.register(app, page=lambda t, a, b: f"<h1>{t}</h1>{b}")
    return app.test_client()


def test_nav_registers_under_command():
    assert desk.NAV == [("Command", "Mission Control", "/mission-control")]


def test_page_renders_aggregation_shell():
    html = _client().get("/mission-control").get_data(as_text=True)
    assert "/api/commandos" in html
    assert "mc-upstreams" in html and "mc-sources" in html and "mc-desks" in html
    # every desk source poll is client-side against same-origin endpoints
    for _, path, _ in desk.SOURCE_POLLS:
        assert path in html


def test_page_has_ops_surface():
    html = _client().get("/mission-control").get_data(as_text=True)
    # operations panel: quick ops + universal action
    assert "mc-ops" in html and "mc-op-path" in html and "mc-op-go" in html
    assert "omega/endstate/refresh" in html
    assert "api/v1/knowledge/freshness-sweep" in html
