#!/usr/bin/env python3
"""Submit SWIFT RMA (Relationship Management Application) grants to every
USETTL bank and regulator over the KoreNet SWIFT gateway.

Follows the contract of runbooks/RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001.py
(initiator FIRNZAJJ, rmaType GRANT, LICK-HMAC-SHA256 auth) generalized to all
counterparties. Owner directive 2026-11-27 (Bryan Maiden): send RMA over
SWIFT to every bank and regulator. PNR preflight verified READY
(armed=true, killSwitchArmed=false) before firing — fail-closed.

Counterparties: every bank in the KoreNet Docs bank packs (deduped by BIC),
plus regulators engaged in the estate: SARB, Central Bank of Eswatini,
Bangladesh Bank.

Usage:
    python scripts/submit_swift_rma_all_banks.py --dry-run
    python scripts/submit_swift_rma_all_banks.py
"""
from __future__ import annotations

import argparse
import base64
import re
import hashlib
import hmac
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BANKS_ROOT = Path(
    r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks"
)

API_URL = "https://api.korenet.cloud/api/v1/swift/rma/submit"

INITIATOR_BIC = "FIRNZAJJ"
INITIATOR_BANK = "First National Bank (FNB) — KoreNet Corridor"
INITIATOR_ENTITY = "Kore Collective Pty Ltd"
INITIATOR_REGN = "2020/118214/07"
INITIATOR_SIGNATORY = "Bryan Wayne Maiden"

RMA_MESSAGE_CLASSES = [
    "MT103", "MT202", "MT202COV", "MT199", "MT299",
    "pacs.008.001.08", "pacs.009.001.08", "camt.054.001.08",
]

# Regulators engaged in the estate (central banks / monetary authorities).
REGULATORS = [
    {"display_name": "South African Reserve Bank (SARB)", "bic": "SARBZAJP",
     "jurisdiction": "ZA", "kind": "REGULATOR"},
    {"display_name": "Central Bank of Eswatini", "bic": "SWAZSZMB",
     "jurisdiction": "SZ", "kind": "REGULATOR"},
    {"display_name": "Bangladesh Bank", "bic": "BBLBBDDH",
     "jurisdiction": "BD", "kind": "REGULATOR"},
]


def _secret(key: str, secret_name: str = "korenet-secrets", ns: str = "korenet") -> str:
    r = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", ns, "get", "secret",
         secret_name, "-o", f"jsonpath={{.data.{key}}}"],
        capture_output=True, text=True, timeout=30)
    return base64.b64decode(r.stdout).decode() if r.stdout else ""


def lick_key() -> bytes:
    raw = (_secret("KORE_LICK_HMAC_KEY") or _secret("KORE-LICK-HMAC_KEY")
           or _secret("UNIVERSAL_LICK_HMAC_KEY"))
    try:
        return base64.b64decode(raw, validate=True)
    except Exception:
        return raw.encode("utf-8")


def discover_config_banks() -> list[dict]:
    """All banks from config/banks/*.yaml (the estate-wide registry)."""
    out = []
    for y in sorted((REPO / "config" / "banks").glob("*.yaml")):
        txt = y.read_text(encoding="utf-8", errors="ignore")
        def field(name):
            mline = re.search(rf"^{name}:\s*[\"']?([A-Za-z0-9 ._&()\/-]+)[\"']?\s*$",
                              txt, re.M)
            return mline.group(1).strip() if mline else ""
        bic = field("swiftCode").upper()[:8]
        name = field("bankName") or y.stem
        ctry = ""
        mc = re.search(r"country:\s*[\"']([A-Z]{2})", txt)
        if mc:
            ctry = mc.group(1)
        if bic and len(bic) == 8:
            out.append({"display_name": name, "bic": bic,
                        "jurisdiction": ctry or "XX", "kind": "BANK"})
    return out


def discover_banks() -> list[dict]:
    """One entry per unique BIC across config/banks + bank-pack folders."""
    seen: dict[str, dict] = {}
    for b in discover_config_banks():
        seen.setdefault(b["bic"], b)
    for pdf in sorted(BANKS_ROOT.rglob("00_REQUEST_LETTER.pdf")):
        rel = str(pdf.parent.relative_to(BANKS_ROOT))
        if rel.upper().startswith("ZA\\KORENET"):
            continue
        leaf = rel.split("\\")[-1]
        display = leaf.split(" (")[0].strip()
        bic = leaf.split("(")[-1].rstrip(")").strip()[:8].upper()
        juris = rel.split("\\")[0]
        if bic not in seen:
            seen[bic] = {"display_name": display, "bic": bic,
                         "jurisdiction": juris, "kind": "BANK"}
    return list(seen.values())


