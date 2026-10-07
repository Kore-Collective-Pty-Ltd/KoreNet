"""Dedicated per-signer co-signature entry points.

Each co-signatory gets a dedicated console exe (korenet-cosign-zaheer,
korenet-cosign-bryan, korenet-cosign-guy) bound to their entry in
config/blockchain/genesis-signers.v1.json. The key name resolves from the
registry; the M365 identity is always captured fresh per signing act.

Env overrides: KORENET_SIGNERS_FILE (registry path), plus the env vars
documented in auth.py and envelope.py.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .auth import authenticate
from .envelope import fail, sign_payload

REGISTRY_DEFAULT = Path(__file__).resolve().parents[3] / "config" / "blockchain" / "genesis-signers.v1.json"


def _registry() -> dict:
    path = Path(os.environ.get("KORENET_SIGNERS_FILE", str(REGISTRY_DEFAULT)))
    if not path.is_file():
        fail(f"signer registry not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _key_for(name_fragment: str, payload: dict | None = None) -> str:
    # Ceremony payloads declare the exact key each authority must use in
    # ceremonySeal.requiredSignatories (vault/key format). That declaration
    # wins over the clique registry, which holds the genesis chain keys.
    if payload:
        signatories = (payload.get("ceremonySeal") or {}).get("requiredSignatories", [])
        frag = name_fragment.lower()
        matches = [
            s for s in signatories
            if (s.get("name") or "").strip().lower() == frag
            or (s.get("authorityId") or "").strip().lower() == frag
        ] or [
            s for s in signatories
            if frag in (s.get("name") or "").lower()
            or frag in (s.get("authorityId") or "").lower()
        ]
        if len(matches) == 1:
            ref = (matches[0].get("keyVaultKeyRef") or "").strip()
            key = ref.rsplit("/", 1)[-1]  # 'vault/key' -> 'key'
            if key:
                return key
            fail(f"signer '{name_fragment}' has an empty keyVaultKeyRef in the payload")
    reg = _registry()
    candidates = [
        s for s in reg.get("cliqueSigners", [])
        if name_fragment.lower() in s.get("name", "").lower()
    ]
    if len(candidates) != 1:
        fail(f"signer '{name_fragment}' resolves to {len(candidates)} registry entries")
    key = candidates[0].get("keyVaultKeyRef", "")
    if not key or key.startswith("PENDING"):
        fail(f"signer '{name_fragment}' has no Key Vault key ref yet ({key})")
    return key


def cosign_as(signer: str) -> None:
    payload_arg = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
    if not payload_arg:
        fail("usage: korenet-cosign-<name> <awaiting-signature.json> [evidence-dir]")
    payload_path = Path(payload_arg)
    if not payload_path.is_file():
        fail(f"payload not found: {payload_path}")
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    if payload.get("status") != "AWAITING_SIGNATURE":
        fail(f"payload status is {payload.get('status')!r}, expected AWAITING_SIGNATURE")

    evidence_dir = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else Path("deployments/sovereign_evidence")
    identity = authenticate()
    envelope = sign_payload(payload, identity, _key_for(signer, payload))
    evidence_dir.mkdir(parents=True, exist_ok=True)
    out = evidence_dir / f"signature-{signer}-{envelope['payloadSha256'][:16]}.json"
    out.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    print(json.dumps({"status": "SIGNED", "signer": signer, "envelopeFile": str(out), "payloadSha256": envelope["payloadSha256"], "signedBy": identity["upn"]}))


def cosign_zaheer() -> None:
    cosign_as("Zaheer")


def cosign_bryan() -> None:
    cosign_as("Bryan Maiden")


def cosign_guy() -> None:
    cosign_as("Guy")
