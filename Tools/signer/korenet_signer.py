"""KoreNet Sovereign Signer - standalone CLI (compiled to korenet-signer.exe).

For signers who do NOT have Python or the Azure CLI. Run from a normal command
prompt. Three commands:

  keygen   Generate your own Ed25519 keypair locally (offline). Writes a private
           key file and prints your PUBLIC key to send to the quorum administrator.

  sign     Sign the quorum request. Key source is either:
             --vault <name>     pull your private key from Azure Key Vault
                                (opens a browser / device-code sign-in), or
             --keyfile <path>   use a local private key file (offline).
           Writes a detached signature file <signer>.sig.json to return to the admin.

  verify   Verify the signatures already in a quorum request file (offline).

Security:
  - Your Ed25519 PRIVATE key stays in memory (and, for --keyfile, on your own disk).
    It is never printed, never embedded in the signature, never transmitted except
    the one-way fetch from your own Key Vault secret.
  - The signature is produced over the canonical JSON of the request's
    canonicalPayloadFields, identical to the server-side verifier.

Examples:
  korenet-signer.exe sign  --signer guy --request QUORUM_REQUEST.json --vault koreconfigsa
  korenet-signer.exe sign  --signer guy --request QUORUM_REQUEST.json --keyfile guy.key
  korenet-signer.exe keygen --signer guy --out guy.key
  korenet-signer.exe verify --request QUORUM_REQUEST.json
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

KV_SECRET_PREFIX = "sovereign-signing-key-"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_request(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _canonical_message(req: dict) -> bytes:
    fields = req.get("canonicalPayloadFields", [])
    payload = {k: req.get(k) for k in fields}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _published_pubkey(req: dict, signer: str):
    for s in req.get("authorizedSigners", []):
        if s.get("signerId") == signer:
            return s.get("publicKey")
    return None


def _fetch_key_from_vault(vault: str, signer: str) -> str:
    # Lazy import so the offline (--keyfile) path needs no Azure libraries at runtime.
    from azure.identity import DefaultAzureCredential, DeviceCodeCredential
    from azure.keyvault.secrets import SecretClient

    url = f"https://{vault}.vault.azure.net"
    try:
        cred = DefaultAzureCredential(exclude_interactive_browser_credential=False)
        client = SecretClient(vault_url=url, credential=cred)
        return client.get_secret(f"{KV_SECRET_PREFIX}{signer}").value
    except Exception:
        # Fall back to explicit device-code sign-in (works on any machine + browser).
        cred = DeviceCodeCredential()
        client = SecretClient(vault_url=url, credential=cred)
        return client.get_secret(f"{KV_SECRET_PREFIX}{signer}").value


def cmd_keygen(args: argparse.Namespace) -> int:
    priv = Ed25519PrivateKey.generate()
    seed_b64 = base64.b64encode(priv.private_bytes_raw()).decode("ascii")
    pub_b64 = base64.b64encode(priv.public_key().public_bytes_raw()).decode("ascii")

    out = args.out or f"{args.signer}.key"
    with open(out, "w", encoding="utf-8") as f:
        f.write(seed_b64)
    print(f"Private key written to: {out}  (KEEP SECRET - do not share or email it)")
    print(f"Your public key (send THIS to the quorum administrator):")
    print(f"  signerId : {args.signer}")
    print(f"  publicKey: {pub_b64}")
    return 0


def _load_private_seed(args: argparse.Namespace) -> str | None:
    if args.keyfile:
        try:
            with open(args.keyfile, "r", encoding="utf-8") as f:
                return f.read().strip()
        except OSError as exc:
            print(f"ERROR: cannot read keyfile '{args.keyfile}': {exc}", file=sys.stderr)
            return None
    if args.vault:
        print(f"Signing in to Azure to fetch your key from vault '{args.vault}' ...")
        try:
            return _fetch_key_from_vault(args.vault, args.signer).strip()
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: could not fetch key from Key Vault: {exc}", file=sys.stderr)
            return None
    print("ERROR: provide --vault <name> or --keyfile <path>.", file=sys.stderr)
    return None


def cmd_sign(args: argparse.Namespace) -> int:
    req = _load_request(args.request)
    signer = args.signer.strip().lower()

    authorized = [s.get("signerId") for s in req.get("authorizedSigners", [])]
    if signer not in authorized:
        print(f"ERROR: '{signer}' is not an authorized signer. Authorized: {authorized}", file=sys.stderr)
        return 2

    seed_b64 = _load_private_seed(args)
    if not seed_b64:
        return 2

    try:
        priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(seed_b64))
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: invalid Ed25519 private key: {exc}", file=sys.stderr)
        return 2

    derived_pub = base64.b64encode(priv.public_key().public_bytes_raw()).decode("ascii")
    published = _published_pubkey(req, signer)
    if published and published != derived_pub:
        print("ERROR: your private key does not match the public key published for you "
              "in the request. (Has your key been rotated?)", file=sys.stderr)
        return 2

    signature_b64 = base64.b64encode(priv.sign(_canonical_message(req))).decode("ascii")
    del priv, seed_b64

    entry = {"signerId": signer, "signatureB64": signature_b64, "signedUtc": _utc()}
    out = args.out or f"{signer}.sig.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(entry, f, indent=2)
        f.write("\n")

    print("Signed successfully.")
    print(f"  signer       : {signer}")
    print(f"  publicKey    : {derived_pub}")
    print(f"  signature    : {signature_b64}")
    print(f"  detached file: {out}")
    print("Return the detached file to the quorum administrator (it contains NO private key).")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    req = _load_request(args.request)
    message = _canonical_message(req)
    quorum_size = int(req.get("quorumPolicy", {}).get("quorumSize", 3))
    pubkeys = {s.get("signerId"): s.get("publicKey") for s in req.get("authorizedSigners", [])}

    valid = []
    for sig in req.get("signatures", []):
        signer = str(sig.get("signerId", "")).strip()
        sig_b64 = str(sig.get("signatureB64", "")).strip()
        pub_b64 = pubkeys.get(signer)
        if not signer or not sig_b64 or not pub_b64:
            continue
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(pub_b64)).verify(
                base64.b64decode(sig_b64), message
            )
            valid.append(signer)
        except (InvalidSignature, ValueError, Exception):  # noqa: BLE001
            continue

    valid = sorted(set(valid))
    ok = len(valid) >= quorum_size
    print(f"verified signers : {valid} ({len(valid)}/{quorum_size})")
    print(f"quorum reached   : {ok}")
    return 0 if ok else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="korenet-signer", description="KoreNet Sovereign Signer")
    sub = parser.add_subparsers(dest="command", required=True)

    p_keygen = sub.add_parser("keygen", help="Generate your own Ed25519 keypair (offline)")
    p_keygen.add_argument("--signer", required=True, help="Your signer id")
    p_keygen.add_argument("--out", help="Private key output file (default <signer>.key)")
    p_keygen.set_defaults(func=cmd_keygen)

    p_sign = sub.add_parser("sign", help="Sign the quorum request")
    p_sign.add_argument("--signer", required=True, help="Your signer id")
    p_sign.add_argument("--request", required=True, help="Path to the quorum request JSON")
    p_sign.add_argument("--vault", help="Azure Key Vault name to fetch your key from")
    p_sign.add_argument("--keyfile", help="Local private key file (offline mode)")
    p_sign.add_argument("--out", help="Detached signature output file (default <signer>.sig.json)")
    p_sign.set_defaults(func=cmd_sign)

    p_verify = sub.add_parser("verify", help="Verify signatures in a request (offline)")
    p_verify.add_argument("--request", required=True, help="Path to the quorum request JSON")
    p_verify.set_defaults(func=cmd_verify)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
