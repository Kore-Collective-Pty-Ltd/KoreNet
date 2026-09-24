"""Full behavioural tests for the Communication layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import communication as comm  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = comm._Store(tmp_path)
    app = Flask(__name__)
    comm.register_communication(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_secure_messaging(client):
    r = _post(
        client,
        "/api/comm/messages",
        {
            "channel": "email",
            "to": "u@korenet.cloud",
            "from": "s@korenet.cloud",
            "subject": "Hi",
            "body": "secret text",
            "secure": True,
        },
    )
    assert r.status_code == 201
    m = r.get_json()["message"]
    assert m["secure"] is True and m["encrypt_at_rest"] is True
    bad = _post(client, "/api/comm/messages", {"channel": "smoke-signal", "to": "x"})
    assert bad.status_code == 400


def test_unified_inbox(client):
    _post(
        client,
        "/api/comm/messages",
        {"channel": "chat", "to": "ada@korenet.cloud", "body": "hey"},
    )
    _post(
        client,
        "/api/comm/notifications",
        {"user": "ada@korenet.cloud", "title": "Deploy done"},
    )
    inbox = client.get("/api/comm/inbox?user=ada@korenet.cloud").get_json()
    assert inbox["count"] == 2
    assert inbox["unread_notifications"] == 1
    kinds = {i["kind"] for i in inbox["items"]}
    assert kinds == {"message", "notification"}


def test_teams_integration_record_only(client):
    r = _post(
        client, "/api/comm/teams/post", {"channel": "Ops", "text": "rollout complete"}
    )
    assert r.status_code == 201
    assert r.get_json()["status"] == "queued"
    assert "record-only" in r.get_json()["note"]


def test_voice_video_sessions(client):
    v = _post(client, "/api/comm/voice/sessions", {"from": "a", "to": "b"}).get_json()[
        "session"
    ]
    assert v["kind"] == "voice" and v["status"] == "active"
    ended = _post(client, f"/api/comm/sessions/{v['id']}/end", {}).get_json()["session"]
    assert ended["status"] == "ended"
    assert ended["duration_s"] is not None
    # double-end -> 409
    assert _post(client, f"/api/comm/sessions/{v['id']}/end", {}).status_code == 409
    vid = _post(
        client, "/api/comm/video/sessions", {"from": "a", "to": "b"}
    ).get_json()["session"]
    assert vid["kind"] == "video"


def test_notification_center(client):
    n = _post(
        client,
        "/api/comm/notifications",
        {"user": "u1", "title": "Alert", "severity": "high"},
    ).get_json()["notification"]
    assert n["read"] is False
    _post(client, f"/api/comm/notifications/{n['id']}/read", {})
    lst = client.get("/api/comm/notifications?user=u1").get_json()
    assert lst["unread"] == 0


def test_broadcast(client):
    r = _post(
        client,
        "/api/comm/broadcast",
        {"audience": ["u1", "u2", "u3"], "title": "Maintenance", "severity": "warning"},
    )
    assert r.status_code == 201
    assert r.get_json()["delivered"] == 3
    assert client.get("/api/comm/notifications?user=u2").get_json()["count"] == 1


def test_event_subscriptions(client):
    _post(
        client,
        "/api/comm/subscriptions",
        {"subscriber": "svcA", "event_types": ["settlement.done", "payment.failed"]},
    )
    _post(
        client,
        "/api/comm/subscriptions",
        {"subscriber": "svcB", "event_types": ["payment.failed"]},
    )
    pub = _post(
        client,
        "/api/comm/events/publish",
        {"event_type": "payment.failed", "payload": {"id": 1}},
    ).get_json()
    assert pub["matched_subscribers"] == 2
    pub2 = _post(
        client, "/api/comm/events/publish", {"event_type": "settlement.done"}
    ).get_json()
    assert pub2["matched_subscribers"] == 1


def test_communication_analytics(client):
    _post(client, "/api/comm/messages", {"channel": "email", "to": "x"})
    _post(client, "/api/comm/messages", {"channel": "teams", "to": "y"})
    n = _post(
        client, "/api/comm/notifications", {"user": "u1", "title": "n"}
    ).get_json()["notification"]
    _post(client, f"/api/comm/notifications/{n['id']}/read", {})
    a = client.get("/api/comm/analytics").get_json()
    assert a["messages"] == 2
    assert a["by_channel"]["email"] == 1
    assert a["notification_read_rate"] == 1.0


def test_federation_messaging(client):
    r = _post(
        client,
        "/api/comm/federation/send",
        {"peer_org": "PartnerBank", "message": "settlement instruction ref"},
    )
    assert r.status_code == 201
    assert r.get_json()["federation"]["status"] == "routed"
    assert client.get("/api/comm/federation").get_json()["count"] == 1
    bad = _post(client, "/api/comm/federation/send", {"peer_org": "X"})
    assert bad.status_code == 400
