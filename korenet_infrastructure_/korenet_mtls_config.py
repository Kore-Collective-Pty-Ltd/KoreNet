#!/usr/bin/env python3
"""
KoreNet Universal mTLS Configuration Module v7.7.7

Configures the SUPERADMIN mTLS certificate for all bank API calls.
Entity-level authentication: one certificate covers all accounts under Kore Collective.

Supported Banks:
  - Wells Fargo Bank, N.A. (WFBIUS6S)
  - Bank of America, N.A. (BOFAUS3N)
  - JPMorgan Chase Bank, N.A. (CHASUS33)
  - Citibank, N.A. (CITIUS33)
  - HSBC Bank plc (HSBCGB2L)
  - Barclays Bank plc (BARCGB22)
  - Deutsche Bank AG (DEUTDEFF)
  - ABSA Bank Ltd (ABSAZAJJ)
  - Standard Bank of South Africa (SBZAZAJJ)
  - FirstRand Bank / FNB (FIRNZAJJ)
  - Nedbank Ltd (NEDSZAJJ)
  - Investec Bank Ltd (LOYDGB2L)
  - Capitec Bank Ltd (CABORAJJ)
  - STANLIB (via Standard Bank custody)
  - Equity Bank Uganda (EABORUKK)
  - Bank of China (BKCHCNBJ)

Certificate Source:
  1. Environment variables: KORENET_SUPERADMIN_MTLS_CERT / KORENET_SUPERADMIN_MTLS_KEY
  2. Azure Key Vault: korenet-kv / superadmin-mtls-cert / superadmin-mtls-key
  3. File paths: /etc/korenet/certs/superadmin.pem / superadmin.key

Auth: bryan@korenet.cloud (SUPERADMIN)
Entity: Kore Collective Pty Ltd (2020/118214/07)
"""

import atexit
import base64
import json
import logging
import os
import ssl
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

# =============================================================================
# BANK REGISTRY - All supported banks with API endpoints and mTLS config
# =============================================================================

