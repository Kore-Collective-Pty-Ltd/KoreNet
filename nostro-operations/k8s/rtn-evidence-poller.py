"""RTN evidence poller — snapshots agent-node instruction state for the
four post-Dec-1 dispatched payments and prints one JSON line per payment.

Runs as a CronJob. Agent-node services are backed by multiple replicas
with in-memory, non-shared instruction state (verified 2026-12-16 on
standardbank-agent-node), so each node is queried repeatedly and results
are merged by (instructionId, correlationId).
"""
import json
import sys
import urllib.request

NODES = {
    "investec": "http://investec-agent-node.korenet.svc.cluster.local:8080",
    "capitec": "http://capitec-agent-node.korenet.svc.cluster.local:8080",
    "fnb-bank": "http://fnb-bank-agent-node.korenet.svc.cluster.local:8080",
    "standardbank": "http://standardbank-agent-node.korenet.svc.cluster.local:8080",
}

# instructionId / UETR pairs we track
TRACKED = {
    "OMEGA777-ZAR50000-CAP-SBZ-LEG2": "4e9a8597-1358-435f-aa42-4e517d2dc5c0",
    "KORE-TXN-CE950A95-98A1": "d26aa64b-ddc6-43ee-a8e1-eac3a6536c04",
    "KORE-TXN-B2A693FC-B82E": "c989f7cd-47d1-4b16-8f12-dbcd26a23aa1",
    "KORE-LIQ-CAPL-KC-20261215": "321376a2-9aec-4f5f-82a4-dce4391760b5",
}
UETRS = set(TRACKED.values())

ATTEMPTS = 8  # cover multi-replica nodes with split in-memory state


def fetch_instructions(base):
    """Query /api/v1/bank/instructions ATTEMPTS times, merge results."""
    merged = {}
    ok = 0
    for _ in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(
                base + "/api/v1/bank/instructions", timeout=10
            ) as r:
                data = json.loads(r.read().decode())
            ok += 1
            for ins in data.get("instructions", []):
                key = (ins.get("instructionId"), ins.get("correlationId"))
                # keep the entry with the longest history (most advanced)
                if key not in merged or len(ins.get("history", [])) > len(
                    merged[key].get("history", [])
                ):
                    merged[key] = ins
        except Exception:
            pass
    return list(merged.values()), ok


def main():
    out = {"poll": "rtn-evidence", "payments": {}}
    for kore_id, uetr in TRACKED.items():
        sightings = []
        for node, base in NODES.items():
            instrs, ok = fetch_instructions(base)
            for ins in instrs:
                blob = json.dumps(ins)
                if kore_id in blob or uetr in blob:
                    sightings.append({
                        "node": node,
                        "status": ins.get("status"),
                        "rtnClass": ins.get("rtnClass"),
                        "delivered": ins.get("delivered"),
                        "observedAt": ins.get("observedAt"),
                        "correlationId": ins.get("correlationId"),
                        "history": ins.get("history"),
                    })
        classes = {s["rtnClass"] for s in sightings}
        out["payments"][kore_id] = {
            "uetr": uetr,
            "sightings": sightings,
            "classes": sorted(c for c in classes if c),
            "bankEvidence": bool(classes & {"DEBIT_ADVICE", "CREDIT_EVIDENCE", "SETTLED", "CREDITED"}),
        }
    print("RTN_POLL " + json.dumps(out))


if __name__ == "__main__":
    main()
