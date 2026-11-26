from __future__ import annotations

import importlib.util
from pathlib import Path

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "register_trio_usetrtn_backfill.py"
)
SPEC = importlib.util.spec_from_file_location(
    "register_trio_usetrtn_backfill", MODULE_PATH
)
assert SPEC and SPEC.loader
BACKFILL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BACKFILL)


def test_dry_run_only_builds_plan(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setattr(BACKFILL, "EVIDENCE_DIR", tmp_path)
    monkeypatch.setattr(BACKFILL.sys, "argv", [str(MODULE_PATH)])

    assert BACKFILL.main() == 0
    assert '"dryRun": true' in capsys.readouterr().out


def test_execute_fails_closed_to_registered_runbook(
    monkeypatch, tmp_path, capsys
) -> None:
    monkeypatch.setattr(BACKFILL, "EVIDENCE_DIR", tmp_path)
    monkeypatch.setattr(BACKFILL.sys, "argv", [str(MODULE_PATH), "--execute"])

    assert BACKFILL.main() == 2
    captured = capsys.readouterr()
    assert '"dryRun": true' in captured.out
    assert "direct execution disabled" in captured.err
    assert "registered runbook with approval and PNR preflight" in captured.err
