#!/usr/bin/env python3
"""Read-only quorum verifier. Verifies EXISTING Ed25519 signatures only.
NEVER creates, fabricates, or self-supplies a signature. Holds no private keys."""
from __future__ import annotations

import base64
import glob
import json
import os
import sys

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PATH = sys.argv[1]
doc = json.load(open(PATH, encoding="utf-8"))

# Optional: collate loose <signer>.sig.json files from a directory (sig files are
# produced by the signers themselves; this tool only VERIFIES, never generates).
sigs_dir = sys.argv[2] if len(sys.argv) > 2 else None
collated = list(doc.get("signatures", []))
if sigs_dir:
    seen = {s["signerId"] for s in collated}
    for f in sorted(glob.glob(os.path.join(sigs_dir, "*.sig.json"))):
        s = json.load(open(f, encoding="utf-8"))
        if s.get("signerId") and s["signerId"] not in seen:
            collated.append(s)
            seen.add(s["signerId"])
    doc["signatures"] = collated

signers = {s["signerId"]: s["publicKey"] for s in doc["authorizedSigners"]}
fields = doc["canonicalPayloadFields"]
policy = doc["quorumPolicy"]
qsize = policy["quorumSize"]

# Build the payload object from exactly the canonical fields, in declared order.
payload = {f: doc[f] for f in fields}

# Try several plausible canonicalizations of "canonical-request".
# The FIRST candidate is byte-identical to the official signer
# (Scripts/sovereign_sign_quorum.py `_canonical_message`): sorted keys, compact
# separators, and ensure_ascii=True (json.dumps default). Without this, any
# payload containing a non-ASCII character (e.g. an em-dash in a note) signs as
# \uXXXX but was only ever checked against raw-UTF-8 forms below, so a valid
# signature would fail to verify. The ensure_ascii=False variants are kept for
# backward compatibility with older signatures.
candidates = {
    "signer-canonical": json.dumps(payload, sort_keys=True, separators=(",", ":")),
    "compact-ordered-ascii": json.dumps(payload, separators=(",", ":")),
    "compact-ordered": json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
    "compact-sorted": json.dumps(
        payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False
    ),
    "spaced-ordered": json.dumps(payload, ensure_ascii=False),
    "spaced-sorted": json.dumps(payload, sort_keys=True, ensure_ascii=False),
}

print(f"QUORUM VERIFY (read-only) — {doc['requestId']}")
print(f"  runbookId         = {doc['runbookId']}")
print(
    f"  quorumSize        = {qsize}  distinctRequired={policy.get('distinctSignersRequired')}  agentMayNotSign={policy.get('agentMayNotSign')}"
)
print(f"  signaturesPresent = {len(doc.get('signatures', []))}")
print("")

verified = set()
for sig in doc.get("signatures", []):
    sid = sig["signerId"]
    pub_b64 = signers.get(sid)
    if not pub_b64:
        print(f"  [{sid}] REJECT: not an authorized signer")
        continue
    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(pub_b64))
    raw = base64.b64decode(sig["signatureB64"])
    ok_form = None
    for name, msg in candidates.items():
        try:
            pub.verify(raw, msg.encode("utf-8"))
            ok_form = name
            break
        except InvalidSignature:
            continue
    if ok_form:
        verified.add(sid)
        print(f"  [{sid}] VERIFIED  (canonicalization: {ok_form})")
    else:
        print(f"  [{sid}] NOT VERIFIED against any tried canonicalization")
        print(
            f"           -> signature may use a different canonical form, or is invalid. NOT fabricating anything."
        )

distinct = len(verified)
obtained = distinct >= qsize
print("")
print(f"  distinct VERIFIED signers = {distinct} / {qsize}")
print(f"  QUORUM OBTAINED           = {obtained}")
if not obtained:
    missing = [s for s in signers if s not in verified]
    print(f"  OUTSTANDING (must sign with THEIR OWN private key) = {missing}")
print("")
print("  This tool armed nothing and generated no signatures.")
sys.exit(0 if obtained else 2)
