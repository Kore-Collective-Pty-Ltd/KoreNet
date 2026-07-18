#!/usr/bin/env python3
"""
Generate the operator-approval exports for the morgan_stanley PACS.008 executor.

This signs the exact immutable payment-critical fields used by the fail-gated
morgan_stanley connector. It does not call morgan_stanley and does not dispatch payment.
"""

from __future__ import annotations

import argparse
import hmac
import os
import shlex
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_MORGAN_STANLEY_DIR = Path(__file__).resolve().parent
for _path in (str(REPO_ROOT), str(_MORGAN_STANLEY_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from korenet_infrastructure.banking_rails.morgan_stanley_connector import (  # noqa: E402
    OPERATOR_APPROVAL_SECRET_DEFAULT_NAME,
    MorganStanleyConnector,
)
from execute_morgan_stanley_pacs008_1b_elaine_papa import (  # noqa: E402
    AMOUNT_USD,
    BENEFICIARY_ACCOUNT_ENV,
    CURRENCY,
    OPERATOR_APPROVAL_REQUIRED_ACTOR,
    SOURCE_ACCOUNT_NUMBER,
    generate_uuid4_uetr,
)

APPROVAL_SCOPE = "MORGAN_STANLEY_PACS008_USD_1B_ELAINE_PAPA_T0"
DEFAULT_APPROVAL_VALIDITY_MINUTES = 15
AZ_CLI = os.environ.get(
    "AZ_CLI",
    r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd",
)


def _az_cmd() -> str:
    return AZ_CLI if Path(AZ_CLI).is_file() else "az"


class KoreIdType(str, Enum):
    TXN = "TXN"


class KoreIdGenerator:
    def generate(self, entity_type: KoreIdType) -> str:
        return f"KID-{entity_type.value}-{uuid.uuid4()}"


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"FAIL-GATE: required environment variable missing: {name}")
    return value


def keyvault_secret_name() -> str:
    return os.environ.get(
        "MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET_NAME",
        OPERATOR_APPROVAL_SECRET_DEFAULT_NAME,
    ).strip()


def load_operator_approval_secret() -> str:
    secret = os.environ.get("MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET", "").strip()
    if secret:
        return secret

    vault_name = os.environ.get("MORGAN_STANLEY_OPERATOR_APPROVAL_KEYVAULT_NAME", "").strip()
    if not vault_name:
        raise SystemExit(
            "FAIL-GATE: set MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET or "
            "MORGAN_STANLEY_OPERATOR_APPROVAL_KEYVAULT_NAME"
        )
    result = subprocess.run(
        [
            _az_cmd(),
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
    vault_name = require_env("MORGAN_STANLEY_OPERATOR_APPROVAL_KEYVAULT_NAME")
    secret_name = keyvault_secret_name()
    existing = subprocess.run(
        [
            _az_cmd(),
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
            _az_cmd(),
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate MORGAN_STANLEY_OPERATOR_APPROVAL_* exports for the fail-gated "
            "morgan_stanley PACS.008 USD 1B workflow."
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
        default=f"APR-MS-{uuid.uuid4()}",
        help="Unique approval ID to bind into the signature",
    )
    parser.add_argument(
        "--actor",
        default=os.environ.get(
            "MORGAN_STANLEY_OPERATOR_APPROVAL_ACTOR", OPERATOR_APPROVAL_REQUIRED_ACTOR
        ),
        help="Operator actor email; must match the connector required actor",
    )
    parser.add_argument(
        "--approval-scope",
        default=APPROVAL_SCOPE,
        help="Immutable approval scope bound into the signature",
    )
    parser.add_argument(
        "--expires-at",
        default="",
        help=(
            "ISO-8601 UTC approval expiry bound into the signature; defaults to "
            "now plus --valid-for-minutes"
        ),
    )
    parser.add_argument(
        "--valid-for-minutes",
        type=int,
        default=int(
            os.environ.get(
                "MORGAN_STANLEY_OPERATOR_APPROVAL_VALID_FOR_MINUTES",
                str(DEFAULT_APPROVAL_VALIDITY_MINUTES),
            )
        ),
        help="Approval validity when --expires-at is omitted",
    )
    parser.add_argument(
        "--ensure-keyvault-secret",
        action="store_true",
        help=(
            "Create MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET_NAME in the configured "
            "Azure Key Vault if missing, then exit."
        ),
    )
    return parser.parse_args()


def validate_uuid4_uetr(uetr: str) -> None:
    parsed = uuid.UUID(uetr, version=4)
    if str(parsed) != uetr or parsed.version != 4:
        raise ValueError("UETR must be canonical lowercase UUIDv4")


def build_expires_at(raw_expires_at: str, valid_for_minutes: int) -> str:
    if raw_expires_at:
        expires_at = raw_expires_at.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(expires_at)
        if parsed.tzinfo is None:
            raise ValueError("approval expiry must include timezone")
        return parsed.astimezone(timezone.utc).isoformat()

    if valid_for_minutes <= 0:
        raise ValueError("approval validity must be positive")
    return (
        datetime.now(timezone.utc) + timedelta(minutes=valid_for_minutes)
    ).isoformat()


def main() -> None:
    args = parse_args()
    if args.ensure_keyvault_secret:
        ensure_keyvault_secret()
        return

    kore_id = args.kore_id or KoreIdGenerator().generate(KoreIdType.TXN)
    uetr = args.uetr or generate_uuid4_uetr()
    try:
        validate_uuid4_uetr(uetr)
    except ValueError as exc:
        raise SystemExit(f"FAIL-GATE: invalid UETR: {exc}") from exc
    try:
        expires_at = build_expires_at(args.expires_at, args.valid_for_minutes)
    except ValueError as exc:
        raise SystemExit(f"FAIL-GATE: invalid approval expiry: {exc}") from exc

    secret = load_operator_approval_secret()
    beneficiary_account = require_env(BENEFICIARY_ACCOUNT_ENV)
    payload = MorganStanleyConnector.build_operator_approval_payload(
        kore_id=kore_id,
        uetr=uetr,
        amount=AMOUNT_USD,
        currency=CURRENCY,
        sender_account=SOURCE_ACCOUNT_NUMBER,
        beneficiary_account=beneficiary_account,
        actor=args.actor,
        approval_id=args.approval_id,
        scope=args.approval_scope,
        expires_at=expires_at,
    )
    signature = hmac.new(secret.encode(), payload.encode(), "sha256").hexdigest()

    print("# Review this approval payload before exporting.")
    print(
        "# Then run: python Scripts/morgan_stanley/execute_morgan_stanley_pacs008_1b_elaine_papa.py"
    )
    print(f"# {payload}")
    print(f"export MORGAN_STANLEY_APPROVAL_KORE_ID={shlex.quote(kore_id)}")
    print(f"export MORGAN_STANLEY_APPROVAL_UETR={shlex.quote(uetr)}")
    print(f"export MORGAN_STANLEY_OPERATOR_APPROVAL_ID={shlex.quote(args.approval_id)}")
    print(f"export MORGAN_STANLEY_OPERATOR_APPROVAL_ACTOR={shlex.quote(args.actor)}")
    print(f"export MORGAN_STANLEY_OPERATOR_APPROVAL_SCOPE={shlex.quote(args.approval_scope)}")
    print(f"export MORGAN_STANLEY_OPERATOR_APPROVAL_EXPIRES_AT={shlex.quote(expires_at)}")
    print(f"export MORGAN_STANLEY_OPERATOR_APPROVAL_SIGNATURE={shlex.quote(signature)}")


if __name__ == "__main__":
    main()
