import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from config import AutoremConfig
from worker import AutoremWorker


def _event(action="restart-deployment", name="chat-gateway", ns="korenet", **extra):
    e = {
        "eventId": "evt-1",
        "correlationId": "corr-1",
        "eventType": "INFRA.POD_UNHEALTHY",
        "payload": {
            "remediation": {
                "requestedAction": action,
                "target": {"kind": "deployment", "namespace": ns, "name": name},
            }
        },
    }
    e.update(extra)
    return e


def _worker(armed=True, kill_clear=True, ns=("korenet", "default"), cooldown_s=900):
    cfg = AutoremConfig(
        remediation_namespaces=ns,
        action_cooldown_s=cooldown_s,
        actions_per_hour_max=5,
        autorem_armed=armed,
        max_delivery_attempts=5,
    )
    pub = MagicMock()
    pub.enabled.return_value = True
    act = MagicMock()
    act.pnr_status.return_value = (kill_clear, "test")
    act.resolve_namespace.return_value = ("korenet", "resolved")
    act.restart_deployment.return_value = {"ok": True}
    act.restart_pod.return_value = {"ok": True}
    return AutoremWorker(cfg, publisher=pub, actuator=act), pub, act


class TestGates(unittest.TestCase):
    def test_happy_path_executes_and_audits(self):
        w, pub, act = _worker()
        r = w.process(_event(), topic="korenet-ops-events", delivery_count=1)
        self.assertEqual(r["action"], "complete")
        self.assertEqual(r["reason"], "executed")
        act.restart_deployment.assert_called_once_with("korenet", "chat-gateway")
        types = [c.args[1] for c in pub.publish.call_args_list]
        self.assertIn("KOREOPS.AUTOREMEDIATION.EXECUTED", types)

    def test_not_armed_denies(self):
        w, pub, act = _worker(armed=False)
        r = w.process(_event(), topic="korenet-ops-events", delivery_count=1)
        self.assertEqual(r["reason"], "denied:not-armed")
        act.restart_deployment.assert_not_called()

    def test_kill_switch_denies(self):
        w, pub, act = _worker(kill_clear=False)
        r = w.process(_event(), topic="korenet-ops-events", delivery_count=1)
        self.assertEqual(r["reason"], "denied:killswitch")
        act.restart_deployment.assert_not_called()

    def test_denylisted_target_denied(self):
        w, pub, act = _worker()
        r = w.process(
            _event(name="universal-settlement"),
            topic="korenet-ops-events",
            delivery_count=1,
        )
        self.assertEqual(r["reason"], "denied:denylist")
        act.restart_deployment.assert_not_called()

    def test_namespace_outside_allowlist_denied(self):
        w, pub, act = _worker()
        r = w.process(
            _event(ns="kore-settlement"),
            topic="korenet-ops-events",
            delivery_count=1,
        )
        self.assertEqual(r["reason"], "denied:namespace")
        act.restart_deployment.assert_not_called()

    def test_financial_event_never_reaches_actuator(self):
        w, pub, act = _worker()
        e = _event()
        e["eventType"] = "PAYMENT.SETTLEMENT_FAILED"
        r = w.process(e, topic="korenet-payment-errors", delivery_count=1)
        self.assertEqual(r["action"], "complete")
        self.assertTrue(r["reason"].startswith("escalated"))
        act.restart_deployment.assert_not_called()

    def test_duplicate_message_id_completes_quietly(self):
        w, pub, act = _worker()
        w.process(_event(), topic="korenet-ops-events", delivery_count=1)
        r = w.process(_event(), topic="korenet-ops-events", delivery_count=1)
        self.assertEqual(r["reason"], "duplicate")
        self.assertEqual(act.restart_deployment.call_count, 1)

    def test_cooldown_blocks_repeat_action(self):
        w, pub, act = _worker()
        w.process(_event(), topic="t1", delivery_count=1)
        r = w.process(
            _event(eventId="evt-2", correlationId="c2"),
            topic="t2",
            delivery_count=1,
        )
        self.assertEqual(r["reason"], "cooldown")
        self.assertEqual(act.restart_deployment.call_count, 1)

    def test_self_produced_event_completed(self):
        w, pub, act = _worker()
        e = _event()
        e["producer"] = "koreops-autorem"
        r = w.process(e, topic="korenet-ops-events", delivery_count=1)
        self.assertEqual(r["reason"], "self-produced")
        act.restart_deployment.assert_not_called()

    def test_poison_message_deadletters(self):
        w, pub, act = _worker()
        r = w.process(_event(), topic="korenet-ops-events", delivery_count=6)
        self.assertEqual(r["action"], "deadletter")
        pub.publish_error.assert_called()

    def test_execution_failure_abandons(self):
        w, pub, act = _worker()
        act.restart_deployment.side_effect = RuntimeError("api gone")
        r = w.process(_event(), topic="korenet-ops-events", delivery_count=1)
        self.assertEqual(r["action"], "abandon")
        self.assertEqual(r["reason"], "execution-failed")

    def test_rate_cap_denies(self):
        w, pub, act = _worker()
        cfg = w._config
        # cap is 5; exhaust it with unique targets
        for i in range(5):
            w.process(
                _event(name=f"svc-{i}", eventId=f"e{i}", correlationId=f"c{i}"),
                topic="t",
                delivery_count=1,
            )
        r = w.process(
            _event(name="svc-x", eventId="ex", correlationId="cx"),
            topic="t",
            delivery_count=1,
        )
        self.assertEqual(r["reason"], "denied:rate-cap")


if __name__ == "__main__":
    unittest.main()
