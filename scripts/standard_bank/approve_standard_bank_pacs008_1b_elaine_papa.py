#!/usr/bin/env python3
"""
Generate the operator-approval exports for the Standard Bank PACS.008 executor.

This signs the exact immutable payment-critical fields used by the fail-gated
Standard Bank connector. It does not call Standard Bank and does not dispatch payment.
"""

from __future__ import annotations

import argparse
import hmac
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from execute_standard_bank_pacs008_1b_elaine_papa import (  # noqa: E402
    AMOUNT_USD,
    BENEFICIARY_ACCOUNT_ENV,
    CURRENCY,
    OPERATOR_APPROVAL_REQUIRED_ACTOR,
    OPERATOR_APPROVAL_REQUIRED_SCOPE,
    SOURCE_ACCOUNT_NUMBER,
    generate_uuid4_uetr,
)

APPROVAL_SCOPE = OPERATOR_APPROVAL_REQUIRED_SCOPE
DEFAULT_APPROVAL_VALIDITY_MINUTES = 15
OPERATOR_APPROVAL_SECRET_DEFAULT_NAME = "STDBANK-OPERATOR-APPROVAL-SECRET"


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"FAIL-GATE: required environment variable missing: {name}")
    return value


def keyvault_secret_name() -> str:
    return os.environ.get(
        "STDBANK_OPERATOR_APPROVAL_SECRET_NAME",
        OPERATOR_APPROVAL_SECRET_DEFAULT_NAME,
    ).strip()


def load_operator_approval_secret() -> str:
    secret = os.environ.get("STDBANK_OPERATOR_APPROVAL_SECRET", "").strip()
    if secret:
        return secret

    vault_name = os.environ.get("STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME", "").strip()
    if not vault_name:
        raise SystemExit(
            "FAIL-GATE: set STDBANK_OPERATOR_APPROVAL_SECRET or "
            "STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME"
        )
    result = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            vault_name,
            "--name",
            keyvault_secret_name(),
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise SystemExit(
            "FAIL-GATE: unable to read operator approval secret from Azure Key Vault"
        )
    return result.stdout.strip()


def ensure_keyvault_secret() -> None:
    vault_name = require_env("STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME")
    secret_name = keyvault_secret_name()
    existing = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            vault_name,
            "--name",
            secret_name,
            "--query",
            "id",
            "-o",
            "tsv",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if existing.returncode == 0 and existing.stdout.strip():
        print(f"Key Vault secret exists: {vault_name}/{secret_name}")
        return

    generated = uuid.uuid4().hex + uuid.uuid4().hex
    created = subprocess.run(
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
            generated,
            "--query",
            "id",
            "-o",
            "tsv",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if created.returncode != 0:
        raise SystemExit(
            "FAIL-GATE: unable to create operator approval secret in Azure Key Vault"
        )
    print(f"Key Vault secret created: {vault_name}/{secret_name}")


def build_expires_at(valid_for_minutes: int) -> str:
    return (
        datetime.now(timezone.utc) + timedelta(minutes=valid_for_minutes)
    ).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate STDBANK_OPERATOR_APPROVAL_* exports for the fail-gated "
            "Standard Bank PACS.008 USD 1B workflow."
        )
    )
    parser.add_argument(
        "--kore-id",
        default="",
        help="Kore transaction ID to approve; generated if omitted",
    )
    parser.add_argument(
        "--uetr",
        default="",
        help="Lowercase UUIDv4 UETR to approve; generated if omitted",
    )
    parser.add_argument(
        "--approval-id",
        default=f"APR-STD-{uuid.uuid4()}",
        help="Unique approval ID to bind into the signature",
    )
    parser.add_argument(
        "--actor",
        default=os.environ.get(
            "STDBANK_OPERATOR_APPROVAL_ACTOR", OPERATOR_APPROVAL_REQUIRED_ACTOR
        ),
        help=f"Approval actor email (default: {OPERATOR_APPROVAL_REQUIRED_ACTOR})",
    )
    parser.add_argument(
        "--approval-scope",
        default=APPROVAL_SCOPE,
        help=f"Approval scope (default: {APPROVAL_SCOPE})",
    )
    parser.add_argument(
        "--expires-at",
        default="",
        help="ISO-8601 expiry timestamp (default: now + validity window)",
    )
    parser.add_argument(
        "--valid-for-minutes",
        type=int,
        default=DEFAULT_APPROVAL_VALIDITY_MINUTES,
        help=f"Approval validity window (default: {DEFAULT_APPROVAL_VALIDITY_MINUTES})",
    )
    parser.add_argument(
        "--ensure-keyvault-secret",
        action="store_true",
        help="Create the Key Vault secret if it doesn't exist, then exit.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.ensure_keyvault_secret:
        ensure_keyvault_secret()
        return

    kore_id = args.kore_id or f"KID-TXN-{uuid.uuid4()}"
    uetr = args.uetr or generate_uuid4_uetr()

    # Validate UETR
    if uetr != uetr.lower() or len(uetr) != 36:
        raise SystemExit(
            f"FAIL-GATE: invalid UETR: UETR must be canonical lowercase UUIDv4"
        )
    try:
        parsed = uuid.UUID(uetr, version=4)
        if str(parsed) != uetr:
            raise ValueError("non-canonical")
    except ValueError as exc:
        raise SystemExit(
            f"FAIL-GATE: invalid UETR: UETR must be canonical lowercase UUIDv4"
        ) from exc

    secret = load_operator_approval_secret()
    beneficiary_account = os.environ.get(BENEFICIARY_ACCOUNT_ENV, "").strip()
    actor = args.actor.strip().lower()
    approval_id = args.approval_id.strip()
    scope = args.approval_scope.strip()
    expires_at = args.expires_at or build_expires_at(args.valid_for_minutes)

    payload = (
        f"{kore_id}|{uetr}|{AMOUNT_USD:.2f}|{CURRENCY}|"
        f"{SOURCE_ACCOUNT_NUMBER}|{beneficiary_account}|"
        f"{actor}|{approval_id}|{scope}|{expires_at}|pacs.008.001.08"
    )

    signature = hmac.new(secret.encode(), payload.encode(), "sha256").hexdigest()

    print("# Review this approval payload before exporting.")
    print(f"# Payload: {payload}")
    print(f"# Kore ID: {kore_id}")
    print(f"# UETR: {uetr}")
    print(f"# Amount: {CURRENCY} {AMOUNT_USD:,.2f}")
    print(f"# Sender: {SOURCE_ACCOUNT_NUMBER}")
    print(f"# Beneficiary: {beneficiary_account}")
    print(f"# Actor: {actor}")
    print(f"# Approval ID: {approval_id}")
    print(f"# Scope: {scope}")
    print(f"# Expires: {expires_at}")
    print(f"# Message type: pacs.008.001.08")
    print()
    print(f"export STDBANK_APPROVAL_KORE_ID={kore_id}")
    print(f"export STDBANK_APPROVAL_UETR={uetr}")
    print(f"export STDBANK_OPERATOR_APPROVAL_ID={approval_id}")
    print(f"export STDBANK_OPERATOR_APPROVAL_ACTOR={actor}")
    print(f"export STDBANK_OPERATOR_APPROVAL_SCOPE={scope}")
    print(f"export STDBANK_OPERATOR_APPROVAL_EXPIRES_AT={expires_at}")
    print(f"export STDBANK_OPERATOR_APPROVAL_SIGNATURE={signature}")


if __name__ == "__main__":
    main()
