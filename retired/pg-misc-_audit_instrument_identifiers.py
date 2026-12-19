<<<<<<< origin/main
"""Read-only audit of security identifiers on crm_instruments.

Validates CUSIP, CINS and ISIN check digits (pure arithmetic, no external
calls) and cross-checks ISIN<->CUSIP linkage for US/CA instruments. Reports
missing and invalid identifiers so records can be corrected through the proper
issuer/CGS channel. This script performs SELECT statements only -- it never
mutates instrument rows and it never fabricates or "forces" an identifier.
"""

from __future__ import annotations

import asyncio
import csv
import os
import re
import sys

import asyncpg

_CUSIP_VAL = {str(i): i for i in range(10)}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    _CUSIP_VAL[_c] = 10 + _i
_CUSIP_VAL.update({"*": 36, "@": 37, "#": 38})

_CUSIP_RE = re.compile(r"^[0-9A-Z*@#]{8}[0-9]$")
_CINS_RE = re.compile(r"^[A-Z][0-9A-Z*@#]{7}[0-9]$")
_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")

# US/CA ISINs embed the 9-char CUSIP: ISIN = country(2) + CUSIP(9) + check(1).
_NORTH_AMERICAN = {"US", "CA"}


def _cusip_check_ok(code: str) -> bool:
    """True when the 9-char CUSIP/CINS base+check digit is self-consistent."""
    total = 0
    for i, ch in enumerate(code[:8]):
        v = _CUSIP_VAL.get(ch, -1)
        if v < 0:
            return False
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return (10 - (total % 10)) % 10 == int(code[8])


def cusip_valid(cusip: str) -> bool:
    cusip = cusip.strip().upper()
    return bool(_CUSIP_RE.match(cusip)) and _cusip_check_ok(cusip)


def cins_valid(cins: str) -> bool:
    # CINS is structurally a CUSIP whose first character is a domicile letter;
    # the check digit is computed over all 8 leading characters (letter incl.).
    cins = cins.strip().upper()
    return bool(_CINS_RE.match(cins)) and _cusip_check_ok(cins)


def isin_valid(isin: str) -> bool:
    isin = isin.strip().upper()
    if not _ISIN_RE.match(isin):
        return False
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in isin[:-1])
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return (10 - (total % 10)) % 10 == int(isin[-1])


def _clean(value: str | None) -> str:
    return (value or "").strip()


