"""Sent-transfer register generator — OMEGA-777-V1.4 (CS-04).

Reads the node-desk crossings store (USETTL desk crossings) and emits:

  - sent_transfer_register.json  — every sent transfer with outcome, UETR,
    traceIds and acceptance evidence
  - sent_transfer_register.csv   — same, flattened
  - sent_transfer_per_site.csv   — per-site (fromBank->toBank) outcome matrix
  - register_manifest.json       — row counts + sha256 of emitted artifacts

The register is generated from durable local crossing metadata
(LOCAL_IMPLEMENTATION provenance). It is a desk register — it does not assert
bank-side posting; bankInstructionReference is reported when present.
"""
import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

DATA_DIR = os.environ.get(
    "NODE_DESK_DATA",
    r"C:\Users\BryanMaiden\AppData\Roaming\devin\cli\plugins_cache\cache"
    r"\C__Users_BryanMaiden_korenet-plugin-v2-e224fe61\local\.nodedesk-data",
)
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()

TRACE_FIELDS = ("trn", "settlementRef", "matchReference", "bankInstructionReference",
                "escrowUetr", "escrowOnChainId", "escrowAtomicTransactionId",
                "treasuryHoldId", "clientPortalRef")


def trace_ids(c):
    return sorted({str(c[f]) for f in TRACE_FIELDS if c.get(f)})


def outcome_of(c):
    status = c.get("status") or "UNKNOWN"
    if status == "SETTLED":
        return "SETTLED" if not c.get("reversal") else "SETTLED_REVERSED"
    return status


def row(c):
    return {
        "crossingId": c.get("crossingId"),
        "reference": c.get("reference"),
        "fromBank": c.get("fromBank"),
        "toBank": c.get("toBank"),
        "amount": c.get("amount"),
        "currency": c.get("currency"),
        "rail": c.get("rail"),
        "settlementMode": c.get("settlementMode"),
        "status": c.get("status"),
        "outcome": outcome_of(c),
        "createdAt": c.get("createdAt"),
        "matchedAt": c.get("matchedAt"),
        "settledAt": c.get("settledAt"),
        "rejectedAt": c.get("rejectedAt"),
        "uetr": c.get("uetr"),
        "trn": c.get("trn"),
        "settlementRef": c.get("settlementRef"),
        "bankInstructionReference": c.get("bankInstructionReference"),
        "purposeCode": c.get("purposeCode"),
        "evidenceSource": c.get("evidenceSource", "UNSPECIFIED"),
        "acceptanceStates": c.get("acceptanceStates", []),
        "traceIds": trace_ids(c),
        "statusReason": c.get("statusReason") or c.get("rejectReason"),
    }


def main():
    src = os.path.join(DATA_DIR, "crossings.json")
    source_bytes = open(src, "rb").read()
    store = json.loads(source_bytes.decode("utf-8"))
    crossings = store if isinstance(store, list) else store["crossings"]
    if not isinstance(crossings, list) or any(not isinstance(c, dict) for c in crossings):
        raise ValueError("crossings must be an array of records")
    rows = [row(c) for c in crossings]

    generated = datetime.now(timezone.utc).isoformat()
    register = {
        "registerId": "SENT_REGISTER",
        "generatedAtUtc": generated,
        "source": src,
        "sourceSha256": hashlib.sha256(source_bytes).hexdigest(),
        "provenance": {"source": "LOCAL_IMPLEMENTATION", "fabricated": False},
        "transferCount": len(rows),
        "transfers": rows,
    }
    jp = os.path.join(OUT_DIR, "sent_transfer_register.json")
    json.dump(register, open(jp, "w", encoding="utf-8"), indent=2)

    cp = os.path.join(OUT_DIR, "sent_transfer_register.csv")
    cols = [k for k in row({}).keys() if k != "acceptanceStates"] + ["acceptanceStateCount"]
    with open(cp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            flat = {k: ("|".join(v) if isinstance(v, list) else v) for k, v in r.items() if k in cols}
            flat["acceptanceStateCount"] = len(r["acceptanceStates"])
            w.writerow(flat)

    sites = {}
    for r in rows:
        key = f"{r['fromBank']}->{r['toBank']}"
        s = sites.setdefault(key, {"site": key, "total": 0, "settled": 0,
                                   "rejected": 0, "open": 0, "matched": 0,
                                   "currencies": set(), "rails": set(), "uetrs": 0})
        s["total"] += 1
        st = (r["status"] or "").lower()
        if st in ("settled", "rejected", "open", "matched"):
            s[st] += 1
        s["currencies"].add(r["currency"] or "?")
        s["rails"].add(r["rail"] or "?")
        if r["uetr"]:
            s["uetrs"] += 1
    mp = os.path.join(OUT_DIR, "sent_transfer_per_site.csv")
    with open(mp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["site", "total", "settled", "rejected",
                                        "open", "matched", "uetrs",
                                        "currencies", "rails"])
        w.writeheader()
        for key in sorted(sites):
            s = sites[key]
            w.writerow({**{k: s[k] for k in ("site", "total", "settled", "rejected",
                                           "open", "matched", "uetrs")},
                        "currencies": "|".join(sorted(s["currencies"])),
                        "rails": "|".join(sorted(s["rails"]))})

    manifest = {
        "generatedAtUtc": generated,
        "artifacts": {
            os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
            for p in (jp, cp, mp)
        },
        "transferCount": len(rows),
        "siteCount": len(sites),
        "uetrCoverage": sum(1 for r in rows if r["uetr"]),
    }
    json.dump(manifest, open(os.path.join(OUT_DIR, "register_manifest.json"), "w"), indent=2)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
