#!/usr/bin/env python3
"""Trusted-authority register authoring, classification, cataloguing, and export.

Builds and maintains a *library* of KoreNet trusted authorities — the entities
whose RS256-signed approval envelopes the runbook-executor will accept. Each
register entry carries the exact executor schema PLUS catalogue metadata
(classification, description, meta tags, public-key fingerprint, audit trail).

FAIL-CLOSED and PUBLIC-KEY-ONLY:
  - Only PUBLIC keys are ever stored. No private key material touches the library.
  - Entries are validated against the executor contract (RS256 only, RSA key,
    non-empty roles/channels, reserved 'pandora' channel rejected, no duplicates).
  - ``build`` refuses to emit a registry if ANY included entry fails validation.
  - Nothing here pushes to Key Vault, the cluster, or executes anything. It emits
    reviewable artifacts; provisioning stays a governed, separate step.

Executor schema (per Tools/runbook-executor/src/approvalEnvelope.ts):
  {authorityId, enabled, roles[], sourceChannels[], algorithms:["RS256"], publicKeyPem}
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from approval_signing import (
    ApprovalSigningError,
    evaluate_envelope,
    generate_rsa_keypair,
    load_rsa_public_key,
    public_key_fingerprint,
)

SCHEMA_VERSION = 1
AUTHORITY_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,127}$")

# Controlled classification vocabulary. Values outside these sets are rejected so
# the catalogue stays consistent and filterable. Extend deliberately via review.
CLASSIFICATION_TIERS = ("sovereign", "operational", "service", "delegate")
CLASSIFICATION_ENVIRONMENTS = ("production", "staging", "development", "break-glass")
CLASSIFICATION_SENSITIVITIES = ("critical", "high", "medium", "low")

DEFAULT_LIBRARY_DIR = Path(__file__).resolve().parent / "library"
CATALOGUE_FILENAME = "catalogue.json"


class RegistryError(ValueError):
    """Raised on any fail-closed validation failure."""


@dataclass
class Classification:
    tier: str
    environment: str
    sensitivity: str
    scope: str = "global"

    def validate(self) -> None:
        if self.tier not in CLASSIFICATION_TIERS:
            raise RegistryError(
                f"classification.tier must be one of {CLASSIFICATION_TIERS}"
            )
        if self.environment not in CLASSIFICATION_ENVIRONMENTS:
            raise RegistryError(
                f"classification.environment must be one of {CLASSIFICATION_ENVIRONMENTS}"
            )
        if self.sensitivity not in CLASSIFICATION_SENSITIVITIES:
            raise RegistryError(
                f"classification.sensitivity must be one of {CLASSIFICATION_SENSITIVITIES}"
            )
        if not self.scope.strip():
            raise RegistryError("classification.scope is required")

    def to_dict(self) -> dict[str, str]:
        return {
            "tier": self.tier,
            "environment": self.environment,
            "sensitivity": self.sensitivity,
            "scope": self.scope,
        }


@dataclass
class TrustedAuthorityEntry:
    """A catalogued trusted authority (executor fields + metadata)."""

    authorityId: str
    enabled: bool
    roles: list[str]
    sourceChannels: list[str]
    publicKeyPem: str
    classification: Classification
    description: str = ""
    tags: list[str] = field(default_factory=list)
    algorithms: list[str] = field(default_factory=lambda: ["RS256"])
    fingerprint: str = ""
    createdAt: str = ""
    updatedAt: str = ""
    createdBy: str = ""
    auditTrail: list[dict[str, str]] = field(default_factory=list)

    # ---- validation ----------------------------------------------------------
    def validate(self) -> None:
        if not AUTHORITY_ID_PATTERN.match(self.authorityId or ""):
            raise RegistryError(
                "authorityId must match ^[A-Za-z0-9][A-Za-z0-9._:-]{1,127}$"
            )
        if not isinstance(self.enabled, bool):
            raise RegistryError("enabled must be a boolean")
        if not self.roles or not all(
            isinstance(r, str) and r.strip() for r in self.roles
        ):
            raise RegistryError("roles must be a non-empty list of non-empty strings")
        if not self.sourceChannels or not all(
            isinstance(c, str) and c.strip() for c in self.sourceChannels
        ):
            raise RegistryError(
                "sourceChannels must be a non-empty list of non-empty strings"
            )
        if any(c.strip().lower() == "pandora" for c in self.sourceChannels):
            raise RegistryError(
                "sourceChannel 'pandora' is permanently rejected by the executor"
            )
        if self.algorithms != ["RS256"]:
            raise RegistryError("algorithms must be exactly ['RS256']")
        # Assert the public key is a real RSA key (matches executor createPublicKey check).
        load_rsa_public_key(self.publicKeyPem)
        self.classification.validate()
        if not all(isinstance(t, str) and t.strip() for t in self.tags):
            raise RegistryError("tags must be non-empty strings")

    # ---- serialization --------------------------------------------------------
    def to_catalogue_dict(self) -> dict[str, Any]:
        return {
            "schemaVersion": SCHEMA_VERSION,
            "authorityId": self.authorityId,
            "enabled": self.enabled,
            "roles": self.roles,
            "sourceChannels": self.sourceChannels,
            "algorithms": self.algorithms,
            "publicKeyPem": self.publicKeyPem,
            "classification": self.classification.to_dict(),
            "description": self.description,
            "tags": self.tags,
            "fingerprint": self.fingerprint,
            "createdAt": self.createdAt,
            "updatedAt": self.updatedAt,
            "createdBy": self.createdBy,
            "auditTrail": self.auditTrail,
        }

    def to_executor_entry(self) -> dict[str, Any]:
        """Only the six fields loadTrustedAuthoritiesFromEnv accepts."""
        return {
            "authorityId": self.authorityId,
            "enabled": self.enabled,
            "roles": list(self.roles),
            "sourceChannels": list(self.sourceChannels),
            "algorithms": list(self.algorithms),
            "publicKeyPem": self.publicKeyPem,
        }

    @staticmethod
    def from_catalogue_dict(data: dict[str, Any]) -> "TrustedAuthorityEntry":
        cls = data.get("classification", {})
        return TrustedAuthorityEntry(
            authorityId=data["authorityId"],
            enabled=bool(data["enabled"]),
            roles=list(data.get("roles", [])),
            sourceChannels=list(data.get("sourceChannels", [])),
            publicKeyPem=data["publicKeyPem"],
            classification=Classification(
                tier=cls.get("tier", ""),
                environment=cls.get("environment", ""),
                sensitivity=cls.get("sensitivity", ""),
                scope=cls.get("scope", "global"),
            ),
            description=data.get("description", ""),
            tags=list(data.get("tags", [])),
            algorithms=list(data.get("algorithms", ["RS256"])),
            fingerprint=data.get("fingerprint", ""),
            createdAt=data.get("createdAt", ""),
            updatedAt=data.get("updatedAt", ""),
            createdBy=data.get("createdBy", ""),
            auditTrail=list(data.get("auditTrail", [])),
        )


def _now_iso() -> str:
    return (
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.")
        + f"{datetime.now(timezone.utc).microsecond // 1000:03d}Z"
    )


def _slug(authority_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", authority_id)


class RegistryLibrary:
    """A directory-backed catalogue of trusted-authority registers."""

    def __init__(self, library_dir: Path | str = DEFAULT_LIBRARY_DIR) -> None:
        self.library_dir = Path(library_dir)
        self.entries_dir = self.library_dir / "entries"
        self.catalogue_path = self.library_dir / CATALOGUE_FILENAME

    # ---- persistence ----------------------------------------------------------
    def _ensure_dirs(self) -> None:
        self.entries_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, TrustedAuthorityEntry]:
        result: dict[str, TrustedAuthorityEntry] = {}
        if not self.entries_dir.exists():
            return result
        for path in sorted(self.entries_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            entry = TrustedAuthorityEntry.from_catalogue_dict(data)
            result[entry.authorityId] = entry
        return result

    def _write_entry(self, entry: TrustedAuthorityEntry) -> Path:
        self._ensure_dirs()
        path = self.entries_dir / f"{_slug(entry.authorityId)}.json"
        path.write_text(
            json.dumps(entry.to_catalogue_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return path

    def _rebuild_catalogue(self) -> dict[str, Any]:
        entries = self.load()
        catalogue = {
            "schemaVersion": SCHEMA_VERSION,
            "generatedAt": _now_iso(),
            "count": len(entries),
            "classifications": self._classification_summary(entries.values()),
            "authorities": [
                {
                    "authorityId": e.authorityId,
                    "enabled": e.enabled,
                    "classification": e.classification.to_dict(),
                    "description": e.description,
                    "tags": e.tags,
                    "roles": e.roles,
                    "sourceChannels": e.sourceChannels,
                    "fingerprint": e.fingerprint,
                    "updatedAt": e.updatedAt,
                }
                for e in sorted(entries.values(), key=lambda x: x.authorityId)
            ],
        }
        self._ensure_dirs()
        self.catalogue_path.write_text(
            json.dumps(catalogue, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        return catalogue

    @staticmethod
    def _classification_summary(
        entries: Iterable[TrustedAuthorityEntry],
    ) -> dict[str, dict[str, int]]:
        summary: dict[str, dict[str, int]] = {
            "tier": {},
            "environment": {},
            "sensitivity": {},
            "scope": {},
        }
        for e in entries:
            c = e.classification
            for axis, value in (
                ("tier", c.tier),
                ("environment", c.environment),
                ("sensitivity", c.sensitivity),
                ("scope", c.scope),
            ):
                summary[axis][value] = summary[axis].get(value, 0) + 1
        return summary

    # ---- operations -----------------------------------------------------------
    def add(
        self, entry: TrustedAuthorityEntry, *, actor: str, overwrite: bool = False
    ) -> Path:
        entry.validate()
        existing = self.load()
        if entry.authorityId in existing and not overwrite:
            raise RegistryError(
                f"authorityId '{entry.authorityId}' already exists (use --overwrite to replace)"
            )
        entry.fingerprint = public_key_fingerprint(entry.publicKeyPem)
        now = _now_iso()
        if entry.authorityId in existing:
            entry.createdAt = existing[entry.authorityId].createdAt or now
            entry.createdBy = existing[entry.authorityId].createdBy or actor
            entry.auditTrail = list(existing[entry.authorityId].auditTrail)
            action = "updated"
        else:
            entry.createdAt = now
            entry.createdBy = actor
            action = "created"
        entry.updatedAt = now
        entry.auditTrail.append(
            {
                "at": now,
                "actor": actor,
                "action": action,
                "fingerprint": entry.fingerprint,
            }
        )
        path = self._write_entry(entry)
        self._rebuild_catalogue()
        return path

    def set_enabled(self, authority_id: str, enabled: bool, *, actor: str) -> None:
        entries = self.load()
        if authority_id not in entries:
            raise RegistryError(f"authorityId '{authority_id}' not found")
        entry = entries[authority_id]
        entry.enabled = enabled
        now = _now_iso()
        entry.updatedAt = now
        entry.auditTrail.append(
            {
                "at": now,
                "actor": actor,
                "action": "enabled" if enabled else "disabled",
                "fingerprint": entry.fingerprint,
            }
        )
        self._write_entry(entry)
        self._rebuild_catalogue()

    def validate_all(self) -> list[str]:
        problems: list[str] = []
        for authority_id, entry in self.load().items():
            try:
                entry.validate()
            except RegistryError as exc:
                problems.append(f"{authority_id}: {exc}")
        return problems

    def build_registry(
        self,
        *,
        environment: str | None = None,
        tier: str | None = None,
        tag: str | None = None,
        include_disabled: bool = False,
    ) -> list[dict[str, Any]]:
        """Compile the exact executor registry-json array (fail-closed)."""
        entries = self.load()
        selected: list[TrustedAuthorityEntry] = []
        for entry in sorted(entries.values(), key=lambda x: x.authorityId):
            if not entry.enabled and not include_disabled:
                continue
            if environment and entry.classification.environment != environment:
                continue
            if tier and entry.classification.tier != tier:
                continue
            if tag and tag not in entry.tags:
                continue
            entry.validate()  # refuse to emit anything invalid
            selected.append(entry)
        if not selected:
            raise RegistryError(
                "no authorities matched the filter — registry must be a non-empty array"
            )
        return [e.to_executor_entry() for e in selected]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _read_pem(args: argparse.Namespace) -> str:
    if args.public_key_file:
        return Path(args.public_key_file).read_text(encoding="utf-8")
    if args.public_key_pem:
        return args.public_key_pem
    raise SystemExit("provide --public-key-file or --public-key-pem")


def _actor(args: argparse.Namespace) -> str:
    return (
        args.actor
        or os.environ.get("USERNAME")
        or os.environ.get("USER")
        or getpass.getuser()
    )


def cmd_add(args: argparse.Namespace) -> int:
    lib = RegistryLibrary(args.library)
    entry = TrustedAuthorityEntry(
        authorityId=args.authority_id,
        enabled=not args.disabled,
        roles=[r.strip() for r in args.roles.split(",") if r.strip()],
        sourceChannels=[
            c.strip() for c in args.source_channels.split(",") if c.strip()
        ],
        publicKeyPem=_read_pem(args),
        classification=Classification(
            tier=args.tier,
            environment=args.environment,
            sensitivity=args.sensitivity,
            scope=args.scope,
        ),
        description=args.description or "",
        tags=[t.strip() for t in (args.tags or "").split(",") if t.strip()],
    )
    path = lib.add(entry, actor=_actor(args), overwrite=args.overwrite)
    print(f"registered {entry.authorityId} -> {path}")
    print(f"fingerprint {entry.fingerprint}")
    return 0


def cmd_keygen(args: argparse.Namespace) -> int:
    private_pem, public_pem = generate_rsa_keypair(args.bits)
    pub_path = Path(args.public_out)
    pub_path.parent.mkdir(parents=True, exist_ok=True)
    pub_path.write_text(public_pem, encoding="utf-8")
    print(f"public key  -> {pub_path}")
    if args.private_out:
        priv_path = Path(args.private_out)
        priv_path.parent.mkdir(parents=True, exist_ok=True)
        priv_path.write_text(private_pem, encoding="utf-8")
        try:
            os.chmod(priv_path, 0o600)
        except OSError:
            pass
        print(
            f"private key -> {priv_path}  (PROTECT THIS FILE — it is the signing authority)"
        )
    else:
        print(
            "private key NOT written (pass --private-out to persist; keep it offline/HSM)."
        )
    print(f"fingerprint {public_key_fingerprint(public_pem)}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    lib = RegistryLibrary(args.library)
    entries = lib.load()
    if not entries:
        print("(library is empty)")
        return 0
    for entry in sorted(entries.values(), key=lambda x: x.authorityId):
        c = entry.classification
        state = "enabled " if entry.enabled else "DISABLED"
        tags = ",".join(entry.tags) or "-"
        print(f"[{state}] {entry.authorityId}")
        print(
            f"    class: {c.tier}/{c.environment}/{c.sensitivity} scope={c.scope}  tags: {tags}"
        )
        print(
            f"    roles: {','.join(entry.roles)}  channels: {','.join(entry.sourceChannels)}"
        )
        print(f"    {entry.description or '(no description)'}")
        print(f"    {entry.fingerprint}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    lib = RegistryLibrary(args.library)
    problems = lib.validate_all()
    if problems:
        print("INVALID:")
        for p in problems:
            print(f"  - {p}")
        return 2
    print(f"OK: all {len(lib.load())} authorities valid")
    return 0


@dataclass
class _ResolvedAuthority:
    """A source-agnostic view of an authority (library entry or registry-json row)."""

    enabled: bool
    roles: list[str]
    sourceChannels: list[str]
    publicKeyPem: str


def _load_authorities_for_verify(
    args: argparse.Namespace,
) -> tuple[dict[str, _ResolvedAuthority], str]:
    """Resolve authorities from either an exported registry-json file or the library."""
    if getattr(args, "registry_file", None):
        raw = json.loads(Path(args.registry_file).read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise RegistryError(
                "registry file must be a JSON array of authority entries"
            )
        resolved: dict[str, _ResolvedAuthority] = {}
        for row in raw:
            resolved[str(row.get("authorityId", ""))] = _ResolvedAuthority(
                enabled=bool(row.get("enabled", False)),
                roles=list(row.get("roles", [])),
                sourceChannels=list(row.get("sourceChannels", [])),
                publicKeyPem=str(row.get("publicKeyPem", "")),
            )
        return resolved, f"registry file {args.registry_file}"
    entries = RegistryLibrary(args.library).load()
    resolved = {
        aid: _ResolvedAuthority(
            enabled=e.enabled,
            roles=e.roles,
            sourceChannels=e.sourceChannels,
            publicKeyPem=e.publicKeyPem,
        )
        for aid, e in entries.items()
    }
    return resolved, "library"


def cmd_verify(args: argparse.Namespace) -> int:
    """Validate an externally-supplied envelope against a library or registry authority (READ-ONLY)."""
    authorities, source = _load_authorities_for_verify(args)
    envelope = json.loads(Path(args.envelope_file).read_text(encoding="utf-8"))
    parameters = None
    if args.parameters_file:
        parameters = json.loads(Path(args.parameters_file).read_text(encoding="utf-8"))

    authority_id = args.authority_id or envelope.get("authorityId")
    if not authority_id or authority_id not in authorities:
        print(f"DENIED: authority '{authority_id}' is not in the {source}")
        return 2
    authority = authorities[authority_id]

    # Membership checks mirror the executor's trusted-registry gate.
    if not authority.enabled:
        print(f"DENIED: authority '{authority_id}' is disabled")
        return 2
    if envelope.get("authorityId") != authority_id:
        print("DENIED: envelope authorityId does not match the selected authority")
        return 2
    if envelope.get("authorityRole") not in authority.roles:
        print(
            f"DENIED: authorityRole '{envelope.get('authorityRole')}' not granted to this authority"
        )
        return 2
    if envelope.get("sourceChannel") not in authority.sourceChannels:
        print(
            f"DENIED: sourceChannel '{envelope.get('sourceChannel')}' not permitted for this authority"
        )
        return 2

    allowed, reason = evaluate_envelope(
        envelope,
        authority.publicKeyPem,
        parameters=parameters,
        runbook_id=args.runbook_id,
        correlation_id=args.correlation_id,
    )
    if allowed:
        print(
            f"OK: envelope verifies against '{authority_id}' in the {source} ({reason})"
        )
        print(
            "NOTE: single-use nonce, PNR preflight, receipt signing, and the confirmation phrase are still enforced by the executor at run time."
        )
        return 0
    print(f"DENIED: {reason}")
    return 2


def cmd_enable(args: argparse.Namespace) -> int:
    RegistryLibrary(args.library).set_enabled(
        args.authority_id, True, actor=_actor(args)
    )
    print(f"enabled {args.authority_id}")
    return 0


def cmd_disable(args: argparse.Namespace) -> int:
    RegistryLibrary(args.library).set_enabled(
        args.authority_id, False, actor=_actor(args)
    )
    print(f"disabled {args.authority_id}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    lib = RegistryLibrary(args.library)
    registry = lib.build_registry(
        environment=args.environment,
        tier=args.tier,
        tag=args.tag,
        include_disabled=args.include_disabled,
    )
    text = json.dumps(registry, indent=2) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"wrote {len(registry)} authorities -> {args.out}")
        print(
            "NOTE: provisioning to Key Vault / CSI is a separate governed step; this tool does not push."
        )
    else:
        sys.stdout.write(text)
    return 0


# Fixed provisioning targets for the runbook-executor trusted-authority registry
# (see deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml).
PROVISION_VAULT = "koreconfigsa"
PROVISION_KV_SECRET = "KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON"
PROVISION_NAMESPACE = "korenet-copilot"
PROVISION_K8S_SECRET = "korenet-trusted-authorities"
PROVISION_DEPLOYMENT = "mcp-runbook-executor"
PROVISION_SPC = "deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml"


def _provision_ps1() -> str:
    return f"""#Requires -Version 5.1
