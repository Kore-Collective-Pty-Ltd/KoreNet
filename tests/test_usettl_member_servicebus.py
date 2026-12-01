"""Tests for Scripts/usettl_member_servicebus.py — plan, filters, Bicep and gated apply."""

import importlib.util
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "usettl_member_servicebus", ROOT / "Scripts" / "usettl_member_servicebus.py"
)
sb = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sb
_spec.loader.exec_module(sb)


def consumer(sub, key, deployment, kind="bank-agent-node", slug=None, ctx="aks-a"):
    return {
        "context": ctx,
        "namespace": "ns",
        "deployment": deployment,
        "container": "c",
        "image": "x",
        "consumerKind": kind,
        "replicas": 1,
        "bankSlug": slug or sub.replace("-ledger-sync", ""),
        "bankKeyRaw": key,
        "bankKeyUnresolved": False,
        "topic": "rail-events",
        "subscription": sub,
    }


def live_sub(name, rules=None):
    return {
        "name": name,
        "lockDuration": "PT1M",
        "maxDeliveryCount": 10,
        "defaultMessageTimeToLive": "P14D",
        "deadLetteringOnMessageExpiration": True,
        "deadLetteringOnFilterEvaluationExceptions": True,
        "enableBatchedOperations": True,
        "requiresSession": False,
        "rules": rules if rules is not None else [{"name": "$Default", "sql": "1=1"}],
    }


INVENTORY = {
    "capturedAtUtc": "2026-11-29T00:00:00Z",
    "subscriptions": [
        live_sub("alpha-ledger-sync"),
        live_sub("beta-ledger-sync"),
        live_sub("orphan-ledger-sync"),
        live_sub("extra-ledger-sync", [{"name": "$Default", "sql": "1=1"}, {"name": "custom", "sql": "x=1"}]),
    ],
    "consumers": [
        consumer("alpha-ledger-sync", "alpha", "alpha-agent-node"),
        consumer("alpha-ledger-sync", "ALPHA", "edge-alpha", kind="other-image-possible-consumer"),
        consumer("beta-ledger-sync", "BETA_BANK", "beta-agent-node"),
        consumer("beta-ledger-sync", "BET", "korenet-edge-bank-agent", kind="other-image-possible-consumer"),
        consumer("gamma-ledger-sync", "gamma-bank", "gamma-agent-node"),
        consumer("extra-ledger-sync", "EXTRA", "extra-agent-node"),
    ],
}
REGISTRY = {
    "members": [
        {"bankNodeId": "alpha", "bic": "ALPHZZ00", "membership": "FOUNDING"},
        {"bankNodeId": "gamma", "bic": "GAMMZZ00", "membership": "ADMITTED"},
        {"bankNodeId": "delta", "bic": "DELTZZ00", "membership": "ADMITTED"},
    ]
}


