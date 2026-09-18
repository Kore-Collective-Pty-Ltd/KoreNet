import importlib.util
import pathlib
from decimal import Decimal

MODULE_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "Scripts"
    / "rb_fnb_payroll_handoff_001.py"
)

spec = importlib.util.spec_from_file_location("rb_fnb", MODULE_PATH)
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


def row(eid, name, acct, bic="FIRNZAJJ", amount="100.00", ccy="ZAR",
        bank="First National Bank", branch="250655"):
    return {
        "employeeId": eid, "fullName": name, "accountNumber": acct,
        "bankName": bank, "swiftBic": bic, "currency": ccy,
        "amount": Decimal(amount), "branchCode": branch,
    }


def test_collapses_same_name_same_account_re_enrolment():
    rows = [row("EMP-1", "Jane Doe", "123"), row("EMP-2", "JANE  DOE", "123")]
    kept, removed = rb.collapse_duplicates(rows)
    assert len(kept) == 1 and len(removed) == 1


def test_preserves_two_people_sharing_one_account():
    rows = [row("EMP-1", "Jane Doe", "123"), row("EMP-2", "John Smith", "123")]
    kept, removed = rb.collapse_duplicates(rows)
    assert len(kept) == 2 and removed == []


def test_routes_fnb_domestic_and_international_separately():
    rows = [
        row("EMP-1", "Fnb Person", "1", "FIRNZAJJ"),
        row("EMP-2", "Capitec Person", "2", "CABLZAJJ", bank="Capitec",
            branch="470010"),
        row("EMP-3", "Us Person", "3", "CHASUS33", ccy="USD", bank="Chase",
            branch=""),
    ]
    fnb, domestic, international = rb.classify(rows)
    assert [r["employeeId"] for r in fnb] == ["EMP-1"]
    assert [r["employeeId"] for r in domestic] == ["EMP-2"]
    assert [r["employeeId"] for r in international] == ["EMP-3"]


def test_headcount_mismatch_blocks_the_pack():
    problems = rb.validate([row("EMP-1", "Jane Doe", "123", "FIRNZAJJ")], 315)
    assert any(p["check"] == "headcount" for p in problems)


def test_malformed_bic_blocks_the_pack():
    problems = rb.validate([row("EMP-1", "Jane Doe", "123", "FIRNZJJ")], None)
    assert any(p["check"] == "invalid-bic" for p in problems)


def test_missing_branch_code_blocks_a_zar_line():
    problems = rb.validate(
        [row("EMP-1", "Jane Doe", "123", "FIRNZAJJ", branch="")], None
    )
    assert any(p["check"] == "missing-branch-code" for p in problems)


def test_non_positive_amount_blocks_the_pack():
    problems = rb.validate(
        [row("EMP-1", "Jane Doe", "123", "FIRNZAJJ", amount="0.00")], None
    )
    assert any(p["check"] == "non-positive-amount" for p in problems)


def test_clean_pack_reports_no_problems():
    rows = [row("EMP-1", "Jane Doe", "123", "FIRNZAJJ"),
            row("EMP-2", "John Smith", "456", "CABLZAJJ", bank="Capitec",
                branch="470010")]
    assert rb.validate(rows, 2) == []


def test_branch_code_falls_back_to_the_bic_hint():
    assert rb.branch_for("Unrecognised Bank Ltd", "CABLZAJJ", "") == "470010"


def test_existing_branch_code_is_preferred():
    assert rb.branch_for("First National Bank", "FIRNZAJJ", "999999") == "999999"