async def run() -> None:
    dsn = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")
    if not dsn:
        raise SystemExit("KORENET_CRM_PG_CONNECTION_STRING not set (fail-closed)")

    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(
            """
            SELECT instrument_id, name, instrument_type, currency,
                   isin, cusip, cins, euroclear_isin, clearstream_isin,
                   status, is_globally_searchable
            FROM crm_instruments
            WHERE COALESCE(is_archived, false) = false
            ORDER BY instrument_type, created_at DESC
            """
        )
    finally:
        await conn.close()

    # Optional remediation-worklist export: --csv <path> writes every DEFINITE
    # error (invalid check digit / broken linkage) to a CSV. Read-only: this only
    # records what is wrong so it can be corrected via the proper CGS/numbering
    # channel -- it never fabricates or writes a replacement identifier.
    csv_path = None
    if "--csv" in sys.argv:
        i = sys.argv.index("--csv")
        if i + 1 < len(sys.argv):
            csv_path = sys.argv[i + 1]
        else:
            raise SystemExit("--csv requires an output path")
    worklist: list[dict] = []

    total = len(rows)
    no_identifier: list = []  # no ISIN, CUSIP or CINS at all
    cusip_missing: list = []  # informational (not all instruments need one)
    cusip_invalid: list = []  # definite error
    cins_invalid: list = []  # definite error
    isin_invalid: list = []  # definite error
    linkage_mismatch: list = []  # US/CA ISIN whose embedded CUSIP != cusip col

    def _wl(iid, name, error_type, bad_value, r) -> None:
        worklist.append(
            {
                "instrument_id": iid,
                "name": r["name"] or "",
                "error_type": error_type,
                "bad_value": bad_value,
                "instrument_type": r["instrument_type"] or "",
                "currency": r["currency"] or "",
                "status": r["status"] or "",
                "remediation": "reissue via CGS/numbering agency; do not fabricate",
            }
        )

    for r in rows:
        iid = r["instrument_id"]
        name = (r["name"] or "")[:44]
        isin = _clean(r["isin"])
        cusip = _clean(r["cusip"])
        cins = _clean(r["cins"])

        if not isin and not cusip and not cins:
            no_identifier.append((iid, name))

        if not cusip:
            cusip_missing.append((iid, name))
        elif not cusip_valid(cusip):
            cusip_invalid.append((iid, name, cusip))
            _wl(iid, name, "invalid_cusip", cusip, r)

        if cins and not cins_valid(cins):
            cins_invalid.append((iid, name, cins))
            _wl(iid, name, "invalid_cins", cins, r)

        if isin and not isin_valid(isin):
            isin_invalid.append((iid, name, isin))
            _wl(iid, name, "invalid_isin", isin, r)

        if isin and isin_valid(isin) and isin[:2] in _NORTH_AMERICAN and cusip:
            if isin[2:11].upper() != cusip.upper():
                linkage_mismatch.append((iid, name, isin, cusip))
                _wl(iid, name, "isin_cusip_linkage_mismatch", f"{isin}|{cusip}", r)

    def show(title: str, items: list, fmt) -> None:
        print(f"\n=== {title}: {len(items)} ===")
        for row in items[:25]:
            print("  " + fmt(row))
        if len(items) > 25:
            print(f"  ... and {len(items) - 25} more")

    print(f"crm_instruments audited (non-archived): {total}")
    print("DEFINITE ERRORS (invalid check digits / broken linkage):")
    show("Invalid CUSIP", cusip_invalid, lambda x: f"{x[0]:<38} {x[2]:<11} {x[1]}")
    show("Invalid CINS", cins_invalid, lambda x: f"{x[0]:<38} {x[2]:<11} {x[1]}")
    show("Invalid ISIN", isin_invalid, lambda x: f"{x[0]:<38} {x[2]:<13} {x[1]}")
    show(
        "ISIN<->CUSIP linkage mismatch (US/CA)",
        linkage_mismatch,
        lambda x: f"{x[0]:<38} ISIN={x[2]} CUSIP={x[3]} {x[1]}",
    )
    print("\nINFORMATIONAL (context-dependent, not necessarily errors):")
    show("No ISIN/CUSIP/CINS at all", no_identifier, lambda x: f"{x[0]:<38} {x[1]}")
    show("Missing CUSIP", cusip_missing, lambda x: f"{x[0]:<38} {x[1]}")

    definite = (
        len(cusip_invalid)
        + len(cins_invalid)
        + len(isin_invalid)
        + len(linkage_mismatch)
    )
    print("\n----------------------------------------")
    print(f"TOTAL DEFINITE IDENTIFIER ERRORS: {definite}")
    print(f"  invalid CUSIP:        {len(cusip_invalid)}")
    print(f"  invalid CINS:         {len(cins_invalid)}")
    print(f"  invalid ISIN:         {len(isin_invalid)}")
    print(f"  ISIN/CUSIP mismatch:  {len(linkage_mismatch)}")
    print(f"records with NO identifier at all: {len(no_identifier)}")
    print(f"records missing CUSIP (informational): {len(cusip_missing)}")

    if csv_path:
        fields = [
            "instrument_id",
            "name",
            "error_type",
            "bad_value",
            "instrument_type",
            "currency",
            "status",
            "remediation",
        ]
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            writer.writerows(worklist)
        print(f"\nCSV remediation worklist written: {csv_path} ({len(worklist)} rows)")


