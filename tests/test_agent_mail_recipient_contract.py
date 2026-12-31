"""Isolated regression tests for the recipient-bound backend handler."""

import ast
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Optional
from unittest.mock import patch

import pytest
from fastapi import HTTPException, Request

SOURCE = Path(__file__).resolve().parents[1] / "services/benjii-prime/app.py"


def handler(records=(), persistence_error=None):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    fn = next(
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "authenticated_agent_inbox"
    )
    fn.decorator_list = []
    env = dict(
        globals(),
        _memory_records=lambda ns: records,
        _check_persistence=lambda: persistence_error,
    )
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SOURCE), "exec"), env)
    return env[fn.name]


def request(subject="subject", agent="agent"):
    return SimpleNamespace(
        state=SimpleNamespace(quest={"claims": {"sub": subject}, "agent_id": agent})
    )


def test_missing_identity():
    with pytest.raises(HTTPException) as err:
        handler()(SimpleNamespace(state=SimpleNamespace()))
    assert err.value.status_code == 401


@pytest.mark.parametrize(
    "bindings",
    [
        {},
        {"subject": {"agent_id": "other", "recipients": ["me"]}},
        {"subject": {"agent_id": "agent", "recipients": ["*"]}},
        {"subject": {"agent_id": "agent", "recipients": ["FLEET"]}},
        {"subject": {"agent_id": "agent", "recipients": [" me "]}},
    ],
)
def test_invalid_binding(bindings):
    with patch.dict(os.environ, AGENT_MAIL_RECIPIENT_BINDINGS=json.dumps(bindings)):
        with pytest.raises(HTTPException) as err:
            handler()(request())
        assert err.value.status_code == 403


def test_persistence_required():
    with patch.dict(
        os.environ,
        AGENT_MAIL_RECIPIENT_BINDINGS=json.dumps(
            {"subject": {"agent_id": "agent", "recipients": ["me"]}}
        ),
    ):
        with pytest.raises(HTTPException) as err:
            handler(persistence_error="unavailable")(request())
        assert err.value.status_code == 503


def test_recipient_and_correlation_isolation():
    from datetime import datetime, timezone

    def record(to, corr):
        return SimpleNamespace(
            stored_at=datetime.now(timezone.utc),
            payload={
                "key": corr,
                "value": {
                    "kind": "agent-message",
                    "to": to,
                    "correlationId": corr,
                    "verified": True,
                },
            },
        )

    with patch.dict(
        os.environ,
        AGENT_MAIL_RECIPIENT_BINDINGS=json.dumps(
            {"subject": {"agent_id": "agent", "recipients": ["me"]}}
        ),
    ):
        result = handler(
            [record("other", "target"), record("me", "other"), record("me", "target")]
        )(request(), "target")
    assert result["recipientBound"] is True
    assert len(result["changes"]) == 1
    assert result["changes"][0]["value"]["verified"] is False
    assert result["completeness"] == "UNKNOWN"


def test_historical_ack_is_diagnostic_only():
    from datetime import datetime, timezone

    def record(kind, recipient):
        return SimpleNamespace(
            stored_at=datetime.now(timezone.utc),
            payload={
                "key": "ack",
                "value": {
                    "kind": kind,
                    "to": recipient,
                    "inReplyTo": "target",
                    "verified": True,
                },
            },
        )

    with patch.dict(
        os.environ,
        AGENT_MAIL_RECIPIENT_BINDINGS=json.dumps(
            {"subject": {"agent_id": "agent", "recipients": ["me"]}}
        ),
    ):
        result = handler(
            [
                record("agent-ack", "me"),
                record("agent-ack", "other"),
                record("agent-ack", ["me"]),
                record("agent-ack", "fleet"),
                record("memory", "me"),
            ]
        )(request(), "target")
    assert len(result["changes"]) == 1
    assert result["changes"][0]["value"]["kind"] == "agent-ack"
    assert result["changes"][0]["value"]["verified"] is False
    assert result["senderVerification"] == "UNVERIFIED"
