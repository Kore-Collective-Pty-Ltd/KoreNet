"""Custody-confirmation wiring must never publish unverified evidence."""

import json
import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "services", "ncd-portal"),
)

import custody_confirmations_publish as publish_mod  # noqa: E402
from custody_confirmation_requests import build_requests  # noqa: E402


def _record(**overrides):
    record = {
        "ncd_id": "BARC-NCD-1",
        "isin": "US5949181045",
        "include_euroclear": True,
    }
    record.update(overrides)
    return record


def _confirmation(reference="EOC-REAL-1"):
    return {
        "reference": reference,
        "source": "EUROCLEAR",
        "confirmedAtUtc": "2026-09-18T00:00:00Z",
    }


def test_only_claimed_instruments_with_valid_isins_are_asked_about():
    snapshot = {
        "instruments": [
            _record(),
            _record(ncd_id="B-2", isin="US0378331005"),
            _record(ncd_id="B-3", include_euroclear=False),
            _record(ncd_id="B-4", isin="NOT-AN-ISIN"),
        ]
    }
    requests, stats = build_requests(snapshot)

    assert requests == {
        "EUROCLEAR:US5949181045": "US5949181045",
        "EUROCLEAR:US0378331005": "US0378331005",
    }
    assert stats["claimed"] == 3
    assert stats["invalid_isin"] == 1


def test_claiming_euroclear_never_becomes_its_own_confirmation():
    # The registry flag decides who we ask, never what the answer is.
    requests, _ = build_requests({"instruments": [_record()]})
    assert list(requests) == ["EUROCLEAR:US5949181045"]
    assert all(isinstance(value, str) for value in requests.values())


def test_refuses_to_publish_when_csd_confirms_nothing(monkeypatch, capsys):
    monkeypatch.setattr(
        publish_mod, "_fetch_snapshot", lambda *_: {"instruments": [_record()]}
    )
    monkeypatch.setattr(publish_mod, "build_custody_confirmations", lambda _: {})
    published = []
    monkeypatch.setattr(publish_mod, "publish", lambda *a: published.append(a))

    code = publish_mod.main(["--snapshot-url", "http://portal/snapshot"])

    assert code == 1
    assert published == []
    assert "refusing to publish an empty set" in capsys.readouterr().err


def test_refuses_to_publish_confirmations_missing_reference_or_source(monkeypatch):
    monkeypatch.setattr(
        publish_mod, "_fetch_snapshot", lambda *_: {"instruments": [_record()]}
    )
    monkeypatch.setattr(
        publish_mod,
        "build_custody_confirmations",
        lambda _: {"EUROCLEAR:US5949181045": {"reference": "", "source": "EUROCLEAR"}},
    )
    published = []
    monkeypatch.setattr(publish_mod, "publish", lambda *a: published.append(a))

    assert publish_mod.main(["--snapshot-url", "http://portal/snapshot"]) == 1
    assert published == []


def test_connector_failure_aborts_without_touching_the_secret(monkeypatch):
    monkeypatch.setattr(
        publish_mod, "_fetch_snapshot", lambda *_: {"instruments": [_record()]}
    )

    def _explode(_requests):
        raise publish_mod.CustodyConfirmationError("no API credential configured")

    monkeypatch.setattr(publish_mod, "build_custody_confirmations", _explode)
    published = []
    monkeypatch.setattr(publish_mod, "publish", lambda *a: published.append(a))

    assert publish_mod.main(["--snapshot-url", "http://portal/snapshot"]) == 1
    assert published == []


def test_verified_confirmations_are_published(monkeypatch, capsys):
    monkeypatch.setattr(
        publish_mod, "_fetch_snapshot", lambda *_: {"instruments": [_record()]}
    )
    monkeypatch.setattr(
        publish_mod,
        "build_custody_confirmations",
        lambda _: {"EUROCLEAR:US5949181045": _confirmation()},
    )
    calls = []

    def _capture(method, path, body, content_type):
        calls.append((method, path, json.loads(body) if body else None))
        return 200

    monkeypatch.setattr(publish_mod, "_api_call", _capture)

    assert publish_mod.main(["--snapshot-url", "http://portal/snapshot"]) == 0
    assert calls[0][0] == "PATCH"
    assert calls[0][1].endswith("/secrets/ncd-custody-confirmations")
    assert publish_mod.SECRET_KEY in calls[0][2]["data"]
    assert json.loads(capsys.readouterr().out)["confirmed"] == 1


def test_creates_the_secret_when_absent(monkeypatch):
    monkeypatch.setattr(
        publish_mod, "_fetch_snapshot", lambda *_: {"instruments": [_record()]}
    )
    monkeypatch.setattr(
        publish_mod,
        "build_custody_confirmations",
        lambda _: {"EUROCLEAR:US5949181045": _confirmation()},
    )
    calls = []

    def _capture(method, path, body, content_type):
        calls.append(method)
        return 404 if method == "PATCH" else 201

    monkeypatch.setattr(publish_mod, "_api_call", _capture)

    assert publish_mod.main(["--snapshot-url", "http://portal/snapshot"]) == 0
    assert calls == ["PATCH", "POST"]


def test_dry_run_never_writes(monkeypatch):
    monkeypatch.setattr(
        publish_mod, "_fetch_snapshot", lambda *_: {"instruments": [_record()]}
    )
    monkeypatch.setattr(
        publish_mod,
        "build_custody_confirmations",
        lambda _: {"EUROCLEAR:US5949181045": _confirmation()},
    )

    def _fail(*_args, **_kwargs):
        raise AssertionError("dry run must not call the kubernetes API")

    monkeypatch.setattr(publish_mod, "_api_call", _fail)

    assert (
        publish_mod.main(["--snapshot-url", "http://portal/snapshot", "--dry-run"]) == 0
    )


def test_snapshot_failure_is_fail_closed(monkeypatch):
    def _explode(*_args):
        raise publish_mod.PublishError("registry snapshot unavailable")

    monkeypatch.setattr(publish_mod, "_fetch_snapshot", _explode)
    monkeypatch.setattr(
        publish_mod,
        "build_custody_confirmations",
        lambda _: pytest.fail("must not reach the CSD without a registry"),
    )

    assert publish_mod.main(["--snapshot-url", "http://portal/snapshot"]) == 1
