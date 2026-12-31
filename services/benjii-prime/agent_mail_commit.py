"""Benjii Prime's own recipient inbox and Ed25519 commit receipts.

No gateway or other fleet agent can use this signer. Only newly authenticated
connector dispatches are accepted. Receipt publication is independent of execution.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import tempfile
import time
import uuid
from pathlib import Path

import jwt

CONNECTOR = "chatgpt-sovereign-connector"
RECIPIENT = "benjii-prime"


class MailCommitError(Exception):
    pass


def _uuid(value):
    if not isinstance(value, str) or str(uuid.UUID(value)) != value:
        raise MailCommitError("Invalid canonical correlation UUID")
    return value


def validate_dispatch(body, ctx, bindings):
    """Recipient and sender are bound to validated QUEST, never envelope claims."""
    claims = ctx.get("claims") if isinstance(ctx, dict) else None
    subject = claims.get("sub") if isinstance(claims, dict) else None
    agent = ctx.get("agent_id") if isinstance(ctx, dict) else None
    if (
        not isinstance(subject, str)
        or not subject
        or not isinstance(agent, str)
        or not agent
    ):
        raise MailCommitError("Unbound sender")
    binding = bindings.get(subject) if isinstance(bindings, dict) else None
    if not isinstance(binding, dict) or binding.get("agent_id") != agent:
        raise MailCommitError("Unbound sender")
    aliases = binding.get("recipients")
    if (
        not isinstance(aliases, list)
        or CONNECTOR not in aliases
        or RECIPIENT in aliases
        or any(
            not isinstance(a, str)
            or not a.strip()
            or a != a.strip()
            or a.casefold() in ("*", "fleet")
            for a in aliases
        )
    ):
        raise MailCommitError("Unbound connector identity")
    value = body.get("value") if isinstance(body, dict) else None
    if not isinstance(value, dict):
        raise MailCommitError("Invalid dispatch")
    sender = value.get("from")
    message = value.get("message")
    corr = _uuid(value.get("correlationId"))
    if (
        value.get("kind") != "agent-message"
        or value.get("to") != RECIPIENT
        or value.get("inReplyTo") is not None
        or not isinstance(sender, dict)
        or sender.get("agent") != CONNECTOR
        or value.get("replyTo") not in aliases
        or not isinstance(message, str)
        or not message
        or len(message.encode("utf-8")) > 65536
        or body.get("key") != f"to::{RECIPIENT}::{corr}"
    ):
        raise MailCommitError("Dispatch binding mismatch")
    expected = hashlib.sha256(
        f"out::{RECIPIENT}::{corr}\n{message}".encode()
    ).hexdigest()[:32]
    if value.get("messageId") != expected:
        raise MailCommitError("Message ID mismatch")
    return {
        "correlationId": corr,
        "messageId": expected,
        "message": message,
        "from": CONNECTOR,
        "to": RECIPIENT,
        "senderSubject": subject,
        "senderAgent": agent,
    }


def _atomic_write(path, data):
    """Commit on the mounted durable volume; a filesystem failure returns no ACK."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".commit-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, separators=(",", ":"), ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
        _sync_dir(path.parent)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _sync_dir(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _read(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


class RecipientInbox:
    """One authority-owned durable inbox. Lock and fsync must work on its volume."""

    def __init__(self, root, key_file, kid):
        self.root = Path(root)
        if not self.root.is_dir() or not re.fullmatch(
            r"[A-Za-z0-9_-]{1,80}", kid or ""
        ):
            raise MailCommitError("Receipt store or signer is not provisioned")
        self.key_file = Path(key_file)
        self.kid = kid

    def commit(self, dispatch):
        corr = _uuid(dispatch["correlationId"])
        path = self.root / f"{corr}.json"
        # The lock is held across original and receipt writes. A crash releases
        # it; identical retry can finish the receipt, never execute the work.
        with (self.root / f"{corr}.lock").open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if path.exists():
                record = _read(path)
                if record.get("dispatch") != dispatch:
                    raise MailCommitError("Conflicting correlation")
            else:
                record = {
                    "dispatch": dispatch,
                    "receiptId": str(uuid.uuid4()),
                    "committedAt": int(time.time()),
                }
                _atomic_write(path, record)
            # Re-fsync the committed original on recovery after an uncertain
            # directory sync. Never sign an uncommitted record.
            _sync_dir(self.root)
            if "token" not in record:
                claims = {
                    "iss": RECIPIENT,
                    "aud": CONNECTOR,
                    "sub": dispatch["messageId"],
                    "correlationId": corr,
                    "event": "agent-mail.committed",
                    "jti": record["receiptId"],
                    "iat": int(time.time()),
                }
                with self.key_file.open("rb") as key:
                    token = jwt.encode(
                        claims,
                        key.read(),
                        algorithm="EdDSA",
                        headers={"typ": "agent-ack+jwt", "kid": self.kid},
                    )
                record = {**record, "token": token}
                _atomic_write(path, record)
            return {
                "messageId": dispatch["messageId"],
                "receiptId": record["receiptId"],
                "recipientCommitted": True,
                "executionVerified": False,
            }

    def changes(self, recipients, correlation_id=None, *, subject=None, agent=None):
        # All newly committed messages are visible to the actual recipient;
        # only the originating connector can see the signed return envelope.
        if RECIPIENT not in recipients and CONNECTOR not in recipients:
            return []
        paths = (
            [self.root / f"{_uuid(correlation_id)}.json"]
            if correlation_id
            else sorted(
                self.root.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
            )[:100]
        )
        result = []
        for path in paths:
            if not path.is_file():
                continue
            record = _read(path)
            # Readers cannot see a newly published ACK before its fsync completes.
            corr = record["dispatch"]["correlationId"]
            with (self.root / f"{_uuid(corr)}.lock").open("a+b") as lock:
                fcntl.flock(lock, fcntl.LOCK_SH)
                record = _read(path)
                _sync_dir(self.root)
                d = record["dispatch"]
                if RECIPIENT in recipients:
                    result.append(
                        {
                            "key": f"to::{RECIPIENT}::{corr}",
                            "value": {
                                "kind": "agent-message",
                                "to": RECIPIENT,
                                "from": {"agent": CONNECTOR},
                                "replyTo": CONNECTOR,
                                "correlationId": corr,
                                "messageId": d["messageId"],
                                "message": d["message"],
                                "verified": False,
                            },
                        }
                    )
                # Aliases alone do not authorize a receipt read. Bind the return
                # to the exact validated principal of the original commit.
                if (
                    CONNECTOR in recipients
                    and isinstance(subject, str)
                    and bool(subject)
                    and isinstance(agent, str)
                    and bool(agent)
                    and d.get("senderSubject") == subject
                    and d.get("senderAgent") == agent
                    and "token" in record
                ):
                    result.append(
                        {
                            "key": f"to::{CONNECTOR}::{record['receiptId']}",
                            "value": {
                                "kind": "agent-message",
                                "to": CONNECTOR,
                                "from": {"agent": RECIPIENT},
                                "correlationId": record["receiptId"],
                                "inReplyTo": corr,
                                "message": f"agent-ack:{d['messageId']}:{record['token']}",
                                "verified": False,
                            },
                        }
                    )
        return result
