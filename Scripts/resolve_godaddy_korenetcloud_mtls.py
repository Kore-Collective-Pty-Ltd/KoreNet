#!/usr/bin/env python3
"""Resolve GoDaddy *.korenet.cloud client/server mTLS material (korenetcloud).

Priority:
  1. infra/agent-identity/mtls-cache/godaddy-korenetcloud.{pem,key}
  2. repo-root complete_chain.crt + key from koreconfigsa KV secret
  3. Azure Key Vault koreconfigsa / korenetcloud2a355947-4abf-421a-88e0-80df83a72a94

Usage:
  python Scripts/resolve_godaddy_korenetcloud_mtls.py --print-paths
  python Scripts/resolve_godaddy_korenetcloud_mtls.py --refresh
"""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    pkcs12,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "infra" / "agent-identity" / "mtls-cache"
CERT_PATH = CACHE_DIR / "godaddy-korenetcloud.pem"
KEY_PATH = CACHE_DIR / "godaddy-korenetcloud.key"
CHAIN_PATH = REPO_ROOT / "complete_chain.crt"
KV_VAULT = "koreconfigsa"
KV_SECRET = "korenetcloud2a355947-4abf-421a-88e0-80df83a72a94"
INTERMEDIATE_PATH = REPO_ROOT / "godaddy_intermediate.crt"
FULLCHAIN_VERIFY_PATH = CACHE_DIR / "godaddy-korenetcloud-fullchain.pem"
KORENET_SERVER_CA = (
    REPO_ROOT / "welcome-packs" / "vector-zulu" / "certificates" / "korenet-cloud-server-ca.pem"
)


def _write_pair(cert_pem: bytes, key_pem: bytes) -> tuple[Path, Path]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CERT_PATH.write_bytes(cert_pem if cert_pem.endswith(b"\n") else cert_pem + b"\n")
    KEY_PATH.write_bytes(key_pem if key_pem.endswith(b"\n") else key_pem + b"\n")
    return CERT_PATH, KEY_PATH


def _from_kv() -> tuple[Path, Path] | None:
    tmp = CACHE_DIR / "godaddy-korenetcloud.pfx.b64"
    result = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "download",
            "--vault-name",
            KV_VAULT,
            "--name",
            KV_SECRET,
            "--file",
            str(tmp),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not tmp.exists():
        return None
    pfx = base64.b64decode(tmp.read_text().strip())
    key, cert, extras = pkcs12.load_key_and_certificates(pfx, b"")
    if not key or not cert:
        return None
    chain = b"".join(c.public_bytes(Encoding.PEM) for c in (extras or []))
    if CHAIN_PATH.exists():
        cert_pem = CHAIN_PATH.read_bytes()
    else:
        cert_pem = cert.public_bytes(Encoding.PEM) + chain
    key_pem = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    return _write_pair(cert_pem, key_pem)


<<<<<<< HEAD
def resolve(refresh: bool = False) -> tuple[Path, Path]:
    if not refresh and CERT_PATH.exists() and KEY_PATH.exists():
=======
def _assert_godaddy_leaf(cert_pem: bytes) -> None:
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend

    cert = x509.load_pem_x509_certificate(cert_pem, default_backend())
    issuer = cert.issuer.rfc4514_string()
    if "Kore Collective" in issuer:
        raise ValueError(
            "Certificate is Kore Collective private CA (browser-untrusted). "
            "Use complete_chain.crt + GoDaddy key from Key Vault, not korenetcloud internal CA."
        )


def resolve(refresh: bool = False) -> tuple[Path, Path]:
    if not refresh and CERT_PATH.exists() and KEY_PATH.exists():
        leaf = CHAIN_PATH.read_bytes() if CHAIN_PATH.exists() else CERT_PATH.read_bytes()
        _assert_godaddy_leaf(leaf.split(b"-----END CERTIFICATE-----")[0] + b"-----END CERTIFICATE-----\n")
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
        return CERT_PATH, KEY_PATH

    pair = _from_kv()
    if pair:
        return pair

    raise FileNotFoundError(
        "GoDaddy korenetcloud cert not found. Run with --refresh after az login, "
        f"or ensure {KV_VAULT}/{KV_SECRET} is accessible."
    )


