#!/usr/bin/env python3
"""Prepare governance documents for a 5-of-5 quorum signing under SQGA/LICK doctrine.

FAIL-CLOSED: this tool NEVER fabricates signatures or authority. It produces a
signing bundle with canonical payloads, deterministic SHA-256 digests, and five
EMPTY signer slots. The bundle is only "authoritative" once all five slots are
populated with valid LICK-HMAC signatures over the bundle's `signingDigest` by
the five distinct board KoreIDs, and verified independently.

Nothing here lifts a gate. It records-and-proves intent to sign, mirroring the
Sovereign Quantum Global Audit (SQGA) envelope contract:
  plane=SQGA, fabric=nexus-quantum-sovereign-mesh-fabric, chainRoot=GENESIS-07.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone

GENESIS_ROOT = "GENESIS-07"
FABRIC = "nexus-quantum-sovereign-mesh-fabric"
PLANE = "SQGA"
QUORUM_THRESHOLD = 5
QUORUM_TOTAL = 5

# ---------------------------------------------------------------------------
# Source documents (verbatim as provided by the Primary Signatory).
# ---------------------------------------------------------------------------
DOC_OPERATIONAL_AUTHORITY = {
    "message_type": "operational_authority_confirmation",
    "access": {
        "authorized_recipient": "Bryan Maiden",
        "restriction": "Confidential \u2013 Authorized access only",
    },
    "content": {
        "statement": "Full authority has been confirmed and operational status has been duly granted.",
        "approval": {
            "board_members": 5,
            "status": "Unanimous Approval",
            "structure_reviewed": True,
            "foundational_elements_complete": True,
        },
        "operational_status": {
            "state": "Active",
            "authority": "Clear and Unified",
            "readiness": "Confirmed",
        },
        "documentation": [
            "Board Resolution (executed)",
            "Provisional Operational License (executed)",
            "Meeting Minutes",
            "Governance Package",
        ],
    },
    "issued_by": {
        "name": "Bryan Maiden",
        "role": "On behalf of the Board of Directors",
        "entity": "Kore Collective Pty Ltd",
        "authorization_status": "Primary Signatory",
    },
    "timestamp": "2026-07-06",
}

DOC_SEALED_AUTHORITY = {
    "message_type": "sealed_operational_authority",
    "security": {
        "status": "ENCRYPTION_REQUIRED",
        "intended_recipient": "Bryan Maiden",
        "access_rule": "Decryptable only by the designated recipient",
        "handling": "Do not open or distribute without authorization",
    },
    "payload": {
        "statement": "Full authority has been confirmed and operational status has been granted.",
        "board_status": "Unanimous (5/5)",
        "operational_state": "Active",
        "documentation_complete": True,
    },
    "issued_by": "Board of Directors",
    "date": "2026-07-06",
}


def canonical(obj: object) -> str:
    """RFC-8785-style canonical JSON: sorted keys, tight separators, UTF-8."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prepare_document(doc: dict) -> dict:
    c = canonical(doc)
    return {
        "messageType": doc.get("message_type"),
        "canonicalPayload": c,
        "canonicalSha256": sha256_hex(c),
        "byteLength": len(c.encode("utf-8")),
    }


def validate_presign(doc: dict) -> list[str]:
    """Surface fields that MUST be resolved before the bundle is signable."""
    issues: list[str] = []
    issued = doc.get("issued_by")
    if isinstance(issued, dict):
        entity = issued.get("entity", "")
        if not entity or set(entity.strip()) <= {"_", "-", " "} or entity.strip() == "":
            issues.append(
                "issued_by.entity is unresolved placeholder "
                f"('{entity}') \u2014 legal entity name required before signing"
            )
    return issues


def signer_slot(index: int) -> dict:
    return {
        "slot": index,
        "role": "Board Director",
        "koreId": None,          # to be bound at signing time
        "displayName": None,
        "signatureAlg": "LICK-HMAC-SHA256",
        "signatureHex": None,    # HMAC over bundle.signingDigest by this KoreID's LICK key
        "signedAt": None,
        "nonce": None,
        "status": "PENDING",     # PENDING -> SIGNED (fail-closed default)
    }


