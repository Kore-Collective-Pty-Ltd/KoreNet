#!/usr/bin/env python3
"""Provision Sovereign Agent Identity Bundles (SAIB) for the KoreNet fleet in parallel.

Generates per-agent LICK HMAC keys, scoped JWT superadmin tokens, and mTLS client
certificates (CN=KoreNet-SuperAdmin-Universal-{slug}) signed by the sovereign root CA.
Writes bundles to infra/agent-identity/bundles/{slug}/ (gitignored secrets).

Usage:
  python Scripts/provision_fleet_saib_parallel.py
  python Scripts/provision_fleet_saib_parallel.py --workers 20 --limit 20
  python Scripts/provision_fleet_saib_parallel.py --push-keyvault --vault-name koreconfigsa
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import secrets
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_YAML = REPO_ROOT / "infra" / "agent-registry" / "agents.yaml"
IDENTITY_ROOT = REPO_ROOT / "infra" / "agent-identity"
CA_DIR = IDENTITY_ROOT / "ca"
BUNDLE_DIR = IDENTITY_ROOT / "bundles"
REPORT_PATH = IDENTITY_ROOT / "provision-report.json"

sys.path.insert(0, str(REPO_ROOT))
from generate_superadmin_jwt_token import generate_agent_jwt_token  # noqa: E402


@dataclass
class ProvisionResult:
    slug: str
    bot_id: str
    display_name: str
    status: str
    correlation_id: str
    bundle_path: str
    lick_signer_id: str
    mtls_cn: str
    mtls_fingerprint: str | None = None
    keyvault_lick: str | None = None
    keyvault_jwt: str | None = None
    error: str | None = None


def _log(level: str, message: str, **fields: Any) -> None:
    entry = {
        "level": level,
        "message": message,
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        **fields,
    }
    print(json.dumps(entry, default=str))


def load_production_agents(limit: int | None = None) -> list[dict]:
    with REGISTRY_YAML.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    agents = [a for a in data.get("agents", []) if a.get("tier") == "production"]
    agents.sort(key=lambda a: a["slug"])
    if limit is not None:
        agents = agents[:limit]
    return agents


def ensure_sovereign_ca() -> tuple[Path, Path]:
    CA_DIR.mkdir(parents=True, exist_ok=True)
    ca_key_path = CA_DIR / "sovereign-root-ca.key"
    ca_cert_path = CA_DIR / "sovereign-root-ca.pem"
    quantum_path = CA_DIR / "universal-quantum-sovereign.pem"

    if ca_key_path.exists() and ca_cert_path.exists():
        return ca_key_path, ca_cert_path

    key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "KoreNet Sovereign Cloud"),
            x509.NameAttribute(NameOID.COMMON_NAME, "KoreNet-Sovereign-Root-CA"),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(dt.datetime.now(dt.timezone.utc))
        .not_valid_after(dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=1), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=True,
                crl_sign=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )

    ca_key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    ca_cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    quantum_path.write_bytes(ca_cert_path.read_bytes())
    _log("INFO", "Generated sovereign root CA", path=str(ca_cert_path))
    return ca_key_path, ca_cert_path


def _cert_fingerprint(cert_pem: bytes) -> str:
    cert = x509.load_pem_x509_certificate(cert_pem)
    return cert.fingerprint(hashes.SHA256()).hex().upper()


def generate_agent_mtls(slug: str, bot_id: str, ca_key_path: Path, ca_cert_path: Path) -> tuple[bytes, bytes, str]:
    ca_key = serialization.load_pem_private_key(ca_key_path.read_bytes(), password=None)
    ca_cert = x509.load_pem_x509_certificate(ca_cert_path.read_bytes())

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cn = f"KoreNet-SuperAdmin-Universal-{slug}"
    subject = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "KoreNet Fleet"),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, bot_id),
            x509.NameAttribute(NameOID.COMMON_NAME, cn),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(dt.datetime.now(dt.timezone.utc))
        .not_valid_after(dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=825))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=True,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return cert_pem, key_pem, cn


def push_keyvault_secret(vault_name: str, secret_name: str, value: str) -> bool:
    try:
        proc = subprocess.run(
            [
                "az",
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
            timeout=60,
        )
        return proc.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def provision_one_agent(
    agent: dict,
    ca_key_path: Path,
    ca_cert_path: Path,
    *,
    push_keyvault: bool,
    vault_name: str | None,
    jwt_hours: int,
) -> ProvisionResult:
    slug = agent["slug"]
    bot_id = agent["botId"]
    display_name = agent["displayName"]
    correlation_id = str(uuid.uuid4())
    lick_signer_id = slug
    creds = agent.get("credentials") or {}

    bundle_path = BUNDLE_DIR / slug
    mtls_dir = bundle_path / "mtls"
    mtls_dir.mkdir(parents=True, exist_ok=True)

    try:
        lick_key = secrets.token_hex(32)
        jwt_token = generate_agent_jwt_token(
            agent_slug=slug,
            bot_id=bot_id,
            display_name=display_name,
            expiration_hours=jwt_hours,
            jwt_audience=creds.get("jwtAudience"),
        )
        cert_pem, key_pem, cn = generate_agent_mtls(slug, bot_id, ca_key_path, ca_cert_path)
        fingerprint = _cert_fingerprint(cert_pem)

        (bundle_path / "lick-hmac-key").write_text(lick_key, encoding="utf-8")
        (bundle_path / "jwt-token").write_text(jwt_token, encoding="utf-8")
        (mtls_dir / "tls.crt").write_bytes(cert_pem)
        (mtls_dir / "tls.key").write_bytes(key_pem)
        (mtls_dir / "ca-bundle.pem").write_bytes(ca_cert_path.read_bytes())
        (mtls_dir / "universal-quantum-sovereign.pem").write_bytes(
            (CA_DIR / "universal-quantum-sovereign.pem").read_bytes()
        )

        manifest = {
            "agentSlug": slug,
            "botId": bot_id,
            "displayName": display_name,
            "correlationId": correlation_id,
            "provisionedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
            "lickSignerId": lick_signer_id,
            "lickHmacKeyRef": creds.get("lickHmacKeyRef"),
            "jwtAudience": creds.get("jwtAudience", "api.korenet.cloud"),
            "mtlsCommonName": cn,
            "mtlsFingerprintSha256": fingerprint,
            "status": "provisioned",
            "channels": agent.get("channels", {}),
            "errorTopics": agent.get("errorTopics", []),
            "domainTopics": agent.get("domainTopics", []),
        }
        (bundle_path / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

        kv_lick = kv_jwt = None
        if push_keyvault and vault_name:
            sys.path.insert(0, str(REPO_ROOT / "Scripts"))
            from push_fleet_saib_keyvault import push_agent_bundle_to_keyvault  # noqa: WPS433

            kv = push_agent_bundle_to_keyvault(
                vault_name, slug, lick_key, jwt_token, cert_pem, key_pem
            )
            kv_lick, kv_jwt = kv.get("lick"), kv.get("jwt")

        return ProvisionResult(
            slug=slug,
            bot_id=bot_id,
            display_name=display_name,
            status="provisioned",
            correlation_id=correlation_id,
            bundle_path=str(bundle_path.relative_to(REPO_ROOT)),
            lick_signer_id=lick_signer_id,
            mtls_cn=cn,
            mtls_fingerprint=fingerprint,
            keyvault_lick=kv_lick,
            keyvault_jwt=kv_jwt,
        )
    except Exception as exc:  # noqa: BLE001
        return ProvisionResult(
            slug=slug,
            bot_id=bot_id,
            display_name=display_name,
            status="failed",
            correlation_id=correlation_id,
            bundle_path=str(bundle_path.relative_to(REPO_ROOT)),
            lick_signer_id=lick_signer_id,
            mtls_cn=f"KoreNet-SuperAdmin-Universal-{slug}",
            error=str(exc),
        )


def write_report(results: list[ProvisionResult], workers: int) -> None:
    IDENTITY_ROOT.mkdir(parents=True, exist_ok=True)
    ok = [r for r in results if r.status == "provisioned"]
    failed = [r for r in results if r.status != "provisioned"]
    report = {
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "workers": workers,
        "total": len(results),
        "provisioned": len(ok),
        "failed": len(failed),
        "agents": [
            {k: v for k, v in asdict(r).items() if k not in ("error",) or v}
            for r in sorted(results, key=lambda x: x.slug)
        ],
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision fleet SAIB bundles in parallel")
    parser.add_argument("--workers", type=int, default=20, help="Max parallel workers (default 20)")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of agents (default all production)")
    parser.add_argument(
        "--only",
        default=None,
        help="Comma-separated agent slugs to provision (default: all production)",
    )
    parser.add_argument("--jwt-hours", type=int, default=8760, help="JWT validity hours (default 8760 = 1y)")
    parser.add_argument("--push-keyvault", action="store_true", help="Push secrets to Azure Key Vault when az CLI available")
    parser.add_argument("--vault-name", default=os.getenv("KORENET_KEYVAULT", "koreconfigsa"))
    args = parser.parse_args()

    only_list = [s.strip() for s in args.only.split(",")] if args.only else None
    agents = load_production_agents(args.limit)
    if only_list:
        allowed = {s for s in only_list if s}
        agents = [a for a in agents if a["slug"] in allowed]
    if not agents:
        _log("ERROR", "No production agents found", path=str(REGISTRY_YAML))
        return 1

    ca_key_path, ca_cert_path = ensure_sovereign_ca()
    BUNDLE_DIR.mkdir(parents=True, exist_ok=True)

    _log(
        "INFO",
        "Starting parallel SAIB provisioning",
        workers=args.workers,
        agentCount=len(agents),
        correlationId=str(uuid.uuid4()),
    )

    results: list[ProvisionResult] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                provision_one_agent,
                agent,
                ca_key_path,
                ca_cert_path,
                push_keyvault=args.push_keyvault,
                vault_name=args.vault_name,
                jwt_hours=args.jwt_hours,
            ): agent["slug"]
            for agent in agents
        }
        for future in as_completed(futures):
            slug = futures[future]
            try:
                result = future.result()
            except Exception as exc:  # noqa: BLE001
                result = ProvisionResult(
                    slug=slug,
                    bot_id="",
                    display_name=slug,
                    status="failed",
                    correlation_id=str(uuid.uuid4()),
                    bundle_path="",
                    lick_signer_id=slug,
                    mtls_cn="",
                    error=str(exc),
                )
            results.append(result)
            _log(
                "INFO" if result.status == "provisioned" else "ERROR",
                f"Agent {result.slug}: {result.status}",
                correlationId=result.correlation_id,
                mtlsFingerprint=result.mtls_fingerprint,
                error=result.error,
            )

    write_report(results, args.workers)
    provisioned = sum(1 for r in results if r.status == "provisioned")
    failed = len(results) - provisioned
    _log(
        "INFO",
        "SAIB provisioning complete",
        provisioned=provisioned,
        failed=failed,
        report=str(REPORT_PATH.relative_to(REPO_ROOT)),
    )
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
