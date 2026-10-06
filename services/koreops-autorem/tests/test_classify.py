import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import classify


def ev(event_type="", payload=None, **kw):
    e = {"eventId": "evt-1", "correlationId": "corr-1", "eventType": event_type}
    if payload is not None:
        e["payload"] = payload
    e.update(kw)
    return e


class TestClassify(unittest.TestCase):
    def test_financial_topic_fails_closed(self):
        self.assertEqual(
            classify.classify(ev("POD.UNHEALTHY"), "korenet-payment-errors"),
            classify.CLASS_FINANCIAL,
        )
        self.assertEqual(
            classify.classify(ev("POD.UNHEALTHY"), "korenet-settlement-errors"),
            classify.CLASS_FINANCIAL,
        )

    def test_financial_keywords_fail_closed_any_topic(self):
        for et in (
            "PAYMENT.FAILED",
            "SETTLEMENT.MISMATCH",
            "LEDGER.POSTING.ERROR",
            "VAULT.ACCESS.DENIED",
            "RUNBOOK.EXECUTION_REJECTED",
            "TREASURY.RECON.BREAK",
        ):
            self.assertEqual(
                classify.classify(ev(et), "korenet-ops-events"),
                classify.CLASS_FINANCIAL,
                et,
            )

    def test_sentinel_and_gbcc_classes(self):
        self.assertEqual(
            classify.classify(ev("ANY"), "sentinel-escalations"),
            classify.CLASS_SENTINEL,
        )
        self.assertEqual(
            classify.classify(ev("KRPT.TIER2"), "korenet-ops-events"),
            classify.CLASS_SENTINEL,
        )
        self.assertEqual(
            classify.classify(ev("GBCC.HANDOVER.REQUESTED"), "gbcc-ops-events"),
            classify.CLASS_GBCC,
        )

    def test_ops_and_unknown(self):
        self.assertEqual(
            classify.classify(ev("POD.CRASHLOOP"), "korenet-infrastructure-errors"),
            classify.CLASS_OPS,
        )
        self.assertEqual(
            classify.classify(ev(""), "korenet-ops-events"),
            classify.CLASS_UNKNOWN,
        )


class TestIntent(unittest.TestCase):
    def test_financial_event_escalates_never_acts(self):
        intent = classify.resolve_intent(
            ev(
                "PAYMENT.FAILED",
                payload={
                    "remediation": {
                        "requestedAction": "restart-deployment",
                        "target": {
                            "kind": "deployment",
                            "namespace": "korenet",
                            "name": "anything",
                        },
                    }
                },
            ),
            classify.CLASS_FINANCIAL,
        )
        self.assertEqual(intent["kind"], "escalate")

    def test_explicit_restart_action(self):
        intent = classify.resolve_intent(
            ev(
                "INFRA.POD_UNHEALTHY",
                payload={
                    "remediation": {
                        "requestedAction": "restart-deployment",
                        "target": {
                            "kind": "deployment",
                            "namespace": "korenet",
                            "name": "chat-gateway",
                        },
                    }
                },
            ),
            classify.CLASS_OPS,
        )
        self.assertEqual(intent["kind"], "action")
        self.assertEqual(intent["action"], "restart-deployment")
        self.assertFalse(intent["denylisted"])

    def test_crashloop_hint_maps_to_restart(self):
        intent = classify.resolve_intent(
            ev("INFRA.ERROR", payload={"deployment": "edge-gateway", "code": "CrashLoopBackOff"}),
            classify.CLASS_OPS,
        )
        self.assertEqual(intent["kind"], "action")
        self.assertEqual(intent["action"], "restart-deployment")

    def test_denylisted_target_flagged(self):
        intent = classify.resolve_intent(
            ev(
                "INFRA.ERROR",
                payload={
                    "remediation": {
                        "requestedAction": "restart-deployment",
                        "target": {
                            "kind": "deployment",
                            "namespace": "korenet",
                            "name": "universal-settlement",
                        },
                    }
                },
            ),
            classify.CLASS_OPS,
        )
        self.assertEqual(intent["kind"], "action")
        self.assertTrue(intent["denylisted"])

    def test_non_grant_action_proposed(self):
        intent = classify.resolve_intent(
            ev(
                "INFRA.ERROR",
                payload={
                    "remediation": {
                        "requestedAction": "delete-deployment",
                        "target": {"kind": "deployment", "namespace": "korenet", "name": "x"},
                    }
                },
            ),
            classify.CLASS_OPS,
        )
        self.assertEqual(intent["kind"], "propose")
        self.assertEqual(intent["reason"], "action-not-in-grant")

    def test_dlq_backlog_propose_only(self):
        intent = classify.resolve_intent(
            ev("INFRA.DLQ_DEPTH_HIGH", payload={"queue": "citi-supernode"}),
            classify.CLASS_OPS,
        )
        self.assertEqual(intent["kind"], "propose")

    def test_unspecified_target_proposed(self):
        intent = classify.resolve_intent(
            ev("INFRA.ERROR", payload={"remediation": {"requestedAction": "restart-pod"}}),
            classify.CLASS_OPS,
        )
        self.assertEqual(intent["kind"], "propose")
        self.assertEqual(intent["reason"], "target-unspecified")


if __name__ == "__main__":
    unittest.main()
