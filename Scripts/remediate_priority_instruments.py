"""Surgical priority-instrument identifier remediation (authorized placeholder fixes).

Fixes ONLY invalid/placeholder CUSIP/CINS and (with explicit confirmation)
structurally-invalid ISINs. It NEVER changes an already-valid ISIN or CUSIP, and
never touches any other field. Dry-run by default.

Rules:
  * VALID ISIN + VALID CUSIP with matching combination  -> left untouched.
  * Placeholder/invalid CINS (e.g. 'XXXXXX...' or bad check digit):
      - if a real alpha CINS body exists, recompute its check digit;
      - else, when the ISIN already embeds the CUSIP as its NSIN (so a CINS is
        not structurally required), CLEAR the placeholder rather than fabricate.
  * Placeholder CUSIP ('XXXXXX...') with a VALID ISIN -> derive CUSIP from the
    ISIN's NSIN (isin[2:11]).
  * Structurally-invalid ISIN (bad ISO country code): NOT changed automatically.
    Requires --confirm-isin "<NCD_ID>=<NEW_ISIN>" and the new ISIN must pass
    full validation (format + ISO country + check digit).

Usage:
  python Scripts/remediate_priority_instruments.py registry.json            # dry-run
  python Scripts/remediate_priority_instruments.py registry.json --ncd-id TBILL-GS25B-20260424-C01CC6CC
  python Scripts/remediate_priority_instruments.py registry.json --apply --out fixed.json \
      --confirm-isin "HSBC-NCD-USD-20260510-D883BFCB=HK7094533785"
"""
from __future__ import annotations

import argparse
import json
import re
import sys

# Minimal ISO 3166-1 alpha-2 set sufficient for ISIN country validation. 'XS'
# is the supranational ISIN prefix (Euroclear/Clearstream) and is valid.
_ISO = set(
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ "
    "BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR "
    "CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU "
    "ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ "
    "LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ "
    "MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF "
    "PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI "
    "SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR "
    "TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS XS YE YT ZA ZM ZW".split()
)
_ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def isin_check_digit(body11: str) -> str:
    digits = ""
    for ch in body11:
        digits += ch if ch.isdigit() else str(ord(ch) - 55)
    tot = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        tot += n
    return str((10 - (tot % 10)) % 10)


def isin_valid(isin: str) -> bool:
    isin = (isin or "").strip().upper()
    if not _ISIN_RE.match(isin):
        return False
    if isin[:2] not in _ISO:
        return False
    return isin_check_digit(isin[:11]) == isin[11]


def cusip_check_digit(body8: str) -> str:
    tot = 0
    for i, ch in enumerate(body8):
        v = int(ch) if ch.isdigit() else (ord(ch) - 55 if ch.isalpha() else {"*": 36, "@": 37, "#": 38}[ch])
        if i % 2 == 1:
            v *= 2
        tot += v // 10 + v % 10
    return str((10 - (tot % 10)) % 10)


def cusip_valid(code: str) -> bool:
    code = (code or "").strip().upper()
    if len(code) != 9 or not re.match(r"^[A-Z0-9*@#]{8}[0-9]$", code):
        return False
    return cusip_check_digit(code[:8]) == code[8]


def is_placeholder(v: str) -> bool:
    return bool(v) and v.strip().upper().startswith("XXXXXX")


def plan_fix(inst: dict) -> dict:
    isin = (inst.get("isin") or "").strip().upper()
    cusip = (inst.get("cusip") or "").strip().upper()
    cins = (inst.get("cins") or "").strip().upper()
    changes: dict[str, dict] = {}
    needs_isin_confirm = False

    isin_ok = isin_valid(isin)
    if not isin_ok and isin:
        needs_isin_confirm = True  # cannot auto-fix an ISIN

    # CUSIP: only derive when placeholder AND we have a valid ISIN to source NSIN.
    if (is_placeholder(cusip) or not cusip_valid(cusip)) and isin_ok:
        nsin = isin[2:11]
        if cusip_valid(nsin):
            if nsin != cusip:
                changes["cusip"] = {"from": cusip, "to": nsin, "why": "derive from ISIN NSIN"}

    # CINS: recompute check digit on a real alpha body, else clear placeholder
    # when the ISIN already embeds the CUSIP (CINS not structurally required).
    if is_placeholder(cins) or (cins and cusip_check_digit(cins[:8]) != cins[8:9]):
        if cins and not is_placeholder(cins) and re.match(r"^[A-Z][A-Z0-9]{7}", cins):
            fixed = cins[:8] + cusip_check_digit(cins[:8])
            changes["cins"] = {"from": cins, "to": fixed, "why": "recompute CINS check digit"}
        elif isin_ok and isin[2:11] == (cusip if cusip_valid(cusip) else isin[2:11]):
            changes["cins"] = {"from": cins, "to": "", "why": "clear placeholder (ISIN embeds CUSIP; CINS not required)"}

    return {
        "ncd_id": inst.get("ncd_id"),
        "amount": inst.get("amount"),
        "isin": isin,
        "isin_valid": isin_ok,
        "needs_isin_confirmation": needs_isin_confirm,
        "changes": changes,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Surgical priority-instrument identifier remediation")
    ap.add_argument("registry", help="path to ncd_registry.json")
    ap.add_argument("--ncd-id", action="append", default=[], help="limit to these ncd_ids (repeatable)")
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    ap.add_argument("--out", default=None, help="output path for --apply (default: in place)")
    ap.add_argument("--confirm-isin", action="append", default=[],
                    help='authorize an ISIN change: "<NCD_ID>=<NEW_ISIN>" (validated)')
    args = ap.parse_args()

    data = json.loads(open(args.registry, encoding="utf-8").read())
    isin_confirms = {}
    for pair in args.confirm_isin:
        nid, _, val = pair.partition("=")
        isin_confirms[nid.strip()] = val.strip().upper()

    targets = set(args.ncd_id)
    applied = 0
    for inst in data:
        if not isinstance(inst, dict):
            continue
        nid = inst.get("ncd_id")
        if targets and nid not in targets:
            continue
        plan = plan_fix(inst)
        if not plan["changes"] and not plan["needs_isin_confirmation"]:
            continue
        print(json.dumps(plan))

        if not args.apply:
            continue
        # Apply non-ISIN changes.
        for field, ch in plan["changes"].items():
            inst[field] = ch["to"]
            applied += 1
        # Apply confirmed ISIN change (fully validated).
        if plan["needs_isin_confirmation"] and nid in isin_confirms:
            new_isin = isin_confirms[nid]
            if not isin_valid(new_isin):
                print(json.dumps({"event": "isin_change_rejected", "ncd_id": nid,
                                  "new_isin": new_isin, "reason": "fails validation"}), file=sys.stderr)
                return 3
            print(json.dumps({"event": "isin_changed", "ncd_id": nid,
                              "from": inst.get("isin"), "to": new_isin}))
            inst["isin"] = new_isin
            applied += 1

    if args.apply:
        out = args.out or args.registry
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, default=str)
        print(json.dumps({"event": "remediation_applied", "changes": applied, "out": out}))
    else:
        print(json.dumps({"event": "dry_run_complete", "note": "no changes written"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
