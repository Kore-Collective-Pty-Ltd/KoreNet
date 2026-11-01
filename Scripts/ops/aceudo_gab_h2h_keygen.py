#!/usr/bin/env python3
"""Generate the KoreNet sender signing key for ACEUDO / Global Africa Bank H2H.

GAB onboarding needs the sender's signing PUBLIC key and key ID; the private
key never leaves KoreNet. This writes:

- ``<out>/gab-h2h-signing-public.pem``  - send to GAB
- ``<out>/gab-h2h-onboarding.json``     - key ID, algorithm, fingerprint, JWK
- the private key, either into Azure Key Vault (``--key-vault``) or into
  ``<out>/gab-h2h-signing-private.pem`` with mode 0600.

Key Vault secret names are the client's env var names with ``-`` for ``_``.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from korenet_infrastructure.banking_rails.aceudo_gab_h2h import (  # noqa: E402
    GAB_H2H_HOST,
    GAB_INSTITUTION,
    SIGNATURE_ALG,
    derive_key_id,
)

VAULT_ENTRY_SIGNER_PEM = "ACEUDO_GAB_H2H_SIGNING_KEY_PEM".replace("_", "-")
VAULT_ENTRY_SIGNER_ID = "ACEUDO_GAB_H2H_KEY_ID".replace("_", "-")


def _kv_set(vault: str, name: str, file_path: str) -> None:
    subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "set",
            "--vault-name",
            vault,
            "--name",
            name,
            "--file",
            file_path,
            "--output",
            "none",
        ],
        check=True,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, help="output directory")
    parser.add_argument("--key-id-prefix", default="korenet-gab")
    parser.add_argument("--key-vault", help="store the private key in this Key Vault")
    args = parser.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    key_id = derive_key_id(public_key, args.key_id_prefix)
    raw_public = public_key.public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    public_pem = public_key.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )

    (out / "gab-h2h-signing-public.pem").write_bytes(public_pem)
    onboarding = {
        "institution": GAB_INSTITUTION,
        "endpoint": f"https://{GAB_H2H_HOST}",
        "keyId": key_id,
        "algorithm": SIGNATURE_ALG,
        "signatureProfile": "RFC 9421 HTTP Message Signatures, RFC 9530 Content-Digest sha-256",
        "publicKeySha256": hashlib.sha256(raw_public).hexdigest(),
        "publicKeyJwk": {
            "kty": "OKP",
            "crv": "Ed25519",
            "kid": key_id,
            "x": base64.urlsafe_b64encode(raw_public).rstrip(b"=").decode(),
        },
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    (out / "gab-h2h-onboarding.json").write_text(
        json.dumps(onboarding, indent=2) + "\n"
    )

    if args.key_vault:
        with tempfile.TemporaryDirectory() as tmp:
            key_file = Path(tmp) / "k.pem"
            id_file = Path(tmp) / "id.txt"
            fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(private_pem)
            id_file.write_text(key_id)
            _kv_set(args.key_vault, VAULT_ENTRY_SIGNER_PEM, str(key_file))
            _kv_set(args.key_vault, VAULT_ENTRY_SIGNER_ID, str(id_file))
        location = f"Key Vault {args.key_vault}/{VAULT_ENTRY_SIGNER_PEM}"
    else:
        key_path = out / "gab-h2h-signing-private.pem"
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(private_pem)
        location = f"{key_path} (mode 0600; move into Key Vault, then delete)"

    print(
        json.dumps(
            {
                "keyId": key_id,
                "privateKey": location,
                "publicKey": str(out / "gab-h2h-signing-public.pem"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
