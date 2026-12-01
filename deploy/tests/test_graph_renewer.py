from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "k8s" / "mcp-graph" / "renew.py"
SPEC = importlib.util.spec_from_file_location("graph_renewer", SCRIPT)
assert SPEC and SPEC.loader
renew = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(renew)

TEAM = "fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4"
CHANNEL = "19:abc@thread.tacv2"
CHANNEL_RESOURCE = f"/teams/{TEAM}/channels/{CHANNEL}/messages"
ACBOPS = "/users/acbops@korenet.cloud/mailFolders('Inbox')/messages"
LIQUIDITY = "/users/acbliquidityops@korenet.cloud/mailFolders('Inbox')/messages"


def _env(monkeypatch) -> None:
    monkeypatch.setenv("TEAMS_TEAM_ID", TEAM)
    monkeypatch.setenv("TEAMS_CHANNEL_ID", CHANNEL)
    monkeypatch.delenv("TEAMS_CHANNEL_IDS", raising=False)
    monkeypatch.setenv("GRAPH_NOTIFICATION_URL", "https://mcp-graph.example/api/graph/notifications")
    monkeypatch.setenv("OPS_MAILBOX_UPNS", "acbops@korenet.cloud, acbliquidityops@korenet.cloud")


def _minutes_ahead(iso: str) -> float:
    expiry = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S.000Z").replace(tzinfo=timezone.utc)
    return (expiry - datetime.now(timezone.utc)).total_seconds() / 60


def test_lapsed_mailbox_subscription_is_recreated_with_mail_lifetime(monkeypatch) -> None:
    _env(monkeypatch)
    calls: list[tuple[str, str, dict | None]] = []

    def fake_http(method, url, token, body=None):
        calls.append((method, url, body))
        if method == "GET":
            return {"value": [
                {"id": "c1", "resource": CHANNEL_RESOURCE},
                {"id": "m1", "resource": ACBOPS},
            ]}
        return {"id": "new", "expirationDateTime": body.get("expirationDateTime") if body else None}

    monkeypatch.setattr(renew, "_http", fake_http)
    assert renew.renew_all("token") == 2

    patches = {url.rsplit("/", 1)[-1]: body for method, url, body in calls if method == "PATCH"}
    assert _minutes_ahead(patches["c1"]["expirationDateTime"]) <= 60
    assert _minutes_ahead(patches["m1"]["expirationDateTime"]) > 4000

    posts = [body for method, _url, body in calls if method == "POST"]
    assert [body["resource"] for body in posts] == [LIQUIDITY]
    assert posts[0]["changeType"] == "created"
    assert 4000 < _minutes_ahead(posts[0]["expirationDateTime"]) <= 4230


def test_mailboxes_are_optional(monkeypatch) -> None:
    _env(monkeypatch)
    monkeypatch.delenv("OPS_MAILBOX_UPNS")
    assert renew.mailbox_resources() == []
