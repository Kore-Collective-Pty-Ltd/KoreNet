import pytest
import yaml

from Scripts import record_wise_2398890377_cancelled as w

GOOD = dict(
    id=2398890377,
    status="cancelled",
    reference=w.TARGET["reference"],
    sourceCurrency="USD",
    sourceValue=9999993.89,
    created="2026-09-29 07:38:31",
)


def test_target_is_on_no_recredit_register():
    cases = yaml.safe_load(open("config/omegafinal/no-recredit-register.v1.yaml"))[
        "cases"
    ]
    wise = [c for c in cases if c["caseId"].startswith("NRC-WISE")]
    assert wise and w.TARGET["uetr"] in wise[0]["identifiers"]["uetrs"]


def test_cancelled_transfer_builds_terminal_event():
    w.check_transfer(GOOD)
    ev = w.build_event(GOOD)
    assert ev["FinalityState"] == "TERMINAL_CANCELLED"
    assert ev["ConfirmationState"] == "REFUTED"
    assert ev["SourceAuthorityLevel"] == 4


@pytest.mark.parametrize(
    "change",
    [
        dict(status="incoming_payment_waiting"),
        dict(status="outgoing_payment_sent"),
        dict(id=1),
        dict(reference="OTHER"),
        dict(sourceCurrency="EUR"),
        dict(sourceValue=5000000.0),
    ],
)
def test_refuses_unless_expected_cancelled_transfer(change):
    with pytest.raises(SystemExit):
        w.check_transfer({**GOOD, **change})


def test_dry_run_writes_nothing(monkeypatch, capsys):
    monkeypatch.setattr(w, "apply", lambda ev: pytest.fail("apply called"))
    assert w.main([], fetch=lambda _id: GOOD) == 0
    assert "dry run" in capsys.readouterr().out


def test_apply_requires_phrase():
    assert (
        w.main(
            ["--apply", "--confirm", "nope"], fetch=lambda _id: pytest.fail("fetched")
        )
        == 2
    )
