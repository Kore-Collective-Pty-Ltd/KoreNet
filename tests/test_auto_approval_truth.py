from pathlib import Path


CONTROLLER = (
    Path(__file__).parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "AutoApprovalController.cs"
)


def test_automatic_approval_does_not_impersonate_hardcoded_approvers():
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    method = source.split('HttpPost("process-bryan-benjii-approvals")', 1)[1].split(
        'HttpPost("force-execute-approved-payments")', 1
    )[0]

    assert "[AllowAnonymous]" not in method
    assert "automatic_approval_provider_unavailable" in method
    assert "SubmitVoteAsync" not in method
    assert "bryan.maiden@korenet.vip" not in method
    assert "general.benjii@korenet.vip" not in method


def test_force_execution_fails_closed_without_execution_provider():
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    method = source.split('HttpPost("force-execute-approved-payments")', 1)[1].split(
        'HttpGet("pending-summary")', 1
    )[0]

    assert "[AllowAnonymous]" not in method
    assert "Status503ServiceUnavailable" in method
    assert "payment_execution_provider_unavailable" in method
    assert 'status = "FORCE_EXECUTED"' not in source
    assert 'success = true' not in method