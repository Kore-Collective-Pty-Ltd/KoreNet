import unittest

from Scripts.usettl_pmir_workflow_shadow import STAGES, inspect_order


class PMIRWorkflowShadowTests(unittest.TestCase):
    def test_complete_order_is_not_finality(self):
        result = inspect_order(STAGES)
        self.assertEqual(result["sequenceStatus"], "ORDER_MATCH")
        for key in (
            "releaseAuthorized",
            "bankAckVerified",
            "beneficiaryCreditVerified",
            "finalityVerified",
            "visibilityVerified",
        ):
            self.assertFalse(result[key])

    def test_provisional_post_requires_reservation(self):
        self.assertEqual(inspect_order([STAGES[1]])["sequenceStatus"], "INVALID")

    def test_preack_requires_provisional_post(self):
        self.assertEqual(
            inspect_order([STAGES[0], STAGES[2]])["sequenceStatus"], "INVALID"
        )

    def test_release_cannot_skip_pre_release_ack_in_this_sequence(self):
        self.assertEqual(
            inspect_order([*STAGES[:4], STAGES[5]])["sequenceStatus"], "INVALID"
        )

    def test_duplicate_stage(self):
        self.assertEqual(
            inspect_order([STAGES[0], STAGES[0]])["sequenceStatus"], "INVALID"
        )

    def test_dlt_only_not_bank_credit(self):
        result = inspect_order(STAGES[:4])
        self.assertEqual(result["sequenceStatus"], "INCOMPLETE")
        self.assertEqual(result["nextExpected"], "PRE_RELEASE_ACK")
        self.assertFalse(result["beneficiaryCreditVerified"])


if __name__ == "__main__":
    unittest.main()
