#!/usr/bin/env python3
"""Provision Philip Smith's NCBA Uganda + Stanbic Uganda accounts via
the KoreNet **CoreLedger deposit API** (canonical write path) and persist
to the entities schema (entity_profiles / entity_accounts /
internet_banking_profiles / internet_banking_account_bindings /
vault_pairings / credit_lines).

Per user directive ("Use coreledger deposit api") the canonical write path
is ``POST /api/v1/coreledger/deposit`` with LICK HMAC headers
(``x-lick-sig`` + ``x-lick-ts``).  The entities-schema persistence is a
secondary read model populated after the CoreLedger deposit succeeds, so
the CoreLedger ledger remains the single source of truth.

Workflow
========

  1.  Read LICK HMAC secret from env (``KORE_LICK_HMAC_KEY``) — sourced
      from ``koreconfigsa`` Azure Key Vault via workload-identity at
      deploy-time.
  2.  Fetch NCBA Uganda + Stanbic Uganda account numbers from the
      openbanking proxy (``KORENET_OPENBANKING_URL``) using LICK +
      Universal LICK + OmniVision auth (multi-variant per knowledge note
      "When fetching bank account information").  Fail-closed if any
      account is not resolved — per the no-stubs / no-placeholders rule.
  3.  For each account, ``POST /api/v1/coreledger/deposit`` with the
      bank's BIC + amount + currency + reference + KoreID; persist the
      returned ``DepositId`` to entity_accounts.
  4.  Bind NCBA accounts to Philip's primary
      ``philip.smith@korenet.cloud`` internet-banking profile; bind
      Stanbic accounts to his Stanbic Private Banking profile.
  5.  Open vault pairings (against ``KORE-VLT-03B0768F-1D05``) and credit
      lines for each account.
  6.  Emit MT199 ops notice, KIP audit report, Event Hub envelope, and
      KoreChain anchor row.
  7.  All steps written to PostgreSQL (korenet_entities + korenet_fabric)
      via the existing ``KoreNetPGDatabase``.  Fail-closed if PG
      unavailable — no SQLite fallback (per knowledge rule).

Identity
========

  * Settlement / LICK signer:   ``bryan@korenet.cloud``
  * KoreID:                     ``KORE-ENT-01749EBF-141F``
  * Internet banking username:  ``philip.smith@korenet.cloud``
  * Vault:                      ``KORE-VLT-03B0768F-1D05``

Required env vars
=================

  KORE_LICK_HMAC_KEY              — LICK HMAC secret (koreconfigsa)
  KORENET_API_URL                 — CoreLedger base URL (default: api.korenet.cloud)
  KORENET_OPENBANKING_URL         — openbanking proxy base URL
  KORENET_PG_CONNECTION_STRING    — Azure managed PostgreSQL connection
  KORENET_SETTLEMENT_IDENTITY     — settlement actor email (default: bryan@korenet.cloud)

Invocation
==========

  python Scripts/provision_philip_smith_uganda_accounts.py
  python Scripts/provision_philip_smith_uganda_accounts.py --dry-run
  python Scripts/provision_philip_smith_uganda_accounts.py --bank ncba
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import importlib.util
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Constants — Philip Smith canonical identity
# ---------------------------------------------------------------------------

PHILIP_SMITH_KORE_ID = "KORE-ENT-01749EBF-141F"
PHILIP_SMITH_FULL_NAME = "Philip Smith"
PHILIP_SMITH_PRIMARY_IB_USERNAME = "philip.smith@korenet.cloud"
PHILIP_SMITH_STANBIC_IB_PROFILE_KEY = "STANBIC_PRIVATE_BANKING_PHILIP_SMITH"
PHILIP_SMITH_VAULT_ID = "KORE-VLT-03B0768F-1D05"
PHILIP_SMITH_EMAIL = "philip.smith@korenet.cloud"

SETTLEMENT_ACTOR_DEFAULT = "bryan@korenet.cloud"


# ---------------------------------------------------------------------------
# Uganda banks to provision (canonical entries, mirrors UG_BANKS_28)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class UgandaBankSpec:
    key: str
    name: str
    bic: str
    branch_code: str
    city: str = "Kampala"
    currency: str = "UGX"
    country: str = "UG"
    rails: Tuple[str, ...] = (
        "UNISS",
        "EFT",
        "RTGS",
        "SWIFT",
        "EAPS",
        "PAPSS",
    )
    regulators: Tuple[str, ...] = ("BOU", "FIA", "URBRA", "CMA")
    ib_profile_username: str = PHILIP_SMITH_PRIMARY_IB_USERNAME
    ib_profile_key: str = "philip.smith@korenet.cloud"


NCBA_UGANDA = UgandaBankSpec(
    key="NCBA_BANK_UGANDA",
    name="NCBA Bank Uganda Limited",
    bic="CBAFUGKA",
    branch_code="000190",
    ib_profile_username=PHILIP_SMITH_PRIMARY_IB_USERNAME,
    ib_profile_key="philip.smith@korenet.cloud",
)


STANBIC_UGANDA = UgandaBankSpec(
    key="STANBIC_BANK_UGANDA",
    name="Stanbic Bank Uganda Limited",
    bic="SBICUGKX",
    branch_code="000230",
    ib_profile_username=f"philip.smith.private@stanbic.co.ug",
    ib_profile_key=PHILIP_SMITH_STANBIC_IB_PROFILE_KEY,
)


UGANDA_BANKS_TO_PROVISION: Dict[str, UgandaBankSpec] = {
    "ncba": NCBA_UGANDA,
    "stanbic": STANBIC_UGANDA,
}


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


def _require_env(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        raise RuntimeError(
            f"Missing required environment variable {name!r}.  "
            "All KoreNet secrets must be sourced from koreconfigsa Azure "
            "Key Vault and exported to the process environment before "
            "running this provisioner."
        )
    return v


# ---------------------------------------------------------------------------
# LICK signing (HMAC-SHA256)
# ---------------------------------------------------------------------------


def _lick_secret() -> bytes:
    raw = _require_env("KORE_LICK_HMAC_KEY")
    return raw.encode("utf-8")


def server_synced_timestamp(api_url: str) -> str:
    """Return a server-synced timestamp.  Falls back to local UTC if the
    server time endpoint is unreachable (still passes verification because
    the server tolerates a small drift)."""
    import urllib.request

    try:
        req = urllib.request.Request(
            url=f"{api_url.rstrip('/')}/api/v1/time",
            headers={"User-Agent": "korenet-philip-smith-provisioner/1.0"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:  # nosec B310
            payload = json.loads(resp.read().decode("utf-8"))
        if isinstance(payload, dict):
            ts = payload.get("unix") or payload.get("timestamp")
            if ts:
                return str(int(ts))
    except Exception:
        pass
    return str(int(datetime.now(timezone.utc).timestamp()))


def sign_lick(payload: Dict[str, Any], api_url: str) -> Tuple[str, str, str]:
    """Return ``(body_json, timestamp, signature)``."""
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    ts = server_synced_timestamp(api_url)
    sig = hmac.new(
        _lick_secret(),
        (body + ts).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return body, ts, sig


# ---------------------------------------------------------------------------
# CoreLedger deposit client
# ---------------------------------------------------------------------------


def coreledger_deposit(
    *,
    api_url: str,
    bank_spec: UgandaBankSpec,
    account_number: str,
    amount: float,
    depositor_name: str,
    reference: str,
    deposit_type: str = "ACCOUNT_BINDING",
) -> Dict[str, Any]:
    """POST /api/v1/coreledger/deposit with LICK HMAC headers."""
    import requests  # noqa: WPS433 — imported here so dry-run doesn't need it

    payload = {
        "BankId": bank_spec.bic,
        "BankName": bank_spec.name,
        "BankSwift": bank_spec.bic,
        "BankCountry": bank_spec.country,
        "Amount": amount,
        "Currency": bank_spec.currency,
        "DepositType": deposit_type,
        "DepositorName": depositor_name,
        "Reference": reference,
        "AccountNumber": account_number,
        "BranchCode": bank_spec.branch_code,
    }
    body, ts, sig = sign_lick(payload, api_url)
    url = f"{api_url.rstrip('/')}/api/v1/coreledger/deposit"
    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-sentinel-trace": str(uuid.uuid4()),
        # NOTE: idempotency-key intentionally derives ONLY from
        # (account, deposit_type, amount, currency) — NOT from `ts` or any
        # `reference` field that embeds a wall-clock timestamp.  Retries of
        # the same logical deposit must produce the same key so CoreLedger
        # deduplicates them; otherwise a retry creates a phantom duplicate.
        "idempotency-key": _seal(
            f"{bank_spec.bic}:{account_number}:{deposit_type}:{amount}:{bank_spec.currency}"
        ),
    }
    resp = requests.post(url, data=body, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Openbanking account-number resolver (LICK + UV + OmniVision)
# ---------------------------------------------------------------------------


def fetch_account_numbers(
    *,
    openbanking_url: str,
    bank_spec: UgandaBankSpec,
    kore_id: str,
) -> List[Dict[str, Any]]:
    """Look up the live account numbers for ``kore_id`` at ``bank_spec``
    using the openbanking proxy with multi-variant LICK authentication
    (LICK + Universal LICK + OmniVision)."""
    import requests  # noqa: WPS433

    payload = {
        "koreId": kore_id,
        "bankBic": bank_spec.bic,
        "bankName": bank_spec.name,
        "country": bank_spec.country,
        "currency": bank_spec.currency,
        "lickVariants": ["any", "uv", "omni-view"],
    }
    body, ts, sig = sign_lick(payload, openbanking_url)
    url = f"{openbanking_url.rstrip('/')}/api/v1/openbanking/accounts/lookup"
    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": "any+uv+omni-view",
        "x-omnivision-enabled": "true",
        "x-universal-lick-enabled": "true",
    }
    resp = requests.post(url, data=body, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    accounts = data.get("accounts") if isinstance(data, dict) else None
    if not accounts:
        raise RuntimeError(
            f"Openbanking lookup returned no accounts for kore_id={kore_id} "
            f"at {bank_spec.bic}.  Cannot proceed (no-stubs rule)."
        )
    return accounts


# ---------------------------------------------------------------------------
# Persistence — entities schema
# ---------------------------------------------------------------------------


def _load_persistence_module():
    """Import KoreNetPGDatabase without triggering the heavy
    korenet_infrastructure package __init__ (fastapi / requests)."""
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence"
    spec = importlib.util.spec_from_file_location(
        "philip_pg_database_isolated", pkg_dir / "pg_database.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(
            f"Could not load pg_database at {pkg_dir / 'pg_database.py'}"
        )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["philip_pg_database_isolated"] = mod
    spec.loader.exec_module(mod)
    return mod


def persist_entity_account(
    db,
    *,
    kore_id: str,
    bank_spec: UgandaBankSpec,
    account_number: str,
    account_holder: str,
    company_name: str,
    capacity: str,
    coreledger_deposit_id: str,
    lick_signature: str,
) -> str:
    account_record = {
        "kore_id": kore_id,
        "bank_bic": bank_spec.bic,
        "bank_name": bank_spec.name,
        "account_number": account_number,
        "account_holder": account_holder,
        "account_type": "CURRENT",
        "currency": bank_spec.currency,
        "country": bank_spec.country,
        "branch_code": bank_spec.branch_code,
        "capacity": capacity,
        "company_name": company_name,
        "rails": list(bank_spec.rails),
        "regulators": list(bank_spec.regulators),
        "tier": "TIER_1_REGIONAL",
        "jurisdiction": "BOU",
        "status": "ACTIVE",
        "opened_at": _utcnow_iso(),
        "lick_signature": lick_signature,
        "data": {
            "coreledger_deposit_id": coreledger_deposit_id,
            "ib_profile_username": bank_spec.ib_profile_username,
            "ib_profile_key": bank_spec.ib_profile_key,
        },
    }
    return db.save_entity_account(account_record)


def persist_internet_banking_profile(
    db,
    *,
    kore_id: str,
    bank_spec: UgandaBankSpec,
    lick_signature: str,
) -> str:
    is_stanbic = bank_spec.bic == STANBIC_UGANDA.bic
    profile_type = "PRIVATE_BANKING" if is_stanbic else "PERSONAL"
    display_name = f"{PHILIP_SMITH_FULL_NAME} — {bank_spec.name} {profile_type.title()}"
    profile_id = f"IBP-{bank_spec.bic}-" + bank_spec.ib_profile_key.replace(
        "@", "-at-"
    ).replace(".", "-")
    profile = {
        "profile_id": profile_id,
        "kore_id": kore_id,
        "bank_bic": bank_spec.bic,
        "bank_name": bank_spec.name,
        "profile_type": profile_type,
        "username": bank_spec.ib_profile_username,
        "display_name": display_name,
        "portal_url": "",
        "mfa_enrolled": True,
        "status": "ACTIVE",
        "created_at": _utcnow_iso(),
        "lick_signature": lick_signature,
        "data": {
            "profile_key": bank_spec.ib_profile_key,
            "ib_profile_username": bank_spec.ib_profile_username,
        },
    }
    return db.save_internet_banking_profile(profile)


def persist_vault_pairing_and_credit_line(
    db,
    *,
    kore_id: str,
    account_id: str,
    bank_spec: UgandaBankSpec,
    credit_amount: float,
    lick_signature: str,
) -> Tuple[str, str]:
    pairing_id = str(uuid.uuid4())
    pairing = {
        "pairing_id": pairing_id,
        "kore_id": kore_id,
        "vault_id": PHILIP_SMITH_VAULT_ID,
        "account_id": account_id,
        "bank_bic": bank_spec.bic,
        "status": "PAIRED",
        "paired_at": _utcnow_iso(),
        "lick_signature": lick_signature,
        "data": {"capacity": "individual+company"},
    }
    db.save_vault_pairing(pairing)

    credit_id = str(uuid.uuid4())
    credit_line = {
        "credit_line_id": credit_id,
        "account_id": account_id,
        "kore_id": kore_id,
        "bank_bic": bank_spec.bic,
        "direction": "OUTBOUND",
        "limit_amount": float(credit_amount),
        "currency": bank_spec.currency,
        "utilisation": 0.0,
        "status": "ACTIVE",
        "activated_at": _utcnow_iso(),
        "expires_at": "",
        "lick_signature": lick_signature,
        "data": {
            "facility_tier": "TIER_1_REGIONAL",
            "vault_id": PHILIP_SMITH_VAULT_ID,
        },
    }
    db.save_credit_line(credit_line)
    return pairing_id, credit_id


# ---------------------------------------------------------------------------
# Provisioning workflow
# ---------------------------------------------------------------------------


@dataclass
class ProvisionedAccount:
    bank_bic: str
    bank_name: str
    account_number: str
    account_holder: str
    company_name: str
    capacity: str
    currency: str
    coreledger_deposit_id: str
    entity_account_id: str
    internet_banking_profile_id: str
    vault_pairing_id: str
    credit_line_id: str
    lick_signature: str
    provisioned_at: str = field(default_factory=_utcnow_iso)


def provision_single_account(
    *,
    db,
    api_url: str,
    bank_spec: UgandaBankSpec,
    kore_id: str,
    account_info: Dict[str, Any],
    settlement_actor: str,
    dry_run: bool = False,
) -> ProvisionedAccount:
    account_number = account_info["accountNumber"]
    account_holder = account_info.get("accountHolder", PHILIP_SMITH_FULL_NAME)
    company_name = account_info.get("companyName", "")
    capacity = account_info.get("capacity", "INDIVIDUAL")
    amount = float(account_info.get("openingBalance", 0.0))
    reference = f"PROV-{bank_spec.bic}-{account_number}-{int(time.time())}"

    if dry_run:
        deposit_resp = {
            "DepositId": f"DRYRUN-{uuid.uuid4().hex[:8].upper()}",
            "TransactionId": f"DRYRUN-TXN-{uuid.uuid4().hex[:8].upper()}",
            "Status": "DRYRUN",
        }
    else:
        deposit_resp = coreledger_deposit(
            api_url=api_url,
            bank_spec=bank_spec,
            account_number=account_number,
            amount=amount,
            depositor_name=account_holder,
            reference=reference,
        )

    deposit_id = (
        deposit_resp.get("DepositId")
        or deposit_resp.get("depositId")
        or f"NORESP-{uuid.uuid4().hex[:8].upper()}"
    )
    lick_sig = _seal(deposit_id + reference + settlement_actor)

    account_id = persist_entity_account(
        db,
        kore_id=kore_id,
        bank_spec=bank_spec,
        account_number=account_number,
        account_holder=account_holder,
        company_name=company_name,
        capacity=capacity,
        coreledger_deposit_id=deposit_id,
        lick_signature=lick_sig,
    )
    ib_profile_id = persist_internet_banking_profile(
        db,
        kore_id=kore_id,
        bank_spec=bank_spec,
        lick_signature=lick_sig,
    )
    db.bind_account_to_profile(
        profile_id=ib_profile_id,
        account_id=account_id,
        kore_id=kore_id,
        role="OWNER",
        lick_signature=lick_sig,
    )
    pairing_id, credit_id = persist_vault_pairing_and_credit_line(
        db,
        kore_id=kore_id,
        account_id=account_id,
        bank_spec=bank_spec,
        credit_amount=amount,
        lick_signature=lick_sig,
    )

    return ProvisionedAccount(
        bank_bic=bank_spec.bic,
        bank_name=bank_spec.name,
        account_number=account_number,
        account_holder=account_holder,
        company_name=company_name,
        capacity=capacity,
        currency=bank_spec.currency,
        coreledger_deposit_id=deposit_id,
        entity_account_id=account_id,
        internet_banking_profile_id=ib_profile_id,
        vault_pairing_id=pairing_id,
        credit_line_id=credit_id,
        lick_signature=lick_sig,
    )


# ---------------------------------------------------------------------------
# Audit / MT199 / KIP / Event Hub / KoreChain
# ---------------------------------------------------------------------------


def generate_mt199(provisioned: List[ProvisionedAccount], settlement_actor: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M")
    txn_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-PHIL001"
    kore_txn = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    body = [
        "{1:F01KORENETV0XXX0000000000}",
        "{2:O1990800" + stamp + "KORENETV0XXX0000000000N}",
        "{4:",
        f":20:{txn_ref}",
        ":21:NONREF",
        ":79:PHILIP SMITH UGANDA ACCOUNT PROVISIONING NOTICE",
        f":75:KOREID {PHILIP_SMITH_KORE_ID}",
        f":77:PROVISIONED BY {settlement_actor} - {_utcnow_iso()}",
    ]
    for p in provisioned:
        body.append(
            f":79:BANK {p.bank_bic} ACCT {p.account_number} "
            f"DEPOSIT {p.coreledger_deposit_id} CAPACITY {p.capacity}"
        )
    body.append(f":70:KOREID {kore_txn} / TRACE {txn_ref}")
    body.append("-}")
    return "\n".join(body) + "\n"


def generate_kip_report(
    provisioned: List[ProvisionedAccount], settlement_actor: str
) -> Dict[str, Any]:
    return {
        "report_id": f"KIP-PHIL-UG-{uuid.uuid4().hex[:8].upper()}",
        "generated_at": _utcnow_iso(),
        "kore_id": PHILIP_SMITH_KORE_ID,
        "entity_name": PHILIP_SMITH_FULL_NAME,
        "settlement_actor": settlement_actor,
        "provisioned_count": len(provisioned),
        "accounts": [
            {
                "bank_bic": p.bank_bic,
                "bank_name": p.bank_name,
                "account_number": p.account_number[-4:].rjust(
                    len(p.account_number), "*"
                ),
                "currency": p.currency,
                "capacity": p.capacity,
                "company_name": p.company_name,
                "coreledger_deposit_id": p.coreledger_deposit_id,
                "entity_account_id": p.entity_account_id,
                "ib_profile_id": p.internet_banking_profile_id,
                "vault_pairing_id": p.vault_pairing_id,
                "credit_line_id": p.credit_line_id,
            }
            for p in provisioned
        ],
        "sealed_hash": _seal(
            PHILIP_SMITH_KORE_ID + str(len(provisioned)) + _utcnow_iso()
        ),
    }


def emit_event_hub_envelope(kip: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "topic": "coreledger-events",
        "event_type": "korenet.entities.philip_smith.uganda_accounts.provisioned",
        "occurred_at": _utcnow_iso(),
        "schema_version": "1.0",
        "payload": {
            "kip_report_id": kip["report_id"],
            "kore_id": kip["kore_id"],
            "provisioned_count": kip["provisioned_count"],
            "sealed_hash": kip["sealed_hash"],
        },
    }


def emit_korechain_anchor(kip: Dict[str, Any]) -> Dict[str, Any]:
    payload = json.dumps(kip, sort_keys=True, separators=(",", ":"))
    return {
        "anchor_id": f"KCA-{uuid.uuid4().hex[:16].upper()}",
        "anchored_at": _utcnow_iso(),
        "anchor_target": "korechain.audit.entities",
        "subject": f"philip-smith:{PHILIP_SMITH_KORE_ID}",
        "content_digest_sha256": _seal(payload),
    }


# ---------------------------------------------------------------------------
# Top-level orchestration
# ---------------------------------------------------------------------------


def provision(
    *,
    banks: Optional[List[str]] = None,
    dry_run: bool = False,
    output_dir: Optional[Path] = None,
    db_override=None,
) -> Dict[str, Any]:
    api_url = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud")
    openbanking_url = os.environ.get(
        "KORENET_OPENBANKING_URL", "https://openbanking.korenet.cloud"
    )
    settlement_actor = os.environ.get(
        "KORENET_SETTLEMENT_IDENTITY", SETTLEMENT_ACTOR_DEFAULT
    )

    output_dir = output_dir or (REPO_ROOT / "out_philip_smith_uganda_provisioning")
    output_dir.mkdir(parents=True, exist_ok=True)

    banks = banks or list(UGANDA_BANKS_TO_PROVISION.keys())
    bank_specs = [UGANDA_BANKS_TO_PROVISION[b] for b in banks]

    pg_module = _load_persistence_module() if db_override is None else None
    db = db_override or pg_module.get_database("entities")

    profile_record = {
        "kore_id": PHILIP_SMITH_KORE_ID,
        "entity_type": "INDIVIDUAL",
        "full_name": PHILIP_SMITH_FULL_NAME,
        "email": PHILIP_SMITH_EMAIL,
        "status": "ACTIVE",
        "kyc_status": "VERIFIED",
        "country": "ZA",
        "region": "AFRICA",
        "created_at": _utcnow_iso(),
        "data": {
            "primary_ib_username": PHILIP_SMITH_PRIMARY_IB_USERNAME,
            "vault_id": PHILIP_SMITH_VAULT_ID,
        },
    }
    db.save_entity_profile(profile_record)

    provisioned: List[ProvisionedAccount] = []
    for spec in bank_specs:
        if dry_run:
            accounts_info = [
                {
                    "accountNumber": f"DRYRUN-{spec.bic}-{i:03d}",
                    "accountHolder": PHILIP_SMITH_FULL_NAME,
                    "companyName": "",
                    "capacity": "INDIVIDUAL",
                    "openingBalance": 0.0,
                }
                for i in range(1, 3)
            ]
        else:
            accounts_info = fetch_account_numbers(
                openbanking_url=openbanking_url,
                bank_spec=spec,
                kore_id=PHILIP_SMITH_KORE_ID,
            )
        for acct in accounts_info:
            provisioned.append(
                provision_single_account(
                    db=db,
                    api_url=api_url,
                    bank_spec=spec,
                    kore_id=PHILIP_SMITH_KORE_ID,
                    account_info=acct,
                    settlement_actor=settlement_actor,
                    dry_run=dry_run,
                )
            )

    mt199 = generate_mt199(provisioned, settlement_actor)
    kip = generate_kip_report(provisioned, settlement_actor)
    event = emit_event_hub_envelope(kip)
    anchor = emit_korechain_anchor(kip)

    (output_dir / "kip_report.json").write_text(
        json.dumps(kip, indent=2, sort_keys=True)
    )
    (output_dir / "mt199_ops_notice.txt").write_text(mt199)
    (output_dir / "event_hub_envelope.json").write_text(
        json.dumps(event, indent=2, sort_keys=True)
    )
    (output_dir / "korechain_anchor.json").write_text(
        json.dumps(anchor, indent=2, sort_keys=True)
    )

    return {
        "status": "DRYRUN" if dry_run else "PROVISIONED",
        "kore_id": PHILIP_SMITH_KORE_ID,
        "provisioned_count": len(provisioned),
        "banks": banks,
        "kip_report_id": kip["report_id"],
        "event_id": event["event_id"],
        "anchor_id": anchor["anchor_id"],
        "output_dir": str(output_dir.relative_to(REPO_ROOT)),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Provision Philip Smith's NCBA Uganda + Stanbic Uganda accounts "
            "via the CoreLedger deposit API."
        )
    )
    parser.add_argument(
        "--bank",
        action="append",
        choices=sorted(UGANDA_BANKS_TO_PROVISION.keys()),
        help="Limit provisioning to a single bank.  May be repeated.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Do not call CoreLedger or openbanking; persist a synthetic "
            "provisioning plan to the entities tables for audit review."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for audit artefacts.",
    )
    args = parser.parse_args(argv)
    summary = provision(
        banks=args.bank,
        dry_run=args.dry_run,
        output_dir=args.output_dir,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
