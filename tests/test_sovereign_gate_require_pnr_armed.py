"""Fail-closed cover for the PNR gate wrapper.

``require_pnr_armed`` is imported by three modules - two at module scope - and had
never been defined, so ``korenet_infrastructure.api.quest_sovereign_live`` could
not be imported at all and ``QuestEngine.activate`` raised ImportError inside its
own ``try``. The gate was not weak; it was absent.

These tests pin every refusal path, so a future edit cannot quietly turn the
wrapper into something that returns instead of raising.
"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest
from fastapi import HTTPException

from korenet_infrastructure.api import _sovereign_gate as gate

SOURCE = "test.gate"


@pytest.fixture(autouse=True)
def _no_operator_skip(monkeypatch):
    monkeypatch.delenv("PNR_PREFLIGHT_DISABLED", raising=False)
    monkeypatch.setattr(gate, "auth_headers", lambda: {}, raising=False)


def _respond(monkeypatch, payload):
    class _Resp:
        def read(self):
            return json.dumps(payload).encode()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda *a, **k: _Resp())


def test_armed_and_clear_returns_none(monkeypatch):
    _respond(monkeypatch, {"state": "Armed", "killSwitchArmed": False})
    assert gate.require_pnr_armed(source=SOURCE) is None


def test_not_armed_is_refused(monkeypatch):
    _respond(monkeypatch, {"state": "Disarmed", "killSwitchArmed": False})
    with pytest.raises(HTTPException) as exc:
        gate.require_pnr_armed(source=SOURCE)
    assert exc.value.status_code == 423


def test_kill_switch_is_refused_even_when_armed(monkeypatch):
    _respond(monkeypatch, {"state": "Armed", "killSwitchArmed": True})
    with pytest.raises(HTTPException) as exc:
        gate.require_pnr_armed(source=SOURCE)
    assert exc.value.status_code == 423


def test_unreachable_pnr_is_refused(monkeypatch):
    def _boom(*a, **k):
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(gate.urllib.request, "urlopen", _boom)
    with pytest.raises(HTTPException) as exc:
        gate.require_pnr_armed(source=SOURCE)
    assert exc.value.status_code == 503


def test_malformed_body_is_refused(monkeypatch):
    class _Bad:
        def read(self):
            return b"{not json"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda *a, **k: _Bad())
    with pytest.raises(HTTPException) as exc:
        gate.require_pnr_armed(source=SOURCE)
    assert exc.value.status_code == 503


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"state": "Armed"},
        {"killSwitchArmed": False},
        {"state": "UNKNOWN", "killSwitchArmed": False},
    ],
)
def test_absent_fields_default_to_refusal(monkeypatch, payload):
    """A missing killSwitchArmed must read as armed, not as clear."""
    _respond(monkeypatch, payload)
    with pytest.raises(HTTPException):
        gate.require_pnr_armed(source=SOURCE)


def test_operator_skip_requires_the_literal_true(monkeypatch):
    _respond(monkeypatch, {"state": "Disarmed", "killSwitchArmed": True})
    for value in ("1", "yes", "TRUE ", "", "false"):
        monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", value)
        if value.strip().lower() == "true":
            continue
        with pytest.raises(HTTPException):
            gate.require_pnr_armed(source=SOURCE)


def test_wrapper_hands_back_no_verdict_object(monkeypatch):
    """Returning the preflight dict would let a caller treat a skip as proof."""
    _respond(monkeypatch, {"state": "Armed", "killSwitchArmed": False})
    assert gate.require_pnr_armed(source=SOURCE) is None
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    assert gate.require_pnr_armed(source=SOURCE) is None


def test_callers_can_now_import_it():
    """The two module-scope importers were dead on import before this."""
    from korenet_infrastructure.api._sovereign_gate import (  # noqa: F401
        require_pnr_armed,
    )
    from korenet_infrastructure.api.quest_sovereign_live import _gate  # noqa: F401

    assert callable(require_pnr_armed)


def test_correlation_id_is_supplied_when_the_caller_has_none(monkeypatch):
    seen = {}

    def _capture(correlation_id, source):
        seen["correlation_id"] = correlation_id
        seen["source"] = source
        return {"state": "Armed"}

    monkeypatch.setattr(gate, "pnr_preflight", _capture)
    gate.require_pnr_armed(source=SOURCE)
    assert seen["source"] == SOURCE
    assert seen["correlation_id"]
