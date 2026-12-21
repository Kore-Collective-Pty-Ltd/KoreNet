"""Bank-side presettlement seam tests — unified settlement engine.

Every submitted payment is presettled from the infinity facility onto the
bank's own ledger BEFORE external dispatch; a failed presettlement blocks
submission (fail closed). Sovereign orchestrators are assigned per payment.
"""

import unittest

from ..engine import SettlementInstruction, UnifiedSettlementEngine
from .test_engine_acceptance import _engine, _ingest


def _authorized(engine, ins):
    engine.verify_beneficiary(ins.payment_id)
    engine.approve_compliance(ins.payment_id)
    engine.select_route(ins.payment_id)
    engine.request_authorization(ins.payment_id, maker="m1", checker="c1")


class _RecordingPresettler:
    def __init__(self, fail: bool = False):
        self.calls = []
        self.fail = fail

    def presettle(self, instruction):
        self.calls.append(instruction.payment_id)
        if self.fail:
            raise RuntimeError("no bank-side channel operable")
        return {
            "posting_id": "PRE-1",
            "kind": "PRESERTTLEMENT",
            "channel": "CORE_BANKING:FINACLE",
            "reference": "PRE-REF-1",
        }


class _AcceptingBankGateway:
    source = "test-bank"

    def __init__(self):
        self.submissions = []

    def submit(self, route, instruction):
        self.submissions.append(instruction.payment_id)
        return {
            "accepted": True,
            "submission_reference": "SUB-1",
            "acceptance_reference": "ACC-1",
            "source": "test-bank",
            "timestamp": "2026-12-19T00:00:00Z",
        }


class TestBankSidePresettlement(unittest.TestCase):
    def test_presettlement_runs_before_submission(self):
        presettler = _RecordingPresettler()
        gateway = _AcceptingBankGateway()
        engine = _engine(presettler=presettler, bank_gateway=gateway)
        ins = _ingest(engine)
        _authorized(engine, ins)

        res = engine.submit(ins.payment_id)

        self.assertEqual(presettler.calls, [ins.payment_id])
        self.assertEqual(gateway.submissions, [ins.payment_id])
        self.assertEqual(
            engine.instructions[ins.payment_id].presettlement["channel"],
            "CORE_BANKING:FINACLE",
        )
        orch = engine.instructions[ins.payment_id].settlement_orchestration
        self.assertEqual(
            orch["orchestrators"],
            ["eternal-dragon-kingdom", "emperor-satoshi"],
        )
        self.assertEqual(res.state, engine.state_of(ins.payment_id))

    def test_failed_presettlement_blocks_submission(self):
        presettler = _RecordingPresettler(fail=True)
        gateway = _AcceptingBankGateway()
        engine = _engine(presettler=presettler, bank_gateway=gateway)
        ins = _ingest(engine)
        _authorized(engine, ins)

        res = engine.submit(ins.payment_id)

        # presettlement attempted, external submission NEVER attempted
        self.assertEqual(presettler.calls, [ins.payment_id])
        self.assertEqual(gateway.submissions, [])
        self.assertNotEqual(res.state, "SETTLEMENT_PENDING")
        self.assertIsNone(engine.instructions[ins.payment_id].presettlement)

    def test_no_presettler_preserves_prior_behavior(self):
        gateway = _AcceptingBankGateway()
        engine = _engine(bank_gateway=gateway)
        ins = _ingest(engine)
        _authorized(engine, ins)

        engine.submit(ins.payment_id)

        self.assertEqual(gateway.submissions, [ins.payment_id])
        # orchestration manifest is still recorded on every payment
        orch = engine.instructions[ins.payment_id].settlement_orchestration
        self.assertIsNotNone(orch)
        self.assertEqual(
            orch["orchestrators"],
            ["eternal-dragon-kingdom", "emperor-satoshi"],
        )


if __name__ == "__main__":
    unittest.main()
