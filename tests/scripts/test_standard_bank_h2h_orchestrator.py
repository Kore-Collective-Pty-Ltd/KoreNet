from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


def test_orchestrate_liquidity_batch_fail_closed_without_live_flag():
    from korenet_infrastructure.sovereign import standard_bank_h2h_orchestrator as orch

    with patch.dict("os.environ", {"STANDARD_BANK_ISO20022_LIVE": "0"}, clear=False):
        with pytest.raises(RuntimeError, match="STANDARD_BANK_ISO20022_LIVE=1 required"):
            orch.orchestrate_liquidity_batch(
                runbook_id="RB-TEST",
                correlation_id="corr-1",
                source_account="051001645723",
                transfers=[
                    {
                        "beneficiaryName": "TEST",
                        "accountNumber": "1234567890",
                        "amount": "100.00",
                        "valueDate": "2026-06-03",
                    }
                ],
                evidence_dir=MagicMock(),
            )


def test_orchestrate_liquidity_batch_requires_source_account():
    from korenet_infrastructure.sovereign import standard_bank_h2h_orchestrator as orch

    with patch.dict("os.environ", {"STANDARD_BANK_ISO20022_LIVE": "1"}, clear=False):
        with pytest.raises(RuntimeError, match="source_account is required"):
            orch.orchestrate_liquidity_batch(
                runbook_id="RB-TEST",
                correlation_id="corr-1",
                source_account="",
                transfers=[
                    {
                        "beneficiaryName": "TEST",
                        "accountNumber": "1234567890",
                        "amount": "100.00",
                        "valueDate": "2026-06-03",
                    }
                ],
                evidence_dir=MagicMock(),
            )
