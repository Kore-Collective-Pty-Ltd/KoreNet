import hashlib
import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "services" / "benjii-prime")
)
import agent_mail_commit as m
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class TestCommit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.key = Ed25519PrivateKey.generate()
        path = self.root / "key.pem"
        path.write_bytes(
            self.key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        self.inbox = m.RecipientInbox(self.root, path, "test-key")
        self.corr = str(uuid.uuid4())
        self.message = "Read-only evidence check"
        self.mid = hashlib.sha256(
            f"out::benjii-prime::{self.corr}\n{self.message}".encode()
        ).hexdigest()[:32]
        self.body = {
            "key": f"to::benjii-prime::{self.corr}",
            "value": {
                "kind": "agent-message",
                "to": "benjii-prime",
                "from": {"agent": m.CONNECTOR},
                "replyTo": "connector-kid",
                "correlationId": self.corr,
                "inReplyTo": None,
                "messageId": self.mid,
                "message": self.message,
            },
        }
        self.ctx = {"claims": {"sub": "connector"}, "agent_id": "connector"}
        self.bindings = {
            "connector": {
                "agent_id": "connector",
                "recipients": [m.CONNECTOR, "connector-kid"],
            }
        }

    def valid(self):
        return m.validate_dispatch(self.body, self.ctx, self.bindings)

    def test_commit_and_replay_and_signature(self):
        d = self.valid()
        first = self.inbox.commit(d)
        record = json.loads((self.root / f"{self.corr}.json").read_text())
        self.assertEqual(first, self.inbox.commit(d))
        self.assertEqual(
            record, json.loads((self.root / f"{self.corr}.json").read_text())
        )
        c = self.inbox.changes(
            [m.CONNECTOR], self.corr, subject="connector", agent="connector"
        )[0]["value"]
        token = c["message"].split(":", 2)[-1]
        p = m.jwt.decode(
            token, self.key.public_key(), algorithms=["EdDSA"], audience=m.CONNECTOR
        )
        self.assertEqual(p["iss"], m.RECIPIENT)
        self.assertEqual(p["sub"], self.mid)
        self.assertEqual(p["correlationId"], self.corr)
        self.assertEqual(p["event"], "agent-mail.committed")
        self.assertFalse(first["executionVerified"])
        self.assertEqual(self.inbox.changes(["other"], self.corr), [])
        self.assertEqual(
            self.inbox.changes([m.RECIPIENT], self.corr)[0]["value"]["message"],
            self.message,
        )

    def test_unbound_or_mutated(self):
        for ctx in ({}, {"claims": {"sub": "wrong"}, "agent_id": "connector"}):
            with self.assertRaises(m.MailCommitError):
                m.validate_dispatch(self.body, ctx, self.bindings)
        self.body["value"]["message"] = "altered"
        with self.assertRaises(m.MailCommitError):
            self.valid()

    def test_failed_commit_never_signs(self):
        with (
            patch.object(m, "_atomic_write", side_effect=OSError("disk failure")),
            patch.object(m.jwt, "encode") as signer,
        ):
            with self.assertRaises(OSError):
                self.inbox.commit(self.valid())
            signer.assert_not_called()
        self.assertEqual(
            self.inbox.changes(
                [m.CONNECTOR], self.corr, subject="connector", agent="connector"
            ),
            [],
        )

    def test_signing_failure_then_restart(self):
        d = self.valid()
        with patch.object(
            m.jwt, "encode", side_effect=ValueError("signing unavailable")
        ):
            with self.assertRaises(ValueError):
                self.inbox.commit(d)
        self.assertEqual(
            self.inbox.changes(
                [m.CONNECTOR], self.corr, subject="connector", agent="connector"
            ),
            [],
        )
        restarted = m.RecipientInbox(self.root, self.inbox.key_file, "test-key")
        self.assertTrue(restarted.commit(d)["recipientCommitted"])

    def test_correlation_conflict(self):
        d = self.valid()
        self.inbox.commit(d)
        with self.assertRaises(m.MailCommitError):
            self.inbox.commit({**d, "message": "different"})

    def test_signed_receipt_is_bound_to_originating_principal(self):
        self.inbox.commit(self.valid())
        for subject, agent in (
            (None, None),
            ("other", "connector"),
            ("connector", "other"),
        ):
            self.assertEqual(
                self.inbox.changes(
                    [m.CONNECTOR], self.corr, subject=subject, agent=agent
                ),
                [],
            )
        self.assertEqual(
            len(
                self.inbox.changes(
                    [m.CONNECTOR], self.corr, subject="connector", agent="connector"
                )
            ),
            1,
        )

    def test_malformed_principal_and_wildcard_alias_rejected(self):
        for subject, agent in ((["connector"], "connector"), ("connector", 1)):
            with self.assertRaises(m.MailCommitError):
                m.validate_dispatch(
                    self.body,
                    {"claims": {"sub": subject}, "agent_id": agent},
                    self.bindings,
                )
        for alias in ("FLEET", " fleet ", " * ", "*"):
            bindings = {
                "connector": {
                    "agent_id": "connector",
                    "recipients": [m.CONNECTOR, "connector-kid", alias],
                }
            }
            with self.assertRaises(m.MailCommitError):
                m.validate_dispatch(self.body, self.ctx, bindings)
