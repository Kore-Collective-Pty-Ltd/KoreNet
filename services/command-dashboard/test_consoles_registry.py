from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import consoles  # noqa: E402


def test_register_all_loads_modules_and_nav(tmp_path, monkeypatch):
    (tmp_path / "demo_desk.py").write_text(
        "NAV = [('Operations', 'Demo', '/demo')]\n"
        "def register(app, page):\n"
        "    app.add_url_rule('/demo', 'demo', lambda: page('Demo', '/demo', 'x'))\n"
    )
    (tmp_path / "_private.py").write_text("raise RuntimeError('must be skipped')\n")
    monkeypatch.setattr(consoles, "__path__", [str(tmp_path)])
    monkeypatch.setattr(consoles, "_nav", [])
    from flask import Flask

    app = Flask(__name__)
    assert consoles.register_all(app, lambda t, a, b: t) == ["demo_desk"]
    assert consoles.nav_entries() == [("Operations", "Demo", "/demo")]
    assert app.test_client().get("/demo").get_data(as_text=True) == "Demo"


def test_sidebar_merges_console_nav(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
    import app as dashboard

    monkeypatch.setattr(
        consoles,
        "_nav",
        [("Operations", "Demo Desk", "/demo-desk"), ("Desks", "New Desk", "/new")],
    )
    html = dashboard._sidebar("/new")
    assert '<a href="/demo-desk">Demo Desk</a>' in html
    assert html.index("Desks") < html.index(">System<")
    assert '<a href="/new" class="active">New Desk</a>' in html
