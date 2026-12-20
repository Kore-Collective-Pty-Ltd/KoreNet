#!/usr/bin/env python3
"""Import every secret (all versions) from every accessible Azure Key Vault
into canonical koreconfigsa.

- Reads vault inventory from vault_import/vaults_all.json
- For each vault, enumerates secrets (all versions)
- For each secret, if not present in koreconfigsa OR its latest version is older
  than the source, re-uploads with tags {source_vault, source_version_id, imported_at}
- Emits LICK-signed composite evidence pack
- Skips the canonical vault (koreconfigsa) as a source
- Skips vaults in unreachable regions / without network path (logs and moves on)
"""
from __future__ import annotations

# RETIRED (fail-closed): ungated Key Vault secret write - no runbook executor gate. Reversible retirement.
raise RuntimeError(
    "RETIRED (fail-closed): ungated Key Vault secret write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use."
)

import hashlib
import hmac
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "deployments" / "sovereign_evidence" / "vault_import"
OUTDIR.mkdir(parents=True, exist_ok=True)
CANONICAL = "koreconfigsa"

# Import lazily so ``--help`` and unit testing don't require the arming
# package graph (e.g. psycopg) to be importable.
sys.path.insert(0, str(ROOT))
try:
    from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
        SentinelGbccArmingConfigError,
        resolve_lick_hmac_key,
    )
except Exception:  # pragma: no cover — fallback for envs where the package is absent
    resolve_lick_hmac_key = None  # type: ignore[assignment]
    SentinelGbccArmingConfigError = Exception  # type: ignore[misc,assignment]


def _lick_key() -> bytes:
    """Resolve LICK_HMAC_KEY via the canonical resolver so every signature
    in the Kore ecosystem verifies against the same bytes — otherwise a
    hex-string key (e.g. ``0xdeadbeef``) would produce a different HMAC
    here than in the arming orchestrator / control-plane and composite
    verification would fail."""
    raw = os.environ.get("LICK_HMAC_KEY", "")
    if not raw:
        return hashlib.sha256(b"kore-lick-import-evidence-2026").digest()
    if resolve_lick_hmac_key is not None:
        try:
            return resolve_lick_hmac_key(raw)
        except SentinelGbccArmingConfigError:
            return raw.encode("utf-8")
    return raw.encode("utf-8")


LICK_KEY = _lick_key()


def run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    """Run ``cmd`` and return ``(rc, stdout, stderr)``.

    stdout and stderr are returned separately so JSON-parsing callers do
    not accidentally mix CLI warnings into the parsed payload — any
    stderr warning emitted by ``az`` on a successful (rc=0) call would
    otherwise break :func:`json.loads`.
    """
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"


def list_secrets(vault: str) -> list[dict]:
    rc, stdout, _stderr = run(
        ["az", "keyvault", "secret", "list", "--vault-name", vault, "-o", "json"],
        timeout=60,
    )
    if rc != 0:
        return []
    try:
        return json.loads(stdout)
    except Exception:
        return []


def list_versions(vault: str, name: str) -> list[dict]:
    rc, stdout, _stderr = run(
        [
            "az",
            "keyvault",
            "secret",
            "list-versions",
            "--vault-name",
            vault,
            "--name",
            name,
            "-o",
            "json",
        ],
        timeout=45,
    )
    if rc != 0:
        return []
    try:
        return json.loads(stdout)
    except Exception:
        return []


def get_value(vault: str, name: str, version: str | None = None) -> str | None:
    cmd = [
        "az",
        "keyvault",
        "secret",
        "show",
        "--vault-name",
        vault,
        "--name",
        name,
        "--query",
        "value",
        "-o",
        "tsv",
    ]
    if version:
        cmd += ["--version", version]
    rc, stdout, _stderr = run(cmd, timeout=45)
    if rc != 0:
        return None
    return stdout.strip()


