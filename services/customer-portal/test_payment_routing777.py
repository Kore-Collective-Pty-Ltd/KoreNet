"""Synthetic unit fixtures only; never use these as production evidence."""
import hashlib
import hmac
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import payment_routing777 as r

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
IDENTITY = {"auth_method": "m365", "tenant": "tenant-a", "sub": "subject-a"}


def iso(d):
    return d.isoformat()


def fixture(route_id="route-a", bank="dest-a", rail="RTGS", currency="ZAR"):
    proof = {"state": "VERIFIED_ACTIVE", "evidenceRef": "synthetic-test",
             "observedAt": iso(NOW-timedelta(minutes=1)), "expiresAt": iso(NOW+timedelta(minutes=1))}
    values = dict(zip(r.FIELDS, ["source-bank", "acct:synthetic00001", "TREASURY", currency,
        bank, "acct:synthetic00002", currency, "DOMESTIC_CREDIT", "GROSS_REAL_TIME",
        "T_PLUS_0", rail, "corridor-"+bank, "RAIL_DECISION", "KOREORCHESTRATOR", "PIPELINE_TEST"]))
    return {"routeId": route_id, "tenantId": "tenant-a", "authorizedSubjects": ["subject-a"],
            "routeState": "AVAILABLE", "values": values, "originCurrency": currency,
            "validFrom": iso(NOW-timedelta(minutes=1)), "validUntil": iso(NOW+timedelta(minutes=1)),
            "minimumOriginAmount": "1", "maximumOriginAmount": "1000",
            "availableOriginAmount": "500", "equipmentIds": ["synthetic-gateway"],
            "proofs": {key: dict(proof) for key in ("source","destination","rail","corridor",
               "calendar","entitlement","engine","orchestrator","pipeline","liquidity")}}


def snapshot(*routes):
    return {"schema": "korenet.payment-routing777.evidence/v1", "snapshotId": "test-snapshot",
            "sourceId": "synthetic-test", "asOf": iso(NOW), "expiresAt": iso(NOW+timedelta(minutes=1)),
            "routes": list(routes)}