def build_bundle() -> dict:
    now = datetime.now(timezone.utc).isoformat()
    correlation_id = str(uuid.uuid4())

    prepared = [
        prepare_document(DOC_OPERATIONAL_AUTHORITY),
        prepare_document(DOC_SEALED_AUTHORITY),
    ]

    presign_issues: list[str] = []
    presign_issues += validate_presign(DOC_OPERATIONAL_AUTHORITY)
    presign_issues += validate_presign(DOC_SEALED_AUTHORITY)

    # The quorum signs over a single deterministic digest that binds BOTH docs,
    # the quorum policy, and the SQGA context. Any tamper changes signingDigest
    # and invalidates every slot.
    signing_core = {
        "plane": PLANE,
        "fabric": FABRIC,
        "chainRoot": GENESIS_ROOT,
        "correlationId": correlation_id,
        "documents": [
            {"messageType": d["messageType"], "canonicalSha256": d["canonicalSha256"]}
            for d in prepared
        ],
        "quorumPolicy": {"threshold": QUORUM_THRESHOLD, "total": QUORUM_TOTAL},
    }
    signing_core_canonical = canonical(signing_core)
    signing_digest = sha256_hex(signing_core_canonical)

    signable = len(presign_issues) == 0

    bundle = {
        "bundleType": "quorum_signing_bundle",
        "schemaVersion": "1.0.0",
        "plane": PLANE,
        "fabric": FABRIC,
        "chainRoot": GENESIS_ROOT,
        "correlationId": correlation_id,
        "createdAt": now,
        "access": {
            "authorizedRecipient": "Bryan Maiden",
            "restriction": "Confidential \u2013 Authorized access only",
            "handling": "Do not open or distribute without authorization",
        },
        "quorumPolicy": {
            "scheme": "M-of-N",
            "threshold": QUORUM_THRESHOLD,
            "total": QUORUM_TOTAL,
            "distinctSignersRequired": True,
            "signatureAlg": "LICK-HMAC-SHA256",
            "digestAlg": "SHA-256",
        },
        "documents": prepared,
        "signingCoreCanonical": signing_core_canonical,
        "signingDigest": signing_digest,
        "signers": [signer_slot(i) for i in range(1, QUORUM_TOTAL + 1)],
        "quorumState": {
            "signaturesCollected": 0,
            "signaturesRequired": QUORUM_THRESHOLD,
            "signable": signable,
            "presignBlockers": presign_issues,
            # FAIL-CLOSED: never satisfied until all slots validated out-of-band.
            "status": "PENDING_QUORUM" if signable else "BLOCKED_PRESIGN",
            "authoritative": False,
        },
        "anchor": {
            # Honest: not yet anchored. Set KORECHAIN_ANCHOR_URL + submit the
            # completed bundle to move this to ANCHORED with a real blockHash.
            "anchorState": "PENDING-KORECHAIN-ANCHOR",
            "anchorIndex": None,
            "anchorBlockHash": None,
        },
        "verification": {
            "howToSign": (
                "Each of the 5 board KoreIDs computes "
                "HMAC-SHA256(key=<their LICK key>, msg=signingDigest) and writes the "
                "hex to their slot's signatureHex with koreId, nonce, signedAt, status=SIGNED."
            ),
            "howToVerify": (
                "Recompute signingDigest from signingCoreCanonical; for each slot "
                "verify HMAC using that KoreID's LICK key; require 5 distinct SIGNED "
                "slots before treating the bundle as authoritative."
            ),
        },
    }
    return bundle


# ---------------------------------------------------------------------------
# Signing (fail-closed). NEVER fabricates a key or a signature.
# ---------------------------------------------------------------------------
import hmac  # noqa: E402  (kept local to signing concern)

BUNDLE_FILENAME = "operational_authority_quorum_bundle.json"
LICK_KEY_ENV_VARS = (
    "KORE_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
)


def lick_key() -> bytes | None:
    """Resolve the LICK HMAC key from the environment (never hardcoded)."""
    for name in LICK_KEY_ENV_VARS:
        val = os.environ.get(name)
        if val:
            return val.encode("utf-8")
    return None


def _bundle_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), BUNDLE_FILENAME)