if __name__ == "__main__":
    asyncio.run(run())
=======
"""Read-only audit of security identifiers on crm_instruments.

Validates CUSIP, CINS and ISIN check digits (pure arithmetic, no external
calls) and cross-checks ISIN<->CUSIP linkage for US/CA instruments. Reports
missing and invalid identifiers so records can be corrected through the proper
issuer/CGS channel. This script performs SELECT statements only -- it never
mutates instrument rows and it never fabricates or "forces" an identifier.
"""

from __future__ import annotations

import asyncio
import csv
import os
import re
import sys

import asyncpg

_CUSIP_VAL = {str(i): i for i in range(10)}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    _CUSIP_VAL[_c] = 10 + _i
_CUSIP_VAL.update({"*": 36, "@": 37, "#": 38})

_CUSIP_RE = re.compile(r"^[0-9A-Z*@#]{8}[0-9]$")
_CINS_RE = re.compile(r"^[A-Z][0-9A-Z*@#]{7}[0-9]$")
_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")

# US/CA ISINs embed the 9-char CUSIP: ISIN = country(2) + CUSIP(9) + check(1).
_NORTH_AMERICAN = {"US", "CA"}


def _cusip_check_ok(code: str) -> bool:
    """True when the 9-char CUSIP/CINS base+check digit is self-consistent."""
    total = 0
    for i, ch in enumerate(code[:8]):
        v = _CUSIP_VAL.get(ch, -1)
        if v < 0:
            return False
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return (10 - (total % 10)) % 10 == int(code[8])


def cusip_valid(cusip: str) -> bool:
    cusip = cusip.strip().upper()
    return bool(_CUSIP_RE.match(cusip)) and _cusip_check_ok(cusip)


def cins_valid(cins: str) -> bool:
    # CINS is structurally a CUSIP whose first character is a domicile letter;
    # the check digit is computed over all 8 leading characters (letter incl.).
    cins = cins.strip().upper()
    return bool(_CINS_RE.match(cins)) and _cusip_check_ok(cins)


def isin_valid(isin: str) -> bool:
    isin = isin.strip().upper()
    if not _ISIN_RE.match(isin):
        return False
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in isin[:-1])
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return (10 - (total % 10)) % 10 == int(isin[-1])


def _clean(value: str | None) -> str:
    return (value or "").strip()


