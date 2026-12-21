"""Anchor the KoreNation Treasury formation instrument into Genesis Block 07.

Calls the LIVE mcp-genesis server over its own localhost MCP endpoint, so the
anchor lands on the real chain rather than the unconfigured local client.
Append-only and immutable: this records the instrument's digest, it does not
move value.
"""

import json
import urllib.error
import urllib.request

BASE = "http://mcp-genesis.korenet-copilot.svc.cluster.local"
DIGEST = "359b5aad2aebfe4f5fc229c1c6ec54dfbbe1cf3159ee6829a1cf1eddc2906fbe"
CORRELATION = "7c4e1b92-3a85-4d17-b6e2-9f0a5c8d1e34"


def rpc(method, params, rid=1):
    body = json.dumps(
        {"jsonrpc": "2.0", "id": rid, "method": method, "params": params}
    ).encode()
    req = urllib.request.Request(
        f"{BASE}/mcp",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode()
    # the endpoint may reply as SSE; take the last data: line if so
    if raw.lstrip().startswith("event:") or "\ndata: " in raw:
        for line in reversed(raw.splitlines()):
            if line.startswith("data: "):
                raw = line[6:]
                break
    return json.loads(raw)


print("=== chain root BEFORE ===")
try:
    out = rpc("tools/call", {"name": "genesis_getRoot", "arguments": {}})
    print(" ", json.dumps(out)[:400])
except urllib.error.HTTPError as e:
    print(f"  HTTP {e.code}: {e.read()[:300]!r}")
    raise SystemExit(1)

print("\n=== anchoring ===")
args = {
    "anchorType": "provenance",
    "subjectRef": "KN-TR-FORM-2026-0001",
    "agentId": "bryan@korenet.cloud",
    "correlationId": CORRELATION,
    "payload": {
        "instrument": "KoreNation Treasury - Instrument of Formation and Registration",
        "reference": "KN-TR-FORM-2026-0001",
        "register": "KoreNation Treasury Register",
        "issuingAuthority": "KoreNation, Sovereign Charter of 2024",
        "executionDate": "2024-03-15",
        "parties": [
            {"name": "Bryan Wayne Maiden", "capacity": "Founder and Principal"},
            {"name": "General Benjii Nakamoto", "capacity": "Co-signatory"},
        ],
        "execution": "joint",
        "contentSha256": DIGEST,
        "scope": "whole of KoreNation",
        "externalStanding": "none asserted; internal sovereign instrument only",
    },
    "metadata": {
        "source": "docs/korenation/KN-TR-FORM-2026-0001_treasury_formation.md",
        "pdf": "docs/korenation/KN-TR-FORM-2026-0001_treasury_formation.pdf",
        "digestScope": "sections 1-5 of the instrument",
    },
}
out = rpc("tools/call", {"name": "genesis_anchor", "arguments": args}, rid=2)
print(" ", json.dumps(out)[:900])

print("\n=== chain root AFTER ===")
out = rpc("tools/call", {"name": "genesis_getRoot", "arguments": {}}, rid=3)
print(" ", json.dumps(out)[:400])

print("\n=== provenance for the instrument ===")
out = rpc(
    "tools/call",
    {"name": "genesis_getProvenance", "arguments": {"subjectRef": "KN-TR-FORM-2026-0001"}},
    rid=4,
)
print(" ", json.dumps(out)[:700])