class Routing777Tests(unittest.TestCase):
    def run_options(self, data, selected=None, **extra):
        return r.options(data, IDENTITY, {"selected": selected or {}, **extra}, NOW)

    def test_directed_combinations_and_prefix(self):
        a = fixture()
        b = fixture("route-b", "dest-b", "ACH")
        data = snapshot(a,b)
        for n in range(len(r.FIELDS)):
            prefix = {k:a["values"][k] for k in r.FIELDS[:n]}
            out = self.run_options(data, prefix)
            self.assertIn(a["values"][r.FIELDS[n]], [x["id"] for x in out["options"]])
        mixed = dict(a["values"], rail="ACH")
        self.assertEqual(self.run_options(data, mixed)["status"], "NO_ELIGIBLE_COMBINATION")
        with self.assertRaises(ValueError):
            self.run_options(data, {"rail":"RTGS"})

    def test_tenant_subject_and_amount_bound(self):
        a = fixture()
        data = snapshot(a)
        self.assertEqual(self.run_options(data, amount="501")["status"], "NO_ELIGIBLE_COMBINATION")
        self.assertEqual(self.run_options(data, amount="500")["matchedRouteCount"], 1)
        other = dict(IDENTITY, sub="subject-b")
        self.assertEqual(r.options(data,other,{},NOW)["matchedRouteCount"], 0)
        other = dict(IDENTITY, tenant="tenant-b")
        self.assertEqual(r.options(data,other,{},NOW)["matchedRouteCount"], 0)
        with self.assertRaises(PermissionError):
            r.options(data,{"auth_method":"aad_jwt","sub":"subject-a"},{},NOW)

    def test_missing_or_expired_proofs_and_raw_account_never_eligible(self):
        a = fixture()
        del a["proofs"]["destination"]
        self.assertEqual(self.run_options(snapshot(a))["matchedRouteCount"], 0)
        a = fixture()
        a["proofs"]["source"]["expiresAt"] = iso(NOW)
        self.assertEqual(self.run_options(snapshot(a))["matchedRouteCount"], 0)
        a = fixture()
        a["values"]["originatorAccount"] = "1234567890"
        self.assertEqual(self.run_options(snapshot(a))["matchedRouteCount"], 0)
        a = fixture(rail="USETTL")
        self.assertEqual(self.run_options(snapshot(a))["matchedRouteCount"], 0)

    def test_missing_history_and_exact_amount_prechecks(self):
        a = fixture()
        d = snapshot(a)
        out = self.run_options(d,a["values"],amount="10")
        self.assertEqual(out["history"]["1d"]["state"],"UNAVAILABLE")
        self.assertIsNone(out["history"]["7d"]["successful"])
        for days, key in ((1,"1d"),(7,"7d")):
            a.setdefault("history",{})[key] = {
                "complete": True, "routeId": "route-a", "currency": "ZAR", "evidenceRef":"test-ref",
                "sourceId":"test-source","basis":"AUTHENTICATED_FINAL_OUTCOMES",
                "from":iso(NOW-timedelta(days=days)),"to":iso(NOW),
                "successful":{"count":0,"value":"0"},"failed":{"count":1,"value":"11.00"}}
        a["prechecks"] = {"compliance": {"state":"PASS","routeId":"route-a","subject":"subject-a",
            "currency":"ZAR","amount":"10","observedAt":iso(NOW),"expiresAt":iso(NOW+timedelta(minutes=1)),
            "evidenceRef":"test-precheck"}}
        out = self.run_options(d,a["values"],amount="10")
        self.assertEqual(out["history"]["1d"]["successful"]["value"],"0")
        self.assertEqual(out["preCompliance"]["state"],"PASS")
        self.assertEqual(out["preSettlement"]["state"],"NOT_AVAILABLE")
        self.assertFalse(out["executionAuthorized"])
        out = self.run_options(d,a["values"],amount="11")
        self.assertEqual(out["preCompliance"]["state"],"NOT_AVAILABLE")
        a["history"]["1d"]["complete"] = False
        self.assertEqual(self.run_options(d,a["values"])["history"]["1d"]["state"],"UNAVAILABLE")

    def test_ambiguous_tuple_explicit_route_and_no_unsigned_snapshot(self):
        a, b = fixture(), fixture("route-b")
        d = snapshot(a,b)
        self.assertEqual(self.run_options(d,a["values"])["status"],"SELECT_EXACT_ROUTE")
        self.assertEqual(self.run_options(d,a["values"],routeId="route-b")["routeId"],"route-b")
        self.assertEqual(self.run_options(d,a["values"],routeId="route-c")["status"],"NO_ELIGIBLE_COMBINATION")
        with tempfile.TemporaryDirectory() as tmp:
            path, key = Path(tmp)/"snapshot.json", Path(tmp)/"key"
            secret = b"x"*32
            key.write_bytes(secret)
            raw = json.dumps(d).encode()
            path.write_bytes(raw)
            with patch.dict(os.environ, {"PAYMENT_ROUTING777_SNAPSHOT":str(path),
                                        "PAYMENT_ROUTING777_HMAC_KEY_FILE":str(key)}):
                with self.assertRaises(r.RoutingUnavailable):
                    r.load_snapshot(NOW)
                Path(str(path)+".sig").write_text(hmac.new(secret,raw,hashlib.sha256).hexdigest())
                self.assertEqual(r.load_snapshot(NOW)["snapshotId"],"test-snapshot")
                with self.assertRaises(r.RoutingUnavailable):
                    r.load_snapshot(NOW+timedelta(minutes=2))
                path.write_bytes(raw+b" ")
                with self.assertRaises(r.RoutingUnavailable):
                    r.load_snapshot(NOW)

    def test_catalogue_is_declared_not_authorized(self):
        c=r.catalogue()
        self.assertEqual(len(c["groups"]),12)
        self.assertTrue(c["policy"]["defaultDeny"])
        self.assertFalse(c["policy"]["permitsFinancialExecution"])
        self.assertTrue(all(v["status"]=="DECLARED_NOT_AUTHORIZED" for g in c["groups"] for v in g["values"]))


if __name__ == "__main__":
    unittest.main()