async def run() -> None:
    dsn = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")
    if not dsn:
        raise SystemExit("KORENET_CRM_PG_CONNECTION_STRING not set (fail-closed)")

    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(
            """
            SELECT instrument_id, name, instrument_type, currency,
                   isin, cusip, cins, euroclear_isin, clearstream_isin,
                   status, is_globally_searchable
            FROM crm_instruments
            WHERE COALESCE(is_archived, false) = false
            ORDER BY instrument_type, created_at DESC
            """
        )
    finally:
        await conn.close()

    # Optional remediation-worklist export: --csv <path> writes every DEFINITE
    # error (invalid check digit / broken linkage) to a CSV. Read-only: this only
    # records what is wrong so it can be corrected via the proper CGS/numbering
    # channel -- it never fabricates or writes a replacement identifier.
    csv_path = None
    if "--csv" in sys.argv:
        i = sys.argv.index("--csv")
        if i + 1 < len(sys.argv):
            csv_path = sys.argv[i + 1]
        else:
            raise SystemExit("--csv requires an output path")
    worklist: list[dict] = []

    total = len(rows)
    no_identifier: list = []  # no ISIN, CUSIP or CINS at all
    cusip_missing: list = []  # informational (not all instruments need one)
    cusip_invalid: list = []  # definite error
    cins_invalid: list = []  # definite error
    isin_invalid: list = []  # definite error
    linkage_mismatch: list = []  # US/CA ISIN whose embedded CUSIP != cusip col

    def _wl(iid, name, error_type, bad_value, r) -> None:
        worklist.append(
            {
                "instrument_id": iid,
                "name": r["name"] or "",
                "error_type": error_type,
                "bad_value": bad_value,
                "instrument_type": r["instrument_type"] or "",
                "currency": r["currency"] or "",
                "status": r["status"] or "",
                "remediation": "reissue via CGS/numbering agency; do not fabricate",
            }
        )

    for r in rows:
        iid = r["instrument_id"]
        name = (r["name"] or "")[:44]
        isin = _clean(r["isin"])
        cusip = _clean(r["cusip"])
        cins = _clean(r["cins"])

        if not isin and not cusip and not cins:
            no_identifier.append((iid, name))

        if not cusip:
            cusip_missing.append((iid, name))
        elif not cusip_valid(cusip):
            cusip_invalid.append((iid, name, cusip))
            _wl(iid, name, "invalid_cusip", cusip, r)

        if cins and not cins_valid(cins):
            cins_invalid.append((iid, name, cins))
            _wl(iid, name, "invalid_cins", cins, r)

        if isin and not isin_valid(isin):
            isin_invalid.append((iid, name, isin))
            _wl(iid, name, "invalid_isin", isin, r)

        if isin and isin_valid(isin) and isin[:2] in _NORTH_AMERICAN and cusip:
            if isin[2:11].upper() != cusip.upper():
                linkage_mismatch.append((iid, name, isin, cusip))
                _wl(iid, name, "isin_cusip_linkage_mismatch", f"{isin}|{cusip}", r)

    def show(title: str, items: list, fmt) -> None:
        print(f"\n=== {title}: {len(items)} ===")
        for row in items[:25]:
            print("  " + fmt(row))
        if len(items) > 25:
            print(f"  ... and {len(items) - 25} more")

    print(f"crm_instruments audited (non-archived): {total}")
    print("DEFINITE ERRORS (invalid check digits / broken linkage):")
    show("Invalid CUSIP", cusip_invalid, lambda x: f"{x[0]:<38} {x[2]:<11} {x[1]}")
    show("Invalid CINS", cins_invalid, lambda x: f"{x[0]:<38} {x[2]:<11} {x[1]}")
    show("Invalid ISIN", isin_invalid, lambda x: f"{x[0]:<38} {x[2]:<13} {x[1]}")
    show(
        "ISIN<->CUSIP linkage mismatch (US/CA)",
        linkage_mismatch,
        lambda x: f"{x[0]:<38} ISIN={x[2]} CUSIP={x[3]} {x[1]}",
    )
    print("\nINFORMATIONAL (context-dependent, not necessarily errors):")
    show("No ISIN/CUSIP/CINS at all", no_identifier, lambda x: f"{x[0]:<38} {x[1]}")
    show("Missing CUSIP", cusip_missing, lambda x: f"{x[0]:<38} {x[1]}")

    definite = (
        len(cusip_invalid)
        + len(cins_invalid)
        + len(isin_invalid)
        + len(linkage_mismatch)
    )
    print("\n----------------------------------------")
    print(f"TOTAL DEFINITE IDENTIFIER ERRORS: {definite}")
    print(f"  invalid CUSIP:        {len(cusip_invalid)}")
    print(f"  invalid CINS:         {len(cins_invalid)}")
    print(f"  invalid ISIN:         {len(isin_invalid)}")
    print(f"  ISIN/CUSIP mismatch:  {len(linkage_mismatch)}")
    print(f"records with NO identifier at all: {len(no_identifier)}")
    print(f"records missing CUSIP (informational): {len(cusip_missing)}")

    if csv_path:
        fields = [
            "instrument_id",
            "name",
            "error_type",
            "bad_value",
            "instrument_type",
            "currency",
            "status",
            "remediation",
        ]
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            writer.writerows(worklist)
        print(f"\nCSV remediation worklist written: {csv_path} ({len(worklist)} rows)")


if __name__ == "__main__":
    asyncio.run(run())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
