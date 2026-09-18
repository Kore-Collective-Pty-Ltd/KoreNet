import importlib.util
import pathlib

import pytest

MODULE_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "Scripts"
    / "rb_crm_payroll_bic_normalise_001.py"
)

spec = importlib.util.spec_from_file_location("rb_bic", MODULE_PATH)
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


@pytest.mark.parametrize(
    "raw,expected,reason",
    [
        ("ABSAZAJJXXX", "ABSAZAJJ", "strip-primary-office-suffix"),
        ("SBZAZAJJXXX", "SBZAZAJJ", "strip-primary-office-suffix"),
        ("CABLZAJJ", "CABLZAJJ", "already-canonical"),
        ("IVESZAJJ XXX", "IVESZAJJ", "strip-primary-office-suffix"),
        ("FIRNZJJ", "FIRNZAJJ", "explicit-repair"),
        ("CHASUS33XX", "CHASUS33", "explicit-repair"),
        ("TRWIGB2LXX", "TRWIGB2L", "explicit-repair"),
    ],
)
def test_normalises_known_defects(raw, expected, reason):
    assert rb.normalise_bic(raw) == (expected, reason)


def test_preserves_a_real_branch_code():
    # TOR is a genuine Toronto branch, not a primary-office placeholder.
    assert rb.normalise_bic("TDOMCATTTOR") == ("TDOMCATTTOR", "branch-code-preserved")


def test_refuses_to_guess_at_an_unknown_bic():
    assert rb.normalise_bic("NOTABIC")[0] is None
    assert rb.normalise_bic("12345678")[0] is None


def test_blank_values_are_skipped_not_failed():
    assert rb.normalise_bic(None) == (None, "null")
    assert rb.normalise_bic("   ") == (None, "empty")


def test_plan_reports_changes_and_holds_unresolved_separately():
    rows = [
        ("EMP-001", "Canonical Already", "FIRNZAJJ"),
        ("EMP-002", "Suffixed", "ABSAZAJJXXX"),
        ("EMP-003", "Malformed", "FIRNZJJ"),
        ("EMP-004", "Unknown", "???"),
        ("EMP-005", "Blank", ""),
    ]
    changes, unresolved = rb.build_plan(rows)
    assert [c["employeeId"] for c in changes] == ["EMP-002", "EMP-003"]
    assert [u["employeeId"] for u in unresolved] == ["EMP-004"]


def test_plan_is_idempotent():
    rows = [("EMP-002", "Suffixed", "ABSAZAJJ")]
    changes, unresolved = rb.build_plan(rows)
    assert changes == [] and unresolved == []