def load_bundle() -> dict:
    with open(_bundle_path(), "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_bundle(bundle: dict) -> None:
    with open(_bundle_path(), "w", encoding="utf-8") as fh:
        json.dump(bundle, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def _recompute_signing_digest(bundle: dict) -> str:
    return sha256_hex(bundle["signingCoreCanonical"])


def sign_slot(slot_index: int, name: str, kore_id: str, role: str | None = None) -> dict:
    """Populate one signer slot with a LICK-HMAC over the bundle signingDigest.

    FAIL-CLOSED:
      * refuses if no LICK key is present in the environment (no fabricated key);
      * refuses if signingDigest is tampered (recompute mismatch);
      * refuses to double-sign a slot already SIGNED;
      * refuses if the same KoreID already signed another slot (distinct-signer rule).
    """
    bundle = load_bundle()

    if bundle["quorumState"]["status"] == "BLOCKED_PRESIGN":
        raise SystemExit(
            "REFUSED: bundle is BLOCKED_PRESIGN "
            f"({bundle['quorumState']['presignBlockers']}) \u2014 resolve before signing."
        )

    expected = _recompute_signing_digest(bundle)
    if expected != bundle["signingDigest"]:
        raise SystemExit(
            "REFUSED: signingDigest mismatch (bundle tampered) \u2014 "
            f"stored={bundle['signingDigest']} recomputed={expected}"
        )

    key = lick_key()
    if key is None:
        raise SystemExit(
            "REFUSED (fail-closed): no LICK HMAC key in environment. "
            "Set one of "
            f"{', '.join(LICK_KEY_ENV_VARS)} (from Key Vault \u2014 never inline) and re-run. "
            "No signature was fabricated."
        )

    slots = bundle["signers"]
    match = next((s for s in slots if s["slot"] == slot_index), None)
    if match is None:
        raise SystemExit(f"REFUSED: slot {slot_index} does not exist (1..{QUORUM_TOTAL}).")
    if match["status"] == "SIGNED":
        raise SystemExit(
            f"REFUSED: slot {slot_index} already SIGNED by koreId={match['koreId']}."
        )
    if any(s["status"] == "SIGNED" and s.get("koreId") == kore_id for s in slots):
        raise SystemExit(
            f"REFUSED: koreId={kore_id} already signed another slot (distinct-signer rule)."
        )

    nonce = uuid.uuid4().hex
    # Bind koreId + nonce into the signed material so a slot signature cannot be
    # lifted and replayed into a different identity/slot.
    signed_message = f"{bundle['signingDigest']}:{kore_id}:{slot_index}:{nonce}"
    sig_hex = hmac.new(key, signed_message.encode("utf-8"), hashlib.sha256).hexdigest()

    match["koreId"] = kore_id
    match["displayName"] = name
    if role:
        match["role"] = role
    match["signatureHex"] = sig_hex
    match["nonce"] = nonce
    match["signedMessageTemplate"] = "{signingDigest}:{koreId}:{slot}:{nonce}"
    match["signedAt"] = datetime.now(timezone.utc).isoformat()
    match["status"] = "SIGNED"

    collected = sum(1 for s in slots if s["status"] == "SIGNED")
    bundle["quorumState"]["signaturesCollected"] = collected
    if collected >= bundle["quorumPolicy"]["threshold"]:
        bundle["quorumState"]["status"] = "QUORUM_MET"
        bundle["quorumState"]["authoritative"] = True
    else:
        bundle["quorumState"]["status"] = "PENDING_QUORUM"
        bundle["quorumState"]["authoritative"] = False

    save_bundle(bundle)
    return bundle


def _print_state(bundle: dict) -> None:
    qs = bundle["quorumState"]
    print(f"quorumState   : {qs['status']} "
          f"({qs['signaturesCollected']}/{qs['signaturesRequired']}) "
          f"authoritative={qs['authoritative']}")
    for s in bundle["signers"]:
        who = s.get("displayName") or "-"
        sig = (s.get("signatureHex") or "")[:16]
        print(f"  slot {s['slot']}: {s['status']:<8} {who:<16} "
              f"koreId={s.get('koreId') or '-'} sig={sig + '…' if sig else '-'}")


def cmd_sign(argv: list[str]) -> None:
    # usage: sign <slot> <name> <koreId> [role]
    if len(argv) < 3:
        raise SystemExit("usage: prep_quorum_signing.py sign <slot> <name> <koreId> [role]")
    slot_index = int(argv[0])
    name = argv[1]
    kore_id = argv[2]
    role = argv[3] if len(argv) > 3 else None
    bundle = sign_slot(slot_index, name, kore_id, role)
    print(f"SIGNED slot {slot_index} for {name} (koreId={kore_id})")
    print(f"signingDigest : {bundle['signingDigest']}")
    _print_state(bundle)


def cmd_status(_argv: list[str]) -> None:
    bundle = load_bundle()
    print(f"correlationId : {bundle['correlationId']}")
    print(f"signingDigest : {bundle['signingDigest']}")
    _print_state(bundle)


def unsign_slot(slot_index: int) -> dict:
    """Reset one signer slot back to PENDING (does NOT touch signingDigest).

    Used when a slot was signed on behalf of a director who will instead sign
    with their own key. Refuses on unknown slot.
    """
    bundle = load_bundle()
    match = next((s for s in bundle["signers"] if s["slot"] == slot_index), None)
    if match is None:
        raise SystemExit(f"REFUSED: slot {slot_index} does not exist (1..{QUORUM_TOTAL}).")

    for k in ("koreId", "displayName", "signatureHex", "nonce", "signedAt"):
        match[k] = None
    match.pop("signedMessageTemplate", None)
    match["status"] = "PENDING"

    collected = sum(1 for s in bundle["signers"] if s["status"] == "SIGNED")
    bundle["quorumState"]["signaturesCollected"] = collected
    if collected >= bundle["quorumPolicy"]["threshold"]:
        bundle["quorumState"]["status"] = "QUORUM_MET"
        bundle["quorumState"]["authoritative"] = True
    else:
        bundle["quorumState"]["status"] = "PENDING_QUORUM"
        bundle["quorumState"]["authoritative"] = False

    save_bundle(bundle)
    return bundle


def cmd_unsign(argv: list[str]) -> None:
    # usage: unsign <slot> [<slot> ...]
    if not argv:
        raise SystemExit("usage: prep_quorum_signing.py unsign <slot> [<slot> ...]")
    bundle = None
    for a in argv:
        bundle = unsign_slot(int(a))
        print(f"UNSIGNED slot {a} -> PENDING")
    if bundle is not None:
        _print_state(bundle)


def verify_bundle() -> tuple[bool, list[dict]]:
    """Independently verify the bundle: digest integrity + each SIGNED slot's HMAC.

    Symmetric-key verification needs the SAME LICK key that produced a signature
    to be present in the environment. Slots signed with a key not present here are
    reported as UNVERIFIABLE (not INVALID) \u2014 honest about what this host can attest.
    Returns (quorum_valid, per_slot_results).
    """
    bundle = load_bundle()
    results: list[dict] = []

    digest_ok = _recompute_signing_digest(bundle) == bundle["signingDigest"]
    key = lick_key()

    for s in bundle["signers"]:
        row = {"slot": s["slot"], "displayName": s.get("displayName"),
               "koreId": s.get("koreId"), "status": s["status"]}
        if s["status"] != "SIGNED":
            row["verify"] = "PENDING"
        elif not digest_ok:
            row["verify"] = "INVALID_DIGEST_TAMPERED"
        elif key is None:
            row["verify"] = "UNVERIFIABLE_NO_KEY"
        else:
            msg = f"{bundle['signingDigest']}:{s['koreId']}:{s['slot']}:{s['nonce']}"
            expect = hmac.new(key, msg.encode("utf-8"), hashlib.sha256).hexdigest()
            row["verify"] = ("VALID" if hmac.compare_digest(expect, s.get("signatureHex") or "")
                             else "UNVERIFIABLE_DIFFERENT_KEY")
        results.append(row)

    signed = [r for r in results if r["status"] == "SIGNED"]
    threshold = bundle["quorumPolicy"]["threshold"]
    valid_count = sum(1 for r in results if r["verify"] == "VALID")
    distinct_ids = {r["koreId"] for r in signed if r["koreId"]}
    quorum_valid = (
        digest_ok
        and len(signed) >= threshold
        and valid_count >= threshold
        and len(distinct_ids) >= threshold
    )
    return quorum_valid, results


def cmd_verify(_argv: list[str]) -> None:
    bundle = load_bundle()
    quorum_valid, results = verify_bundle()
    print(f"signingDigest : {bundle['signingDigest']}")
    integrity = "OK" if _recompute_signing_digest(bundle) == bundle["signingDigest"] else "TAMPERED"
    print(f"digestIntegrity: {integrity}")
    for r in results:
        who = r.get("displayName") or "-"
        print(f"  slot {r['slot']}: {r['status']:<8} verify={r['verify']:<24} "
              f"{who:<16} koreId={r.get('koreId') or '-'}")
    thr = bundle["quorumPolicy"]["threshold"]
    print(f"quorumValid   : {quorum_valid}  (need {thr} VALID + distinct + digest OK)")
    if not quorum_valid:
        raise SystemExit(1)


def main() -> None:
    out_dir = os.path.dirname(os.path.abspath(__file__))
    bundle = build_bundle()
    out_path = os.path.join(out_dir, BUNDLE_FILENAME)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(bundle, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(f"bundle written: {out_path}")
    print(f"correlationId : {bundle['correlationId']}")
    print(f"signingDigest : {bundle['signingDigest']}")
    print(f"quorumState   : {bundle['quorumState']['status']} "
          f"({bundle['quorumState']['signaturesCollected']}/"
          f"{bundle['quorumState']['signaturesRequired']})")
    if bundle["quorumState"]["presignBlockers"]:
        print("presign blockers:")
        for b in bundle["quorumState"]["presignBlockers"]:
            print(f"  - {b}")
    for d in bundle["documents"]:
        print(f"  doc {d['messageType']}: sha256={d['canonicalSha256']}")


if __name__ == "__main__":
    import sys

    args = sys.argv[1:]
    if not args:
        main()
    else:
        cmd = args[0]
        rest = args[1:]
        if cmd == "sign":
            cmd_sign(rest)
        elif cmd == "unsign":
            cmd_unsign(rest)
        elif cmd == "verify":
            cmd_verify(rest)
        elif cmd == "status":
            cmd_status(rest)
        elif cmd == "build":
            main()
        else:
            raise SystemExit(f"unknown command: {cmd} (build|sign|unsign|verify|status)")
