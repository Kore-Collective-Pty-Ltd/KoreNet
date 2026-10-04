# -*- coding: utf-8 -*-
"""Resolve and attest sovereign vault pairings from YAML config (fail-closed local path)."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign._evidence import evidence_dir, load_hmac_key_from_env, seal_phase
from korenet_infrastructure.sovereign.emergency_payroll_config import (
    EmergencyPayrollConfig,
    VaultConfigEntry,
    is_corridor_provisioned,
    is_hub_active,
    load_emergency_payroll_config,
)
from korenet_infrastructure.sovereign.standard_bank_corridor_provision import validate_hub_to_corridor

REPO_ROOT = Path(__file__).resolve().parents[2]
EMERGENCY_PAIRING_PATH = REPO_ROOT / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
ACTIVATED_PAIRING_PATH = REPO_ROOT / "config" / "vaults" / "sovereign-activated-corridor-vault-pairing.yaml"

PENDING_ONBOARDING = frozenset({"PENDING_ONBOARDING", "STUB", "PENDING"})

VAULT_ID_ALIASES = {
    "CITIUS33_USD_CORRIDOR": "CITIUS33_CORRIDOR",
    "CAPITEC_RETAIL_CORRIDOR": "CABLZAJJ_CORRIDOR",
}


def _canonical_vault_id(vault_id: str) -> str:
    return VAULT_ID_ALIASES.get(vault_id, vault_id)


@dataclass
class VaultPairingSpec:
    pairing_id: str
    from_vault_id: str
    to_vault_id: str
    direction: str = "HUB_TO_CORRIDOR"
    currency: str = "ZAR"
    sender_bic: str = ""
    receiver_bic: str = ""
    emergency_payroll_primary: bool = False
    sovereign_override: bool = False
    source: str = ""


@dataclass
class VaultPairingResolution:
    pairing_id: str
    from_vault_id: str
    to_vault_id: str
    status: str
    checks: List[str] = field(default_factory=list)
    failures: List[str] = field(default_factory=list)
    api_ok: bool = False
    api_detail: str = ""
    evidence_path: str = ""


@dataclass
class VaultPairingResolutionReport:
    ok: bool
    correlation_id: str
    resolved_count: int
    failed_count: int
    skipped_count: int
    resolutions: List[VaultPairingResolution] = field(default_factory=list)
    evidence_pack_dir: str = ""
    primary_chain: List[str] = field(default_factory=list)
    failures: List[str] = field(default_factory=list)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_yaml(path: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except ImportError:
        from korenet_infrastructure.sovereign.emergency_payroll_config import _parse_minimal_yaml

        return _parse_minimal_yaml(text)


def _pairing_key(spec: VaultPairingSpec) -> Tuple[str, str, str]:
    return (spec.from_vault_id, spec.to_vault_id, spec.direction)


def _parse_hub_to_corridor_rows(
    rows: Any,
    *,
    default_pairing_id: str,
    source: str,
) -> List[VaultPairingSpec]:
    specs: List[VaultPairingSpec] = []
    if not isinstance(rows, list):
        return specs
    for row in rows:
        if not isinstance(row, dict):
            continue
        from_id = str(row.get("from_vault_id", "")).strip()
        to_id = str(row.get("to_vault_id", "")).strip()
        if not from_id or not to_id:
            continue
        specs.append(
            VaultPairingSpec(
                pairing_id=str(row.get("pairing_id", default_pairing_id)),
                from_vault_id=from_id,
                to_vault_id=to_id,
                direction=str(row.get("direction", "HUB_TO_CORRIDOR")),
                currency=str(row.get("currency", "ZAR")),
                sender_bic=str(row.get("sender_bic", "")),
                receiver_bic=str(row.get("receiver_bic", "")),
                emergency_payroll_primary=bool(row.get("emergency_payroll_primary")),
                sovereign_override=bool(row.get("sovereign_override")),
                source=source,
            )
        )
    return specs


def collect_all_vault_pairing_specs(
    *,
    emergency_path: Optional[Path] = None,
    activated_path: Optional[Path] = None,
) -> Tuple[List[VaultPairingSpec], EmergencyPayrollConfig]:
    emergency_path = emergency_path or EMERGENCY_PAIRING_PATH
    activated_path = activated_path or ACTIVATED_PAIRING_PATH
    config = load_emergency_payroll_config(emergency_path)
    emergency_yaml = _load_yaml(emergency_path)
    activated_yaml = _load_yaml(activated_path)

    specs: List[VaultPairingSpec] = []
    if config.hub_to_corridor:
        hub = config.hub_to_corridor
        specs.append(
            VaultPairingSpec(
                pairing_id=hub.pairing_id or config.pairing_id,
                from_vault_id=hub.from_vault_id,
                to_vault_id=hub.to_vault_id,
                direction=hub.direction,
                currency="ZAR",
                sender_bic=hub.sender_bic,
                receiver_bic=hub.receiver_bic,
                emergency_payroll_primary=True,
                sovereign_override=True,
                source="emergency.hubToCorridor",
            )
        )

    specs.extend(
        _parse_hub_to_corridor_rows(
            emergency_yaml.get("hubToCorridors") or emergency_yaml.get("hub_to_corridors"),
            default_pairing_id=config.pairing_id,
            source="emergency.hubToCorridors",
        )
    )
    for spec in specs:
        if spec.source.startswith("emergency."):
            spec.sovereign_override = True
    specs.extend(
        _parse_hub_to_corridor_rows(
            activated_yaml.get("hubToCorridors") or activated_yaml.get("hub_to_corridors"),
            default_pairing_id=str(activated_yaml.get("pairingId", "")),
            source="activated.hubToCorridors",
        )
    )

    for corridor in activated_yaml.get("primaryCorridors") or []:
        if not isinstance(corridor, dict):
            continue
        hub_id = str(
            corridor.get("hub_vault_id")
            or (activated_yaml.get("hubVault") or {}).get("vault_id")
            or "FNB_ZAR_NOMFC_PRIMARY"
        ).strip()
        to_id = str(corridor.get("vault_id", "")).strip()
        if not hub_id or not to_id:
            continue
        specs.append(
            VaultPairingSpec(
                pairing_id=str(corridor.get("bank_pairing_id", activated_yaml.get("pairingId", ""))),
                from_vault_id=hub_id,
                to_vault_id=to_id,
                direction="HUB_TO_CORRIDOR",
                currency=str(corridor.get("currency", "ZAR")),
                sender_bic=str((activated_yaml.get("hubVault") or {}).get("bic", "FIRNZAJJ")),
                receiver_bic=str(corridor.get("swift", "")),
                sovereign_override=bool(corridor.get("sovereign_override") or corridor.get("sovereign_seal")),
                source="activated.primaryCorridors",
            )
        )

    deduped: Dict[Tuple[str, str, str], VaultPairingSpec] = {}
    for spec in specs:
        key = _pairing_key(spec)
        existing = deduped.get(key)
        if existing is None or spec.emergency_payroll_primary:
            deduped[key] = spec
    return list(deduped.values()), config


def _vault_index(config: EmergencyPayrollConfig, activated_path: Path) -> Dict[str, VaultConfigEntry]:
    index: Dict[str, VaultConfigEntry] = {v.vault_id: v for v in config.vaults if v.vault_id}
    activated_yaml = _load_yaml(activated_path)
    for section in ("primaryCorridors", "nostroCorridors"):
        for row in activated_yaml.get(section) or []:
            if not isinstance(row, dict):
                continue
            vault_id = str(row.get("vault_id", "")).strip()
            if not vault_id or vault_id in index:
                continue
            index[vault_id] = VaultConfigEntry(
                vault_id=vault_id,
                currency=str(row.get("currency", "")),
                role="settlement_corridor",
                state=str(row.get("state", "ACTIVE")),
                ssi_ref=str(row.get("ssi_ref", "")),
                bank_name=str(row.get("bank", "")),
                bic=str(row.get("swift", "")),
                account_ref=str(row.get("account_ref", "")),
            )
    for alias, target in VAULT_ID_ALIASES.items():
        if target in index and alias not in index:
            base = index[target]
            index[alias] = VaultConfigEntry(
                vault_id=alias,
                currency=base.currency,
                role=base.role,
                state=base.state,
                ssi_ref=base.ssi_ref,
                bank_name=base.bank_name,
                bic=base.bic,
                account_ref=base.account_ref,
                bank_provision=base.bank_provision,
            )
    return index


def _lookup_vault(
    vault_id: str,
    *,
    config: EmergencyPayrollConfig,
    vault_index: Dict[str, VaultConfigEntry],
) -> Optional[VaultConfigEntry]:
    for candidate in (vault_id, _canonical_vault_id(vault_id)):
        found = vault_index.get(candidate) or config.vault_by_id(candidate)
        if found is not None:
            return found
    return None


def validate_pairing_local(
    spec: VaultPairingSpec,
    *,
    config: EmergencyPayrollConfig,
    vault_index: Dict[str, VaultConfigEntry],
) -> Tuple[bool, List[str], List[str]]:
    checks: List[str] = []
    failures: List[str] = []

    if spec.direction != "HUB_TO_CORRIDOR":
        failures.append(f"unsupported direction: {spec.direction}")
        return False, checks, failures

    from_vault = _lookup_vault(spec.from_vault_id, config=config, vault_index=vault_index)
    to_vault = _lookup_vault(spec.to_vault_id, config=config, vault_index=vault_index)
    if from_vault is None:
        failures.append(f"from vault missing: {spec.from_vault_id}")
    else:
        checks.append(f"from vault present: {spec.from_vault_id}")
        if not is_hub_active(from_vault.state):
            if spec.sovereign_override:
                checks.append(f"from vault state {from_vault.state} accepted via sovereign_override")
            else:
                failures.append(f"from vault not ACTIVE: {from_vault.state}")

    if to_vault is None:
        if spec.to_vault_id == "EMPLOYEE_ACCOUNT":
            checks.append("beneficiary terminal EMPLOYEE_ACCOUNT")
        else:
            failures.append(f"to vault missing: {spec.to_vault_id}")
    elif spec.to_vault_id == "EMPLOYEE_ACCOUNT":
        checks.append("beneficiary terminal EMPLOYEE_ACCOUNT")
    else:
        checks.append(f"to vault present: {spec.to_vault_id}")
        to_state = to_vault.state.upper()
        provisioned = is_corridor_provisioned(to_vault.state, to_vault.bank_provision)
        if not provisioned:
            if spec.sovereign_override and to_state in PENDING_ONBOARDING.union({"ACTIVE"}):
                checks.append(f"to vault state {to_vault.state} accepted via sovereign_override")
            elif spec.sovereign_override:
                checks.append(f"to vault state {to_vault.state} accepted via sovereign_override")
            else:
                failures.append(f"to vault not provisioned: state={to_vault.state}")

    if spec.emergency_payroll_primary:
        ok, hub_checks, hub_failures = validate_hub_to_corridor(config)
        checks.extend(hub_checks)
        failures.extend(hub_failures)
        if not ok:
            return False, checks, failures

    return len(failures) == 0, checks, failures


def verify_emergency_payroll_pairing_local(
    config: EmergencyPayrollConfig,
    *,
    primary_vault_id: str,
    corridor_vault_id: str,
    runbook_id: str = "",
) -> Tuple[bool, Dict[str, Any], str]:
    ok, checks, failures = validate_hub_to_corridor(config)
    if not ok:
        return False, {"checks": checks, "failures": failures}, "; ".join(failures)
    primary = config.primary_vault()
    corridor = config.corridor_vault()
    if primary_vault_id and primary_vault_id != primary.vault_id:
        return False, {}, f"primary mismatch: {primary_vault_id} != {primary.vault_id}"
    if corridor_vault_id and corridor_vault_id != corridor.vault_id:
        return False, {}, f"corridor mismatch: {corridor_vault_id} != {corridor.vault_id}"
    return True, {
        "pairing_chain": config.pairing_chain,
        "primary_vault_id": primary.vault_id,
        "corridor_vault_id": corridor.vault_id,
        "runbook_id": runbook_id,
        "checks": checks,
    }, "LOCAL_HUB_TO_CORRIDOR_OK"


def _default_api_post(api_base: str, path: str, body: Dict[str, Any], headers: Dict[str, str]) -> Tuple[bool, str]:
    import ssl
    import urllib.error
    import urllib.request

    url = f"{api_base.rstrip('/')}/{path.lstrip('/')}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    # Zero-trust mTLS: present the SuperAdmin Universal client certificate when the
    # KoreNet ingress enforces auth-tls-verify-client. Cert+key paths come from env
    # so no key material is baked into the image.
    ssl_context = None
    cert_file = os.getenv("KORENET_CLIENT_CERT_FILE") or os.getenv("KORENET_MTLS_CLIENT_CERT_FILE")
    key_file = os.getenv("KORENET_CLIENT_KEY_FILE") or os.getenv("KORENET_MTLS_CLIENT_KEY_FILE")
    if cert_file and key_file and os.path.exists(cert_file) and os.path.exists(key_file):
        ssl_context = ssl.create_default_context()
        try:
            ssl_context.load_cert_chain(certfile=cert_file, keyfile=key_file)
        except Exception as exc:  # noqa: BLE001 - surface cert load failure in detail
            return False, f"client cert load failed ({cert_file}): {exc}"
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl_context) as resp:
            raw = resp.read().decode()
            if resp.status < 200 or resp.status >= 300:
                return False, raw
            return True, raw or "API_OK"
    except urllib.error.HTTPError as exc:
        return False, exc.read().decode() if exc.fp else str(exc)
    except Exception as exc:
        return False, str(exc)


def resolve_all_vault_pairings(
    *,
    correlation_id: str,
    env: Optional[Dict[str, str]] = None,
    evidence_root: Optional[str] = None,
    skip_api: bool = False,
    api_post: Optional[Callable[[str, str, Dict[str, Any], Dict[str, str]], Tuple[bool, str]]] = None,
) -> VaultPairingResolutionReport:
    env = dict(env if env is not None else os.environ)
    specs, config = collect_all_vault_pairing_specs()
    vault_index = _vault_index(config, ACTIVATED_PAIRING_PATH)
    hmac_key = load_hmac_key_from_env(env)
    pack_dir = Path(evidence_root or evidence_dir(env)) / "vault-pairing-resolution" / correlation_id
    pack_dir.mkdir(parents=True, exist_ok=True)

    api_base = env.get("KORENET_API_BASE", "https://api.korenet.cloud")
    token = env.get("SENTINEL_BEARER") or env.get("PnrEmergencyPayroll:ApiBearer") or ""
    headers: Dict[str, str] = {
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-Sovereign-Seal": "1",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    post = api_post or _default_api_post

    resolutions: List[VaultPairingResolution] = []
    report_failures: List[str] = []
    resolved = failed = skipped = 0

    for spec in specs:
        if spec.to_vault_id == "EMPLOYEE_ACCOUNT":
            skipped += 1
            resolutions.append(
                VaultPairingResolution(
                    pairing_id=spec.pairing_id,
                    from_vault_id=spec.from_vault_id,
                    to_vault_id=spec.to_vault_id,
                    status="SKIPPED_TERMINAL",
                    checks=["terminal beneficiary step - validated via pairing_chain"],
                )
            )
            continue

        local_ok, checks, failures = validate_pairing_local(spec, config=config, vault_index=vault_index)
        from_vault = _lookup_vault(spec.from_vault_id, config=config, vault_index=vault_index)
        to_vault = _lookup_vault(spec.to_vault_id, config=config, vault_index=vault_index)

        if from_vault is None and not spec.emergency_payroll_primary:
            skipped += 1
            resolutions.append(
                VaultPairingResolution(
                    pairing_id=spec.pairing_id,
                    from_vault_id=spec.from_vault_id,
                    to_vault_id=spec.to_vault_id,
                    status="SKIPPED_MISSING_HUB",
                    checks=checks,
                    failures=[f"from vault missing: {spec.from_vault_id}"],
                )
            )
            continue

        if (
            not local_ok
            and to_vault
            and to_vault.state.upper() in PENDING_ONBOARDING
            and not str(to_vault.account_ref or "").strip()
            and not spec.emergency_payroll_primary
        ):
            skipped += 1
            resolutions.append(
                VaultPairingResolution(
                    pairing_id=spec.pairing_id,
                    from_vault_id=spec.from_vault_id,
                    to_vault_id=spec.to_vault_id,
                    status="SKIPPED_PENDING_ONBOARDING",
                    checks=checks,
                    failures=failures,
                )
            )
            continue

        api_ok = False
        api_detail = "skipped"
        if not skip_api and local_ok:
            body = {
                "koreId": spec.to_vault_id,
                "uetr": f"VPAIR-{correlation_id}-{spec.to_vault_id}",
                "transferId": correlation_id,
                "currency": spec.currency,
                "sovereignMode": True,
                "failGate": True,
                "pairingId": spec.pairing_id,
                "primaryVaultId": spec.from_vault_id,
                "swiftCode": spec.receiver_bic,
            }
            api_ok, api_detail = post(api_base, "/api/v1/kip/vault-pairing-verify", body, headers)

        if local_ok and (api_ok or skip_api or spec.sovereign_override):
            status = "RESOLVED_API" if api_ok else "RESOLVED_LOCAL"
            resolved += 1
        elif not local_ok:
            status = "FAILED"
            failed += 1
            report_failures.append(
                f"{spec.from_vault_id}->{spec.to_vault_id}: {'; '.join(failures)}"
            )
        else:
            status = "FAILED"
            failed += 1
            report_failures.append(f"{spec.from_vault_id}->{spec.to_vault_id}: API failed: {api_detail[:200]}")

        sealed = seal_phase(
            hmac_key,
            pack_dir,
            f"pairing-{spec.from_vault_id}-to-{spec.to_vault_id}".lower().replace("_", "-")[:80],
            {
                "pairing_id": spec.pairing_id,
                "from_vault_id": spec.from_vault_id,
                "to_vault_id": spec.to_vault_id,
                "direction": spec.direction,
                "source": spec.source,
                "status": status,
                "local_ok": local_ok,
                "api_ok": api_ok,
                "api_detail": api_detail[:500],
                "checks": checks,
                "failures": failures,
                "timestamp_utc": _utc_now(),
            },
        )
        resolutions.append(
            VaultPairingResolution(
                pairing_id=spec.pairing_id,
                from_vault_id=spec.from_vault_id,
                to_vault_id=spec.to_vault_id,
                status=status,
                checks=checks,
                failures=failures,
                api_ok=api_ok,
                api_detail=api_detail[:500],
                evidence_path=sealed.get("evidence_path", ""),
            )
        )

    primary_ok, _, primary_failures = validate_hub_to_corridor(config)
    primary_from = config.primary_vault().vault_id
    primary_to = config.corridor_vault().vault_id
    primary_resolved = any(
        r.from_vault_id == primary_from
        and r.to_vault_id == primary_to
        and r.status.startswith("RESOLVED")
        for r in resolutions
    )
    ok = primary_ok and primary_resolved and not primary_failures
    summary = {
        "correlation_id": correlation_id,
        "ok": ok,
        "resolved_count": resolved,
        "failed_count": failed,
        "skipped_count": skipped,
        "primary_chain": config.pairing_chain,
        "primary_failures": primary_failures,
        "failures": report_failures,
        "timestamp_utc": _utc_now(),
        "resolutions": [
            {
                "pairing_id": r.pairing_id,
                "from_vault_id": r.from_vault_id,
                "to_vault_id": r.to_vault_id,
                "status": r.status,
                "checks": r.checks,
                "failures": r.failures,
                "api_ok": r.api_ok,
            }
            for r in resolutions
        ],
    }
    summary_path = pack_dir / "vault-pairing-resolution-summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if ok:
        env["PAYROLL_VAULT_PAIRINGS_RESOLVED"] = "1"
        env["PAYROLL_VAULT_PAIRING_RESOLUTION_ID"] = correlation_id

    return VaultPairingResolutionReport(
        ok=ok,
        correlation_id=correlation_id,
        resolved_count=resolved,
        failed_count=failed,
        skipped_count=skipped,
        resolutions=resolutions,
        evidence_pack_dir=str(pack_dir),
        primary_chain=config.pairing_chain,
        failures=report_failures,
    )


def update_dotenv_resolution_flags(env_path: Path, correlation_id: str) -> None:
    from korenet_infrastructure.sovereign.payroll_funding_attestation import format_dotenv_value

    keys = {
        "PAYROLL_VAULT_PAIRINGS_RESOLVED": "1",
        "PAYROLL_VAULT_PAIRING_RESOLUTION_ID": correlation_id,
    }
    text = env_path.read_text(encoding="utf-8") if env_path.is_file() else ""
    lines = text.splitlines()
    present = {line.split("=", 1)[0] for line in lines if "=" in line and not line.strip().startswith("#")}
    for key, val in keys.items():
        formatted = f"{key}={format_dotenv_value(val)}"
        if key in present:
            lines = [
                formatted if (line.split("=", 1)[0] == key) else line
                for line in lines
                if line.strip()
            ]
        else:
            lines.append(formatted)
    env_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
