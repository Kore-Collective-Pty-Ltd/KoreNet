#!/usr/bin/env python3
"""Resolve wildcardcloudcert (*.korenet.cloud) PEM + key for client mTLS.

Priority:
  1. infra/agent-identity/mtls-cache/wildcardcloudcert.{pem,key}
  2. repo-root wildcardcloudcert.{pem,key}
  3. Azure Key Vault korenet-kv certificate + secret wildcardcloudcert
  4. wildcardcert.json (k8s secret export, UTF-16 or UTF-8)

Usage:
  python Scripts/resolve_wildcardcloud_mtls.py --print-paths
  python Scripts/resolve_wildcardcloud_mtls.py --refresh
"""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "infra" / "agent-identity" / "mtls-cache"
CERT_NAME = "wildcardcloudcert"
KV_NAME = "korenet-kv"
K8S_EXPORT = REPO_ROOT / "wildcardcert.json"


def _write_pair(cert_pem: str, key_pem: str) -> tuple[Path, Path]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cert_path = CACHE_DIR / f"{CERT_NAME}.pem"
    key_path = CACHE_DIR / f"{CERT_NAME}.key"
    cert_path.write_text(cert_pem.strip() + "\n", encoding="utf-8")
    key_path.write_text(key_pem.strip() + "\n", encoding="utf-8")
    return cert_path, key_path


def _from_k8s_export() -> tuple[Path, Path] | None:
    if not K8S_EXPORT.exists():
        return None
    for encoding in ("utf-16", "utf-8-sig", "utf-8"):
        try:
            raw = K8S_EXPORT.read_text(encoding=encoding)
            data = json.loads(raw)
            break
        except (UnicodeDecodeError, json.JSONDecodeError):
            data = None
    if not data or "data" not in data:
        return None
    cert_pem = base64.b64decode(data["data"]["tls.crt"]).decode()
    key_pem = base64.b64decode(data["data"]["tls.key"]).decode()
    return _write_pair(cert_pem, key_pem)


def _from_keyvault() -> tuple[Path, Path] | None:
    cert_path = CACHE_DIR / f"{CERT_NAME}.pem"
    key_path = CACHE_DIR / f"{CERT_NAME}.key"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cert_dl = subprocess.run(
        [
            "az",
            "keyvault",
            "certificate",
            "download",
            "--vault-name",
            KV_NAME,
            "--name",
            CERT_NAME,
            "--file",
            str(cert_path),
            "--encoding",
            "PEM",
        ],
        capture_output=True,
        text=True,
    )
    if cert_dl.returncode != 0:
        return None
    key_dl = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            KV_NAME,
            "--name",
            CERT_NAME,
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
    )
    if key_dl.returncode != 0 or not key_dl.stdout.strip():
        return None
    key_path.write_text(key_dl.stdout.strip() + "\n", encoding="utf-8")
    return cert_path, key_path


def resolve(refresh: bool = False) -> tuple[Path, Path]:
    if not refresh:
        cached = CACHE_DIR / f"{CERT_NAME}.pem", CACHE_DIR / f"{CERT_NAME}.key"
        if all(p.exists() for p in cached):
            return cached[0], cached[1]
        for cert_path, key_path in (
            (REPO_ROOT / f"{CERT_NAME}.pem", REPO_ROOT / f"{CERT_NAME}.key"),
        ):
            if cert_path.exists() and key_path.exists():
                return cert_path, key_path

    for resolver in (_from_keyvault, _from_k8s_export):
        pair = resolver()
        if pair:
            return pair

    raise FileNotFoundError(
        "wildcardcloudcert not found. Run with --refresh after az login, "
        "or ensure wildcardcert.json exists at repo root."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve wildcardcloudcert mTLS material")
    parser.add_argument("--refresh", action="store_true", help="Re-download from Key Vault / k8s export")
    parser.add_argument("--print-paths", action="store_true", help="Print cert and key paths")
    args = parser.parse_args()
    try:
        cert_path, key_path = resolve(refresh=args.refresh)
    except FileNotFoundError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    if args.print_paths:
        print(json.dumps({"cert": str(cert_path), "key": str(key_path)}))
    else:
        print(str(cert_path))
        print(str(key_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
