"""
KoreNet Royal Bank of Canada (RBC) Banking Rail Connector.

Royal Bank of Canada (Canada — Big Six):
- Lynx (Bank of Canada high-value RTGS, real-time final), ACSS (retail batch
  clearing via Payments Canada), Interac e-Transfer (real-time retail),
  SWIFT gpi / ISO 20022 pacs.008 (cross-border).
- BIC: ROYCCAT2XXX · Institution number: 003 · API: RBC Express / RBC Payments.

Extends InternationalConnector. FAIL CLOSED on validation failure.
"""

from __future__ import annotations

import glob
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .base import BankingRailType, StatementRetrievalUnavailableError
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.RBC")

RBC_BIC = "ROYCCAT2XXX"
RBC_SWIFT = "ROYCCAT2"
RBC_COUNTRY = "CA"
RBC_CURRENCY = "CAD"
RBC_INSTITUTION = "003"
RBC_API_BASE = os.environ.get("RBC_API_BASE", "https://api.rbc.com/payments/v1")
RBC_AUTH_URL = os.environ.get("RBC_AUTH_URL", "https://api.rbc.com/oauth2/token")

RBC_CHANNELS = {
    "RBC_EXPRESS": "RBC Express",
    "PAYMENTS_API": "RBC Payments API",
    "SWIFT_ALLIANCE": "RBC SWIFT Alliance Access",
    "INBOUND_DIR": "RBC inbound statement file drop",
}

# File extensions collected from an inbound statement drop (MT940 / camt.053).
RBC_INBOUND_MT940_GLOBS = ("*.mt940", "*.sta", "*.fin", "*.txt")
RBC_INBOUND_CAMT053_GLOBS = ("*.xml", "*.camt053")


class NoInboundStatement(NotImplementedError):
    """No statement file was present in the configured inbound directory.

    Subclasses NotImplementedError so the ledger puller records an explicit
    skip — an absent statement must never be read as a statement with no
    transactions.
    """


