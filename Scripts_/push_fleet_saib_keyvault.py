#!/usr/bin/env python3
"""Push provisioned fleet SAIB bundles to Azure Key Vault (parallel workers).

Secret naming (Key Vault allows alphanumeric and hyphens only):
  fleet-{slug}-lick-hmac-key
  fleet-{slug}-jwt-superadmin
  fleet-{slug}-mtls-cert
  fleet-{slug}-mtls-key

Usage:
  python Scripts/push_fleet_saib_keyvault.py --workers 20
  python Scripts/push_fleet_saib_keyvault.py --vault-name koreconfigsa --workers 20
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_YAML = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
BUNDLE_DIR = REPO_ROOT / "infra" / "agent-identity" / "bundles"
REPORT_PATH = REPO_ROOT / "infra" / "agent-identity" / "keyvault-push-report.json"


def kv_secret_names(slug: str) -> dict[str, str]:
    return {
        "lick": f"fleet-{slug}-lick-hmac-key",
        "jwt": f"fleet-{slug}-jwt-superadmin",
        "mtls_cert": f"fleet-{slug}-mtls-cert",
        "mtls_key": f"fleet-{slug}-mtls-key",
    }


def _log(level: str, message: str, **fields) -> None:
    print(
        json.dumps(
            {
                "level": level,
                "message": message,
                "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
                **fields,
            },
            default=str,
        )
    )


def _az_executable() -> str:
    found = shutil.which("az")
    if found:
        return found
    candidates = [
        os.path.expandvars(r"%ProgramFiles%\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    raise FileNotFoundError(
        "Azure CLI (az) not found on PATH. Install Azure CLI or add az to PATH."
    )


def set_keyvault_secret(vault_name: str, secret_name: str, value: str) -> bool:
    az = _az_executable()
    proc = subprocess.run(
        [
            az,
            "keyvault",
            "secret",
            "set",
            "--vault-name",
            vault_name,
            "--name",
            secret_name,
            "--value",
            value,
            "-o",
            "none",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        _log("ERROR", "Key Vault set failed", secret=secret_name, stderr=proc.stderr.strip())
    return proc.returncode == 0


def push_agent_bundle_to_keyvault(
    vault_name: str,
    slug: str,
    lick_key: str | None = None,
    jwt_token: str | None = None,
    cert_pem: bytes | None = None,
    key_pem: bytes | None = None,
) -> dict[str, str | None]:
    bundle = BUNDLE_DIR / slug
    names = kv_secret_names(slug)

    if lick_key is None:
        lick_path = bundle / "lick-hmac-key"
        lick_key = lick_path.read_text(encoding="utf-8").strip() if lick_path.exists() else None
    if jwt_token is None:
        jwt_path = bundle / "jwt-token"
        jwt_token = jwt_path.read_text(encoding="utf-8").strip() if jwt_path.exists() else None
    if cert_pem is None:
        cert_path = bundle / "mtls" / "tls.crt"
        cert_pem = cert_path.read_bytes() if cert_path.exists() else None
    if key_pem is None:
        key_path = bundle / "mtls" / "tls.key"
        key_pem = key_path.read_bytes() if key_path.exists() else None

    result: dict[str, str | None] = {k: None for k in names}
    if lick_key and set_keyvault_secret(vault_name, names["lick"], lick_key):
        result["lick"] = names["lick"]
    if jwt_token and set_keyvault_secret(vault_name, names["jwt"], jwt_token):
        result["jwt"] = names["jwt"]
    if cert_pem and set_keyvault_secret(vault_name, names["mtls_cert"], cert_pem.decode("utf-8")):
        result["mtls_cert"] = names["mtls_cert"]
    if key_pem and set_keyvault_secret(vault_name, names["mtls_key"], key_pem.decode("utf-8")):
        result["mtls_key"] = names["mtls_key"]
    return result


@dataclass
class PushResult:
    slug: str
    status: str
    secrets: dict[str, str | None]
    error: str | None = None


def load_production_slugs(only: list[str] | None = None) -> list[str]:
    with REGISTRY_YAML.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    slugs = sorted(a["slug"] for a in data.get("agents", []) if a.get("tier") == "production")
    if only:
        allowed = {s for s in only if s}
        slugs = [s for s in slugs if s in allowed]
    return slugs


def push_one(slug: str, vault_name: str) -> PushResult:
    bundle = BUNDLE_DIR / slug
    if not (bundle / "manifest.json").exists():
        return PushResult(
            slug=slug,
            status="skipped",
            secrets={},
            error="no local SAIB bundle (provision first)",
        )
    try:
        secrets = push_agent_bundle_to_keyvault(vault_name, slug)
        ok = all(secrets.get(k) for k in ("lick", "jwt", "mtls_cert", "mtls_key"))
        return PushResult(
            slug=slug,
            status="pushed" if ok else "partial",
            secrets=secrets,
            error=None if ok else "one or more secrets failed",
        )
    except Exception as exc:  # noqa: BLE001
        return PushResult(slug=slug, status="failed", secrets={}, error=str(exc))


def main() -> int:
    parser = argparse.ArgumentParser(description="Push fleet SAIB bundles to Azure Key Vault")
    parser.add_argument("--workers", type=int, default=20)
    parser.add_argument("--vault-name", default=os.getenv("KORENET_KEYVAULT", "koreconfigsa"))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--only",
        default=None,
        help="Comma-separated agent slugs to push (default: all production)",
    )
    args = parser.parse_args()

    only_list = [s.strip() for s in args.only.split(",")] if args.only else None
    slugs = load_production_slugs(only_list)
    if args.limit:
        slugs = slugs[: args.limit]

    correlation_id = str(uuid.uuid4())
    _log(
        "INFO",
        "Starting Key Vault SAIB push",
        workers=args.workers,
        vault=args.vault_name,
        agentCount=len(slugs),
        correlationId=correlation_id,
    )

    results: list[PushResult] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(push_one, slug, args.vault_name): slug for slug in slugs}
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            _log(
                "INFO" if result.status == "pushed" else "WARN",
                f"{result.slug}: {result.status}",
                correlationId=correlation_id,
                secrets=result.secrets,
                error=result.error,
            )

    pushed = sum(1 for r in results if r.status == "pushed")
    partial = sum(1 for r in results if r.status == "partial")
    failed = sum(1 for r in results if r.status == "failed")
    skipped = sum(1 for r in results if r.status == "skipped")
    report = {
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "correlationId": correlation_id,
        "vaultName": args.vault_name,
        "workers": args.workers,
        "pushed": pushed,
        "partial": partial,
        "failed": failed,
        "skipped": skipped,
        "agents": [asdict(r) for r in sorted(results, key=lambda x: x.slug)],
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    _log(
        "INFO",
        "Key Vault push complete",
        pushed=pushed,
        partial=partial,
        failed=failed,
        skipped=skipped,
        report=str(REPORT_PATH.relative_to(REPO_ROOT)),
    )
    return 0 if failed == 0 and partial == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
