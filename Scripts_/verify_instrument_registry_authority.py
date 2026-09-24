"""Read-ONLY instrument registry authority + searchability auditor.

Audits every instrument (NCDs, bills, bonds, ...) in the NCD registry for:

  * ISIN present + ISO 6166 format + mod-10 (Luhn) check digit
    * CUSIP or CINS present, with format + standard check digit validation
    * VALID COMBINATION — US/CA ISINs embed the CUSIP as their 9-char NSIN;
        foreign CUSIP/CINS identifiers are validated independently
  * globally_searchable flag set
  * exchange / depository registration flags (Euroclear, Clearstream, Bloomberg)
  * sovereign_certified + registration authoritative (ANNA/registry published)

It CHANGES NOTHING — it never mutates ISIN/CUSIP/CINS or any flag. It reports
what is already authoritative and what still needs certification, and surfaces a
PRIORITY instrument (default: the 25B LGT/JPM trade) at the top.

Usage:
  # against an exported registry json
  python Scripts/verify_instrument_registry_authority.py path/to/ncd_registry.json
  # or pipe the live registry in:
  kubectl exec -n default ncd-portal-0 -c ncd-portal -- cat /data/ncd_registry.json \
      | python Scripts/verify_instrument_registry_authority.py -
"""
from __future__ import annotations

import argparse
import json
import re
import sys

_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_CUSIP_RE = re.compile(r"^[A-Z0-9*@#]{9}$")
_CINS_RE = re.compile(r"^[A-Z][A-Z0-9]{8}$")


def _isin_luhn_ok(isin: str) -> bool:
    isin = (isin or "").strip().upper()
    if len(isin) != 12 or not _ISIN_RE.match(isin):
        return False
    digits = ""
    for ch in isin[:11]:
        digits += ch if ch.isdigit() else str(ord(ch) - 55)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return (10 - (total % 10)) % 10 == int(isin[11])


def _cusip_check_ok(code: str) -> bool:
    code = (code or "").strip().upper()
    if len(code) != 9:
        return False
    total = 0
    for i, ch in enumerate(code[:8]):
        if ch.isdigit():
            v = int(ch)
        elif ch.isalpha():
            v = ord(ch) - 55
        elif ch == "*":
            v = 36
        elif ch == "@":
            v = 37
        elif ch == "#":
            v = 38
        else:
            return False
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    check = (10 - (total % 10)) % 10
    return code[8].isdigit() and int(code[8]) == check


def _combination_ok(isin: str, cusip: str, cins: str) -> tuple[bool, str]:
    """Require embedded CUSIP for US/CA ISINs; validate foreign IDs independently."""
    isin = (isin or "").strip().upper()
    if len(isin) != 12:
        return False, "isin not 12 chars"
    nsin = isin[2:11]
    cusip = (cusip or "").strip().upper()
    cins = (cins or "").strip().upper()
    if isin[:2] in {"US", "CA"}:
        if not cusip:
            return False, f"{isin[:2]} ISIN requires embedded CUSIP"
        if nsin == cusip:
            return True, "isin embeds cusip"
        return False, f"isin NSIN '{nsin}' != cusip '{cusip}'"
    if cusip or cins:
        return True, "foreign cusip/cins validated independently"
    if not cusip and not cins:
        return False, "no cusip/cins to cross-check"
    return True, "foreign cusip/cins validated independently"


