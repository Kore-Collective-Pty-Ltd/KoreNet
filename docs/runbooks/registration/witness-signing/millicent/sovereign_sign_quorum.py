"""Sovereign quorum registration + signing CLI for gated runbooks.

Operates on a QUORUM_REQUEST_*.json authority record. Defaults to the
RB-MASTER-SOVEREIGN-ARMED-V1 registration; target any other runbook's record with
--request (e.g. an infrastructure-rollout runbook).

Commands:
  register  Register a named signer (and optionally provision their Key Vault key).
  sign      Sign your slot using your sovereign key.
  revoke    Remove a registered signer.
  status    Show quorum status.

Security model:
  - Each signer signs with THEIR OWN key, sourced from Key Vault.
  - The signing key is read from env SOVEREIGN_SIGNING_KEY, or fetched from Key
    Vault with --vault. It is NEVER printed, logged, committed, or sent to the agent.
  - `authorizedSigners` is part of the signed canonical payload. Registering or
    revoking a signer changes that payload, so ALL existing signatures are
    invalidated and must be re-collected. This is enforced, not optional.
  - The executing agent cannot sign (agentMayNotSign) and holds no keys.

Examples:
  python Scripts/sovereign_sign_quorum.py register --signer alice --provision-key --vault koreconfigsa
  python Scripts/sovereign_sign_quorum.py register --signer alice
  python Scripts/sovereign_sign_quorum.py sign --signer alice --vault koreconfigsa
  python Scripts/sovereign_sign_quorum.py sign --signer alice   # key already in env
  python Scripts/sovereign_sign_quorum.py status \\
    --request docs/runbooks/registration/QUORUM_REQUEST_RB-PLATFORM-ROLLOUT-001.json
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

REQUEST_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "docs",
    "runbooks",
    "registration",
    "QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json",
)  # default; override at runtime with --request <path>
KEY_ENV = "SOVEREIGN_SIGNING_KEY"
SIGNER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load() -> Dict[str, Any]:
    with open(REQUEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(doc: Dict[str, Any]) -> None:
    with open(REQUEST_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, sort_keys=False)
        f.write("\n")


def _canonical_message(doc: Dict[str, Any]) -> bytes:
    fields = doc.get("canonicalPayloadFields", [])
    payload = {k: doc.get(k) for k in fields}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _authorized_ids(doc: Dict[str, Any]) -> List[str]:
    return [s.get("signerId") for s in doc.get("authorizedSigners", [])]


def _refresh_state(doc: Dict[str, Any]) -> None:
    distinct = sorted({s.get("signerId") for s in doc.get("signatures", [])})
    required = int(doc.get("quorumPolicy", {}).get("quorumSize", 3))
    obtained = len(distinct) >= required
    doc["currentState"] = {
        "signaturesPresent": len(distinct),
        "signaturesRequired": required,
        "quorumObtained": obtained,
    }
    if obtained:
        doc["status"] = "QUORUM_REACHED"
    elif doc.get("signatures"):
        doc["status"] = "PARTIALLY_SIGNED"
    else:
        doc["status"] = "OPEN_UNSIGNED"


def _kv_secret_name(signer: str) -> str:
    return f"sovereign-signing-key-{signer}"


def _az(args: List[str]) -> subprocess.CompletedProcess:
    az = "az.cmd" if os.name == "nt" else "az"
    return subprocess.run([az, *args], capture_output=True, text=True)


def _provision_kv_key(signer: str, vault: str) -> int:
    # Generate an Ed25519 keypair. The PRIVATE seed (32 bytes, base64) is stored
    # in the signer's Key Vault secret, written via a temp file so it never
    # appears in the process argument list. The PUBLIC key (32 bytes, base64) is
    # published into the quorum request so the verifier needs no private material.
    priv = Ed25519PrivateKey.generate()
    seed_b64 = base64.b64encode(priv.private_bytes_raw()).decode("ascii")
    pub_b64 = base64.b64encode(priv.public_key().public_bytes_raw()).decode("ascii")

    fd, path = tempfile.mkstemp(prefix="sk_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(seed_b64)
        proc = _az(
            [
                "keyvault",
                "secret",
                "set",
                "--vault-name",
                vault,
                "--name",
                _kv_secret_name(signer),
                "--file",
                path,
                "--output",
                "none",
            ]
        )
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    del seed_b64

    if proc.returncode != 0:
        print(
            f"ERROR provisioning KV key for '{signer}': {proc.stderr.strip()}",
            file=sys.stderr,
        )
        return proc.returncode

    # Publish the public key into the signer's authorizedSigners entry. Because
    # authorizedSigners is part of the signed canonical payload, changing a
    # public key invalidates existing signatures.
    doc = _load()
    changed = False
    for s in doc.get("authorizedSigners", []):
        if s.get("signerId") == signer:
            if s.get("publicKey") != pub_b64:
                s["publicKey"] = pub_b64
                changed = True
            break
    if changed and doc.get("signatures"):
        doc["signatures"] = []
        print(
            "WARNING: public key changed -> invalidated prior signature(s). All signers must re-sign."
        )
    doc["registeredUpdatedUtc"] = _utc()
    _refresh_state(doc)
    _save(doc)

    print(
        f"Provisioned Ed25519 keypair: private in Key Vault secret '{_kv_secret_name(signer)}', "
        f"public key published for '{signer}'."
    )
    return 0


def _get_signing_key(signer: str, vault: Optional[str]) -> Optional[str]:
    key = os.environ.get(KEY_ENV, "").strip()
    if key:
        return key
    if not vault:
        return None
    proc = _az(
        [
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            vault,
            "--name",
            _kv_secret_name(signer),
            "--query",
            "value",
            "--output",
            "tsv",
        ]
    )
    if proc.returncode != 0:
        print(
            f"ERROR fetching KV key for '{signer}': {proc.stderr.strip()}",
            file=sys.stderr,
        )
        return None
    return proc.stdout.strip()


def cmd_register(args: argparse.Namespace) -> int:
    signer = args.signer.strip().lower()
    if not SIGNER_ID_RE.match(signer):
        print(
            "ERROR: signer id must be 2-63 chars, lowercase alphanumeric or hyphen.",
            file=sys.stderr,
        )
        return 2

    doc = _load()
    if doc.get("quorumPolicy", {}).get("agentMayNotSign") and signer == "agent":
        print("ERROR: 'agent' may not be a signer.", file=sys.stderr)
        return 2

    if signer in _authorized_ids(doc):
        print(f"Signer '{signer}' is already registered.")
    else:
        doc.setdefault("authorizedSigners", []).append(
            {"signerId": signer, "role": args.role}
        )
        invalidated = len(doc.get("signatures", []))
        if invalidated:
            doc["signatures"] = []
            print(
                f"WARNING: signer set changed -> invalidated {invalidated} prior signature(s). "
                "All signers must re-sign."
            )
        doc["registeredUpdatedUtc"] = _utc()
        _refresh_state(doc)
        _save(doc)
        print(f"Registered signer '{signer}' (role={args.role}).")

    if args.provision_key:
        if not args.vault:
            print(
                "ERROR: --provision-key requires --vault <keyvault-name>.",
                file=sys.stderr,
            )
            return 2
        rc = _provision_kv_key(signer, args.vault)
        if rc != 0:
            return rc

    doc = _load()
    required = int(doc.get("quorumPolicy", {}).get("quorumSize", 3))
    print(f"Authorized signers: {_authorized_ids(doc)} (quorumSize={required})")
    return 0


def cmd_revoke(args: argparse.Namespace) -> int:
    signer = args.signer.strip().lower()
    doc = _load()
    if signer not in _authorized_ids(doc):
        print(f"Signer '{signer}' is not registered.")
        return 0
    doc["authorizedSigners"] = [
        s for s in doc.get("authorizedSigners", []) if s.get("signerId") != signer
    ]
    invalidated = len(doc.get("signatures", []))
    doc["signatures"] = []
    doc["registeredUpdatedUtc"] = _utc()
    _refresh_state(doc)
    _save(doc)
    print(
        f"Revoked signer '{signer}'. Invalidated {invalidated} signature(s); remaining signers must re-sign."
    )
    print(f"Authorized signers: {_authorized_ids(doc)}")
    return 0


def cmd_sign(args: argparse.Namespace) -> int:
    signer = args.signer.strip().lower()
    doc = _load()
    if signer not in _authorized_ids(doc):
        print(
            f"ERROR: '{signer}' is not a registered signer. Run 'register' first. "
            f"Authorized: {_authorized_ids(doc)}",
            file=sys.stderr,
        )
        return 2

    key_b64 = _get_signing_key(signer, args.vault)
    if not key_b64:
        print(
            f"ERROR: no signing key. Set {KEY_ENV} or pass --vault <keyvault-name>.",
            file=sys.stderr,
        )
        return 2

    pub_published = next(
        (
            s.get("publicKey")
            for s in doc.get("authorizedSigners", [])
            if s.get("signerId") == signer
        ),
        None,
    )
    if not pub_published:
        print(
            f"ERROR: '{signer}' has no published public key. Run register --provision-key first.",
            file=sys.stderr,
        )
        return 2

    try:
        priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(key_b64))
    except (ValueError, Exception) as exc:  # noqa: BLE001
        print(
            f"ERROR: invalid Ed25519 private key for '{signer}': {exc}", file=sys.stderr
        )
        return 2

    # Sanity-check the private key matches the published public key.
    derived_pub = base64.b64encode(priv.public_key().public_bytes_raw()).decode("ascii")
    if derived_pub != pub_published:
        print(
            f"ERROR: private key for '{signer}' does not match published public key.",
            file=sys.stderr,
        )
        return 2

    signature_b64 = base64.b64encode(priv.sign(_canonical_message(doc))).decode("ascii")
    del priv, key_b64

    sigs = [s for s in doc.get("signatures", []) if s.get("signerId") != signer]
    sigs.append(
        {"signerId": signer, "signatureB64": signature_b64, "signedUtc": _utc()}
    )
    doc["signatures"] = sigs
    _refresh_state(doc)
    _save(doc)

    distinct = sorted({s["signerId"] for s in sigs})
    required = int(doc.get("quorumPolicy", {}).get("quorumSize", 3))
    print(f"Signed as '{signer}'. Signatures: {len(distinct)}/{required}.")
    if doc["currentState"]["quorumObtained"]:
        print(
            "QUORUM REACHED. (Armed gate still requires PNR Armed + kill-switch clear + confirmation phrase.)"
        )
    else:
        print(
            f"Still required from: {[s for s in _authorized_ids(doc) if s not in distinct]}"
        )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    doc = _load()
    distinct = sorted({s.get("signerId") for s in doc.get("signatures", [])})
    required = int(doc.get("quorumPolicy", {}).get("quorumSize", 3))
    print(f"requestId : {doc.get('requestId')}")
    print(f"runbookId : {doc.get('runbookId')}")
    print(f"status    : {doc.get('status')}")
    print(f"signers   : {_authorized_ids(doc)}")
    print(f"signed    : {distinct} ({len(distinct)}/{required})")
    print(f"pending   : {[s for s in _authorized_ids(doc) if s not in distinct]}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sovereign quorum registration + signing CLI"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def _add_request(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--request",
            help="Path to the QUORUM_REQUEST_*.json to operate on "
            "(default: the master runbook registration).",
        )

    p_reg = sub.add_parser("register", help="Register a named signer")
    p_reg.add_argument(
        "--signer", required=True, help="Signer id (lowercase alphanumeric/hyphen)"
    )
    p_reg.add_argument("--role", default="sovereign-signer", help="Signer role label")
    p_reg.add_argument(
        "--provision-key",
        action="store_true",
        help="Generate + store the signer's KV key",
    )
    p_reg.add_argument("--vault", help="Key Vault name (required with --provision-key)")
    _add_request(p_reg)
    p_reg.set_defaults(func=cmd_register)

    p_rev = sub.add_parser("revoke", help="Revoke a registered signer")
    p_rev.add_argument("--signer", required=True)
    _add_request(p_rev)
    p_rev.set_defaults(func=cmd_revoke)

    p_sign = sub.add_parser("sign", help="Sign your slot")
    p_sign.add_argument("--signer", required=True)
    p_sign.add_argument(
        "--vault", help="Key Vault to fetch the signing key from (if not in env)"
    )
    _add_request(p_sign)
    p_sign.set_defaults(func=cmd_sign)

    p_status = sub.add_parser("status", help="Show quorum status")
    _add_request(p_status)
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()

    # Optionally target a different quorum request file (e.g. an infrastructure-rollout
    # runbook's authority record). Defaults to the master runbook registration.
    request = getattr(args, "request", None)
    if request:
        global REQUEST_PATH
        REQUEST_PATH = os.path.abspath(request)
        if not os.path.isfile(REQUEST_PATH):
            print(f"ERROR: request file not found: {REQUEST_PATH}", file=sys.stderr)
            return 2

    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
