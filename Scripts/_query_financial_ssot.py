#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Tools"))
from financial_ssot import list_records, count_by_type

bonds = list_records(record_types=["BOND"])
corporates = list_records(record_types=["CORPORATE_NCD"], exclude_kore_issuer=True)
counts = count_by_type()

print("=== count_by_type ===")
for t, c in sorted(counts.items()):
    print(f"  {t}: {c}")

print(f"\n=== BOND ({len(bonds)}) ===")
for b in bonds:
    issuer = (b.get("issuer") or "")[:40]
    isin = b.get("isin") or ""
    ccy = b.get("currency") or ""
    amt = float(b.get("face_value") or 0)
    print(f"  {issuer:40} | {isin} | {ccy} {amt:,.0f}")

print(f"\n=== CORPORATE_NCD non-Kore ({len(corporates)}) ===")
for c in corporates:
    issuer = (c.get("issuer") or "")[:40]
    isin = c.get("isin") or ""
    ccy = c.get("currency") or ""
    amt = float(c.get("face_value") or 0)
    print(f"  {issuer:40} | {isin} | {ccy} {amt:,.0f}")