BANK_REGISTRY: Dict[str, Dict] = {
    "WELLS_FARGO": {
        "bankName": "Wells Fargo Bank, N.A.",
        "swift": "WFBIUS6S",
        "swiftFull": "WFBIUS6SXXX",
        "country": "US",
        "routing": "121000248",
        "apiBaseUrl": "https://api.wellsfargo.com",
        "achEndpoint": "/ach/v2/payments/direct-debits",
        "transferEndpoint": "/transfer/v1/payments",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+apikey",
        "apiKeyHeader": "Gateway-API-Key",
        "apiKeySecretRef": "kv:WELLSFARGO-ACH-API-KEY",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "BANK_OF_AMERICA": {
        "bankName": "Bank of America, N.A.",
        "swift": "BOFAUS3N",
        "swiftFull": "BOFAUS3NXXX",
        "country": "US",
        "routing": "026009593",
        "apiBaseUrl": "https://api.bankofamerica.com",
        "transferEndpoint": "/payments/v1/transfers",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://oauth.bankofamerica.com/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "JPMORGAN_CHASE": {
        "bankName": "JPMorgan Chase Bank, N.A.",
        "swift": "CHASUS33",
        "swiftFull": "CHASUS33XXX",
        "country": "US",
        "routing": "021000021",
        "apiBaseUrl": "https://apigateway.jpmorgan.com",
        "transferEndpoint": "/payments/v2/transfers",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://authe.jpmorganchase.com/as/token.oauth2",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "CITIBANK": {
        "bankName": "Citibank, N.A.",
        "swift": "CITIUS33",
        "swiftFull": "CITIUS33XXX",
        "country": "US",
        "routing": "021000089",
        "apiBaseUrl": "https://api.citi.com",
        "transferEndpoint": "/citiconnect/payments/v1",
        "accountsEndpoint": "/citiconnect/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.citi.com/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "MORGAN_STANLEY": {
        "bankName": "Morgan Stanley Bank, N.A.",
        "swift": "MSNYUS33",
        "swiftFull": "MSNYUS33XXX",
        "country": "US",
        "routing": "021100361",
        "apiBaseUrl": "https://api.morganstanley.com",
        "transferEndpoint": "/banking/v1/payments",
        "accountsEndpoint": "/banking/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.morganstanley.com/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "HSBC": {
        "bankName": "HSBC Bank plc",
        "swift": "HSBCGB2L",
        "swiftFull": "HSBCGB2LXXX",
        "country": "GB",
        "apiBaseUrl": "https://api.hsbc.com",
        "transferEndpoint": "/payments/v1",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.hsbc.com/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "BARCLAYS": {
        "bankName": "Barclays Bank plc",
        "swift": "BARCGB22",
        "swiftFull": "BARCGB22XXX",
        "country": "GB",
        "apiBaseUrl": "https://api.barclays.com",
        "transferEndpoint": "/payments/v1/domestic-payments",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.barclays.com/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "DEUTSCHE_BANK": {
        "bankName": "Deutsche Bank AG",
        "swift": "DEUTDEFF",
        "swiftFull": "DEUTDEFFXXX",
        "country": "DE",
        "apiBaseUrl": "https://api.db.com",
        "transferEndpoint": "/gw/dbapi/paymentInitiation/payments/v1",
        "accountsEndpoint": "/gw/dbapi/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.db.com/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "ABSA": {
        "bankName": "ABSA Bank Ltd",
        "swift": "ABSAZAJJ",
        "swiftFull": "ABSAZAJJXXX",
        "country": "ZA",
        "apiBaseUrl": "https://api.absa.co.za",
        "transferEndpoint": "/banking/v1/payments",
        "accountsEndpoint": "/banking/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.absa.co.za/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "STANDARD_BANK": {
        "bankName": "Standard Bank of South Africa",
        "swift": "SBZAZAJJ",
        "swiftFull": "SBZAZAJJXXX",
        "country": "ZA",
        "apiBaseUrl": os.environ.get("STANDARD_BANK_API_BASE_URL", ""),
        "transferEndpoint": "/open-banking/v1/payments",
        "accountsEndpoint": "/open-banking/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": os.environ.get("STANDARD_BANK_TOKEN_URL", ""),
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "FNB": {
        "bankName": "FirstRand Bank Ltd (FNB)",
        "swift": "FIRNZAJJ",
        "swiftFull": "FIRNZAJJXXX",
        "country": "ZA",
        "apiBaseUrl": "https://api.fnb.co.za",
        "transferEndpoint": "/banking/v1/payments",
        "accountsEndpoint": "/banking/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.fnb.co.za/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "NEDBANK": {
        "bankName": "Nedbank Ltd",
        "swift": "NEDSZAJJ",
        "swiftFull": "NEDSZAJJXXX",
        "country": "ZA",
        "apiBaseUrl": "https://api.nedbank.co.za",
        "transferEndpoint": "/open-banking/v1/payments",
        "accountsEndpoint": "/open-banking/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.nedbank.co.za/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "INVESTEC": {
        "bankName": "Investec Bank Ltd",
        "swift": "LOYDGB2L",
        "swiftFull": "LOYDGB2LXXX",
        "country": "ZA",
        "apiBaseUrl": "https://openapi.investec.com",
        "transferEndpoint": "/za/pb/v1/accounts/transfermultiple",
        "accountsEndpoint": "/za/pb/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://openapi.investec.com/identity/v2/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "CAPITEC": {
        "bankName": "Capitec Bank Ltd",
        "swift": "CABORAJJ",
        "swiftFull": "CABORAJJXXX",
        "country": "ZA",
        "apiBaseUrl": "https://api.capitecbank.co.za",
        "transferEndpoint": "/open-banking/v1/payments",
        "accountsEndpoint": "/open-banking/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.capitecbank.co.za/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "STANLIB": {
        "bankName": "STANLIB (Standard Bank Custody)",
        "swift": "SBZAZAJJ",
        "swiftFull": "SBZAZAJJXXX",
        "country": "ZA",
        "apiBaseUrl": os.environ.get("STANDARD_BANK_API_BASE_URL", ""),
        "transferEndpoint": "/custody/v1/payments",
        "accountsEndpoint": "/custody/v1/accounts",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": os.environ.get("STANDARD_BANK_TOKEN_URL", ""),
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "EQUITY_BANK_UGANDA": {
        "bankName": "Equity Bank Uganda",
        "swift": "EABORUKK",
        "swiftFull": "EABORUKKXXX",
        "country": "UG",
        "apiBaseUrl": "https://api.equitybankgroup.com",
        "transferEndpoint": "/payments/v1/transfers",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.equitybankgroup.com/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
    "BANK_OF_CHINA": {
        "bankName": "Bank of China",
        "swift": "BKCHCNBJ",
        "swiftFull": "BKCHCNBJXXX",
        "country": "CN",
        "apiBaseUrl": "https://api.boc.cn",
        "transferEndpoint": "/payments/v1/transfers",
        "accountsEndpoint": "/accounts/v1",
        "authMode": "mtls+oauth2",
        "tokenEndpoint": "https://api.boc.cn/oauth2/token",
        "mtls": {
            "enabled": True,
            "certSource": "superadmin",
            "entityLevel": True,
            "entityName": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
        },
    },
}

# =============================================================================
# KORENET API ENDPOINTS (internal, also use SUPERADMIN mTLS)
# =============================================================================

KORENET_API_REGISTRY = {
    "CORELEDGER": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "accounts": "/api/v1/coreledger/accounts",
            "transactions": "/api/v1/coreledger/transactions",
            "balances": "/api/v1/coreledger/balances",
            "ledgerEntries": "/api/v1/coreledger/entries",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
    "LICK": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "activate": "/api/v1/lick/activate",
            "verify": "/api/v1/lick/verify",
            "variants": "/api/v1/lick/variants",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
    "UV": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "trace": "/api/v1/universal-visibility/trace",
            "modes": "/api/v1/universal-visibility/modes",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
    "OMNIVISION": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "spectrum": "/api/v1/omnivision/spectrum",
            "modes": "/api/v1/omnivision/modes",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
    "ULL": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "broadcast": "/api/v1/ull/broadcast",
            "status": "/api/v1/ull/status",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
    "ONBOARDING": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "register": "/api/v1/onboarding/register",
            "status": "/api/v1/onboarding/status",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
    "WELLS_FARGO_ACH": {
        "baseUrl": "https://api.korenet.cloud",
        "endpoints": {
            "submitDirectDebit": "/api/wells-fargo-ach/submit-direct-debit",
            "paymentStatus": "/api/wells-fargo-ach/payment-status",
            "submitBatch": "/api/wells-fargo-ach/submit-batch",
            "vaultToAccount": "/api/wells-fargo-ach/vault-to-account",
        },
        "mtls": {"enabled": True, "certSource": "superadmin"},
    },
}


# =============================================================================
# mTLS CERTIFICATE MANAGER
# =============================================================================


def normalize_pem_material(raw: str) -> str:
    """
    Normalize PEM from Key Vault / env: literal \\n, base64 blobs, missing newlines.
    Never logs material; returns empty string if input is empty.
    """
    text = (raw or "").strip().strip('"').strip("'")
    if not text:
        return ""
    if "\\n" in text:
        text = text.replace("\\n", "\n")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    for _ in range(3):
        if "-----BEGIN" in text:
            break
        try:
            decoded = base64.b64decode(text, validate=True).decode("utf-8").strip()
            if decoded and decoded != text:
                text = decoded
            else:
                break
        except Exception:
            break
    if "-----BEGIN" in text:
        for marker in (
            "-----BEGIN CERTIFICATE-----",
            "-----BEGIN RSA PRIVATE KEY-----",
            "-----BEGIN PRIVATE KEY-----",
            "-----BEGIN ENCRYPTED PRIVATE KEY-----",
        ):
            if marker in text and f"{marker}\n" not in text:
                text = text.replace(marker, f"{marker}\n", 1)
        for end_marker in (
            "-----END CERTIFICATE-----",
            "-----END RSA PRIVATE KEY-----",
            "-----END PRIVATE KEY-----",
            "-----END ENCRYPTED PRIVATE KEY-----",
        ):
            if end_marker in text and f"\n{end_marker}" not in text:
                text = text.replace(end_marker, f"\n{end_marker}", 1)
    if "-----BEGIN" in text and not text.endswith("\n"):
        text = text + "\n"
    return text


def mtls_pems_loadable(cert_pem: str, key_pem: str) -> bool:
    """Return True if cert/key pair loads for TLS client auth (no logging)."""
    cert = normalize_pem_material(cert_pem)
    key = normalize_pem_material(key_pem)
    if not cert or not key or "-----BEGIN" not in cert or "-----BEGIN" not in key:
        return False
    cert_fd, cert_path = tempfile.mkstemp(
        suffix=".pem", prefix="korenet_mtls_probe_cert_"
    )
    key_fd, key_path = tempfile.mkstemp(suffix=".pem", prefix="korenet_mtls_probe_key_")
    try:
        with os.fdopen(cert_fd, "w", encoding="utf-8") as f:
            f.write(cert)
        with os.fdopen(key_fd, "w", encoding="utf-8") as f:
            f.write(key)
        os.chmod(key_path, 0o600)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_cert_chain(cert_path, key_path)
        return True
    except ssl.SSLError:
        return False
    finally:
        for path in (cert_path, key_path):
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass


class KoreNetMtlsCertificateManager:
    """
    Universal mTLS certificate manager for all KoreNet and bank API calls.

    Loads the SUPERADMIN certificate from environment, Azure Key Vault, or filesystem.
    Provides configured requests.Session objects for any bank.

    Usage:
        mgr = KoreNetMtlsCertificateManager()
        session = mgr.get_session("WELLS_FARGO")
        resp = session.post(url, json=payload, headers=headers)
    """

    def __init__(self):
        self._cert_pem: Optional[str] = None
        self._key_pem: Optional[str] = None
        self._cert_file: Optional[str] = None
        self._key_file: Optional[str] = None
        self._temp_files: list = []
        self._sessions: Dict[str, requests.Session] = {}
        self._loaded = False
        self._load_certificate()
        atexit.register(self._cleanup_temp_files)

    def _load_certificate(self):
        """Load SUPERADMIN mTLS certificate from available sources"""

        # Source 1: Environment variables (PEM content)
        cert_env = os.getenv("KORENET_SUPERADMIN_MTLS_CERT")
        key_env = os.getenv("KORENET_SUPERADMIN_MTLS_KEY")

        if cert_env and key_env:
            self._cert_pem = normalize_pem_material(cert_env)
            self._key_pem = normalize_pem_material(key_env)
            if not mtls_pems_loadable(self._cert_pem, self._key_pem):
                logger.warning(
                    "mTLS SUPERADMIN cert/key from environment failed PEM validation "
                    "(check KV formatting: newlines, base64, cert/key pair)"
                )
                self._cert_pem = None
                self._key_pem = None
            else:
                self._write_temp_files()
                self._loaded = True
                logger.info(
                    "mTLS SUPERADMIN certificate loaded from environment variables"
                )
                return

        # Source 2: File paths
        cert_paths = [
            "/etc/korenet/certs/superadmin.pem",
            os.path.expanduser("~/.korenet/certs/superadmin.pem"),
            "/tmp/korenet_superadmin_mtls_cert.pem",
        ]
        key_paths = [
            "/etc/korenet/certs/superadmin.key",
            os.path.expanduser("~/.korenet/certs/superadmin.key"),
            "/tmp/korenet_superadmin_mtls_key.pem",
        ]

        for cert_path, key_path in zip(cert_paths, key_paths):
            if os.path.exists(cert_path) and os.path.exists(key_path):
                self._cert_file = cert_path
                self._key_file = key_path
                self._loaded = True
                logger.info(
                    f"mTLS SUPERADMIN certificate loaded from filesystem: {cert_path}"
                )
                return

        # Source 3: Azure Key Vault (koreconfigsa / korenet-kv via az CLI)
        if self._try_load_from_key_vault():
            return

        logger.warning(
            "mTLS SUPERADMIN certificate not found. "
            "Set KORENET_SUPERADMIN_MTLS_CERT and KORENET_SUPERADMIN_MTLS_KEY environment variables, "
            "or place cert at /etc/korenet/certs/superadmin.pem"
        )

    def _try_load_from_key_vault(self) -> bool:
        """Load SUPERADMIN PEM from Azure Key Vault (no secret values logged)."""
        vault = os.getenv("KORENET_MTLS_KEYVAULT_NAME", "koreconfigsa").strip()
        cert_name = os.getenv(
            "KORENET_SUPERADMIN_MTLS_CERT_SECRET",
            "bryan-korenet-superadmin-mtls-cert",
        ).strip()
        key_name = os.getenv(
            "KORENET_SUPERADMIN_MTLS_KEY_SECRET",
            "bryan-korenet-superadmin-mtls-key",
        ).strip()
        fallbacks = [
            (vault, cert_name, key_name),
            ("korenet-kv", "superadmin-mtls-cert", "superadmin-mtls-key"),
        ]
        seen: set[tuple[str, str, str]] = set()
        for v_name, c_name, k_name in fallbacks:
            key = (v_name, c_name, k_name)
            if key in seen or not v_name or not c_name or not k_name:
                continue
            seen.add(key)
            cert_pem, key_pem = _fetch_keyvault_pem_pair(v_name, c_name, k_name)
            if not cert_pem or not key_pem:
                continue
            cert_pem = normalize_pem_material(cert_pem)
            key_pem = normalize_pem_material(key_pem)
            if mtls_pems_loadable(cert_pem, key_pem):
                self._cert_pem = cert_pem
                self._key_pem = key_pem
                self._write_temp_files()
                self._loaded = True
                logger.info(
                    "mTLS SUPERADMIN certificate loaded from Azure Key Vault (%s)",
                    v_name,
                )
                return True
        return False

    def _write_temp_files(self):
        """Write PEM content to secure temp files for requests library"""
        cert_fd, cert_path = tempfile.mkstemp(
            suffix=".pem", prefix="korenet_superadmin_cert_"
        )
        key_fd, key_path = tempfile.mkstemp(
            suffix=".pem", prefix="korenet_superadmin_key_"
        )

        with os.fdopen(cert_fd, "w") as f:
            f.write(self._cert_pem)
        with os.fdopen(key_fd, "w") as f:
            f.write(self._key_pem)

        os.chmod(key_path, 0o600)

        self._cert_file = cert_path
        self._key_file = key_path
        self._temp_files.extend([cert_path, key_path])

    def _cleanup_temp_files(self):
        """Remove temp files containing private key material on shutdown"""
        for path in self._temp_files:
            try:
                if os.path.exists(path):
                    os.remove(path)
                    logger.debug(f"Cleaned up temp file: {path}")
            except OSError as e:
                logger.warning(f"Failed to clean up temp file {path}: {e}")

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def cert_files(self) -> Optional[Tuple[str, str]]:
        if self._cert_file and self._key_file:
            return (self._cert_file, self._key_file)
        return None

    def get_session(self, bank_key: Optional[str] = None) -> requests.Session:
        """
        Get a requests.Session configured with mTLS for the specified bank.

        Args:
            bank_key: Bank identifier from BANK_REGISTRY (e.g. "WELLS_FARGO", "ABSA").
                      If None, returns a generic mTLS session for KoreNet APIs.

        Returns:
            requests.Session with mTLS cert attached if available.
        """
        cache_key = bank_key or "__korenet__"

        if cache_key in self._sessions:
            return self._sessions[cache_key]

        session = requests.Session()

        if self._loaded and self._cert_file and self._key_file:
            session.cert = (self._cert_file, self._key_file)
            logger.info(
                f"mTLS session created for {'KoreNet' if not bank_key else bank_key} (SUPERADMIN entity-level)"
            )
        else:
            logger.warning(
                f"mTLS not configured for {'KoreNet' if not bank_key else bank_key} - using standard HTTPS"
            )

        self._sessions[cache_key] = session
        return session

    def get_bank_config(self, bank_key: str) -> Optional[Dict]:
        """Get full bank configuration by key"""
        return BANK_REGISTRY.get(bank_key)

    def get_bank_api_url(
        self, bank_key: str, endpoint_type: str = "transferEndpoint"
    ) -> Optional[str]:
        """Get full API URL for a bank endpoint"""
        config = BANK_REGISTRY.get(bank_key)
        if not config:
            return None
        base = config.get("apiBaseUrl", "")
        endpoint = config.get(endpoint_type, "")
        return f"{base}{endpoint}" if base and endpoint else None

    def get_korenet_session(self, service: str = "CORELEDGER") -> requests.Session:
        """Get a session for KoreNet internal APIs"""
        return self.get_session(f"KORENET_{service}")

    def get_all_bank_sessions(self) -> Dict[str, requests.Session]:
        """Get sessions for all configured banks"""
        sessions = {}
        for bank_key in BANK_REGISTRY:
            sessions[bank_key] = self.get_session(bank_key)
        return sessions

    def get_auth_headers(
        self, bank_key: str, bearer_token: str = "", api_key: str = ""
    ) -> Dict[str, str]:
        """Get authentication headers for a specific bank"""
        config = BANK_REGISTRY.get(bank_key, {})
        headers = {
            "Content-Type": "application/json",
            "X-KoreNet-Entity": "Kore Collective Pty Ltd",
            "X-KoreNet-Entity-ID": "2020/118214/07",
            "X-KoreNet-Auth": "SUPERADMIN",
            "X-KoreNet-Auth-Method": "mTLS+LICK",
        }

        if bearer_token:
            headers["Authorization"] = f"Bearer {bearer_token}"

        api_key_header = config.get("apiKeyHeader")
        if api_key_header and api_key:
            headers[api_key_header] = api_key

        return headers

    def status(self) -> Dict:
        """Return mTLS configuration status for all banks"""
        banks_status = {}
        for bank_key, config in BANK_REGISTRY.items():
            mtls_config = config.get("mtls", {})
            banks_status[bank_key] = {
                "bankName": config["bankName"],
                "swift": config["swift"],
                "country": config["country"],
                "apiBaseUrl": config["apiBaseUrl"],
                "authMode": config.get("authMode", "unknown"),
                "mtlsEnabled": mtls_config.get("enabled", False),
                "mtlsCertSource": mtls_config.get("certSource", "none"),
                "mtlsEntityLevel": mtls_config.get("entityLevel", False),
                "mtlsCertLoaded": self._loaded,
            }

        return {
            "version": "7.7.7",
            "certLoaded": self._loaded,
            "certSource": (
                "environment"
                if os.getenv("KORENET_SUPERADMIN_MTLS_CERT")
                else (
                    "filesystem"
                    if self._cert_file and not self._cert_pem
                    else "azure_keyvault" if self._loaded else "not_loaded"
                )
            ),
            "entity": "Kore Collective Pty Ltd",
            "entityId": "2020/118214/07",
            "authLevel": "SUPERADMIN",
            "authUser": "bryan@korenet.cloud",
            "totalBanks": len(BANK_REGISTRY),
            "banks": banks_status,
            "korenetServices": list(KORENET_API_REGISTRY.keys()),
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================


def _fetch_keyvault_pem_pair(
    vault_name: str, cert_secret: str, key_secret: str
) -> Tuple[str, str]:
    """Return (cert_pem, key_pem) from Key Vault or empty strings on failure."""
    import subprocess

    az = os.environ.get(
        "AZURE_CLI_PATH",
        r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd",
    )
    if not Path(az).is_file():
        az = "az"

    def _show(name: str) -> str:
        try:
            proc = subprocess.run(
                [
                    az,
                    "keyvault",
                    "secret",
                    "show",
                    "--vault-name",
                    vault_name,
                    "--name",
                    name,
                    "--query",
                    "value",
                    "-o",
                    "tsv",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (FileNotFoundError, OSError, subprocess.SubprocessError) as exc:
            logger.warning(
                "Key Vault secret fetch via az CLI unavailable (%s); "
                "falling back to other mTLS sources",
                type(exc).__name__,
            )
            return ""
        if proc.returncode != 0:
            return ""
        return proc.stdout.strip()

    return _show(cert_secret), _show(key_secret)


def load_superadmin_mtls_into_environ(
    *,
    vault_name: Optional[str] = None,
    cert_secret: Optional[str] = None,
    key_secret: Optional[str] = None,
) -> bool:
    """
    Fetch SUPERADMIN mTLS PEM from Key Vault into process env and reload manager.
    Returns True when cert/key are loadable. Does not log secret material.
    """
    vault = (
        vault_name or os.getenv("KORENET_MTLS_KEYVAULT_NAME", "koreconfigsa")
    ).strip()
    c_name = (
        cert_secret
        or os.getenv(
            "KORENET_SUPERADMIN_MTLS_CERT_SECRET", "bryan-korenet-superadmin-mtls-cert"
        )
    ).strip()
    k_name = (
        key_secret
        or os.getenv(
            "KORENET_SUPERADMIN_MTLS_KEY_SECRET", "bryan-korenet-superadmin-mtls-key"
        )
    ).strip()
    cert_pem, key_pem = _fetch_keyvault_pem_pair(vault, c_name, k_name)
    if not cert_pem or not key_pem:
        return False
    cert_pem = normalize_pem_material(cert_pem)
    key_pem = normalize_pem_material(key_pem)
    if not mtls_pems_loadable(cert_pem, key_pem):
        return False
    os.environ["KORENET_SUPERADMIN_MTLS_CERT"] = cert_pem
    os.environ["KORENET_SUPERADMIN_MTLS_KEY"] = key_pem
    os.environ.setdefault("CITIBANK_MTLS_REQUIRED", "1")
    os.environ.setdefault("KORENET_MTLS_SUPERADMIN_OVERRIDE", "1")
    os.environ.setdefault("KORENET_SOVEREIGN_STACK_OVERRIDE", "1")
    reload_mtls_manager()
    return get_mtls_manager().is_loaded


_manager: Optional[KoreNetMtlsCertificateManager] = None


def reload_mtls_manager() -> KoreNetMtlsCertificateManager:
    """Drop cached manager and reload certificate material (after env/KV bootstrap)."""
    global _manager
    if _manager is not None:
        _manager._cleanup_temp_files()
        _manager._sessions.clear()
    _manager = KoreNetMtlsCertificateManager()
    return _manager


def get_mtls_manager() -> KoreNetMtlsCertificateManager:
    """Get the singleton mTLS certificate manager"""
    global _manager
    if _manager is None:
        _manager = KoreNetMtlsCertificateManager()
    return _manager


def get_bank_session(bank_key: str) -> requests.Session:
    """Convenience: Get an mTLS session for a specific bank"""
    return get_mtls_manager().get_session(bank_key)


def get_korenet_session(service: str = "CORELEDGER") -> requests.Session:
    """Convenience: Get an mTLS session for KoreNet internal APIs"""
    return get_mtls_manager().get_korenet_session(service)


# =============================================================================
# CLI / STANDALONE USAGE
# =============================================================================


def main():
    """Print mTLS configuration status for all banks"""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )

    mgr = KoreNetMtlsCertificateManager()
    status = mgr.status()

    print("\n" + "=" * 80)
    print("KORENET v7.7.7 - UNIVERSAL mTLS CONFIGURATION STATUS")
    print("=" * 80)
    print(f"  Certificate Loaded:  {status['certLoaded']}")
    print(f"  Certificate Source:  {status['certSource']}")
    print(f"  Entity:              {status['entity']}")
    print(f"  Entity ID:           {status['entityId']}")
    print(f"  Auth Level:          {status['authLevel']}")
    print(f"  Auth User:           {status['authUser']}")
    print(f"  Total Banks:         {status['totalBanks']}")
    print(f"  KoreNet Services:    {', '.join(status['korenetServices'])}")
    print("=" * 80)

    print("\n  BANK API mTLS STATUS:")
    print("  " + "-" * 76)
    for bank_key, bank_status in status["banks"].items():
        cert_status = "LOADED" if bank_status["mtlsCertLoaded"] else "NOT LOADED"
        print(
            f"  {bank_key:25s} | {bank_status['swift']:12s} | {bank_status['country']:3s} | "
            f"mTLS: {bank_status['mtlsEnabled']} | Cert: {cert_status} | "
            f"Auth: {bank_status['authMode']}"
        )
    print("  " + "-" * 76)

    # Save status JSON
    output_path = Path(
        f"mtls_config_status_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(output_path, "w") as f:
        json.dump(status, f, indent=2)
    print(f"\n  Status saved: {output_path}")
    print("=" * 80)

    return status


if __name__ == "__main__":
    main()
