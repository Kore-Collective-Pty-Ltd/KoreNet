"""Read-only Ed25519 verification of KoreNet quorum-request signatures.

Doctrine: evidence before representation. This script holds NO private keys and
signs NOTHING. It only checks whether each PUBLISHED signature verifies against
the PUBLISHED Ed25519 public key over the file's OWN canonical payload, exactly
as each request's `instructions` define:

    canonical = json.dumps(payload, separators=(',',':'), sort_keys=True)
                over exactly the fields listed in canonicalPayloadFields.

Output: per-file, which signatures are cryptographically valid, the count of
DISTINCT valid signers, and whether quorum is TRULY met vs. the stored claim.
"""
from __future__ import annotations

import base64
import glob
import json
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

REG_DIR = os.path.join("docs", "runbooks", "registration")


def canonical_bytes(doc: dict) -> bytes:
    fields = doc["canonicalPayloadFields"]
    payload = {k: doc[k] for k in fields}
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def verify_file(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)

    pubkeys = {s["signerId"]: s["publicKey"] for s in doc.get("authorizedSigners", [])}
    msg = canonical_bytes(doc)

    quorum_size = doc.get("quorumPolicy", {}).get("quorumSize")
    stored = doc.get("currentState", {})
    sigs = doc.get("signatures", []) or []

    valid_signers: set[str] = set()
    per_sig = []
    for s in sigs:
        signer = s.get("signerId")
        b64 = s.get("signatureB64", "")
        ok = False
        detail = ""
        pk = pubkeys.get(signer)
        if not pk:
            detail = "signer not in authorizedSigners"
        else:
            try:
                Ed25519PublicKey.from_public_bytes(base64.b64decode(pk)).verify(
                    base64.b64decode(b64), msg
                )
                ok = True
                valid_signers.add(signer)
            except InvalidSignature:
                detail = "signature does NOT verify for this payload"
            except Exception as exc:  # malformed key/sig
                detail = f"error: {exc}"
        per_sig.append((signer, ok, detail))

    distinct_valid = len(valid_signers)
    truly_met = quorum_size is not None and distinct_valid >= quorum_size

    return {
        "runbookId": doc.get("runbookId"),
        "fileStatus": doc.get("status"),
        "quorumSize": quorum_size,
        "sigCountInArray": len(sigs),
        "storedPresent": stored.get("signaturesPresent"),
        "storedQuorumObtained": stored.get("quorumObtained"),
        "distinctValid": distinct_valid,
        "trulyMet": truly_met,
        "perSig": per_sig,
    }


def main() -> None:
    files = sorted(glob.glob(os.path.join(REG_DIR, "QUORUM_REQUEST_*.json")))
    print(f"Verifying {len(files)} quorum-request file(s) in {REG_DIR}\n")
    print(f"{'runbookId':<48} {'qsz':>3} {'valid':>5} {'claim':>5} {'TRULY_MET':>10}")
    print("-" * 82)
    results = []
    for path in files:
        r = verify_file(path)
        results.append(r)
        claim = "yes" if r["storedQuorumObtained"] else "no"
        met = "YES" if r["trulyMet"] else "NO"
        print(
            f"{r['runbookId']:<48} {str(r['quorumSize']):>3} "
            f"{r['distinctValid']:>5} {claim:>5} {met:>10}"
        )

    print("\nPer-signature detail (only invalid / notable shown):")
    for r in results:
        bad = [p for p in r["perSig"] if not p[1]]
        if bad or r["sigCountInArray"] != (r["storedPresent"] or 0):
            print(f"\n  {r['runbookId']}")
            if r["sigCountInArray"] != (r["storedPresent"] or 0):
                print(
                    f"    ! array has {r['sigCountInArray']} sig(s) but "
                    f"currentState.signaturesPresent = {r['storedPresent']}"
                )
            for signer, ok, detail in bad:
                print(f"    x {signer}: {detail}")

    truly = sum(1 for r in results if r["trulyMet"])
    claimed = sum(1 for r in results if r["storedQuorumObtained"])
    print(
        f"\nSUMMARY: {truly}/{len(results)} genuinely meet quorum by verified "
        f"Ed25519 signatures; {claimed}/{len(results)} merely CLAIM quorumObtained=true."
    )


if __name__ == "__main__":
    main()
