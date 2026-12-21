#!/usr/bin/env python3
"""Collate VERIFIED signer sig files into the quorum request. Re-verifies every
signature with Ed25519 before writing. NEVER generates a signature."""
from __future__ import annotations
import base64, glob, json, os, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

REQ = sys.argv[1]; SIGDIR = sys.argv[2]
doc = json.load(open(REQ, encoding="utf-8"))
signers = {s["signerId"]: s["publicKey"] for s in doc["authorizedSigners"]}
payload = {f: doc[f] for f in doc["canonicalPayloadFields"]}
msg = json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")

def verified(sid, b64):
    pk = signers.get(sid)
    if not pk:
        return False
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(pk)).verify(base64.b64decode(b64), msg)
        return True
    except InvalidSignature:
        return False

sigs = {s["signerId"]: s for s in doc.get("signatures", []) if verified(s["signerId"], s["signatureB64"])}
for f in sorted(glob.glob(os.path.join(SIGDIR, "*.sig.json"))):
    s = json.load(open(f, encoding="utf-8"))
    sid = s.get("signerId")
    if sid and sid not in sigs and verified(sid, s.get("signatureB64", "")):
        sigs[sid] = {"signerId": sid, "signatureB64": s["signatureB64"], "signedUtc": s["signedUtc"]}
        print(f"  + collated VERIFIED signature: {sid}")
    elif sid and sid not in sigs:
        print(f"  ! REJECTED (failed verify or unauthorized): {sid}")

doc["signatures"] = list(sigs.values())
qsize = doc["quorumPolicy"]["quorumSize"]
obtained = len(sigs) >= qsize
doc["currentState"] = {"signaturesPresent": len(sigs), "signaturesRequired": qsize, "quorumObtained": obtained}
doc["status"] = "QUORUM_MET" if obtained else "PARTIALLY_SIGNED"

json.dump(doc, open(REQ, "w", encoding="utf-8"), indent=2)
print(f"\n  distinct VERIFIED = {len(sigs)} / {qsize}   QUORUM OBTAINED = {obtained}")
print("  Collated genuine signatures only. Generated nothing. Armed nothing.")
