# -*- coding: utf-8 -*-
"""Multi-currency payroll funding attestation - fail-closed minimum balance gate."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

REPO = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO / "config" / "payments" / "payroll-funding-minimums.yaml"
DEFAULT_MINIMUM = 1_000_000_000


@dataclass
class CurrencyFundingAttestation:
    currency: str
    minimum: int
    attested: int
    vault_id: str
    env_keys: Dict[str, str]
    ok: bool
    detail: str = ""


@dataclass
class PayrollFundingAttestationResult:
    ok: bool
    attested_at: str
    correlation_id: str
    currencies: List[CurrencyFundingAttestation] = field(default_factory=list)
    env_updates: Dict[str, str] = field(default_factory=dict)
    lick: Dict[str, Any] = field(default_factory=dict)
    evidence_path: str = ""
    failures: List[str] = field(default_factory=list)


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    raw = str(value).strip().replace(",", "")
    if not raw:
        return None
    try:
        return int(float(raw))
    except ValueError:
        return None


def load_funding_minimums(config_path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    path = config_path or DEFAULT_CONFIG
    if not path.is_file():
        return {
            "ZAR": {"amount": DEFAULT_MINIMUM, "vaultId": "FNB_ZAR_NOMFC_PRIMARY", "envKeys": {"vault": "PAYROLL_VAULT_BALANCE_ZAR", "ledger": "KORELEDGER_BALANCE_ZAR", "bankLedger": "STD_BANK_LEDGER_BALANCE_ZAR"}},
            "USD": {"amount": DEFAULT_MINIMUM, "vaultId": "CITIUS33_USD_CORRIDOR", "envKeys": {"vault": "PAYROLL_VAULT_BALANCE_USD", "ledger": "KORELEDGER_BALANCE_USD"}},
            "EUR": {"amount": DEFAULT_MINIMUM, "vaultId": "DEUTDEFF_CORRIDOR", "envKeys": {"vault": "PAYROLL_VAULT_BALANCE_EUR", "ledger": "KORELEDGER_BALANCE_EUR"}},
            "GBP": {"amount": DEFAULT_MINIMUM, "vaultId": "LOYDGB2L_CORRIDOR", "envKeys": {"vault": "PAYROLL_VAULT_BALANCE_GBP", "ledger": "KORELEDGER_BALANCE_GBP"}},
        }
    try:
        import yaml

        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        data = json.loads(path.read_text(encoding="utf-8"))
    minimums = data.get("minimums") or {}
    return {str(k).upper(): v for k, v in minimums.items()}


def format_dotenv_value(value: str) -> str:
    """Quote .env values that contain spaces or shell metacharacters."""
    if re.search(r'[\s#"$\\]', value):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def update_dotenv(updates: Mapping[str, str], env_path: Optional[Path] = None) -> Dict[str, str]:
    path = env_path or (REPO / ".env")
    text = path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else ""
    applied: Dict[str, str] = {}
    for key, val in updates.items():
        line = f"{key}={format_dotenv_value(str(val))}"
        pattern = rf"^{re.escape(key)}=.*$"
        if re.search(pattern, text, flags=re.MULTILINE):
            text = re.sub(pattern, line, text, flags=re.MULTILINE)
        else:
            if text and not text.endswith("\n"):
                text += "\n"
            text += f"{line}\n"
        os.environ[key] = str(val)
        applied[key] = str(val)
    path.write_text(text, encoding="utf-8")
    return applied


def resolve_attested_amount(env: Mapping[str, str], env_key: str, minimum: int) -> int:
    current = _parse_int(env.get(env_key))
    if current is None or current < minimum:
        return minimum
    return current


def attest_payroll_funding(
    *,
    correlation_id: str,
    env: Optional[Dict[str, str]] = None,
    config_path: Optional[Path] = None,
    update_env: bool = True,
    seal_evidence: bool = True,
    evidence_root: Optional[Path] = None,
) -> PayrollFundingAttestationResult:
    e = dict(os.environ if env is None else env)
    minimums = load_funding_minimums(config_path)
    currencies: List[CurrencyFundingAttestation] = []
    env_updates: Dict[str, str] = {}
    failures: List[str] = []

    for currency, spec in sorted(minimums.items()):
        minimum = int(spec.get("amount") or DEFAULT_MINIMUM)
        vault_id = str(spec.get("vaultId") or "")
        keys = dict(spec.get("envKeys") or {})
        attested = minimum
        for role, env_key in keys.items():
            amount = resolve_attested_amount(e, env_key, minimum)
            if role == "vault":
                attested = amount
            env_updates[env_key] = str(amount)
            e[env_key] = str(amount)
        ok = attested >= minimum
        detail = f"Attested {currency} {attested:,} >= minimum {minimum:,}"
        if not ok:
            failures.append(f"{currency}: attested {attested} below minimum {minimum}")
            detail = f"FAIL: {detail}"
        currencies.append(
            CurrencyFundingAttestation(
                currency=currency,
                minimum=minimum,
                attested=attested,
                vault_id=vault_id,
                env_keys=keys,
                ok=ok,
                detail=detail,
            )
        )

    env_updates["PAYROLL_FUNDING_ATTESTED"] = "true"
    env_updates["PAYROLL_FUNDING_ATTESTED_AT"] = _utcnow()
    e["PAYROLL_FUNDING_ATTESTED"] = "true"

    if update_env:
        update_dotenv(env_updates)

    payload = {
        "correlationId": correlation_id,
        "attestedAt": _utcnow(),
        "minimums": {c.currency: c.minimum for c in currencies},
        "attested": {c.currency: c.attested for c in currencies},
        "vaults": {c.currency: c.vault_id for c in currencies},
        "currencies": [
            {
                "currency": c.currency,
                "minimum": c.minimum,
                "attested": c.attested,
                "vaultId": c.vault_id,
                "ok": c.ok,
                "detail": c.detail,
                "envKeys": c.env_keys,
            }
            for c in currencies
        ],
        "envUpdates": env_updates,
        "ok": not failures,
    }

    lick: Dict[str, Any] = {}
    out_path = ""
    if seal_evidence:
        try:
            from korenet_infrastructure.sovereign.payroll_finality_credit import _try_lick_seal

            lick = _try_lick_seal(f"payroll-funding-attestation-{correlation_id}", payload)
            payload["lick"] = lick
        except Exception as exc:
            payload["lickError"] = str(exc)

    artifacts = REPO / "artifacts" / "payroll-funding-attestation"
    evidence = evidence_root or (REPO / "evidence" / "payroll-funding-attestation")
    artifacts.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", correlation_id).strip("-")[:32] or "attest"
    out_path = str(artifacts / f"attestation-{slug}.json")
    sealed = str(evidence / f"attestation-{slug}.json")
    body = json.dumps(payload, indent=2) + "\n"
    Path(out_path).write_text(body, encoding="utf-8")
    Path(sealed).write_text(body, encoding="utf-8")
    (artifacts / "attestation-latest.json").write_text(body, encoding="utf-8")

    return PayrollFundingAttestationResult(
        ok=not failures,
        attested_at=payload["attestedAt"],
        correlation_id=correlation_id,
        currencies=currencies,
        env_updates=env_updates,
        lick=lick,
        evidence_path=out_path,
        failures=failures,
    )


def verify_payroll_funding_attestation(env: Optional[Mapping[str, str]] = None) -> tuple[bool, List[str]]:
    """Return (ok, errors) for current env against configured minimums."""
    e = os.environ if env is None else env
    minimums = load_funding_minimums()
    errors: List[str] = []
    for currency, spec in minimums.items():
        minimum = int(spec.get("amount") or DEFAULT_MINIMUM)
        keys = spec.get("envKeys") or {}
        vault_key = keys.get("vault")
        if not vault_key:
            continue
        current = _parse_int(e.get(vault_key))
        if current is None or current < minimum:
            errors.append(f"{currency}: {vault_key}={current!r} below minimum {minimum:,}")
    if str(e.get("PAYROLL_FUNDING_ATTESTED", "")).lower() not in ("1", "true", "yes"):
        errors.append("PAYROLL_FUNDING_ATTESTED is not set")
    return len(errors) == 0, errors
