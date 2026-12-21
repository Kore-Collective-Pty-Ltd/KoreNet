"""
KoreNet Capitec Bank Connector

Implements connectivity to Capitec Bank South Africa:
- Payment receipt (as beneficiary bank)
- Account validation (CDV check)
- PayShap support (Capitec was early PayShap adopter)
- Balance notification

Capitec Bank:
- BIC: CABLZAJJ
- Universal Branch Code: 470010
- API: Capitec Business API / Open Banking
"""

import hashlib
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
    StatementRetrievalUnavailableError,
)
from .sa_rail_connector import SAST, SARailConnector

logger = logging.getLogger("KoreNet.BankingRails.Capitec")

# Capitec Bank configuration
CAPITEC_BIC = "CABLZAJJ"
CAPITEC_BRANCH = "470010"
CAPITEC_LEGACY_BRANCH_ALIASES = {
    "450105": CAPITEC_BRANCH,
}
CAPITEC_API_BASE = os.environ.get(
    "CAPITEC_API_BASE",
    os.environ.get(
        "CAPITEC_H2H_API_BASE_URL", "https://api.capitecbank.co.za/open-banking/v1"
    ),
)

# Capitec account number format: 10 digits
CAPITEC_ACCOUNT_LENGTH = 10

# Placeholder values pre-created in Key Vault so the CSI mount exists before
# real bank-supplied values arrive. Any of these (or a "PENDING_*" marker such
# as PENDING_BANK_SUPPLIED_ENDPOINT) must be treated as unset — otherwise the
# OAuth cascade fires with garbage and the failure surfaces as an opaque bank
# error instead of an explicit skip.
_PLACEHOLDER_SENTINELS = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}


def _is_placeholder(value: Any) -> bool:
    if value is None:
        return True
    text = str(value).strip()
    return text in _PLACEHOLDER_SENTINELS or text.upper().startswith("PENDING_")


def _resolve_api_base(credentials: Dict[str, Any]) -> str:
    """Resolve the API base URL, fail-closed on placeholders/non-HTTP values."""
    from urllib.parse import urlparse

    candidate = (
        credentials.get("api_base_url")
        or os.environ.get("CAPITEC_API_BASE")
        or os.environ.get("CAPITEC_H2H_API_BASE_URL")
        or CAPITEC_API_BASE
    )
    if _is_placeholder(candidate):
        raise ConnectionError(
            "Capitec API base URL is unset or a placeholder "
            "(PENDING_BANK_SUPPLIED_ENDPOINT / REPLACE_ME). The endpoint must "
            "come from Capitec's H2H onboarding pack via Key Vault."
        )
    parsed = urlparse(str(candidate))
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConnectionError(
            f"Capitec API base URL is not an absolute http(s) URL: {candidate!r}"
        )
    return str(candidate).rstrip("/")