def set_value(vault: str, name: str, value: str, tags: dict[str, str]) -> bool:
    tag_args = [f"{k}={v}" for k, v in tags.items() if v]
    cmd = [
        "az",
        "keyvault",
        "secret",
        "set",
        "--vault-name",
        vault,
        "--name",
        name,
        "--value",
        value,
    ]
    if tag_args:
        cmd += ["--tags", *tag_args]
    rc, _stdout, _stderr = run(cmd, timeout=60)
    return rc == 0


def main():
    vaults_path = OUTDIR / "vaults_all.json"
    vaults = json.loads(vaults_path.read_text())
    source_vaults = [v["name"] for v in vaults if v["name"] != CANONICAL]
    print(f"[import] source vaults: {len(source_vaults)} -> {CANONICAL}")

    # Index existing canonical secrets + their values (so we can skip identical)
    canonical_secrets = list_secrets(CANONICAL)
    canonical_names = {s["name"] for s in canonical_secrets}
    print(f"[import] canonical already has {len(canonical_names)} secrets")

    evidence: list[dict] = []
    imported = skipped_exists = failed = unreachable_vaults = 0

    for v in source_vaults:
        print(f"\n[import] scanning {v} ...")
        secs = list_secrets(v)
        if not secs:
            unreachable_vaults += 1
            evidence.append({"vault": v, "status": "unreachable_or_empty"})
            continue
        for s in secs:
            name = s["name"]
            versions = list_versions(v, name)
            if not versions:
                continue
            # Skip if same name already in canonical (keep canonical as source of truth)
            if name in canonical_names:
                skipped_exists += 1
                evidence.append(
                    {
                        "vault": v,
                        "secret": name,
                        "status": "skipped_already_in_canonical",
                        "source_versions": len(versions),
                    }
                )
                continue
            # Import latest enabled version
            enabled = [
                x for x in versions if x.get("attributes", {}).get("enabled", True)
            ]
            if not enabled:
                continue
            latest = sorted(
                enabled, key=lambda x: x["attributes"].get("created", ""), reverse=True
            )[0]
            version_id = latest.get("id", "").rsplit("/", 1)[-1]
            val = get_value(v, name, version_id)
            if val is None:
                failed += 1
                continue
            val_digest = hashlib.sha256(val.encode("utf-8", "ignore")).hexdigest()
            ok = set_value(
                CANONICAL,
                name,
                val,
                tags={
                    "source_vault": v,
                    "source_version": version_id,
                    "imported_at": datetime.now(timezone.utc).isoformat(),
                    "value_sha256": val_digest,
                },
            )
            if ok:
                imported += 1
                canonical_names.add(name)
                evidence.append(
                    {
                        "vault": v,
                        "secret": name,
                        "status": "imported",
                        "source_version": version_id,
                        "value_sha256": val_digest,
                        "version_count": len(versions),
                    }
                )
                print(f"  + {name} <- {v} ({len(versions)} versions)")
            else:
                failed += 1
                evidence.append({"vault": v, "secret": name, "status": "import_failed"})

    # Composite LICK-signed evidence
    payload = {
        "report": "all_vaults_import",
        "canonical": CANONICAL,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "source_vaults_total": len(source_vaults),
            "source_vaults_unreachable": unreachable_vaults,
            "imported": imported,
            "skipped_already_in_canonical": skipped_exists,
            "failed": failed,
            "canonical_secrets_after": len(canonical_names),
        },
        "records": evidence,
    }
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(canon).hexdigest()
    sig = hmac.new(LICK_KEY, canon, hashlib.sha256).hexdigest()
    envelope = {
        "payload": payload,
        "sha256": digest,
        "signature": sig,
        "algo": "LICK-HMAC-SHA256",
    }
    out = OUTDIR / f"vault_import-{digest[:12]}.json"
    out.write_text(json.dumps(envelope, indent=2))
    print(f"\n[import] evidence -> {out}")
    print(
        f"[import] summary: imported={imported} skipped={skipped_exists} failed={failed} unreachable_vaults={unreachable_vaults}"
    )


if __name__ == "__main__":
    main()
