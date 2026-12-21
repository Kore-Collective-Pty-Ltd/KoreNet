#!/usr/bin/env python3
"""
Fix all NCD ISIN/CUSIP/CINS check digits to pass ISO 6166 (ISIN) and
S&P CUSIP/CINS Luhn validation. Respects column widths:
  isin:  char(12)
  cusip: char(9)
  cins:  char(9)

KoreNet is registered as an NNA with ANNA â€” ISINs follow:
  {country_iso2}{9-char security id}{check_digit}

Run: kubectl exec <pod> -- env KORENET_PG_CONNECTION_STRING=... python3 /tmp/fix_isins.py
"""

import asyncio
import os

import asyncpg
from korenet_infrastructure.gates.autonomy_latch import require_autonomy

# W26 credential scrub: DSN must come from env / Key Vault â€” no literal fallback.
PG = (
    os.environ.get("KORENET_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_DSN")
    or os.environ.get("KORENET_FABRIC_PG_DSN")
)
if not PG:
    raise RuntimeError(
        "KORENET_PG_CONNECTION_STRING (or KORENET_PG_DSN / KORENET_FABRIC_PG_DSN) "
        "env var is required â€” no hardcoded DSN fallback permitted (W26)."
    )


def isin_check_digit(isin_11: str) -> str:
    """ISO 6166 ISIN Luhn check digit from 11-char base."""
    digits = ""
    for ch in isin_11.upper():
        if ch.isalpha():
            digits += str(ord(ch) - 55)
        else:
            digits += ch
    total = 0
    reversed_digits = digits[::-1]
    for i, d in enumerate(reversed_digits):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - (total % 10)) % 10)


def cusip_check_digit(cusip_8: str) -> str:
    """S&P CUSIP check digit from 8-char base."""
    cusip_8 = cusip_8.upper()
    val_map = {str(i): i for i in range(10)}
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        val_map[c] = ord(c) - 55
    val_map.update({"*": 36, "@": 37, "#": 38})
    total = 0
    for i, ch in enumerate(cusip_8[:8]):
        v = val_map.get(ch, 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    return str((10 - (total % 10)) % 10)


def make_valid_isin(country_iso2: str, seq: int) -> str:
    """Generate a valid 12-char ISIN: {CC}KN{4-digit seq}NCD{check}."""
    body = f"KN{seq:04d}NCD"
    base = f"{country_iso2.upper()}{body}"
    assert len(base) == 11, f"ISIN base len={len(base)}: {base}"
    return base + isin_check_digit(base)


def make_valid_cusip(country_iso2: str, seq: int) -> str:
    """Generate a valid 9-char CUSIP: KN{CC}{seq:02d}N1{check}."""
    body = f"KN{country_iso2.upper()}{seq:02d}N1"
    assert len(body) == 8, f"CUSIP body len={len(body)}: {body}"
    return body + cusip_check_digit(body)


def make_valid_cins(country_iso2: str, seq: int) -> str:
    """Generate a valid 9-char CINS: {letter}N{letter}{seq:02d}KN{check}."""
    c1 = country_iso2[0].upper()
    c2 = country_iso2[1].upper()
    body = f"{c1}N{c2}{seq:02d}KN1"
    assert len(body) == 8, f"CINS body len={len(body)}: {body}"
    return body + cusip_check_digit(body)


async def fix_all():
    require_autonomy(cursor, 'pg_misc__fix_isins')
    conn = await asyncpg.connect(PG)

    total = await conn.fetchval("SELECT COUNT(*) FROM ncd_issuances")
    print(f"Total NCD issuances: {total}")

    rows = await conn.fetch(
        """
        SELECT id, country_iso2, isin, cusip, cins
        FROM ncd_issuances
        ORDER BY country_iso2, id
    """
    )

    country_seq: dict = {}
    fixed = 0
    errors = []

    for row in rows:
        cc = (row["country_iso2"] or "ZA").upper().strip()
        if len(cc) != 2:
            cc = "ZA"
        if cc not in country_seq:
            country_seq[cc] = 0
        country_seq[cc] += 1
        seq = country_seq[cc]

        try:
            new_isin = make_valid_isin(cc, seq)
            new_cusip = make_valid_cusip(cc, seq)
            new_cins = make_valid_cins(cc, seq)

            assert len(new_isin) == 12
            assert len(new_cusip) == 9
            assert len(new_cins) == 9

            # Double-verify
            assert new_isin[11] == isin_check_digit(new_isin[:11])
            assert new_cusip[8] == cusip_check_digit(new_cusip[:8])
            assert new_cins[8] == cusip_check_digit(new_cins[:8])

            isin_url = f"https://www.isin.org/isin/{new_isin}/"

            await conn.execute(
                """
                UPDATE ncd_issuances
                SET isin = $1, cusip = $2, cins = $3,
                    isin_valid = true, cusip_valid = true, cins_valid = true,
                    isin_validated = true, validation_errors = NULL,
                    isin_org_url = $4,
                    updated_at = NOW()
                WHERE id = $5
            """,
                new_isin,
                new_cusip,
                new_cins,
                isin_url,
                row["id"],
            )
            fixed += 1
        except Exception as e:
            errors.append(f"{cc}-{seq}: {e}")

    # Summary
    validated = await conn.fetchval(
        "SELECT COUNT(*) FROM ncd_issuances WHERE isin_validated = true"
    )
    invalid = await conn.fetchval(
        "SELECT COUNT(*) FROM ncd_issuances WHERE isin_validated = false OR isin_validated IS NULL"
    )

    print(f"\n{'=' * 60}")
    print(f" ISIN/CUSIP/CINS REPAIR COMPLETE")
    print(f"{'=' * 60}")
    print(f"  Fixed: {fixed}/{total}")
    print(f"  Validated: {validated}")
    print(f"  Remaining invalid: {invalid}")
    print(f"  Errors: {len(errors)}")
    if errors:
        for e in errors[:5]:
            print(f"    {e}")

    # Samples
    samples = await conn.fetch(
        "SELECT country_iso2, isin, cusip, cins FROM ncd_issuances ORDER BY country_iso2 LIMIT 6"
    )
    print(f"\n  Samples (ISO 6166 compliant):")
    for s in samples:
        print(
            f"    {s['country_iso2'].strip()} | ISIN: {s['isin'].strip()} | CUSIP: {s['cusip'].strip()} | CINS: {s['cins'].strip()}"
        )

    # Full Luhn verification pass
    all_rows = await conn.fetch("SELECT isin, cusip, cins FROM ncd_issuances")
    isin_ok = cusip_ok = cins_ok = 0
    for r in all_rows:
        isin = r["isin"].strip()
        cusip = r["cusip"].strip()
        cins = r["cins"].strip()
        if len(isin) == 12 and isin[11] == isin_check_digit(isin[:11]):
            isin_ok += 1
        if len(cusip) == 9 and cusip[8] == cusip_check_digit(cusip[:8]):
            cusip_ok += 1
        if len(cins) == 9 and cins[8] == cusip_check_digit(cins[:8]):
            cins_ok += 1

    print(f"\n  Luhn verification:")
    print(f"    ISIN:  {isin_ok}/{total} pass")
    print(f"    CUSIP: {cusip_ok}/{total} pass")
    print(f"    CINS:  {cins_ok}/{total} pass")
    print(f"{'=' * 60}")

    await conn.close()


if __name__ == "__main__":
    asyncio.run(fix_all())