class CapitecConnector(SARailConnector):
    """
    Capitec Bank connector.

    Extends SARailConnector with Capitec-specific:
    - Account number validation (10-digit format)
    - PayShap early adopter support
    - Savings/transaction account differentiation
    - Business API connectivity

    Capitec is the beneficiary bank for the KoreNet Genesis Transaction.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SAMOS_RTGS,
    ) -> None:
        super().__init__(
            bank_name="Capitec Bank",
            bic=CAPITEC_BIC,
            rail_type=rail_type,
        )
        self._api_base_url = CAPITEC_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """Connect to Capitec Bank API.

        FAIL CLOSED: placeholder or missing credentials / base URL raise
        ``ConnectionError`` rather than attempting OAuth against a dead or
        unintended host.
        """
        base_url = _resolve_api_base(credentials)
        client_id = (
            credentials.get("client_id")
            or os.environ.get("CAPITEC_CLIENT_ID", "")
            or os.environ.get("CAPITEC_BUSINESS_CLIENT_ID", "")
        )
        client_secret = (
            credentials.get("client_secret")
            or os.environ.get("CAPITEC_CLIENT_SECRET", "")
            or os.environ.get("CAPITEC_BUSINESS_CLIENT_SECRET", "")
        )
        if _is_placeholder(client_id) or _is_placeholder(client_secret):
            raise ConnectionError(
                "Capitec credentials are unset or placeholder values "
                "(REPLACE_ME / PENDING_*). Capitec must issue these via its "
                "H2H onboarding pack; they cannot be generated locally."
            )
        credentials = {
            **credentials,
            "api_base_url": base_url,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        self._api_base_url = base_url
        return super().connect(credentials)

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised bank statement from the Capitec Business API.

        FAIL CLOSED: requires ``CAPITEC_CLIENT_ID`` / ``CAPITEC_CLIENT_SECRET``
        (sourced from Key Vault). Without them the account is skipped explicitly
        (raises ``StatementRetrievalUnavailableError``). A non-OK HTTP response
        raises so the puller records it as a pull error.
        """
        import os
        from urllib.parse import urlencode

        from .bank_ledger_ingestion import statement_from_api

        # Placeholder values pre-created in Key Vault so the CSI mount exists
        # before real credentials arrive. Must be treated as unset — otherwise
        # the OAuth cascade fires with garbage and the failure surfaces as an
        # opaque bank error instead of an explicit skip.
        client_id = os.environ.get("CAPITEC_CLIENT_ID", "") or os.environ.get(
            "CAPITEC_BUSINESS_CLIENT_ID", ""
        )
        client_secret = os.environ.get("CAPITEC_CLIENT_SECRET", "") or os.environ.get(
            "CAPITEC_BUSINESS_CLIENT_SECRET", ""
        )
        if _is_placeholder(client_id) or _is_placeholder(client_secret):
            raise StatementRetrievalUnavailableError(
                "Capitec statement retrieval requires CAPITEC_CLIENT_ID/"
                "CAPITEC_CLIENT_SECRET from Key Vault (unset or placeholder)"
            )
        if not self._connected:
            self.connect(
                {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "api_base_url": CAPITEC_API_BASE,
                    "token_url": os.environ.get(
                        "CAPITEC_TOKEN_URL",
                        "https://api.capitecbank.co.za/oauth/token",
                    ),
                }
            )
        self._ensure_token_valid()
        params = {}
        if since:
            params["fromDate"] = since
        if until:
            params["toDate"] = until
        query = f"?{urlencode(params)}" if params else ""
        url = f"{self._api_base_url}/accounts/{account}/statement{query}"
        result = self._http_get(url, token=self._oauth_token or "")
        if not result.get("ok"):
            raise ConnectionError(
                f"Capitec statement fetch failed for {account}: "
                f"HTTP {result.get('status_code')} — {result.get('body')}"
            )
        return statement_from_api(
            account,
            result.get("body"),
            default_currency="ZAR",
            source_channel="capitec-business-api",
            source_format="open-banking-json",
        )

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate Capitec beneficiary account.

        Capitec-specific checks:
        - Account number must be 10 digits
        - Branch code must be 470010 (universal)
        - CDV (Check Digit Verification) for Capitec format
        """
        normalized_branch = CAPITEC_LEGACY_BRANCH_ALIASES.get(branch, branch)
        result = super().validate_beneficiary(account, normalized_branch, account_type)

        # Capitec-specific validation
        capitec_errors: List[str] = []
        warnings: List[str] = list(result.get("warnings", []))

        if account and len(account) != CAPITEC_ACCOUNT_LENGTH:
            capitec_errors.append(
                f"Capitec account must be {CAPITEC_ACCOUNT_LENGTH} digits, "
                f"got {len(account)}"
            )

        if branch in CAPITEC_LEGACY_BRANCH_ALIASES:
            warnings.append(
                "Capitec legacy branch code "
                f"{branch} normalized to universal branch {CAPITEC_BRANCH}"
            )
        elif branch and branch != CAPITEC_BRANCH:
            capitec_errors.append(
                f"Capitec universal branch code is {CAPITEC_BRANCH}, got {branch}"
            )

        if capitec_errors:
            result["valid"] = False
            result["errors"].extend(capitec_errors)

        result["bank"] = "Capitec Bank"
        result["bic"] = CAPITEC_BIC
        result["universal_branch"] = CAPITEC_BRANCH
        result["normalized_branch"] = normalized_branch
        result["warnings"] = warnings

        return result

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """
        Capture Capitec Bank confirmation slip.

        Enriches base slip with Capitec-specific details.
        """
        slip = super().capture_slip(rail_payment_id)

        if rail_payment_id in self._payment_history:
            slip.raw_data["capitec_bank"] = {
                "bank_name": "Capitec Bank",
                "bic": CAPITEC_BIC,
                "branch": CAPITEC_BRANCH,
                "api_version": "v1",
                "payshap_enabled": True,
                "beneficiary_notification": "SMS + Push",
            }
            slip.compute_hash()

        return slip

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        base.update(
            {
                "capitec_api": self._api_base_url,
                "payshap_enabled": True,
                "account_format": f"{CAPITEC_ACCOUNT_LENGTH} digits",
            }
        )
        return base
