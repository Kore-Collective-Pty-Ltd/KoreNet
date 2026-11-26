import pytest

from Scripts import freeze_7777m_resend_instructions as f


def _t(pk):
    return next(t for t in f.TARGETS if t["instruction_pk"] == pk)


def test_targets_are_the_two_resends_on_the_register():
    import yaml

    reg = yaml.safe_load(open(f.REGISTER)).get("cases") or []
    text = repr(reg)
    assert [t["instruction_pk"] for t in f.TARGETS] == [15002, 15003]
    for t in f.TARGETS:
        assert t["uetr"] in text
        assert t["original_uetr"] in text


def test_event_records_freeze_never_confirms():
    ev = f.build_event(_t(15002), 1, "SPENDABLE")
    assert ev["EventType"] == "INSTRUCTION_FROZEN"
    assert ev["PriorStatus"] == "SPENDABLE" and ev["NewStatus"] == "FROZEN"
    assert ev["FinalityState"] == "BLOCKED_EXTERNAL"
    assert "CONFIRMED" not in ev["ConfirmationState"]


def test_check_row_accepts_spendable_and_frozen():
    t = _t(15003)
    assert (
        f.check_row(t, (t["uetr"], "7777777.7700", "USD", "SPENDABLE")) == "SPENDABLE"
    )
    assert f.check_row(t, (t["uetr"].upper(), 7777777.77, "USD", "FROZEN")) == "FROZEN"


@pytest.mark.parametrize(
    "row",
    [
        None,
        ("00000000-0000-0000-0000-000000000000", 7777777.77, "USD", "SPENDABLE"),
        ("cc9cf5a5-7a78-4c08-b928-e166b0216e13", 1.00, "USD", "SPENDABLE"),
        ("cc9cf5a5-7a78-4c08-b928-e166b0216e13", 7777777.77, "ZAR", "SPENDABLE"),
        ("cc9cf5a5-7a78-4c08-b928-e166b0216e13", 7777777.77, "USD", "SETTLED"),
        ("cc9cf5a5-7a78-4c08-b928-e166b0216e13", 7777777.77, "USD", "DISPATCHED"),
    ],
)
def test_check_row_refuses_mismatch_or_unfreezable(row):
    with pytest.raises(SystemExit):
        f.check_row(_t(15003), row)


def test_dry_run_writes_nothing(monkeypatch, capsys):
    monkeypatch.setattr(f, "apply", lambda: (_ for _ in ()).throw(AssertionError))
    assert f.main([]) == 0
    assert "dry run" in capsys.readouterr().out


def test_apply_requires_confirmation_phrase(monkeypatch):
    monkeypatch.setattr(f, "apply", lambda: (_ for _ in ()).throw(AssertionError))
    assert f.main(["--apply", "--confirm", "yes"]) == 2
