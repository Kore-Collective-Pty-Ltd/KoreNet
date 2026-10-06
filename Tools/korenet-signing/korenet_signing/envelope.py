"""Identity-bound signature envelopes for KoreNet ceremonies.

Every signature embeds: payload sha256, M365 UPN, Entra object id, UTC
timestamp, Key Vault key reference and the raw KV signature. The payload
itself is never held by this tool beyond hashing - signing happens inside
Key Vault on a non-exportable key.

Required env:
    KORENET_KEY_VAULT_URL   - e.g. https://<vault>.vault.azure.net
    (key name supplied per-signer via config or --key-name)
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def canonical_sha256(payload: dict) -> str:
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def sign_payload(payload: dict, identity: dict, key_name: str, algorithm: str = "auto") -> dict:
    """Sign payload with a Key Vault key; returns a sealed envelope dict.

    algorithm="auto" (default) resolves the signature algorithm from the
    key's actual type in the vault — EC/EC-HSM -> ES256, RSA/RSA-HSM -> RS256.
    Explicit "RS256"/"ES256" still honoured but must match the key type or
    the vault rejects the call.
    """
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.keys.crypto import CryptographyClient, EncryptionAlgorithm, SignatureAlgorithm

    vault_url = os.environ.get("KORENET_KEY_VAULT_URL", "").strip()
    if not vault_url:
        fail("KORENET_KEY_VAULT_URL is not configured")

    digest_hex = canonical_sha256(payload)
    credential = DefaultAzureCredential()
    client = CryptographyClient(f"{vault_url}/keys/{key_name}", credential)

    if algorithm == "auto":
        from azure.keyvault.keys import KeyClient

        jwk = KeyClient(vault_url, credential).get_key(key_name).key
        kty = str(jwk.kty).upper()
        crv = str(getattr(jwk, "crv", "") or "").upper()
        if kty.startswith("EC"):
            algorithm = "ES256K" if "SECP256K1" in crv else "ES256"
        elif kty.startswith("RSA"):
            algorithm = "RS256"
        else:
            fail(f"unsupported key type for signing: {kty}")
    if algorithm not in ("RS256", "ES256", "ES256K"):
        fail("algorithm must be RS256, ES256 or ES256K")

    sig_alg = {
        "RS256": SignatureAlgorithm.rs256,
        "ES256": SignatureAlgorithm.es256,
        "ES256K": SignatureAlgorithm.es256_k,
    }[algorithm]
    result = client.sign(sig_alg, bytes.fromhex(digest_hex))

    return {
        "envelopeVersion": "1.0.0",
        "payloadSha256": digest_hex,
        "signer": {
            "m365Upn": identity["upn"],
            "entraOid": identity.get("oid", ""),
        },
        "keyVault": {
            "vaultUrl": vault_url,
            "keyName": key_name,
            "algorithm": algorithm,
        },
        "signature": result.signature.hex(),
        "signedAt": datetime.now(timezone.utc).isoformat(),
    }