class FilterTests(unittest.TestCase):
    def test_key_normalisation_mirrors_bank_agent_node(self):
        self.assertEqual(sb.normalise_key(" gamma-bank "), "GAMMA_BANK")
        self.assertIsNone(sb.normalise_key("unknown"))
        self.assertIsNone(sb.normalise_key(""))

    def test_transitional_keeps_property_less_messages_broadcast(self):
        self.assertEqual(sb.filter_expression(["B", "A"], "transitional"), "bankId IN ('A', 'B') OR bankId IS NULL")
        self.assertEqual(sb.filter_expression(["A"], "strict"), "bankId IN ('A')")

    def test_unsafe_literals_and_empty_keys_are_refused(self):
        with self.assertRaises(sb.ServiceBusPlanError):
            sb.filter_expression(["A') OR 1=1 OR ('"], "strict")
        with self.assertRaises(sb.ServiceBusPlanError):
            sb.filter_expression([], "strict")


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = sb.build_plan(INVENTORY, REGISTRY)
        self.by_sub = {e["subscription"]: e for e in self.plan["subscriptions"]}

    def test_keys_are_the_union_of_every_consumer(self):
        self.assertEqual(self.by_sub["alpha-ledger-sync"]["bankKeys"], ["ALPHA"])
        self.assertEqual(self.by_sub["alpha-ledger-sync"]["anomalies"], [])
        beta = self.by_sub["beta-ledger-sync"]
        self.assertEqual(beta["bankKeys"], ["BET", "BETA_BANK"])
        self.assertEqual(beta["anomalies"], ["COMPETING_CONSUMERS_WITH_DIVERGENT_KEYS_UNCONFIRMED"])

    def test_missing_subscription_with_consumer_is_created(self):
        self.assertEqual(self.by_sub["gamma-ledger-sync"]["action"], "CREATE_AND_FILTER")
        self.assertFalse(self.by_sub["gamma-ledger-sync"]["exists"])

    def test_unconsumed_and_custom_rule_subscriptions_are_left_alone(self):
        self.assertEqual(self.by_sub["orphan-ledger-sync"]["action"], "LEAVE_UNFILTERED_NO_CONSUMER")
        self.assertEqual(self.by_sub["extra-ledger-sync"]["action"], "LEAVE_UNFILTERED_REVIEW")
        self.assertNotIn("filters", self.by_sub["extra-ledger-sync"])

    def test_member_mapping(self):
        members = {m["bankNodeId"]: m for m in self.plan["members"]}
        self.assertEqual(members["alpha"]["canonicalStatus"], "SUBSCRIPTION_LIVE")
        self.assertEqual(members["gamma"]["canonicalStatus"], "SUBSCRIPTION_MISSING_CONSUMER_WAITING")
        self.assertEqual(members["delta"]["canonicalStatus"], "NO_SUBSCRIPTION_AND_NO_CONSUMER")

    def test_bicep_declares_filtered_subscriptions_only(self):
        bicep = sb.render_bicep(self.plan, INVENTORY)
        self.assertIn("name: 'alpha-ledger-sync'", bicep)
        self.assertIn("name: 'gamma-ledger-sync'", bicep)
        self.assertNotIn("orphan-ledger-sync", bicep)
        self.assertNotIn("extra-ledger-sync", bicep)
        self.assertIn("filterPhase == 'strict' ? 'bankId IN (\\'ALPHA\\')'", bicep)
        self.assertIn(f"name: '{sb.MEMBER_TOPIC}'", bicep)