class RBCConnector(InternationalConnector):
    """Royal Bank of Canada connector — Lynx / ACSS / Interac + SWIFT gpi."""

    def __init__(self, rail_type: BankingRailType = BankingRailType.LYNX) -> None:
        super().__init__(
            bank_name="Royal Bank of Canada",
            bic=RBC_BIC,
            country=RBC_COUNTRY,
            currency=RBC_CURRENCY,
            rail_type=rail_type,
        )
        self._institution_number = RBC_INSTITUTION
        self._channel = "PAYMENTS_API"
        if not self._api_base_url:
            self._api_base_url = RBC_API_BASE

    def connect(self, credentials: Dict[str, Any]) -> bool:
        if credentials.get("api_base_url"):
            self._api_base_url = str(credentials["api_base_url"]).strip()
        if credentials.get("channel"):
            self._channel = str(credentials["channel"]).strip()
        if credentials.get("inbound_dir"):
            self._inbound_dir = str(credentials["inbound_dir"]).strip()
        connected = super().connect(credentials)
        if connected:
            logger.info(
                "Connected to RBC (%s): rail=%s, status=%s",
                self._bic,
                self._rail_type.value,
                self._connectivity_status,
            )
        return connected

    # ------------------------------------------------------------------
    # Statement retrieval (inbound ledger pull)
    # ------------------------------------------------------------------

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised statement for an RBC account.

        Two channels, both fail closed:

        - ``INBOUND_DIR`` / file drop (RBC Express / SWIFT Alliance reporting):
          newest MT940 or camt.053 file under ``RBC_INBOUND_DIR`` (or the
          ``inbound_dir`` connect credential) is parsed and matched to the
          requested account. An empty directory raises
          :class:`NoInboundStatement` — an explicit skip, never an empty
          statement.
        - ``PAYMENTS_API``: ``GET {RBC_API_BASE}/accounts/{account}/statement``
          over the issuance window, normalised through ``statement_from_api``.
          Requires real API credentials (``RBC_CLIENT_ID`` +
          ``RBC_CLIENT_SECRET``, or ``RBC_API_KEY``); without them the account
          is skipped explicitly via
          :class:`StatementRetrievalUnavailableError`.
        """
        inbound_dir = (
            getattr(self, "_inbound_dir", "")
            or os.environ.get("RBC_INBOUND_DIR", "").strip()
        )
        if inbound_dir:
            return self._statement_from_inbound(account, inbound_dir)
        return self._statement_from_api(account, since=since, until=until)

    def _statement_from_inbound(self, account: str, inbound_dir: str):
        """Parse the newest MT940 / camt.053 file in the inbound drop."""
        from .bank_ledger_ingestion import BankStatement  # noqa: F401
        from .csob_sk_camt053 import parse_camt053
        from .mt940_parser import parse_mt940_statements

        if not os.path.isdir(inbound_dir):
            raise StatementRetrievalUnavailableError(
                f"RBC inbound directory {inbound_dir!r} does not exist"
            )
        candidates: List[str] = []
        for pattern in RBC_INBOUND_MT940_GLOBS + RBC_INBOUND_CAMT053_GLOBS:
            candidates.extend(glob.glob(os.path.join(inbound_dir, pattern)))
        if not candidates:
            raise NoInboundStatement(
                f"no MT940/camt.053 statement present in {inbound_dir!r}"
            )
        newest = max(candidates, key=os.path.getmtime)
        with open(newest, "rb") as fh:
            payload = fh.read()

        is_xml = newest.lower().endswith(
            tuple(g.lstrip("*") for g in RBC_INBOUND_CAMT053_GLOBS)
        )
        statements = (
            [parse_camt053(payload, expected_currency=RBC_CURRENCY)]
            if is_xml
            else parse_mt940_statements(payload, expected_currency=RBC_CURRENCY)
        )
        statement = self._select_account_statement(statements, account, newest)
        logger.info(
            "RBC statement collected: file=%s statementId=%s entries=%d "
            "balanced=%s account=%s",
            os.path.basename(newest),
            statement.statement_id,
            len(statement.entries),
            statement.is_balanced(),
            statement.account,
        )
        return statement

    @staticmethod
    def _select_account_statement(statements, account: str, source: str):
        """Match a parsed statement to the requested account.

        Account numbers are matched exactly, then on the suffix form RBC
        statements often carry (transit-account). A multi-statement file with
        no match fails closed rather than attributing entries to the wrong
        account.
        """
        wanted = str(account).strip()
        for statement in statements:
            sa = str(statement.account).strip()
            if sa == wanted or sa.endswith(wanted) or wanted.endswith(sa):
                return statement
        if len(statements) == 1:
            return statements[0]
        raise NoInboundStatement(
            f"{source!r} carries {len(statements)} statements, none matching "
            f"account {wanted!r}"
        )

    def _statement_from_api(self, account: str, *, since=None, until=None):
        """Fetch a statement over the RBC Payments API."""
        from .bank_ledger_ingestion import statement_from_api

        sentinels = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}
        client_id = os.environ.get("RBC_CLIENT_ID", self._client_id).strip()
        client_secret = os.environ.get(
            "RBC_CLIENT_SECRET", self._client_secret
        ).strip()
        api_key = os.environ.get("RBC_API_KEY", self._api_key).strip()
        has_oauth = client_id not in sentinels and client_secret not in sentinels
        if not has_oauth and api_key in sentinels:
            raise StatementRetrievalUnavailableError(
                "RBC statement retrieval requires RBC_CLIENT_ID/"
                "RBC_CLIENT_SECRET or RBC_API_KEY (Key Vault sourced)"
            )

        def _as_date(value, fallback: datetime) -> str:
            if isinstance(value, datetime):
                return value.date().isoformat()
            if isinstance(value, str) and value:
                return value[:10]
            return fallback.date().isoformat()

        until_dt = datetime.now(timezone.utc)
        since_dt = until_dt - timedelta(
            hours=int(os.environ.get("BANK_LEDGER_WINDOW_HOURS", "24"))
        )
        base = (self._api_base_url or RBC_API_BASE).rstrip("/")
        url = (
            f"{base}/accounts/{account}/statement"
            f"?fromDate={_as_date(since, since_dt)}"
            f"&toDate={_as_date(until, until_dt)}"
        )
        extra_headers = {"x-api-key": api_key} if api_key else None
        result = self._http_get(
            url,
            token=self._oauth_token or "",
            extra_headers=extra_headers,
        )
        for attempt in range(3):
            if result.get("ok") or not self._transient(result):
                break
            logger.warning(
                "RBC statement fetch transient failure (HTTP %s) — retry %d/3",
                result.get("status_code"),
                attempt + 1,
            )
            import time

            time.sleep(2 * (attempt + 1))
            result = self._http_get(
                url,
                token=self._oauth_token or "",
                extra_headers=extra_headers,
            )
        if not result.get("ok"):
            raise ConnectionError(
                f"RBC statement fetch failed for {account}: "
                f"HTTP {result.get('status_code')} — {result.get('body')}"
            )
        return statement_from_api(
            account, result.get("body"), default_currency=RBC_CURRENCY
        )

    @staticmethod
    def _transient(result: dict) -> bool:
        """Transport drops (status 0) and gateway 5xx are worth retrying;
        4xx auth/contract errors are definitive — never retried."""
        status = result.get("status_code") or 0
        return status == 0 or status >= 500
