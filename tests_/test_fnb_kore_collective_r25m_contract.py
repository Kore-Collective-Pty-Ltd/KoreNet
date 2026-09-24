from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_bound_route_rejects_account_drift_before_transfer_creation():
    source = (ROOT / "KoreNet.API/Services/FNBTreasuryFlowOrchestrator.cs").read_text()
    method = source[source.index("ExecuteBoundVaultToTreasuryToCorporateAsync") :]

    mismatch = method.index("FNB treasury account binding mismatch")
    delegate = method.index("ExecuteVaultToTreasuryToCorporateAsync")
    assert mismatch < delegate


def test_executor_calls_only_the_account_bound_route():
    source = (ROOT / "Tools/runbook-executor/src/fnbKoreCollectiveR25mRunbook.ts").read_text()

    assert "api/v1/fnb/treasury/execute-bound-flow" in source
    assert "expectedTreasuryAccountId" in source
    assert "expectedCorporateAccountId" in source
    assert "leg1TransferId" in source
    assert "leg2TransferId" in source


def test_runbook_is_registered_as_executable_critical_money_movement():
    index = (ROOT / "Tools/runbook-executor/src/index.ts").read_text()
    spec = (ROOT / "config/runbooks/RB-FNB-KORE-COLLECTIVE-R25M-001.yaml").read_text()

    start = index.index("runbookId: FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID")
    registration = index[start : start + 1800]
    assert "executable: true" in registration
    assert "movesMoney: true" in registration
    assert "risk: 'CRITICAL'" in registration
    assert "approvalEnvelopeRequired" in spec
    assert "pnrPreflightRequired" in spec