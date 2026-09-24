"""Tests for the instrument-backing linkage layer.

Runs with plain ``python tests/test_instrument_backing.py`` (no pytest needed).
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from korenet_infrastructure.custody import instrument_backing as B  # noqa: E402

_PASS = 0
_FAIL = 0


def check(cond: bool, label: str) -> None:
    global _PASS, _FAIL
    if cond:
        _PASS += 1
    else:
        _FAIL += 1
        print(f"FAIL: {label}")


def _link(**over):
    base = dict(
        instrument_id="TBILL-X",
        instrument_name="T",
        isin="ISIN1",
        principal=25_000_000_000.0,
        currency="USD",
        custodian="Banco Santander, S.A.",
        backing_bank="JPMorgan Chase Bank, N.A.",
        backing_bank_swift="CHASUS33",
        backing_vault_id="CHASUS33_CORRIDOR",
        backing_account_id="SOV-CHASUS33-595097828",
        backing_account_number="595097828",
        backing_currency="USD",
        backing_amount=25_000_000_000.0,
        backing_vault_total=250_000_000_000.0,
    )
    base.update(over)
    return B.link_instrument_to_vault(**base)


def test_full_coverage() -> None:
    link = _link()
    check(link.coverage_status == B.COVERAGE_FULL, "25B/25B is FULLY_BACKED")
    check(link.coverage_ratio == 1.0, "coverage ratio 1.0")
    check(link.custodian == "Banco Santander, S.A.", "custodian preserved")


def test_partial_coverage() -> None:
    link = _link(backing_amount=12_000_000_000.0)
    check(link.coverage_status == B.COVERAGE_PARTIAL, "12B/25B is PARTIALLY_BACKED")
    check(round(link.coverage_ratio, 2) == 0.48, "partial ratio ~0.48")


def test_currency_mismatch_fails_closed() -> None:
    try:
        _link(backing_currency="CHF")
        check(False, "currency mismatch should raise")
    except B.BackingValidationError:
        check(True, "currency mismatch raises")


def test_overallocation_fails_closed() -> None:
    try:
        _link(backing_amount=300_000_000_000.0)  # > 250B vault total
        check(False, "over-allocation should raise")
    except B.BackingValidationError:
        check(True, "over-allocation raises")


def test_registry_roundtrip() -> None:
    link = _link()
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "reg.json"
        B.upsert_link(link, p)
        got = B.resolve_backing(link.instrument_id, p)
        check(got is not None, "link persisted")
        check(got["coverage_status"] == B.COVERAGE_FULL, "persisted coverage")


def main() -> int:
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                global _FAIL
                _FAIL += 1
                print(f"ERROR in {name}: {exc}")
    print(f"tests passed={_PASS} failed={_FAIL}")
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
