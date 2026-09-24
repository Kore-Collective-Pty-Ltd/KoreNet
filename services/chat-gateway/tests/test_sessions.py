"""Tests for the durable agent chat SessionStore (file-fallback path).

Runs off-cluster (no service-account token), so the store uses the local JSON
file backing. Verifies create/list/get/append/rename/clear/delete, auto-title
from the first user message, turn cap trimming, and session cap trimming.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

# Make the chat-gateway app importable (services/chat-gateway on sys.path).
_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.sessions import SessionStore  # noqa: E402


def _store(tmp_path: Path, *, max_sessions: int = 100, max_turns: int = 400) -> SessionStore:
    settings = types.SimpleNamespace(
        sessions_namespace="korenet-copilot",
        sessions_configmap="chat-gateway-sessions",
        sessions_path=str(tmp_path / "sessions.json"),
        max_sessions=max_sessions,
        max_turns=max_turns,
    )
    return SessionStore(settings)


def test_create_and_list(tmp_path: Path) -> None:
    s = _store(tmp_path)
    created = s.create(agent_id="benjii-prime", twin_id="", title="")
    assert created["id"]
    assert created["title"] == "New chat"
    listed = s.list()
    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]
    assert listed[0]["agentId"] == "benjii-prime"
    assert listed[0]["turnCount"] == 0


def test_append_autotitles_and_persists(tmp_path: Path) -> None:
    s = _store(tmp_path)
    sid = s.create(agent_id="benjii-prime")["id"]
    s.append_turn(sid, "user", "How do I restart the settlement runbook?", agent_id="benjii-prime")
    s.append_turn(sid, "assistant", "You would use the runbook executor.", agent_id="benjii-prime")
    full = s.get(sid)
    assert full is not None
    assert len(full["turns"]) == 2
    assert full["title"].startswith("How do I restart")
    # A fresh store over the same file sees the persisted turns.
    reloaded = _store(tmp_path).get(sid)
    assert reloaded is not None
    assert len(reloaded["turns"]) == 2


def test_rename_clear_delete(tmp_path: Path) -> None:
    s = _store(tmp_path)
    sid = s.create()["id"]
    s.append_turn(sid, "user", "hello", agent_id="a")
    meta = s.rename(sid, "My chat")
    assert meta["title"] == "My chat"
    cleared = s.clear(sid)
    assert cleared["turnCount"] == 0
    assert s.delete(sid) is True
    assert s.delete(sid) is False
    assert s.get(sid) is None


def test_turn_cap_trims_oldest(tmp_path: Path) -> None:
    s = _store(tmp_path, max_turns=3)
    sid = s.create()["id"]
    for i in range(5):
        s.append_turn(sid, "user", f"msg-{i}", agent_id="a")
    full = s.get(sid)
    assert full is not None
    contents = [t["content"] for t in full["turns"]]
    assert contents == ["msg-2", "msg-3", "msg-4"]


def test_session_cap_keeps_recent(tmp_path: Path) -> None:
    s = _store(tmp_path, max_sessions=2)
    ids = [s.create(title=f"s{i}")["id"] for i in range(3)]
    listed = {m["id"] for m in s.list()}
    assert len(listed) == 2
    # The first (oldest) session is trimmed; the two most recent remain.
    assert ids[0] not in listed
    assert ids[1] in listed and ids[2] in listed


def test_unknown_session_raises(tmp_path: Path) -> None:
    s = _store(tmp_path)
    import pytest

    with pytest.raises(KeyError):
        s.append_turn("does-not-exist", "user", "hi")
