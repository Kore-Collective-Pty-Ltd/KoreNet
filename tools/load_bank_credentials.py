#!/usr/bin/env python3
"""Load real, bank-issued API credentials from Azure Key Vault into the
environment variables the KoreNet banking-rail connectors consume.

Fail-closed by design:
- A connector env var is set ONLY when the corresponding Key Vault secret
  actually exists. Missing secrets are reported as MISSING and never faked.
- No secret VALUES are ever printed or logged — only secret NAMES and a
  PRESENT/MISSING status. This honours the AGENTS.md rule "do not store, log,
  or transmit secrets".
- This module never fabricates credentials and never contacts a bank. It only
  moves genuine Key Vault material into the env so the connector's own
  fail-gate (AUTH_CREDENTIALS_MISSING / AUTH_FAILED) governs real connectivity.

Usage:
    python tools/load_bank_credentials.py --bank all --check
    python tools/load_bank_credentials.py --bank citibank --self-test
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

DEFAULT_VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")


@dataclass
class CredentialSpec:
    """One connector env var and the Key Vault secret name(s) that may back it."""

    env_var: str
    secret_names: Tuple[str, ...]
    required: bool = True


@dataclass
class BankSpec:
    key: str
    display: str
    connector_module: str
    connector_class: str
    credentials: List[CredentialSpec] = field(default_factory=list)


# Secret-name mappings reflect docs/bank-onboarding/*.md. Only genuine
# per-bank secret names are listed; no cross-bank fallbacks (e.g. Citi creds are
# never mapped onto Morgan Stanley — the bank would reject them anyway).
BANKS: Dict[str, BankSpec] = {
    "citibank": BankSpec(
        key="citibank",
        display="Citibank N.A. (CitiConnect)",
        connector_module="korenet_infrastructure.banking_rails.citibank_connector",
        connector_class="CitibankConnector",
        credentials=[
            CredentialSpec("CITIBANK_CLIENT_ID", ("CITIBANK-CLIENT-ID",)),
            CredentialSpec("CITIBANK_CLIENT_SECRET", ("CITIBANK-CLIENT-SECRET",)),
            CredentialSpec(
                "CITIBANK_API_KEY", ("CITIBANK-API-KEY", "CITI-FEDWIRE-API-KEY")
            ),
            CredentialSpec(
                "CITIBANK_API_BASE_URL", ("CITI-FEDWIRE-ENDPOINT",), required=False
            ),
            CredentialSpec(
                "CITIBANK_OPERATOR_APPROVAL_SECRET",
                ("CITIBANK-OPERATOR-APPROVAL-SECRET",),
                required=False,
            ),
        ],
    ),
    "morgan_stanley": BankSpec(
        key="morgan_stanley",
        display="Morgan Stanley Bank, N.A.",
        connector_module="korenet_infrastructure.banking_rails.morgan_stanley_connector",
        connector_class="MorganStanleyConnector",
        credentials=[
            CredentialSpec(
                "MORGAN_STANLEY_CLIENT_ID",
                (
                    "MORGAN-STANLEY-CLIENT-ID",
                    "SOVEREIGN-9401238847-CLIENT-ID",
                    "SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-ID",
                ),
            ),
            CredentialSpec(
                "MORGAN_STANLEY_CLIENT_SECRET",
                (
                    "MORGAN-STANLEY-CLIENT-SECRET",
                    "SOVEREIGN-9401238847-CLIENT-SECRET",
                    "SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-SECRET",
                ),
            ),
            CredentialSpec(
                "MORGAN_STANLEY_API_KEY",
                (
                    "MORGAN-STANLEY-API-KEY",
                    "SOVEREIGN-9401238847-API-KEY-ID",
                    "SOVEREIGN-SOV-MSNYUS33-9401238847-API-KEY-ID",
                ),
            ),
            CredentialSpec(
                "MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET",
                ("MORGAN-STANLEY-OPERATOR-APPROVAL-SECRET",),
                required=False,
            ),
        ],
    ),
    "fnb": BankSpec(
        key="fnb",
        display="FNB / FirstRand",
        connector_module="korenet_infrastructure.banking_rails.fnb_connector",
        connector_class="FNBConnector",
        credentials=[
            CredentialSpec("FNB_CLIENT_ID", ("FNB-CLIENT-ID",)),
            CredentialSpec("FNB_CLIENT_SECRET", ("FNB-CLIENT-SECRET",)),
        ],
    ),
    # ČSOB Slovakia MultiCash host-to-host (SFTP file exchange).
    # Every value is bank-issued; none has a default. The host-key fingerprint is
    # mandatory because an unpinned SSH channel is a man-in-the-middle exposure.
    "csob_sk": BankSpec(
        key="csob_sk",
        display="CSOB Slovakia (CEKOSKBX) - MultiCash H2H",
        connector_module="korenet_infrastructure.banking_rails.csob_sk_connector",
        connector_class="CsobSkConnector",
        credentials=[
            CredentialSpec("CSOB_SK_SFTP_HOST", ("CSOB-SK-SFTP-HOST",)),
            CredentialSpec("CSOB_SK_SFTP_PORT", ("CSOB-SK-SFTP-PORT",), required=False),
            CredentialSpec("CSOB_SK_SFTP_USERNAME", ("CSOB-SK-SFTP-USERNAME",)),
            # The measured endpoint advertises password auth only; a registered
            # key is accepted instead where the server offers publickey.
            CredentialSpec("CSOB_SK_SFTP_PASSWORD", ("CSOB-SK-SFTP-PASSWORD",)),
            CredentialSpec(
                "CSOB_SK_SFTP_PRIVATE_KEY",
                ("CSOB-SK-SFTP-PRIVATE-KEY",),
                required=False,
            ),
            CredentialSpec(
                "CSOB_SK_SFTP_PRIVATE_KEY_PASSPHRASE",
                ("CSOB-SK-SFTP-PRIVATE-KEY-PASSPHRASE",),
                required=False,
            ),
            CredentialSpec(
                "CSOB_SK_SFTP_HOST_KEY_SHA256", ("CSOB-SK-SFTP-HOST-KEY-SHA256",)
            ),
            CredentialSpec("CSOB_SK_SFTP_OUTBOUND_DIR", ("CSOB-SK-SFTP-OUTBOUND-DIR",)),
            CredentialSpec("CSOB_SK_SFTP_INBOUND_DIR", ("CSOB-SK-SFTP-INBOUND-DIR",)),
            CredentialSpec(
                "CSOB_SK_SFTP_ACK_DIR",
                ("CSOB-SK-ACK-DIR", "CSOB-SK-SFTP-ACK-DIR"),
                required=False,
            ),
            CredentialSpec(
                "CSOB_SK_ORIGINATOR_IBAN",
                ("CSOB-SK-ACCOUNT-NUMBER", "CSOB-SK-ORIGINATOR-IBAN"),
            ),
            CredentialSpec(
                "CSOB_SK_ORIGINATOR_NAME",
                ("CSOB-SK-ACCOUNT-NAME", "CSOB-SK-ORIGINATOR-NAME"),
            ),
            CredentialSpec("CSOB_SK_BIC", ("CSOB-SK-SWIFT",), required=False),
        ],
    ),
    # Same bank, same pain.001, different transport. FTPS pins the server
    # certificate because FTP has no host-key equivalent.
    "csob_sk_ftps": BankSpec(
        key="csob_sk_ftps",
        display="CSOB Slovakia (CEKOSKBX) - MultiCash FTPS",
        connector_module="korenet_infrastructure.banking_rails.csob_sk_connector",
        connector_class="CsobSkConnector",
        credentials=[
            CredentialSpec("CSOB_SK_FTPS_HOST", ("CSOB-SK-FTPS-HOST",)),
            CredentialSpec("CSOB_SK_FTPS_PORT", ("CSOB-SK-FTPS-PORT",), required=False),
            CredentialSpec("CSOB_SK_FTPS_USERNAME", ("CSOB-SK-FTPS-USERNAME",)),
            CredentialSpec("CSOB_SK_FTPS_PASSWORD", ("CSOB-SK-FTPS-PASSWORD",)),
            CredentialSpec("CSOB_SK_FTPS_CERT_SHA256", ("CSOB-SK-FTPS-CERT-SHA256",)),
            CredentialSpec(
                "CSOB_SK_FTPS_TLS_MODE", ("CSOB-SK-FTPS-TLS-MODE",), required=False
            ),
            CredentialSpec("CSOB_SK_FTPS_OUTBOUND_DIR", ("CSOB-SK-FTPS-OUTBOUND-DIR",)),
            CredentialSpec("CSOB_SK_FTPS_INBOUND_DIR", ("CSOB-SK-FTPS-INBOUND-DIR",)),
            CredentialSpec(
                "CSOB_SK_FTPS_ACK_DIR", ("CSOB-SK-FTPS-ACK-DIR",), required=False
            ),
            CredentialSpec("CSOB_SK_ORIGINATOR_IBAN", ("CSOB-SK-ORIGINATOR-IBAN",)),
            CredentialSpec("CSOB_SK_ORIGINATOR_NAME", ("CSOB-SK-ORIGINATOR-NAME",)),
        ],
    ),
    # EBICS is XML over HTTPS, not file transfer: subscriber triple plus the
    # A006/X002/E002 keystore, and the HPB bank-key hash confirmed out of band.
    "csob_sk_ebics": BankSpec(
        key="csob_sk_ebics",
        display="CSOB Slovakia (CEKOSKBX) - MultiCash EBICS",
        connector_module="korenet_infrastructure.banking_rails.csob_sk_connector",
        connector_class="CsobSkConnector",
        credentials=[
            CredentialSpec("CSOB_SK_EBICS_URL", ("CSOB-SK-EBICS-URL",)),
            CredentialSpec("CSOB_SK_EBICS_HOST_ID", ("CSOB-SK-EBICS-HOST-ID",)),
            CredentialSpec("CSOB_SK_EBICS_PARTNER_ID", ("CSOB-SK-EBICS-PARTNER-ID",)),
            CredentialSpec("CSOB_SK_EBICS_USER_ID", ("CSOB-SK-EBICS-USER-ID",)),
            CredentialSpec(
                "CSOB_SK_EBICS_VERSION", ("CSOB-SK-EBICS-VERSION",), required=False
            ),
            CredentialSpec(
                "CSOB_SK_EBICS_KEYSTORE_P12", ("CSOB-SK-EBICS-KEYSTORE-P12",)
            ),
            CredentialSpec(
                "CSOB_SK_EBICS_KEYSTORE_PASSWORD", ("CSOB-SK-EBICS-KEYSTORE-PASSWORD",)
            ),
            CredentialSpec(
                "CSOB_SK_EBICS_BANK_KEY_HASH", ("CSOB-SK-EBICS-BANK-KEY-HASH",)
            ),
            CredentialSpec(
                "CSOB_SK_EBICS_UPLOAD_ORDER_TYPE",
                ("CSOB-SK-EBICS-UPLOAD-ORDER-TYPE",),
                required=False,
            ),
            CredentialSpec(
                "CSOB_SK_EBICS_DOWNLOAD_ORDER_TYPE",
                ("CSOB-SK-EBICS-DOWNLOAD-ORDER-TYPE",),
                required=False,
            ),
            CredentialSpec("CSOB_SK_ORIGINATOR_IBAN", ("CSOB-SK-ORIGINATOR-IBAN",)),
            CredentialSpec("CSOB_SK_ORIGINATOR_NAME", ("CSOB-SK-ORIGINATOR-NAME",)),
        ],
    ),
    # EFG Bank (Luxembourg) — SWIFT/H2H. Reserved names only; no connection
    # sheet has been issued by EFG and the beneficiary account is UNVERIFIED,
    # so every secret here is expected MISSING until real onboarding.
    "efg_lu": BankSpec(
        key="efg_lu",
        display="EFG Bank (Luxembourg) S.A. (EFGBLULL) - SWIFT/H2H",
        connector_module="korenet_infrastructure.banking_rails.efg_lu_connector",
        connector_class="EfgLuConnector",
        credentials=[
            CredentialSpec("EFG_LU_H2H_HOST", ("EFG-LU-H2H-HOST",)),
            CredentialSpec("EFG_LU_H2H_PORT", ("EFG-LU-H2H-PORT",), required=False),
            CredentialSpec("EFG_LU_H2H_USERNAME", ("EFG-LU-H2H-USERNAME",)),
            CredentialSpec("EFG_LU_H2H_PASSWORD", ("EFG-LU-H2H-PASSWORD",)),
            CredentialSpec(
                "EFG_LU_H2H_HOST_KEY_SHA256", ("EFG-LU-H2H-HOST-KEY-SHA256",)
            ),
            CredentialSpec("EFG_LU_H2H_OUTBOUND_DIR", ("EFG-LU-H2H-OUTBOUND-DIR",)),
            CredentialSpec("EFG_LU_H2H_INBOUND_DIR", ("EFG-LU-H2H-INBOUND-DIR",)),
            CredentialSpec("EFG_LU_BENEFICIARY_IBAN", ("EFG-LU-BENEFICIARY-IBAN",)),
            CredentialSpec("EFG_LU_BENEFICIARY_NAME", ("EFG-LU-BENEFICIARY-NAME",)),
            CredentialSpec("EFG_LU_BIC", ("EFG-LU-BIC",), required=False),
        ],
    ),
    # Standard Bank inbound statement collection (SFTP). Distinct from the H2H
    # payment-rail aliases; collection is read-only with its own credentials.
    # No default host: every previously recorded SB host is NXDOMAIN, so the
    # endpoint must come from Standard Bank's onboarding pack.
    "standard_bank_collector": BankSpec(
        key="standard_bank_collector",
        display="Standard Bank (SBZAZAJJ) - statement collection",
        connector_module="korenet_infrastructure.banking_rails.standard_bank_collector",
        connector_class="StandardBankCollector",
        credentials=[
            CredentialSpec("STANDARD_BANK_SFTP_HOST", ("STANDARD-BANK-SFTP-HOST",)),
            CredentialSpec(
                "STANDARD_BANK_SFTP_PORT", ("STANDARD-BANK-SFTP-PORT",), required=False
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_USERNAME", ("STANDARD-BANK-SFTP-USERNAME",)
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_PASSWORD",
                ("STANDARD-BANK-SFTP-PASSWORD",),
                required=False,
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_PRIVATE_KEY",
                ("STANDARD-BANK-SFTP-PRIVATE-KEY",),
                required=False,
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_PRIVATE_KEY_PASSPHRASE",
                ("STANDARD-BANK-SFTP-PRIVATE-KEY-PASSPHRASE",),
                required=False,
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_HOST_KEY_SHA256",
                ("STANDARD-BANK-SFTP-HOST-KEY-SHA256",),
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_INBOUND_DIR", ("STANDARD-BANK-SFTP-INBOUND-DIR",)
            ),
            CredentialSpec(
                "STANDARD_BANK_SFTP_ACK_DIR",
                ("STANDARD-BANK-SFTP-ACK-DIR",),
                required=False,
            ),
            CredentialSpec(
                "STANDARD_BANK_ACCOUNT_NUMBER", ("STANDARD-BANK-ACCOUNT-NUMBER",)
            ),
            CredentialSpec(
                "STANDARD_BANK_ACCOUNT_NAME",
                ("STANDARD-BANK-ACCOUNT-NAME",),
                required=False,
            ),
        ],
    ),
}


def _az_executable() -> str:
    """Resolve the az CLI. On Windows it is az.cmd, which a list-form
    subprocess call will not find by bare name."""
    return shutil.which("az") or "az"


def _get_secret(vault: str, name: str) -> Optional[str]:
    """Fetch a secret value from Key Vault. SDK first, az CLI fallback.

    Returns the value or None. Never prints the value.
    """
    try:
        from azure_kv_helpers import get_secret  # type: ignore

        val = get_secret(vault, name)
        if val:
            return val
    except Exception:
        pass

    try:
        proc = subprocess.run(
            [
                _az_executable(),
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
            ],
            capture_output=True,
            text=True,
            timeout=45,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass
    return None


@dataclass
class LoadResult:
    env_var: str
    secret_name: Optional[str]  # which name resolved, if any
    required: bool
    present: bool


def ensure_env(bank_key: str, vault: str = DEFAULT_VAULT) -> List[LoadResult]:
    """Load a bank's real credentials from Key Vault into os.environ.

    Sets each env var only when a backing secret exists. Returns a per-var
    report (names + status only — never values).
    """
    spec = BANKS[bank_key]
    results: List[LoadResult] = []
    for cred in spec.credentials:
        # Respect anything already exported by the operator.
        if os.environ.get(cred.env_var, "").strip():
            results.append(LoadResult(cred.env_var, "(env)", cred.required, True))
            continue
        resolved_name: Optional[str] = None
        for name in cred.secret_names:
            val = _get_secret(vault, name)
            if val:
                os.environ[cred.env_var] = val
                resolved_name = name
                break
        results.append(
            LoadResult(
                cred.env_var, resolved_name, cred.required, resolved_name is not None
            )
        )
    return results


def _print_report(bank_key: str, results: List[LoadResult]) -> bool:
    spec = BANKS[bank_key]
    print(f"\n{spec.display}  [{spec.key}]")
    all_required_ok = True
    for r in results:
        tag = "PRESENT" if r.present else "MISSING"
        req = "required" if r.required else "optional"
        via = f" via {r.secret_name}" if r.present and r.secret_name else ""
        print(f"  [{tag:7}] {r.env_var}  ({req}){via}")
        if r.required and not r.present:
            all_required_ok = False
    status = "READY" if all_required_ok else "NOT READY — onboarding/secrets missing"
    print(f"  => {status}")
    return all_required_ok


def _self_test(bank_key: str, vault: str = DEFAULT_VAULT) -> int:
    spec = BANKS[bank_key]
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    ensure_env(bank_key, vault=vault)
    try:
        module = __import__(spec.connector_module, fromlist=[spec.connector_class])
        connector_cls = getattr(module, spec.connector_class)
    except Exception as exc:  # pragma: no cover - import-time issues surfaced verbatim
        print(f"  connector import failed: {exc}")
        return 2
    connector = connector_cls()
    try:
        connected = connector.connect({})
    except Exception as exc:
        print(f"  connect() raised (fail-closed): {exc}")
        return 1
    status = getattr(connector, "_connectivity_status", "UNKNOWN")
    print(f"  connect() -> {connected}  status={status}")
    return 0 if connected else 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bank",
        choices=sorted(BANKS.keys()) + ["all"],
        default="all",
        help="Bank to load credentials for.",
    )
    parser.add_argument("--vault", default=DEFAULT_VAULT, help="Azure Key Vault name.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report PRESENT/MISSING per env var (names only). Default mode.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Load creds and run the connector connect() self-test.",
    )
    args = parser.parse_args(argv)

    bank_keys = sorted(BANKS.keys()) if args.bank == "all" else [args.bank]

    if args.self_test:
        rc = 0
        for bank_key in bank_keys:
            print(f"\n=== {BANKS[bank_key].display} self-test ===")
            rc = max(rc, _self_test(bank_key, vault=args.vault))
        return rc

    overall_ok = True
    for bank_key in bank_keys:
        results = ensure_env(bank_key, vault=args.vault)
        overall_ok = _print_report(bank_key, results) and overall_ok
    print()
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
