from Scripts import supersede_7777m_ledger_events as s


def test_one_event_per_original_and_never_confirms():
    events = s.build_events()
    assert [e["RawPayloadReference"] for e in events] == [
        "LE-GRR-20261006-085444-F8C9ED-0003",
        "LE-GRR-20261006-085444-F8C9ED-0004",
    ]
    for e in events:
        assert e["EventType"] == "PROVENANCE_FAILED"
        assert e["SourceAuthorityLevel"] == 0
        assert e["FinalityState"] == "BLOCKED_EXTERNAL"
        assert "CONFIRMED" not in e["ConfirmationState"]
    assert len({e["LedgerEventId"] for e in events}) == 2


def test_dry_run_writes_nothing(monkeypatch, capsys):
    monkeypatch.setattr(s, "apply", lambda ev: (_ for _ in ()).throw(AssertionError))
    assert s.main([]) == 0
    assert "dry run" in capsys.readouterr().out


def test_apply_requires_confirmation_phrase(monkeypatch):
    monkeypatch.setattr(s, "apply", lambda ev: (_ for _ in ()).throw(AssertionError))
    assert s.main(["--apply", "--confirm", "yes"]) == 2
