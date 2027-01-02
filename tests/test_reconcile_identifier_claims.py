"""Tests for the identifier-claim reconciliation tool.

The registry transport is stubbed, so no network call is made. The stubs mirror
real OpenFIGI replies: a match carries ``data``; a miss carries ``warning``.
"""

from __future__ import annotations

import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))

import reconcile_identifier_claims as tool  # noqa: E402
from reconcile_identifier_claims import (  # noqa: E402
    CLAIM_COLUMNS,
    CONFIRMATION,
    RegistryUnavailable,
    confirm_known,
    main,
)

REAL = ("ISIN", "US0378331005")
MINTED = ("CUSIP", "CHASUS459")


def _stub(monkeypatch, mapping):
    """mapping: (kind, value) -> bool known."""

    def fake_post(jobs):
        out = []
        for job in jobs:
            kind = "ISIN" if job["idType"] == "ID_ISIN" else "CUSIP"
            if mapping.get((kind, job["idValue"]), False):
                out.append({"data": [{"name": "SOMETHING"}]})
            else:
                out.append({"warning": "No identifier found."})
        return out

    monkeypatch.setattr(tool, "_post", fake_post)
    monkeypatch.setattr(tool, "_pause_s", lambda: 0)


# -- confirmation ----------------------------------------------------------


def test_known_and_unknown_are_distinguished(monkeypatch):
    _stub(monkeypatch, {REAL: True, MINTED: False})
    confirmed = confirm_known([REAL, MINTED])
    assert confirmed[REAL] is True
    assert confirmed[MINTED] is False


def test_identifiers_are_deduplicated(monkeypatch):
    seen: list[int] = []

    def fake_post(jobs):
        seen.append(len(jobs))
        return [{"warning": "No identifier found."} for _ in jobs]

    monkeypatch.setattr(tool, "_post", fake_post)
    monkeypatch.setattr(tool, "_pause_s", lambda: 0)
    confirm_known([MINTED] * 40)
    assert sum(seen) == 1


def test_blank_identifiers_are_skipped(monkeypatch):
    _stub(monkeypatch, {})
    assert confirm_known([("ISIN", ""), ("CUSIP", "   ")]) == {}


def test_mismatched_batch_raises(monkeypatch):
    monkeypatch.setattr(tool, "_post", lambda jobs: [])
    monkeypatch.setattr(tool, "_pause_s", lambda: 0)
    with pytest.raises(RegistryUnavailable, match="mismatched batch"):
        confirm_known([REAL])


# -- an outage is never a verdict -------------------------------------------


@pytest.mark.parametrize(
    "exc",
    [urllib.error.URLError("dns"), TimeoutError("t"), OSError("reset")],
)
def test_transport_failure_raises(monkeypatch, exc):
    def boom(request, timeout=None):
        raise exc

    monkeypatch.setattr(tool.urllib.request, "urlopen", boom)
    with pytest.raises(RegistryUnavailable, match="unreachable"):
        confirm_known([REAL])


def test_http_error_raises(monkeypatch):
    def boom(request, timeout=None):
        raise urllib.error.HTTPError("u", 500, "err", {}, None)

    monkeypatch.setattr(tool.urllib.request, "urlopen", boom)
    with pytest.raises(RegistryUnavailable, match="HTTP 500"):
        confirm_known([REAL])


def test_an_outage_aborts_without_writing(monkeypatch, capsys):
    """The mirror of the original defect: an outage must not falsify a register."""

    def boom(pairs):
        raise RegistryUnavailable("registry unreachable: dns")

    monkeypatch.setattr(tool, "confirm_known", boom)
    monkeypatch.setattr(tool, "_connect", lambda: _FakeConnection([]))
    assert main(["--apply", "--confirm", CONFIRMATION]) == 3
    assert "nothing written" in capsys.readouterr().out


# -- write gate -------------------------------------------------------------


def test_apply_without_confirmation_refuses(capsys):
    assert main(["--apply"]) == 2
    assert "refusing to write" in capsys.readouterr().out


def test_apply_with_wrong_confirmation_refuses(capsys):
    assert main(["--apply", "--confirm", "yes please"]) == 2
    assert "refusing to write" in capsys.readouterr().out


# -- correction semantics ---------------------------------------------------


class _Cursor:
    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        if sql.strip().upper().startswith("SELECT"):
            self._rows = list(self._conn.rows)
        else:
            self._conn.writes.append((sql, params))

    def fetchall(self):
        return self._rows


class _FakeConnection:
    def __init__(self, rows):
        self.rows = rows
        self.writes: list = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _Cursor(self)


def test_dry_run_writes_nothing(monkeypatch, capsys):
    conn = _FakeConnection([(1, "US0378331005", "CHASUS459")])
    monkeypatch.setattr(tool, "_connect", lambda: conn)
    _stub(monkeypatch, {REAL: True, MINTED: False})
    assert main([]) == 0
    assert conn.writes == []
    assert "dry run" in capsys.readouterr().out


def test_apply_writes_measured_truth(monkeypatch):
    conn = _FakeConnection([(1, "US0378331005", "CHASUS459")])
    monkeypatch.setattr(tool, "_connect", lambda: conn)
    _stub(monkeypatch, {REAL: True, MINTED: False})
    assert main(["--apply", "--confirm", CONFIRMATION]) == 0
    assert conn.writes, "expected an UPDATE"
    ncd_columns = CLAIM_COLUMNS["ncd_issuances"]
    sql, params = conn.writes[0]
    values = dict(zip(ncd_columns, params[: len(ncd_columns)]))
    # ISIN confirmed, CUSIP not: each flag follows its own identifier.
    assert values["isin_valid"] is True
    assert values["isin_validated"] is True
    assert values["cusip_valid"] is False


def test_certification_claims_are_never_set_true(monkeypatch):
    """Presence in reference data is not agency registration or certification."""
    conn = _FakeConnection([(1, "US0378331005", "037833100")])
    monkeypatch.setattr(tool, "_connect", lambda: conn)
    _stub(monkeypatch, {REAL: True, ("CUSIP", "037833100"): True})
    assert main(["--apply", "--confirm", CONFIRMATION]) == 0
    tbill_columns = CLAIM_COLUMNS["tbill_issuances"]
    sql, params = conn.writes[-1]
    values = dict(zip(tbill_columns, params[: len(tbill_columns)]))
    assert values["anna_registered"] is False
    assert values["sovereign_certified"] is False


def test_identifier_columns_are_never_written(monkeypatch):
    conn = _FakeConnection([(1, "US0378331005", "CHASUS459")])
    monkeypatch.setattr(tool, "_connect", lambda: conn)
    _stub(monkeypatch, {REAL: True, MINTED: False})
    assert main(["--apply", "--confirm", CONFIRMATION]) == 0
    assert len(conn.writes) == len(CLAIM_COLUMNS)
    for (table, columns), (sql, params) in zip(CLAIM_COLUMNS.items(), conn.writes):
        assignments = ", ".join(f"[{column}] = %s" for column in columns)
        assert sql == f"UPDATE fabric.{table} SET {assignments} WHERE id = %s"
        assert all(column not in ("isin", "cusip", "id") for column in columns)
        assert len(params) == len(columns) + 1
        assert params[-1] == 1


def test_tool_never_generates_an_identifier():
    source = Path(tool.__file__).read_text(encoding="utf-8")
    for forbidden in ("uuid", "random", "secrets"):
        assert forbidden not in source, f"must not mint identifiers ({forbidden})"
