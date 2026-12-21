import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from Scripts import rb_golive_remediation_validate_001 as validator  # noqa: E402


def test_replay_events_missing_counters_is_unverified(monkeypatch, tmp_path):
    responses = iter(
        [
            ({"state": 1, "killSwitchArmed": False}, None),
            ({"status": "healthy"}, None),
            ({"status": "healthy"}, None),
        ]
    )
    monkeypatch.setattr(validator, "http_get_json", lambda *_args: next(responses))

    context = validator.RunbookContext(
        runbook_id=validator.RUNBOOK_ID,
        correlation_id="9b43f878-6afc-4b77-b648-42595f874482",
        confirmation_phrase=(
            "CONFIRM RUNBOOK EXECUTION: RB-GOLIVE-REMEDIATION-VALIDATE-001"
        ),
        repo_root=tmp_path,
    )

    replay_step = validator.evaluate_steps(context)[1]

    assert replay_step["status"] == "UNVERIFIED"
    assert "missing" in replay_step["detail"].lower()


def test_replay_events_live_shapes_report_open_items(monkeypatch, tmp_path):
    responses = iter(
        [
            ({"state": 1, "killSwitchArmed": False}, None),
            (
                {
                    "recon": [
                        {"recon_status": "reconciled", "count": 109},
                        {"recon_status": "unreconciled", "count": 975},
                    ]
                },
                None,
            ),
            ({"openExceptions": [{"exception_type": "timeout", "count": 41}]}, None),
        ]
    )
    monkeypatch.setattr(validator, "http_get_json", lambda *_args: next(responses))

    context = validator.RunbookContext(
        runbook_id=validator.RUNBOOK_ID,
        correlation_id="864ad110-9a5c-42e3-ae11-ee46fa9541c0",
        confirmation_phrase=(
            "CONFIRM RUNBOOK EXECUTION: RB-GOLIVE-REMEDIATION-VALIDATE-001"
        ),
        repo_root=tmp_path,
    )

    replay_step = validator.evaluate_steps(context)[1]

    assert replay_step["status"] == "FAIL"
    assert "975 reconciliation" in replay_step["detail"]
    assert "41 open exception" in replay_step["detail"]


@pytest.mark.parametrize(
    "recon,exceptions,expected",
    [
        ({"breaks": 0}, {"open": 0}, "PASS"),
        ({"breaks": "0"}, {"count": "1"}, "FAIL"),
        ({"breaks": -1}, {"open": 0}, "UNVERIFIED"),
        ({"breaks": False}, {"open": 0}, "UNVERIFIED"),
        ({"breaks": 0.5}, {"open": 0}, "UNVERIFIED"),
        ({"breaks": "unknown"}, {"open": 0}, "UNVERIFIED"),
        ({"breaks": 0}, {"open": False}, "UNVERIFIED"),
        (
            {"recon": [{"recon_status": "unknown", "count": 0}]},
            {"open": 0},
            "UNVERIFIED",
        ),
        ({"recon": [None]}, {"open": 0}, "UNVERIFIED"),
        ({"breaks": 0}, {"openExceptions": [{}]}, "UNVERIFIED"),
        ({"recon": []}, {"openExceptions": []}, "PASS"),
    ],
)
def test_replay_counters_are_validated(
    monkeypatch, tmp_path, recon, exceptions, expected
):
    responses = iter(
        [
            ({"state": 1, "killSwitchArmed": False}, None),
            (recon, None),
            (exceptions, None),
        ]
    )
    monkeypatch.setattr(validator, "http_get_json", lambda *_args: next(responses))
    context = validator.RunbookContext(
        runbook_id=validator.RUNBOOK_ID,
        correlation_id="864ad110-9a5c-42e3-ae11-ee46fa9541c0",
        confirmation_phrase="CONFIRM RUNBOOK EXECUTION: RB-GOLIVE-REMEDIATION-VALIDATE-001",
        repo_root=tmp_path,
    )
    assert validator.evaluate_steps(context)[1]["status"] == expected