<#
  GATED provisioning of the KoreNet trusted-authority registry.
  Generated by trusted_authority_registry.py 'provision'. Review BEFORE running.
  Runs nothing unless you pass -Confirm. No secret material is embedded here;
  the registry JSON is read from the sibling registry-json.json (PUBLIC keys only).
#>
param([switch]$Confirm)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$registry = Join-Path $here 'registry-json.json'
if (-not (Test-Path $registry)) {{ throw "registry-json.json not found next to this script" }}
Write-Host '=== KoreNet trusted-authority registry provisioning (GATED) ==='
Write-Host "  Key Vault secret : {PROVISION_VAULT} / {PROVISION_KV_SECRET}"
Write-Host "  k8s secret       : {PROVISION_NAMESPACE}/{PROVISION_K8S_SECRET} (key registry-json, via CSI)"
Write-Host "  SecretProvider   : {PROVISION_SPC}"
Write-Host "  Deployment       : {PROVISION_DEPLOYMENT}"
if (-not $Confirm) {{
  Write-Host 'DRY-RUN (no changes). Re-run with -Confirm to execute the steps below:' -ForegroundColor Yellow
  Write-Host "  1) az keyvault secret set --vault-name {PROVISION_VAULT} --name {PROVISION_KV_SECRET} --file `"$registry`""
  Write-Host "  2) kubectl apply -f {PROVISION_SPC}"
  Write-Host "  3) (ensure the CSI volume+mount are on the deployment) kubectl -n {PROVISION_NAMESPACE} rollout restart deploy/{PROVISION_DEPLOYMENT}"
  exit 0
}}
Write-Host 'Confirmed. Executing provisioning steps...' -ForegroundColor Green
az keyvault secret set --vault-name {PROVISION_VAULT} --name {PROVISION_KV_SECRET} --file "$registry" | Out-Null
kubectl apply -f {PROVISION_SPC}
kubectl -n {PROVISION_NAMESPACE} rollout restart deploy/{PROVISION_DEPLOYMENT}
Write-Host 'Done. Verify: kubectl -n {PROVISION_NAMESPACE} get secret {PROVISION_K8S_SECRET}' -ForegroundColor Green
"""


def _provision_sh() -> str:
    return f"""#!/usr/bin/env bash
# GATED provisioning of the KoreNet trusted-authority registry.
# Generated by trusted_authority_registry.py 'provision'. Review BEFORE running.
# Runs nothing unless invoked with --confirm. PUBLIC keys only; no secret material here.
set -euo pipefail
HERE="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
REGISTRY="$HERE/registry-json.json"
[ -f "$REGISTRY" ] || {{ echo "registry-json.json not found next to this script" >&2; exit 1; }}
echo '=== KoreNet trusted-authority registry provisioning (GATED) ==='
echo "  Key Vault secret : {PROVISION_VAULT} / {PROVISION_KV_SECRET}"
echo "  k8s secret       : {PROVISION_NAMESPACE}/{PROVISION_K8S_SECRET} (key registry-json, via CSI)"
echo "  SecretProvider   : {PROVISION_SPC}"
echo "  Deployment       : {PROVISION_DEPLOYMENT}"
if [ "${{1:-}}" != "--confirm" ]; then
  echo 'DRY-RUN (no changes). Re-run with --confirm to execute:'
  echo "  1) az keyvault secret set --vault-name {PROVISION_VAULT} --name {PROVISION_KV_SECRET} --file \\"$REGISTRY\\""
  echo "  2) kubectl apply -f {PROVISION_SPC}"
  echo "  3) kubectl -n {PROVISION_NAMESPACE} rollout restart deploy/{PROVISION_DEPLOYMENT}"
  exit 0
fi
echo 'Confirmed. Executing provisioning steps...'
az keyvault secret set --vault-name {PROVISION_VAULT} --name {PROVISION_KV_SECRET} --file "$REGISTRY" >/dev/null
kubectl apply -f {PROVISION_SPC}
kubectl -n {PROVISION_NAMESPACE} rollout restart deploy/{PROVISION_DEPLOYMENT}
echo 'Done. Verify: kubectl -n {PROVISION_NAMESPACE} get secret {PROVISION_K8S_SECRET}'
"""


def cmd_provision(args: argparse.Namespace) -> int:
    """Emit a GATED provisioning bundle. Never pushes to Key Vault or the cluster."""
    lib = RegistryLibrary(args.library)
    registry = lib.build_registry(
        environment=args.environment,
        tier=args.tier,
        tag=args.tag,
        include_disabled=args.include_disabled,
    )
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    registry_path = out_dir / "registry-json.json"
    registry_path.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    (out_dir / "provision.ps1").write_text(_provision_ps1(), encoding="utf-8")
    sh_path = out_dir / "provision.sh"
    sh_path.write_text(_provision_sh(), encoding="utf-8")
    try:
        os.chmod(sh_path, 0o755)
    except OSError:
        pass
    print(f"provisioning bundle -> {out_dir}")
    print(f"  registry-json.json  ({len(registry)} authorities, public keys only)")
    print(
        "  provision.ps1 / provision.sh  (DRY-RUN by default; pass -Confirm/--confirm to execute)"
    )
    print(
        f"NOTE: this tool wrote artifacts ONLY. Provisioning to Key Vault "
        f"({PROVISION_VAULT}/{PROVISION_KV_SECRET}) and rolling {PROVISION_DEPLOYMENT} "
        "remains a governed, human-run step."
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trusted_authority_registry",
        description="KoreNet trusted-authority register library",
    )
    parser.add_argument(
        "--library", default=str(DEFAULT_LIBRARY_DIR), help="library directory"
    )
    parser.add_argument(
        "--actor", help="operator identity for the audit trail (default: OS user)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="register a trusted authority (public key only)")
    p_add.add_argument("--authority-id", required=True)
    p_add.add_argument("--roles", required=True, help="comma-separated roles")
    p_add.add_argument(
        "--source-channels", required=True, help="comma-separated source channels"
    )
    p_add.add_argument("--tier", required=True, choices=CLASSIFICATION_TIERS)
    p_add.add_argument(
        "--environment", required=True, choices=CLASSIFICATION_ENVIRONMENTS
    )
    p_add.add_argument(
        "--sensitivity", required=True, choices=CLASSIFICATION_SENSITIVITIES
    )
    p_add.add_argument("--scope", default="global")
    p_add.add_argument("--description", default="")
    p_add.add_argument("--tags", default="", help="comma-separated meta tags")
    p_add.add_argument("--public-key-file")
    p_add.add_argument("--public-key-pem")
    p_add.add_argument(
        "--disabled", action="store_true", help="register but leave disabled"
    )
    p_add.add_argument("--overwrite", action="store_true")
    p_add.set_defaults(func=cmd_add)

    p_keygen = sub.add_parser(
        "keygen",
        help="generate an RSA keypair (public for registry; keep private offline)",
    )
    p_keygen.add_argument("--bits", type=int, default=4096)
    p_keygen.add_argument("--public-out", required=True)
    p_keygen.add_argument("--private-out")
    p_keygen.set_defaults(func=cmd_keygen)

    p_list = sub.add_parser("list", help="list the catalogued library")
    p_list.set_defaults(func=cmd_list)

    p_validate = sub.add_parser(
        "validate", help="validate every entry against the executor contract"
    )
    p_validate.set_defaults(func=cmd_validate)

    p_verify = sub.add_parser(
        "verify",
        help="verify an externally-supplied approval envelope against a library authority",
    )
    p_verify.add_argument(
        "--envelope-file", required=True, help="path to the signed envelope JSON"
    )
    p_verify.add_argument(
        "--authority-id",
        help="authority to check against (default: envelope.authorityId)",
    )
    p_verify.add_argument(
        "--parameters-file", help="optional parameters JSON to match parametersSha256"
    )
    p_verify.add_argument(
        "--runbook-id", help="optional expected runbookId context binding"
    )
    p_verify.add_argument(
        "--correlation-id", help="optional expected correlationId context binding"
    )
    p_verify.add_argument(
        "--registry-file",
        help="verify against an exported registry-json array instead of the library (for CI)",
    )
    p_verify.set_defaults(func=cmd_verify)

    p_enable = sub.add_parser("enable", help="enable an authority")
    p_enable.add_argument("--authority-id", required=True)
    p_enable.set_defaults(func=cmd_enable)

    p_disable = sub.add_parser("disable", help="disable an authority")
    p_disable.add_argument("--authority-id", required=True)
    p_disable.set_defaults(func=cmd_disable)

    p_build = sub.add_parser(
        "build", help="compile the executor registry-json (fail-closed)"
    )
    p_build.add_argument("--environment", choices=CLASSIFICATION_ENVIRONMENTS)
    p_build.add_argument("--tier", choices=CLASSIFICATION_TIERS)
    p_build.add_argument("--tag")
    p_build.add_argument("--include-disabled", action="store_true")
    p_build.add_argument("--out")
    p_build.set_defaults(func=cmd_build)

    p_provision = sub.add_parser(
        "provision",
        help="emit a GATED provisioning bundle (registry-json + az/kubectl scripts; no auto-push)",
    )
    p_provision.add_argument(
        "--out-dir", required=True, help="directory for the provisioning bundle"
    )
    p_provision.add_argument("--environment", choices=CLASSIFICATION_ENVIRONMENTS)
    p_provision.add_argument("--tier", choices=CLASSIFICATION_TIERS)
    p_provision.add_argument("--tag")
    p_provision.add_argument("--include-disabled", action="store_true")
    p_provision.set_defaults(func=cmd_provision)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (RegistryError, ApprovalSigningError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
