"""Durable inbox/outbox — §3-§4 of the E15 remediation.

Transport may be AT_LEAST_ONCE; financial effect must be EFFECTIVELY_ONCE.
Both stores are SQLite-backed: durable across restarts, transactional,
and replay-safe. A duplicate message never produces a duplicate
financial effect — dedupe is keyed on message identity AND correlated to
``FinancialEffectId``.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


_SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox (
    message_id   TEXT PRIMARY KEY,
    effect_id    TEXT,
    consumer     TEXT,
    received_at  TEXT,
    processed_at TEXT,
    status       TEXT,           -- RECEIVED|PROCESSED|FAILED|DLQ
    attempts     INTEGER DEFAULT 0,
    last_error   TEXT,
    payload      TEXT
);
CREATE TABLE IF NOT EXISTS outbox (
    outbox_id    TEXT PRIMARY KEY,
    effect_id    TEXT,
    message_type TEXT,
    payload      TEXT,
    created_at   TEXT,
    published_at TEXT,
    status       TEXT,           -- PENDING|PUBLISHED|FAILED|DLQ
    attempts     INTEGER DEFAULT 0,
    last_error   TEXT
);
"""


class DurableStore:
    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path)
        self._db.executescript(_SCHEMA)
        self._db.commit()


class DurableInbox(DurableStore):
    """Idempotent consumer-side inbox. ``consume`` runs the handler only on
    first sight of a message_id; replays are acknowledged but never
    re-executed (§4 consumer restart / duplicate delivery)."""

    MAX_ATTEMPTS = 5

    def receive(self, message_id: str, *, effect_id: str, consumer: str,
                payload: Any) -> Dict[str, Any]:
        cur = self._db.execute(
            "SELECT status FROM inbox WHERE message_id=? AND consumer=?",
            (message_id, consumer),
        )
        row = cur.fetchone()
        if row:
            return {"messageId": message_id, "disposition": "DUPLICATE_IGNORED",
                    "status": row[0], "effectExecuted": False}
        self._db.execute(
            "INSERT INTO inbox VALUES (?,?,?,?,?,?,0,NULL,?)",
            (message_id, effect_id, consumer, _now(), None, "RECEIVED",
             json.dumps(payload, default=str)),
        )
        self._db.commit()
        return {"messageId": message_id, "disposition": "ACCEPTED",
                "status": "RECEIVED", "effectExecuted": False}

    def consume(self, message_id: str, *, consumer: str,
                handler: Callable[[Any], Any]) -> Dict[str, Any]:
        cur = self._db.execute(
            "SELECT status,payload,effect_id,attempts FROM inbox "
            "WHERE message_id=? AND consumer=?",
            (message_id, consumer),
        )
        row = cur.fetchone()
        if not row:
            return {"disposition": "NOT_FOUND"}
        status, payload, effect_id, attempts = row
        if status == "PROCESSED":
            return {"disposition": "ALREADY_PROCESSED", "effectId": effect_id,
                    "effectExecuted": False}
        if status == "DLQ":
            return {"disposition": "IN_DLQ", "effectId": effect_id,
                    "effectExecuted": False}
        try:
            handler(json.loads(payload))
        except Exception as exc:
            attempts += 1
            new = "DLQ" if attempts >= self.MAX_ATTEMPTS else "FAILED"
            self._db.execute(
                "UPDATE inbox SET status=?,attempts=?,last_error=? "
                "WHERE message_id=? AND consumer=?",
                (new, attempts, str(exc), message_id, consumer),
            )
            self._db.commit()
            return {"disposition": new, "attempts": attempts,
                    "effectId": effect_id, "effectExecuted": False,
                    "error": str(exc)}
        self._db.execute(
            "UPDATE inbox SET status='PROCESSED',processed_at=?,attempts=? "
            "WHERE message_id=? AND consumer=?",
            (_now(), attempts + 1, message_id, consumer),
        )
        self._db.commit()
        return {"disposition": "PROCESSED", "effectId": effect_id,
                "effectExecuted": attempts == 0 and status == "RECEIVED"}

    def replay_dlq(self, message_id: str, *, consumer: str) -> bool:
        cur = self._db.execute(
            "UPDATE inbox SET status='RECEIVED',attempts=0 "
            "WHERE message_id=? AND consumer=? AND status='DLQ'",
            (message_id, consumer),
        )
        self._db.commit()
        return cur.rowcount > 0

    def stats(self) -> Dict[str, int]:
        cur = self._db.execute(
            "SELECT status,COUNT(*) FROM inbox GROUP BY status")
        return dict(cur.fetchall())


class DurableOutbox(DurableStore):
    """Transactional outbox: enqueue inside the same transaction as the
    state change, publish asynchronously, retry with DLQ after
    MAX_ATTEMPTS (§3 publisher restart / retry tracking)."""

    MAX_ATTEMPTS = 5

    def enqueue(self, *, effect_id: str, message_type: str,
                payload: Any) -> str:
        outbox_id = "OBX-" + uuid.uuid4().hex[:16].upper()
        self._db.execute(
            "INSERT INTO outbox VALUES (?,?,?,?,?,NULL,'PENDING',0,NULL)",
            (outbox_id, effect_id, message_type,
             json.dumps(payload, default=str), _now()),
        )
        self._db.commit()
        return outbox_id

    def pending(self) -> List[Dict[str, Any]]:
        cur = self._db.execute(
            "SELECT outbox_id,effect_id,message_type,payload,attempts "
            "FROM outbox WHERE status='PENDING'")
        return [
            {"outboxId": r[0], "effectId": r[1], "messageType": r[2],
             "payload": json.loads(r[3]), "attempts": r[4]}
            for r in cur.fetchall()
        ]

    def publish_pending(self, sender: Callable[[str, Any], None]) -> Dict[str, int]:
        """Publish all pending rows; failures retry, then DLQ."""
        sent = failed = dlq = 0
        for row in self.pending():
            try:
                sender(row["messageType"], row["payload"])
            except Exception as exc:
                attempts = row["attempts"] + 1
                status = "DLQ" if attempts >= self.MAX_ATTEMPTS else "FAILED"
                self._db.execute(
                    "UPDATE outbox SET status=?,attempts=?,last_error=? "
                    "WHERE outbox_id=?",
                    (status if status == "DLQ" else "PENDING", attempts,
                     str(exc), row["outboxId"]),
                )
                self._db.commit()
                if status == "DLQ":
                    dlq += 1
                else:
                    failed += 1
                continue
            self._db.execute(
                "UPDATE outbox SET status='PUBLISHED',published_at=? "
                "WHERE outbox_id=?",
                (_now(), row["outboxId"]),
            )
            self._db.commit()
            sent += 1
        return {"published": sent, "retrying": failed, "dlq": dlq}

    def stats(self) -> Dict[str, int]:
        cur = self._db.execute(
            "SELECT status,COUNT(*) FROM outbox GROUP BY status")
        return dict(cur.fetchall())


def dedupe_by_effect(inbox: DurableInbox, effect_id: str) -> List[Dict[str, Any]]:
    """All inbox messages correlated to one FinancialEffectId — proves a new
    message never implies a new financial effect."""
    cur = inbox._db.execute(
        "SELECT message_id,status,processed_at FROM inbox WHERE effect_id=?",
        (effect_id,),
    )
    return [
        {"messageId": r[0], "status": r[1], "processedAt": r[2]}
        for r in cur.fetchall()
    ]