class FakeAz:
    """In-memory Service Bus control plane for apply(), including the real-world
    quirk that a PUT/update on the reserved $Default rule removes it."""

    def __init__(self):
        self.topics = {
            "rail-events": {n["name"]: {r["name"]: r["sql"] for r in n["rules"]} for n in INVENTORY["subscriptions"]}
        }
        self.writes = []

    def __call__(self, args):
        joined = " ".join(args)
        if args[:3] == ["servicebus", "topic", "list"]:
            return json.dumps(list(self.topics))
        topic = args[args.index("--topic-name") + 1] if "--topic-name" in args else None
        if args[:4] == ["servicebus", "topic", "subscription", "list"]:
            return json.dumps([{"name": n} for n in self.topics.get(topic, {})])
        if args[:5] == ["servicebus", "topic", "subscription", "rule", "list"]:
            name = args[args.index("--subscription-name") + 1]
            return json.dumps(
                [{"name": k, "sqlFilter": {"sqlExpression": v}} for k, v in self.topics[topic][name].items()]
            )
        self.writes.append(joined)
        if args[:3] == ["servicebus", "topic", "create"]:
            self.topics[args[args.index("-n") + 1]] = {}
        elif args[:4] == ["servicebus", "topic", "subscription", "create"]:
            self.topics[topic][args[args.index("-n") + 1]] = {"$Default": "1=1"}
        elif args[:4] == ["servicebus", "topic", "subscription", "rule"]:
            sub = args[args.index("--subscription-name") + 1]
            rule = args[args.index("-n") + 1]
            rules = self.topics[topic][sub]
            if args[4] == "update" and rule == "$Default":
                rules.pop("$Default", None)
            elif args[4] in ("create", "update"):
                rules[rule] = args[args.index("--filter-sql-expression") + 1]
            elif args[4] == "delete":
                rules.pop(rule)
        return "{}"


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        plan_path = self.tmp / sb.PLAN_REL
        plan_path.parent.mkdir(parents=True)
        plan_path.write_text(json.dumps(sb.build_plan(INVENTORY, REGISTRY)), encoding="utf-8")
        self.az = FakeAz()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_apply(self, phase="transitional", execute=True, confirm=False, only=None):
        return sb.apply(self.tmp, self.az, phase, execute, only, confirm, "corr-1")

    def test_dry_run_writes_nothing(self):
        report = self.run_apply(execute=False)
        self.assertEqual(self.az.writes, [])
        self.assertEqual(report["byStatus"], {"WOULD_APPLY": 3})

    def test_execute_creates_verifies_then_deletes_and_is_idempotent(self):
        report = self.run_apply()
        self.assertEqual(report["byStatus"], {"APPLIED": 3})
        rail = self.az.topics["rail-events"]
        self.assertEqual(
            rail["alpha-ledger-sync"], {"bank-scope-transitional": "bankId IN ('ALPHA') OR bankId IS NULL"}
        )
        self.assertEqual(
            rail["gamma-ledger-sync"], {"bank-scope-transitional": "bankId IN ('GAMMA_BANK') OR bankId IS NULL"}
        )
        self.assertEqual(rail["orphan-ledger-sync"], {"$Default": "1=1"})
        self.assertIn(sb.MEMBER_TOPIC, self.az.topics)
        self.assertFalse(any(" rule update " in f" {w} " for w in self.az.writes))
        alpha_writes = [w for w in self.az.writes if "alpha-ledger-sync" in w]
        self.assertIn("rule create", alpha_writes[0])
        self.assertIn("rule delete", alpha_writes[1])
        writes = len(self.az.writes)
        self.assertEqual(self.run_apply()["byStatus"], {"ALREADY_APPLIED": 3})
        self.assertEqual(len(self.az.writes), writes)
        self.assertTrue((self.tmp / sb.RESULTS_DIR_REL / "apply-transitional-corr-1.json").is_file())

    def test_phase_switch_never_leaves_a_subscription_without_its_rule(self):
        self.run_apply()
        self.assertEqual(self.run_apply(phase="strict", confirm=True)["byStatus"], {"APPLIED": 3})
        self.assertEqual(
            self.az.topics["rail-events"]["alpha-ledger-sync"], {"bank-scope-strict": "bankId IN ('ALPHA')"}
        )

    def test_unmanaged_rule_halts_untouched(self):
        self.az.topics["rail-events"]["alpha-ledger-sync"]["someone-elses"] = "x=1"
        report = self.run_apply()
        self.assertEqual(report["haltedAt"], "alpha-ledger-sync")
        self.assertEqual(
            self.az.topics["rail-events"]["alpha-ledger-sync"], {"$Default": "1=1", "someone-elses": "x=1"}
        )

    def test_strict_requires_publisher_confirmation(self):
        with self.assertRaises(sb.ServiceBusPlanError):
            self.run_apply(phase="strict")
        self.assertEqual(self.az.writes, [])
        self.assertEqual(self.run_apply(phase="strict", confirm=True)["byStatus"], {"APPLIED": 3})

    def test_only_rejects_unfilterable_targets(self):
        with self.assertRaises(sb.ServiceBusPlanError):
            self.run_apply(only=["orphan-ledger-sync"])
        self.assertEqual(self.run_apply(only=["alpha-ledger-sync"])["byStatus"], {"APPLIED": 1})

    def test_verification_failure_halts_with_old_rule_intact(self):
        real = self.az.__call__

        def silent_create(args):
            if args[:5] == ["servicebus", "topic", "subscription", "rule", "create"]:
                self.az.writes.append(" ".join(args))
                return "{}"
            return real(args)

        report = sb.apply(self.tmp, silent_create, "transitional", True, None, False, "corr-2")
        self.assertEqual(report["haltedAt"], "alpha-ledger-sync")
        self.assertEqual(len(report["subscriptions"]), 1)
        self.assertEqual(self.az.topics["rail-events"]["alpha-ledger-sync"], {"$Default": "1=1"})
        self.assertFalse(any("rule delete" in w for w in self.az.writes))

    def test_bicep_rule_is_phase_named_and_never_default(self):
        bicep = sb.render_bicep(sb.build_plan(INVENTORY, REGISTRY), INVENTORY)
        self.assertIn("name: 'bank-scope-${filterPhase}'", bicep)
        self.assertNotIn("name: '$Default'", bicep)

    def test_key_change_swaps_via_staging_without_gap(self):
        self.run_apply()
        plan_path = self.tmp / sb.PLAN_REL
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        alpha = next(e for e in plan["subscriptions"] if e["subscription"] == "alpha-ledger-sync")
        alpha["filters"] = {p: sb.filter_expression(["ALPHA2"], p) for p in sb.PHASES}
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        seen_rules = []
        real = self.az.__call__

        def watching(args):
            out = real(args)
            if args[:4] == ["servicebus", "topic", "subscription", "rule"] and args[4] in ("create", "delete"):
                seen_rules.append(dict(self.az.topics["rail-events"]["alpha-ledger-sync"]))
            return out

        report = sb.apply(self.tmp, watching, "transitional", True, ["alpha-ledger-sync"], False, "corr-3")
        self.assertEqual(report["byStatus"], {"APPLIED": 1})
        self.assertTrue(all(seen_rules), "subscription was left with zero rules")
        self.assertEqual(
            self.az.topics["rail-events"]["alpha-ledger-sync"],
            {"bank-scope-transitional": "bankId IN ('ALPHA2') OR bankId IS NULL"},
        )


class IsolateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        inventory = json.loads(json.dumps(INVENTORY))
        for c in inventory["consumers"]:
            if c["deployment"] == "korenet-edge-bank-agent":
                c["consumerKind"] = "bank-agent-node"
        plan_path = self.tmp / sb.PLAN_REL
        plan_path.parent.mkdir(parents=True)
        plan_path.write_text(json.dumps(sb.build_plan(inventory, REGISTRY)), encoding="utf-8")
        self.az = FakeAz()
        self.kubectl_calls = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def kubectl(self, args):
        self.kubectl_calls.append(args)
        return ""

    def test_divergent_agent_moves_to_own_filtered_subscription_before_repoint(self):
        report = sb.isolate(self.tmp, self.az, self.kubectl, "transitional", True, "corr-iso")
        self.assertEqual(
            [(m["from"], m["subscription"], m["status"]) for m in report["moves"]],
            [("beta-ledger-sync", "beta-bet-ledger-sync", "APPLIED")],
        )
        self.assertEqual(
            self.az.topics["rail-events"]["beta-bet-ledger-sync"],
            {"bank-scope-transitional": "bankId IN ('BET') OR bankId IS NULL"},
        )
        set_env = [a for a in self.kubectl_calls if "set" in a]
        self.assertEqual(
            set_env,
            [
                [
                    "--context",
                    "aks-a",
                    "-n",
                    "ns",
                    "set",
                    "env",
                    "deploy/korenet-edge-bank-agent",
                    "BANK_SERVICE_BUS_SUBSCRIPTION=beta-bet-ledger-sync",
                ]
            ],
        )

    def test_dry_run_touches_nothing(self):
        report = sb.isolate(self.tmp, self.az, self.kubectl, "transitional", False, "corr-iso")
        self.assertEqual(report["moves"][0]["status"], "WOULD_APPLY")
        self.assertEqual((self.az.writes, self.kubectl_calls), ([], []))


class CommittedArtifactsTests(unittest.TestCase):
    def test_committed_plan_and_bicep_match_inventory(self):
        self.assertEqual(sb.check_outputs(ROOT, sb.plan_outputs(ROOT)), [])


if __name__ == "__main__":
    unittest.main()
