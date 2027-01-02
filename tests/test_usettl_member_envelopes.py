"""Tests for the hardened 777.1.1 envelope schema and USETTL member envelope builder."""

import copy
import importlib.util
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "build_usettl_member_envelopes",
    ROOT / "Scripts" / "build_usettl_member_envelopes.py",
)
builder = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = builder
_spec.loader.exec_module(builder)

SCHEMA = json.loads((ROOT / builder.SCHEMA_REL).read_text(encoding="utf-8"))
AS_OF = datetime(2026, 11, 29, tzinfo=timezone.utc)
SHA = "a" * 64


class SchemaHardeningTests(unittest.TestCase):
    def setUp(self):
        self.validator = builder.build_validator(SCHEMA)
        self.env = {
            "schemaVersion": "777.1.1",
            "eventId": "7b1c314b-103e-5362-a494-86545650ec56",
            "eventType": "usettl.member.node.state",
            "eventVersion": 1,
            "eventTimeUtc": "2026-11-29T00:00:00Z",
            "sourceSystem": "usettl",
            "sourceRecordId": "bank:BAP-1",
            "category": "usettl-membership",
            "projectId": "p",
            "releaseClass": "777",
            "environment": "production",
            "correlationId": "19515f35-59be-5d33-aa7c-3fd7dedcc56d",
            "status": "ADMITTED",
            "evidenceState": "MEMBER_NODE_SIGNED_OFF",
            "memberNode": {
                "state": "MEMBER_NODE_SIGNED_OFF",
                "institutionId": "BANKXX00",
                "nodeId": "bank",
                "pairingId": "BAP-1",
                "signoffEvidenceRefs": ["config/usettl/pairing-manifests/bank.json"],
                "runtimeConnectivityVerified": False,
                "live": False,
            },
            "payload": {},
            "evidenceRefs": [
                {"ref": "config/usettl/member-bank-roots.json", "sha256": SHA}
            ],
            "receiptRefs": [],
            "security": {},
            "routing": {},
        }

    def errors(self, env):
        return builder.validation_errors(self.validator, env)

    def mutate(self, fn):
        env = copy.deepcopy(self.env)
        fn(env)
        return self.errors(env)

    def test_baseline_signed_off_envelope_is_valid(self):
        self.assertEqual(self.errors(self.env), [])

    def test_live_state_requires_live_and_connectivity_flags(self):
        def live_without_flags(e):
            e["evidenceState"] = "VALIDATED"
            e["memberNode"]["state"] = "LIVE"

        self.assertTrue(self.mutate(live_without_flags))

        def live_fully(e):
            e["evidenceState"] = "VALIDATED"
            e["memberNode"].update(
                state="LIVE", live=True, runtimeConnectivityVerified=True
            )

        self.assertEqual(self.mutate(live_fully), [])

    def test_live_flag_cannot_accompany_non_live_state(self):
        def blocked_but_live(e):
            e["evidenceState"] = "BLOCKED"
            e["memberNode"].update(state="BLOCKED", live=True)

        self.assertTrue(self.mutate(blocked_but_live))

    def test_signed_off_node_must_bind_institution_node_and_pairing(self):
        for key in ("institutionId", "nodeId", "pairingId"):
            with self.subTest(key=key):
                self.assertTrue(self.mutate(lambda e, k=key: e["memberNode"].pop(k)))
                self.assertTrue(
                    self.mutate(lambda e, k=key: e["memberNode"].__setitem__(k, ""))
                )

    def test_bank_verified_requires_signoff_evidence(self):
        def verified_no_refs(e):
            e["evidenceState"] = "VALIDATED"
            e["memberNode"].update(state="BANK_VERIFIED", signoffEvidenceRefs=[])

        self.assertTrue(self.mutate(verified_no_refs))

    def test_signed_off_requires_top_level_evidence(self):
        self.assertTrue(self.mutate(lambda e: e.__setitem__("evidenceRefs", [])))

    def test_evidence_and_receipt_refs_need_ref_and_sha256(self):
        self.assertTrue(self.mutate(lambda e: e.__setitem__("evidenceRefs", [{}])))
        self.assertTrue(
            self.mutate(
                lambda e: e.__setitem__(
                    "evidenceRefs", [{"ref": "x", "sha256": "nothex"}]
                )
            )
        )
        self.assertTrue(
            self.mutate(lambda e: e.__setitem__("receiptRefs", [{"ref": "r"}]))
        )

    def test_format_assertion_is_enforced(self):
        self.assertTrue(self.mutate(lambda e: e.__setitem__("eventId", "not-a-uuid")))
        self.assertTrue(
            self.mutate(lambda e: e.__setitem__("eventTimeUtc", "yesterday"))
        )