def ensure_godaddy_ca_bundle() -> Path:
    """Intermediate CA PEM extracted from complete_chain.crt (GoDaddy chain)."""
    ca_only = CACHE_DIR / "godaddy-ca-bundle.pem"
    if ca_only.exists():
        return ca_only
    if not CHAIN_PATH.exists():
        raise FileNotFoundError(f"Missing {CHAIN_PATH} for GoDaddy CA bundle")
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives.serialization import Encoding

    parts = CHAIN_PATH.read_bytes().split(b"-----END CERTIFICATE-----")
    certs = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        block = part + b"-----END CERTIFICATE-----"
        if b"BEGIN" not in block:
            block = b"-----BEGIN CERTIFICATE-----\n" + block
        certs.append(x509.load_pem_x509_certificate(block, default_backend()))
    if len(certs) > 1:
        ca_pem = b"".join(c.public_bytes(Encoding.PEM) for c in certs[1:])
    else:
        ca_pem = b""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ca_only.write_bytes(ca_pem)
    return ca_only


def build_godaddy_fullchain_verify_pem() -> Path:
    """Trust bundle for requests/httpx: Mozilla roots + GoDaddy chain + KoreNet server CA."""
    import certifi

    chunks: list[bytes] = [Path(certifi.where()).read_bytes()]
    chunks.append(ensure_godaddy_ca_bundle().read_bytes())
    if INTERMEDIATE_PATH.exists():
        chunks.append(INTERMEDIATE_PATH.read_bytes())
    if KORENET_SERVER_CA.exists():
        chunks.append(KORENET_SERVER_CA.read_bytes())
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    FULLCHAIN_VERIFY_PATH.write_bytes(b"\n".join(c for c in chunks if c.strip()))
    return FULLCHAIN_VERIFY_PATH


def tls_verify() -> bool | str:
    """Return verify= path for requests, False if KORENET_TLS_INSECURE=1."""
    import os

    if os.getenv("KORENET_TLS_INSECURE", "").strip().lower() in ("1", "true", "yes"):
        return False
    explicit = os.getenv("KORENET_CA_BUNDLE") or os.getenv("REQUESTS_CA_BUNDLE")
    if explicit and Path(explicit).is_file():
        return explicit
    if os.getenv("KORENET_VERIFY_SSL", "1").strip().lower() in ("0", "false", "no"):
        return False
    return str(build_godaddy_fullchain_verify_pem())


def mtls_client_cert() -> tuple[Path, Path] | None:
    """Optional fleet client cert when KORENET_MTLS is enabled."""
    import os

    if os.getenv("KORENET_MTLS", "").strip().lower() not in ("1", "true", "yes"):
        return None
    cert_path, key_path = resolve(refresh=False)
    return cert_path, key_path


def ca_bundle_pem() -> bytes:
    ca_only = CACHE_DIR / "godaddy-ca-bundle.pem"
    if ca_only.exists():
        return ca_only.read_bytes()
    if CHAIN_PATH.exists():
        from cryptography import x509
        from cryptography.hazmat.backends import default_backend

        parts = CHAIN_PATH.read_bytes().split(b"-----END CERTIFICATE-----")
        certs = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            block = part + b"-----END CERTIFICATE-----"
            if b"BEGIN" not in block:
                block = b"-----BEGIN CERTIFICATE-----\n" + block
            certs.append(x509.load_pem_x509_certificate(block, default_backend()))
        if len(certs) > 1:
            return b"".join(c.public_bytes(Encoding.PEM) for c in certs[1:])
    if INTERMEDIATE_PATH.exists() and CERT_PATH.exists():
        return CERT_PATH.read_bytes() + INTERMEDIATE_PATH.read_bytes()
    if CERT_PATH.exists():
        return CERT_PATH.read_bytes()
    raise FileNotFoundError("GoDaddy CA bundle unavailable")


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve GoDaddy korenetcloud mTLS material")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--print-paths", action="store_true")
    parser.add_argument("--build-fullchain-verify", action="store_true")
    args = parser.parse_args()
    try:
        cert_path, key_path = resolve(refresh=args.refresh)
    except FileNotFoundError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    if args.build_fullchain_verify:
        print(str(build_godaddy_fullchain_verify_pem()))
        return 0
    if args.print_paths:
        print(
            json.dumps(
                {
                    "cert": str(cert_path),
                    "key": str(key_path),
                    "fullchainVerify": str(FULLCHAIN_VERIFY_PATH),
                    "source": "godaddy-korenetcloud",
                }
            )
        )
    else:
        print(str(cert_path))
        print(str(key_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