def _truthy(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on", "registered", "certified")
    return bool(v)


def audit_instrument(inst: dict) -> dict:
    isin = (inst.get("isin") or "").strip().upper()
    cusip = (inst.get("cusip") or "").strip().upper()
    cins = (inst.get("cins") or "").strip().upper()
    combo_ok, combo_reason = _combination_ok(isin, cusip, cins)
    searchable = _truthy(inst.get("globally_searchable")) or _truthy(inst.get("include_isin"))
    exchanges = {
        "euroclear": _truthy(inst.get("include_euroclear")),
        "clearstream": _truthy(inst.get("include_clearstream")),
        "bloomberg": _truthy(inst.get("include_bloomberg")),
    }
    issues = []
    if not isin:
        issues.append("missing ISIN")
    elif not _isin_luhn_ok(isin):
        issues.append("invalid ISIN check digit/format")
    if not cusip and not cins:
        issues.append("missing CUSIP/CINS")
    if cusip and not _CUSIP_RE.match(cusip):
        issues.append("invalid CUSIP check digit/format")
    elif cusip and not _cusip_check_ok(cusip):
        issues.append("invalid CUSIP check digit/format")
    if cins and (not _CINS_RE.match(cins) or not _cusip_check_ok(cins)):
        issues.append("invalid CINS check digit/format")
    if isin and (cusip or cins) and not combo_ok:
        issues.append(f"combination mismatch ({combo_reason})")
    if not searchable:
        issues.append("not globally_searchable")
    if not all(exchanges.values()):
        off = [k for k, v in exchanges.items() if not v]
        issues.append("exchange flags off: " + ",".join(off))
    if not _truthy(inst.get("sovereign_certified")):
        issues.append("not sovereign_certified")
    return {
        "ncd_id": inst.get("ncd_id"),
        "bank": inst.get("bank_name"),
        "amount": inst.get("amount"),
        "currency": inst.get("currency"),
        "isin": isin,
        "cusip": cusip,
        "cins": cins,
        "isin_valid": _isin_luhn_ok(isin) if isin else None,
        "cusip_valid": (
            bool(_CUSIP_RE.match(cusip)) and _cusip_check_ok(cusip)
            if cusip
            else None
        ),
        "cins_valid": (
            bool(_CINS_RE.match(cins)) and _cusip_check_ok(cins)
            if cins
            else None
        ),
        "combination_ok": combo_ok,
        "globally_searchable": searchable,
        "exchanges": exchanges,
        "sovereign_certified": _truthy(inst.get("sovereign_certified")),
        "identifiers_locked": _truthy(inst.get("identifiers_locked")),
        "authoritative": _truthy(inst.get("anna_registered")) or _truthy(inst.get("registry_published")),
        "issues": issues,
        "fully_authoritative": not issues,
    }


def _is_priority(inst: dict, needles: list[str]) -> bool:
    blob = json.dumps(inst, default=str).lower()
    if any(n in blob for n in needles):
        return True
    try:
        return abs(float(inst.get("amount") or 0) - 25_000_000_000) < 1.0
    except (TypeError, ValueError):
        return False


def _validity_label(value: bool | None) -> str:
    if value is None:
        return "N/A"
    return "OK" if value else "X"


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only instrument authority auditor")
    parser.add_argument("registry", help="path to ncd_registry.json, or '-' for stdin")
    parser.add_argument(
        "--priority",
        default="lgt,jpm,j.p. morgan,jpmorgan",
        help="comma-separated needles flagged as priority (also matches amount 25,000,000,000)",
    )
    parser.add_argument("--only-issues", action="store_true", help="list only instruments with issues")
    args = parser.parse_args()

    raw = sys.stdin.read() if args.registry == "-" else open(args.registry, encoding="utf-8").read()
    data = json.loads(raw)
    if not isinstance(data, list):
        print("ERROR: registry is not a JSON list", file=sys.stderr)
        return 2
    needles = [n.strip().lower() for n in args.priority.split(",") if n.strip()]

    audited = [audit_instrument(i) for i in data if isinstance(i, dict)]
    total = len(audited)
    full = sum(1 for a in audited if a["fully_authoritative"])
    certified = sum(1 for a in audited if a["sovereign_certified"])
    searchable = sum(1 for a in audited if a["globally_searchable"])
    bad_combo = sum(1 for a in audited if a["isin"] and not a["combination_ok"])

    print(json.dumps({
        "event": "instrument_authority_audit",
        "total": total,
        "fully_authoritative": full,
        "sovereign_certified": certified,
        "globally_searchable": searchable,
        "combination_mismatches": bad_combo,
        "needs_attention": total - full,
    }))

    # PRIORITY instruments first.
    priority = [(inst, a) for inst, a in zip(data, audited) if _is_priority(inst, needles)]
    if priority:
        print("\n=== PRIORITY INSTRUMENTS ===")
        for _inst, a in priority:
            print(json.dumps(a))

    print("\n=== INSTRUMENTS NEEDING ATTENTION ===" if args.only_issues else "\n=== ALL INSTRUMENTS ===")
    for a in audited:
        if args.only_issues and a["fully_authoritative"]:
            continue
        print(f"  {a['ncd_id']:<24} {a['currency']} {str(a['amount']):>18}  "
              f"ISIN={_validity_label(a['isin_valid'])} "
              f"CUSIP={_validity_label(a['cusip_valid'])} "
              f"CINS={_validity_label(a['cins_valid'])} "
              f"COMBO={'OK' if a['combination_ok'] else 'X'} "
              f"SRCH={'OK' if a['globally_searchable'] else 'X'} "
              f"CERT={'OK' if a['sovereign_certified'] else 'X'}"
              + ("" if a["fully_authoritative"] else "  ! " + "; ".join(a["issues"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
