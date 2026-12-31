"""Validate fixed count requests and the strict review-only export boundary."""
import copy
import importlib.util
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from test_korefactory_nexus import n

sys.modules["korefactory_nexus"] = n
spec = importlib.util.spec_from_file_location(
    "korefactory_registry_observation",
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "korefactory_registry_observation.py",
)
o = importlib.util.module_from_spec(spec)
spec.loader.exec_module(o)

CID = "9f0af042-d369-49aa-8a95-efe6749b62c4"
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


def envelope():
    counts = {
        "correlationId": CID,
        "fields": list(o.FIELDS),
        "rowCount": 1,
        "truncated": False,
        "rows": [dict.fromkeys(o.FIELDS, "0")],
    }
    value = {
        "provenance": {
            "sourceSystem": "mcp-sql",
            "originClassification": "LOCAL_IMPLEMENTATION",
            "policyDecision": "DIRECT_FLEET_CALL",
            "verificationBasis": "direct fleet-MCP tools/call sql_query",
            "authenticationMethod": "entra-oauth",
            "authenticatedPrincipal": "test-principal",
            "fabricated": False,
            "correlationId": CID,
            "timestampUtc": NOW.isoformat(),
        },
        "result": {
            "jsonrpc": "2.0",
            "id": CID,
            "result": {"content": [{"type": "text", "text": json.dumps(counts)}]},
        },
    }
    return value, counts


def exported(value, counts):
    value = copy.deepcopy(value)
    value["result"]["result"]["content"][0]["text"] = json.dumps(counts)
    return {"content": [{"type": "text", "text": json.dumps(value)}], "isError": False}


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.value, self.counts = envelope()

    def normalize(self):
        return o.empty_snapshot(exported(self.value, self.counts), CID, NOW)

    def test_query_is_fixed_and_parameterized(self):
        q = o.query(CID)
        self.assertEqual(q["server"], "sql")
        self.assertEqual(q["toolName"], "sql_query")
        self.assertEqual(q["args"]["params"], [*o.IDS, n.CAMPAIGN, n.CAMPAIGN])
        self.assertEqual(q["args"]["sql"].count("?"), 12)
        self.assertNotIn(n.CAMPAIGN, q["args"]["sql"])
        self.assertEqual(q["args"]["maxRows"], 1)

    def test_zero_returns_exact_review_only_snapshot(self):
        result = self.normalize()
        self.assertEqual(result, self.normalize())
        self.assertEqual(result["snapshot"]["missions"], dict.fromkeys(o.IDS))
        self.assertFalse(result["submissionAuthorized"])
        self.assertEqual(result["snapshotTrust"], "OPERATOR_EXPORT_UNVERIFIED")
        self.assertNotIn("test-principal", json.dumps(result))
        digest = result.pop("evidenceSha256")
        self.assertEqual(digest, n.digest(result))

    def test_nonzero_or_invalid_count_rejects(self):
        for count in (1, "1", False, None, "00", 0.0):
            with self.subTest(count=count):
                self.counts["rows"][0]["ExactMissionCount"] = count
                with self.assertRaisesRegex(n.InvalidInventory, "nonempty or invalid"):
                    self.normalize()

    def test_incomplete_read_rejected(self):
        self.counts["truncated"] = True
        with self.assertRaisesRegex(n.InvalidInventory, "incomplete"):
            self.normalize()

    def test_missing_row_rejected(self):
        self.counts["rows"] = []
        with self.assertRaisesRegex(n.InvalidInventory, "unexpected count row"):
            self.normalize()

    def test_stale_and_future_dates_rejected(self):
        for delta in (-301, 31):
            with self.subTest(delta=delta):
                self.value["provenance"]["timestampUtc"] = (
                    NOW + timedelta(seconds=delta)
                ).isoformat()
                with self.assertRaisesRegex(n.InvalidInventory, "stale or future"):
                    self.normalize()

    def test_correlation_mismatch_rejected_at_each_layer(self):
        for target in ("provenance", "rpc", "sql"):
            self.value, self.counts = envelope()
            if target == "provenance":
                self.value["provenance"]["correlationId"] = "different"
            elif target == "rpc":
                self.value["result"]["id"] = "different"
            else:
                self.counts["correlationId"] = "different"
            with self.subTest(target=target):
                with self.assertRaises(n.InvalidInventory):
                    self.normalize()

    def test_wrong_source_rejected(self):
        self.value["provenance"]["sourceSystem"] = "other"
        with self.assertRaisesRegex(n.InvalidInventory, "source provenance"):
            self.normalize()

    def test_gateway_error_rejected(self):
        with self.assertRaisesRegex(n.InvalidInventory, "reported an error"):
            o.empty_snapshot({"isError": True}, CID, NOW)

    def test_malformed_uuid_rejected(self):
        with self.assertRaises(ValueError):
            o.query("not-a-uuid")


if __name__ == "__main__":
    unittest.main()