class CommittedEnvelopeTests(unittest.TestCase):
    def test_committed_envelopes_match_sources(self):
        result = builder.plan(ROOT, datetime.now(timezone.utc), "production")
        self.assertEqual(builder.check(ROOT, result), [])

    def test_no_envelope_claims_unevidenced_bank_state(self):
        index = json.loads(
            (ROOT / builder.OUT_DIR_REL / "index.json").read_text(encoding="utf-8")
        )
        registry = json.loads((ROOT / builder.REGISTRY_REL).read_text(encoding="utf-8"))
        self.assertEqual(index["memberCount"], len(registry["members"]))
        for row in index["members"]:
            env = json.loads(
                (ROOT / builder.OUT_DIR_REL / row["file"]).read_text(encoding="utf-8")
            )
            with self.subTest(member=row["bankNodeId"]):
                self.assertNotIn(env["memberNode"]["state"], {"BANK_VERIFIED", "LIVE"})
                self.assertFalse(env["memberNode"]["runtimeConnectivityVerified"])
                self.assertFalse(env["memberNode"]["live"])


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        (self.tmp / "config/usettl/pairing-manifests").mkdir(parents=True)
        (self.tmp / "config/desired-state").mkdir(parents=True)
        shutil.copy(ROOT / builder.SCHEMA_REL, self.tmp / builder.SCHEMA_REL)
        self.write(
            "config/usettl/member-bank-roots.json",
            {
                "members": [
                    {
                        "bankNodeId": "alpha",
                        "bic": "ALPHZZ00",
                        "bankName": "Alpha",
                        "jurisdiction": "ZZ",
                        "membership": "FOUNDING",
                        "pairingId": "BAP-ALPHA-001",
                        "routes": ["SWIFT"],
                        "evidence": "signed-manifest",
                    },
                    {
                        "bankNodeId": "beta",
                        "bic": "BETAZZ00",
                        "bankName": "Beta",
                        "jurisdiction": "ZZ",
                        "membership": "ADMITTED",
                        "pairingId": "BAP-BETA-001",
                        "routes": ["SWIFT"],
                        "evidence": "signed-manifest",
                    },
                ]
            },
        )
        self.write(
            "config/usettl/pairing-manifests/alpha.json",
            {
                "pairingId": "BAP-ALPHA-001",
                "bankNodeId": "alpha",
                "issuedAt": "2026-01-01T00:00:00Z",
                "expiresAt": "2027-01-01T00:00:00Z",
                "bankSignature": "MEUCIQ-test-signature",
            },
        )
        self.write(
            "config/usettl/pairing-manifests/beta.json",
            {
                "pairingId": "BAP-BETA-001",
                "bankNodeId": "beta",
                "issuedAt": "2025-01-01T00:00:00Z",
                "expiresAt": "2026-01-01T00:00:00Z",
                "bankSignature": "MEUCIQ-test-signature",
            },
        )
        self.write(
            "config/desired-state/cluster-zz.banks.json",
            {
                "ScopeKey": "aks-zz",
                "Components": [
                    {
                        "Name": "alpha-agent-node",
                        "Namespace": "bank-alphzz00",
                        "Baseline": {"baselineSource": "live-inventory-2026-11-24"},
                    },
                    {
                        "Name": "beta-agent-node",
                        "Namespace": "bank-betazz00",
                        "Baseline": {
                            "baselineSource": "declared 2026-11-25 (desk not yet deployed)"
                        },
                    },
                ],
            },
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, obj):
        (self.tmp / rel).write_text(json.dumps(obj), encoding="utf-8")

    def build(self, as_of=AS_OF):
        return builder.write(self.tmp, builder.plan(self.tmp, as_of, "production"))

    def envelope(self, node):
        return json.loads(
            (self.tmp / builder.OUT_DIR_REL / f"{node}.json").read_text(
                encoding="utf-8"
            )
        )

    def test_signed_unexpired_observed_member_is_signed_off(self):
        self.build()
        node = self.envelope("alpha")["memberNode"]
        self.assertEqual(
            self.envelope("alpha")["evidenceState"], "MEMBER_NODE_SIGNED_OFF"
        )
        self.assertEqual(node["state"], "MEMBER_NODE_SIGNED_OFF")
        self.assertEqual(
            node["signoffEvidenceRefs"], ["config/usettl/pairing-manifests/alpha.json"]
        )
        self.assertFalse(node["live"])

    def test_expired_and_unobserved_member_is_blocked_with_reasons(self):
        self.build()
        node = self.envelope("beta")["memberNode"]
        self.assertEqual(node["state"], "BLOCKED")
        self.assertIn("PAIRING_MANIFEST_EXPIRED", node["blockedReasons"])
        self.assertIn("AGENT_NODE_DESK_DECLARED_NOT_OBSERVED", node["blockedReasons"])

    def test_rebuild_is_idempotent_and_preserves_event_identity(self):
        self.build()
        first = self.envelope("alpha")
        self.assertEqual(
            self.build(as_of=datetime(2026, 12, 1, tzinfo=timezone.utc)), []
        )
        self.assertEqual(self.envelope("alpha"), first)

    def test_changed_source_reissues_only_affected_member(self):
        self.build()
        alpha, beta = self.envelope("alpha"), self.envelope("beta")
        self.write(
            "config/usettl/pairing-manifests/alpha.json",
            {
                "pairingId": "BAP-ALPHA-001",
                "bankNodeId": "alpha",
                "issuedAt": "2026-01-01T00:00:00Z",
                "expiresAt": "2027-01-01T00:00:00Z",
            },
        )
        changed = self.build()
        self.assertIn("alpha.json", changed)
        self.assertNotIn("beta.json", changed)
        self.assertNotEqual(self.envelope("alpha")["eventId"], alpha["eventId"])
        self.assertEqual(self.envelope("alpha")["memberNode"]["state"], "BLOCKED")
        self.assertEqual(self.envelope("beta"), beta)

    def test_stale_envelope_is_flagged_then_removed(self):
        self.build()
        (self.tmp / builder.OUT_DIR_REL / "gone.json").write_text(
            "{}", encoding="utf-8"
        )
        result = builder.plan(self.tmp, AS_OF, "production")
        self.assertIn("stale envelope file: gone.json", builder.check(self.tmp, result))
        self.assertIn("-gone.json", builder.write(self.tmp, result))
        self.assertFalse((self.tmp / builder.OUT_DIR_REL / "gone.json").exists())

    def test_duplicate_member_fails_closed(self):
        roots = json.loads(
            (self.tmp / builder.REGISTRY_REL).read_text(encoding="utf-8")
        )
        roots["members"].append(dict(roots["members"][0]))
        self.write(builder.REGISTRY_REL, roots)
        with self.assertRaises(builder.EnvelopeBuildError):
            builder.plan(self.tmp, AS_OF, "production")

    def test_ambiguous_pairing_sources_are_quarantined_without_admission_or_publish(
        self,
    ):
        self.build()
        beta = self.envelope("beta")
        for suffix in ("second", "third"):
            self.write(
                f"config/usettl/pairing-manifests/alpha-{suffix}.json",
                {
                    "bankNodeId": "alpha",
                    "pairingId": "BAP-ALPHA-001",
                    "issuedAt": "2026-02-01T00:00:00Z",
                    "expiresAt": "2027-02-01T00:00:00Z",
                    "bankSignature": "present-but-not-verified",
                },
            )
        result = builder.plan(self.tmp, AS_OF, "production")
        builder.write(self.tmp, result)
        alpha = self.envelope("alpha")
        self.assertEqual(result.ambiguous_members, ("alpha",))
        self.assertEqual(alpha["evidenceState"], "WAITING_FOR_SOURCE")
        self.assertEqual(alpha["memberNode"]["state"], "BLOCKED")
        self.assertEqual(alpha["memberNode"]["signoffEvidenceRefs"], [])
        self.assertEqual(alpha["status"], "FOUNDING")  # unchanged local registry label
        self.assertEqual(
            alpha["routing"]["publishState"], "BLOCKED_AMBIGUOUS_PAIRING_MANIFESTS"
        )
        self.assertFalse(alpha["memberNode"]["live"])
        self.assertFalse(alpha["memberNode"]["runtimeConnectivityVerified"])
        self.assertIn(
            "AMBIGUOUS_PAIRING_MANIFESTS", alpha["memberNode"]["blockedReasons"]
        )
        summary = alpha["payload"]["pairingManifest"]
        self.assertEqual(summary["resolution"], "AMBIGUOUS_QUARANTINED")
        self.assertEqual(len(summary["candidates"]), 3)
        for candidate in summary["candidates"]:
            self.assertEqual(
                builder.sha256_bytes((self.tmp / candidate["ref"]).read_bytes()),
                candidate["sha256"],
            )
            self.assertIn(
                {**candidate, "kind": "ksscp-pairing-manifest"},
                alpha["evidenceRefs"],
            )
        self.assertEqual(self.envelope("beta"), beta)
        self.assertEqual(
            builder.check(self.tmp, builder.plan(self.tmp, AS_OF, "production")), []
        )
        sent = []
        with self.assertRaisesRegex(builder.EnvelopeBuildError, "ambiguous"):
            builder.publish(self.tmp, result, sent.extend)
        self.assertEqual(sent, [])
        self.assertFalse((self.tmp / builder.PUBLISH_RECEIPTS_DIR_REL).exists())

    def test_envelopes_route_to_member_topic(self):
        self.build()
        routing = self.envelope("alpha")["routing"]
        self.assertEqual(
            (routing["namespace"], routing["topic"]),
            ("korenet-servicebus", "usettl-member-events"),
        )

    def test_publish_sends_every_envelope_with_event_id_and_records_receipt(self):
        self.build()
        sent = []
        receipt = builder.publish(
            self.tmp, builder.plan(self.tmp, AS_OF, "production"), sent.extend
        )
        self.assertEqual(len(sent), 2)
        alpha = self.envelope("alpha")
        msg = next(
            m for m in sent if m["application_properties"]["bankNodeId"] == "alpha"
        )
        self.assertEqual(msg["message_id"], alpha["eventId"])
        self.assertEqual(
            msg["application_properties"]["memberNodeState"], "MEMBER_NODE_SIGNED_OFF"
        )
        self.assertEqual(json.loads(msg["body"]), alpha)
        self.assertTrue((self.tmp / receipt["receiptRef"]).is_file())

    def test_publish_refuses_out_of_sync_envelopes_and_surfaces_send_failures(self):
        self.build()
        (self.tmp / builder.OUT_DIR_REL / "gone.json").write_text(
            "{}", encoding="utf-8"
        )
        sent = []
        with self.assertRaises(builder.EnvelopeBuildError):
            builder.publish(
                self.tmp, builder.plan(self.tmp, AS_OF, "production"), sent.extend
            )
        self.assertEqual(sent, [])
        (self.tmp / builder.OUT_DIR_REL / "gone.json").unlink()

        def broken(_messages):
            raise ConnectionError("unauthorized")

        with self.assertRaises(builder.EnvelopeBuildError):
            builder.publish(
                self.tmp, builder.plan(self.tmp, AS_OF, "production"), broken
            )
        self.assertFalse((self.tmp / builder.PUBLISH_RECEIPTS_DIR_REL).exists())


if __name__ == "__main__":
    unittest.main()