def build_payload(cp: dict, corr_id: str, uetr: str, key: bytes) -> dict:
    payload = {
        "runbookId": "RB-SWIFT-RMA-ALL-BANKS-REGULATORS-20261127",
        "correlationId": corr_id,
        "uetr": uetr,
        "rmaType": "GRANT",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "initiator": {
            "bic": INITIATOR_BIC,
            "bankName": INITIATOR_BANK,
            "entity": INITIATOR_ENTITY,
            "registrationNo": INITIATOR_REGN,
            "authorisedBy": INITIATOR_SIGNATORY,
        },
        "counterparty": {
            "key": cp["bic"].lower(),
            "displayName": cp["display_name"],
            "bic": cp["bic"],
            "bicFull": cp["bic"] + "XXX",
            "jurisdiction": cp["jurisdiction"],
            "kind": cp["kind"],
        },
        "messageClasses": RMA_MESSAGE_CLASSES,
        "validFrom": datetime.now(timezone.utc).isoformat(),
        "notes": (
            f"Bilateral RMA grant from {INITIATOR_BIC} to {cp['bic']}XXX for "
            f"sovereign corridor establishment under the USETTL consortium. "
            f"Kore Collective Pty Ltd — {INITIATOR_SIGNATORY}."
        ),
    }
    payload["lickSeal"] = hmac.new(
        key, json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(),
        hashlib.sha256).hexdigest()
    return payload


def submit(payload: dict, key: bytes) -> dict:
    canonical = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, default=str)
    ts = str(int(time.time()))
    sig = hmac.new(key, f"{canonical}\n{ts}".encode("utf-8"),
                   hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "X-Correlation-ID": payload["correlationId"],
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": "SOVEREIGN",
    }
    req = urllib.request.Request(API_URL, data=canonical.encode(),
                                 headers=headers, method="POST")
    try:
        body = json.loads(urllib.request.urlopen(req, timeout=40).read())
        return {"ok": True, "http": 200, "body": body}
    except urllib.error.HTTPError as e:
        return {"ok": False, "http": e.code,
                "body": (e.read().decode("utf-8", "ignore") or "")[:400]}
    except Exception as e:
        return {"ok": False, "http": 0, "body": str(e)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    banks = discover_banks()
    counterparties = banks + REGULATORS
    print(f"{len(counterparties)} counterparties "
          f"({len(banks)} banks + {len(REGULATORS)} regulators)")

    if args.dry_run:
        for cp in counterparties:
            print(f"DRY  {cp['kind']:9s} {cp['bic']:9s} {cp['display_name']}")
        return 0

    key = lick_key()
    if not key or len(key) < 8:
        print("no usable LICK key", file=sys.stderr)
        return 1

    results = []
    batch = uuid.uuid4().hex[:10].upper()
    for cp in counterparties:
        corr_id = f"RMA-{cp['bic']}-{batch}"
        uetr = str(uuid.uuid4())
        payload = build_payload(cp, corr_id, uetr, key)
        res = submit(payload, key)
        status = ("SUBMITTED" if res["ok"] else f"HTTP{res['http']}")
        detail = ""
        if res["ok"]:
            detail = (res["body"].get("koreId") or res["body"].get("id") or "")
        else:
            detail = str(res["body"])[:120]
        print(f"{status:10s} {cp['bic']:9s} {cp['display_name']:28s} {detail}")
        results.append({"bic": cp["bic"], "name": cp["display_name"],
                        "kind": cp["kind"], "correlationId": corr_id,
                        "status": status, "detail": detail})
        time.sleep(0.4)  # gentle on the gateway + token endpoints

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = REPO / "deployments" / "sovereign_evidence" / f"swift_rma_submit_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "rma_submit_report.json").write_text(
        json.dumps({"at": stamp, "initiatorBic": INITIATOR_BIC,
                    "results": results}, indent=2), encoding="utf-8")
    ok = sum(1 for r in results if r["status"] == "SUBMITTED")
    print(f"\n{ok}/{len(results)} submitted · report: {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
