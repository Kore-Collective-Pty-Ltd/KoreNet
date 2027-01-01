"""Offline regression coverage. No external identity service, payments or network."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import approval_policy as policy
import escrow_signoff
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from signing_store import EnvelopeStore, StoreError


class InternalApprovalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = EnvelopeStore(str(Path(temp.name) / "envelopes.json"))
        self.env = self.store.create_envelope(
            subject="Review",
            payload="version one",
            created_by={"email": "creator@example.org"},
            signers=[{"email": "other@example.org"}],
        )
        self.args = dict(
            envelope_id=self.env["id"],
            actor="buddyf@korenet.cloud",
            revision=policy.envelope_revision(self.env),
            reason="Verified documents",
            correlation_id=str(uuid4()),
        )

    def test_replay_and_signature_preservation(self):
        updated = self.store.approve_pending(**self.args)
        self.assertEqual(updated["status"], "approved")
        self.assertEqual(updated["signers"], self.env["signers"])
        self.assertTrue(self.store.verify_audit_chain(updated["id"])["ok"])
        self.assertEqual(updated["audit"][-1]["actor"], self.args["actor"])
        with self.assertRaises(StoreError):
            self.store.approve_pending(**self.args)

    def test_stale_unqualified_and_empty(self):
        for change in (
            {"revision": "stale"},
            {"actor": "guy"},
            {"reason": " "},
            {"actor": policy.AGENT},
        ):
            with self.assertRaises(StoreError):
                self.store.approve_pending(**(self.args | change))
        self.assertEqual(self.store.get(self.env["id"]), self.env)

    def test_quorum_cannot_be_overridden(self):
        self.assertFalse(
            policy.reviewable(
                self.env | {"payload": '{"kind":"QUORUM_REQUEST_PROJECTION"}'}
            )
        )
        self.assertFalse(
            policy.reviewable(self.env | {"trustedQuorumPayloadSha256": "hash"})
        )

    def test_exact_roster_identity(self):
        tenant = str(uuid4())
        entries = [
            {"signerId": name, "entraObjectId": str(uuid4())} for name in policy.HUMANS
        ]
        with (
            patch.dict(os.environ, AZURE_TENANT_ID=tenant),
            patch.object(policy, "ROSTER") as roster,
        ):
            roster.read_text.return_value = json.dumps({"signers": entries})
            for entry in entries:
                user = dict(
                    auth_method="m365",
                    tenant=tenant,
                    email=entry["signerId"],
                    sub=entry["entraObjectId"],
                )
                self.assertEqual(policy.operator(user), user["email"])
                for bad in (
                    {"sub": str(uuid4())},
                    {"tenant": str(uuid4())},
                    {"auth_method": "service_key"},
                ):
                    self.assertIsNone(policy.operator(user | bad))

    def test_local_approval_key_status_distinguishes_local_configuration_from_trust(
        self,
    ):
        portal = rsa.generate_private_key(65537, 2048)
        agent = rsa.generate_private_key(65537, 2048)
        private_pem = portal.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode()

        def public_pem(key):
            return (
                key.public_key()
                .public_bytes(
                    serialization.Encoding.PEM,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                )
                .decode()
            )

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                policy.local_approval_key_status(),
                {
                    "portalKey": "missing",
                    "agentKey": "missing",
                    "keySeparation": "unverified",
                    "apiTrust": "unverified",
                },
            )
        with patch.dict(
            os.environ,
            SIGNING_APPROVAL_PRIVATE_KEY="invalid-test-key",
            IRON_SHEIKH_APPROVAL_PUBLIC_KEY="wrong-test-key",
        ):
            self.assertEqual(
                policy.local_approval_key_status(),
                {
                    "portalKey": "invalid",
                    "agentKey": "invalid",
                    "keySeparation": "unverified",
                    "apiTrust": "unverified",
                },
            )
        with patch.dict(
            os.environ,
            SIGNING_APPROVAL_PRIVATE_KEY=private_pem,
            IRON_SHEIKH_APPROVAL_PUBLIC_KEY=public_pem(agent),
        ):
            self.assertEqual(
                policy.local_approval_key_status(),
                {
                    "portalKey": "configured",
                    "agentKey": "configured",
                    "keySeparation": "separate",
                    "apiTrust": "unverified",
                },
            )
            self.assertTrue(policy.portal_approval_key_ready())
        with patch.dict(
            os.environ,
            SIGNING_APPROVAL_PRIVATE_KEY=private_pem,
            IRON_SHEIKH_APPROVAL_PUBLIC_KEY=public_pem(portal),
        ):
            self.assertEqual(
                policy.local_approval_key_status()["keySeparation"], "same-key"
            )
            self.assertFalse(policy.portal_approval_key_ready())
        with patch.dict(
            os.environ,
            SIGNING_APPROVAL_PRIVATE_KEY=public_pem(portal),
            IRON_SHEIKH_APPROVAL_PUBLIC_KEY=private_pem,
        ):
            self.assertFalse(policy.portal_approval_key_ready())
            self.assertEqual(policy.local_approval_key_status()["portalKey"], "invalid")
            self.assertEqual(policy.local_approval_key_status()["agentKey"], "invalid")

    def test_only_signed_positive_agent_approval(self):
        key = rsa.generate_private_key(65537, 2048)
        public = (
            key.public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode()
        )
        now = int(time.time())
        claims = dict(
            sub=policy.AGENT,
            iss=policy.AGENT,
            aud="korenet-internal-approval",
            kind="envelope",
            item=self.env["id"],
            revision=self.args["revision"],
            decision="APPROVED",
            reason="Review",
            evidence="desk/123",
            fabricated=False,
            iat=now,
            exp=now + 90,
            jti=str(uuid4()),
        )

        def check(data, signer=key):
            return policy.agent_approval(
                jwt.encode(data, signer, algorithm="RS256"), "envelope", self.env["id"]
            )

        with patch.dict(os.environ, IRON_SHEIKH_APPROVAL_PUBLIC_KEY=public):
            with self.assertRaises(jwt.InvalidSignatureError):
                check(claims, rsa.generate_private_key(65537, 2048))
            for bad in (
                {"item": "other"},
                {"decision": "REJECTED"},
                {"decision": "UNVERIFIED"},
                {"fabricated": True},
                {"exp": now - 1},
                {"exp": now + 301},
                {"evidence": ""},
                {"kind": "escrow"},
            ):
                with self.assertRaises((ValueError, jwt.PyJWTError)):
                    check(claims | bad)
            decision = check(claims)
            result = self.store.approve_pending(
                **(
                    self.args
                    | {"actor": decision["sub"], "evidence": decision["evidence"]}
                )
            )
            self.assertEqual(result["approval"]["actor"], policy.AGENT)
            self.assertEqual(result["approval"]["evidence"], "desk/123")

    def test_escrow_partition(self):
        base = dict(
            treasurySigned=False, legalSigned=False, finalStatus="AWAITING_SIGNATURE"
        )
        queue = dict(
            callerRole="Dual_Signer",
            pending=[
                dict(base, escrowId="act"),
                dict(base, escrowId="wait", signoffPolicy="Evidence"),
                dict(base, escrowId="credit", finalStatus="RELEASED_PENDING_CREDIT"),
                dict(base, escrowId="done", finalStatus="SETTLED"),
            ],
        )
        self.assertEqual(
            {
                k: [r["escrowId"] for r in v]
                for k, v in escrow_signoff.split_queue(queue, {}).items()
            },
            {"inbox": ["act"], "pending": ["wait", "credit"], "complete": ["done"]},
        )
