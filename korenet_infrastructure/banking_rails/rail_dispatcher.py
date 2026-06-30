"""
KoreNet Banking Rail Dispatcher

Central dispatcher that routes payments to the appropriate banking rail connector
based on payment characteristics (BIC, amount, urgency, rail preference).

Integrates with KorePaymentInterceptor to replace placeholder rail dispatch
with real banking rail connectivity.

Supported banks (South Africa):
- Standard Bank (SBZAZAJJ) - Sovereign treasury
- Capitec Bank (CABLZAJJ)
- FirstRand / FNB (FIRNZAJJ)
- Absa (ABSAZAJJ)
- Nedbank (NEDSZAJJ)
- Investec (IVESZAJJ)
- Stanlib (SANLZAJJ) - Standard Bank Group asset management

Supported banks (International):
- Wells Fargo (WFBIUS6SXXX) - US
- Bank of America (BOFAUS3NXXX) - US
- JPMorgan Chase (CHASUS33XXX) - US
- Citibank (CITIUS33XXX) - US
- Barclays (BARCGB2LXXX) - UK
- HSBC (HSBCGB2LXXX) - UK
- Emirates Islamic (MEBLAEADXXX) - UAE
- Deutsche Bank (DEUTDEFFXXX) - DE
- ABN AMRO (ABNANL2AXXX) - NL
"""

import copy
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .absa_connector import ABSAConnector
from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .bofa_connector import BofaConnector
from .capitec_connector import CapitecConnector
from .citibank_connector import CitibankConnector
from .clearstream_connector import ClearstreamConnector
from .euroclear_connector import EuroclearConnector
from .fnb_connector import FNBConnector
from .international_connector import INTERNATIONAL_BANK_REGISTRY, InternationalConnector
from .investec_connector import InvestecConnector
from .sa_rail_connector import SA_UNIVERSAL_BRANCH_CODES, SARailConnector
from .standard_bank_connector import StandardBankConnector
from .stanlib_connector import StanlibConnector
from .wells_fargo_connector import WellsFargoConnector
from .zig_rail_connector import ZIGRailConnector

# Lazy import to avoid circular dependency
_SWIFTConnector = None


def _get_swift_connector_class():
    global _SWIFTConnector
    if _SWIFTConnector is None:
        from ..swift.swift_connector import SWIFTConnector

        _SWIFTConnector = SWIFTConnector
    return _SWIFTConnector


logger = logging.getLogger("KoreNet.BankingRails.Dispatcher")

# BIC to connector mapping for SA banks
SA_BANK_REGISTRY: Dict[str, Dict[str, str]] = {
    "SBZAZAJJ": {
        "name": "Standard Bank of South Africa",
        "branch": "051001",
        "connector": "StandardBankConnector",
        "status": "SOVEREIGN_CONNECTED",
    },
    "CABLZAJJ": {
        "name": "Capitec Bank",
        "branch": "470010",
        "connector": "CapitecConnector",
        "status": "INTEGRATION_READY",
    },
    "FIRNZAJJ": {
        "name": "FirstRand Bank / FNB",
        "branch": "250655",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
    },
    "ABSAZAJJ": {
        "name": "Absa Bank",
        "branch": "632005",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
    },
    "NEDSZAJJ": {
        "name": "Nedbank",
        "branch": "198765",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
    },
    "IVESZAJJ": {
        "name": "Investec Bank",
        "branch": "580105",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
    },
    "SANLZAJJ": {
        "name": "Stanlib Asset Management",
        "branch": "051001",
        "connector": "StanlibConnector",
        "status": "INTEGRATION_READY",
    },
}


class RailDispatcher:
    """
    Central banking rail dispatcher.

    Responsibilities:
    1. Maintain registry of bank connectors
    2. Route payments to appropriate connector based on BIC
    3. Select optimal rail (EFT, PayShap, RTGS) based on payment characteristics
    4. Coordinate payment lifecycle (initiate, poll status, capture slip)
    5. Provide unified health check across all connectors

    FAIL CLOSED: If no connector is found for a BIC, the payment is rejected.
    """

    def __init__(self) -> None:
        self._connectors: Dict[str, BankingRailConnector] = {}
        self._default_credentials: Dict[str, Any] = {}
        self._dispatch_history: List[Dict[str, Any]] = []
        self._initialized = False
        self._swift_connector: Optional[Any] = None

    @property
    def is_initialized(self) -> bool:
        """Whether the dispatcher has been initialized with connectors."""
        return self._initialized

    def initialize(
        self,
        credentials: Optional[Dict[str, Any]] = None,
        lick_variants: Optional[List[str]] = None,
        uv_variants: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Initialize all SA bank connectors.

        Creates and connects connectors for all registered SA banks.
        Standard Bank connector is initialized as sovereign treasury.

        Args:
            credentials: OAuth2 credentials (client_id, client_secret, etc.)
            lick_variants: LICK authentication variants for sovereign auth
            uv_variants: UV authentication variants for sovereign auth

        Returns:
            Initialization report with connector statuses.
        """
        if credentials is None:
            credentials = {}
        else:
            credentials = dict(credentials)
        # FAIL-CLOSED DEFAULT (all banks): unless a caller explicitly opts out,
        # every rail connects in fail-gated mode — real bank credentials are
        # required and there is no synthetic-settlement fallback. A rail that
        # cannot authenticate against its real bank endpoint is marked
        # DISCONNECTED and its payments are REJECTED, never fake-settled.
        credentials.setdefault("fail_gated_no_fallback", True)
        if lick_variants is None:
            lick_variants = []
        if uv_variants is None:
            uv_variants = []

        self._default_credentials = credentials
        results: Dict[str, Any] = {}

        def _safe_connect(connector: Any, creds: Dict[str, Any], bic: str, bank_name: str) -> bool:
            """Connect a rail without aborting boot.

            Mirrors the Citibank fail-gate below: a rail whose live OAuth/mTLS is
            unavailable at boot is marked DISCONNECTED (connect() already sets that
            status before raising) and skipped, so one bank's outage cannot take
            down the whole API (settlement/NCD/health/other rails). Payments through
            a disconnected rail remain FAIL-CLOSED at payment time: with no live
            token the submit carries an empty bearer, the bank returns 401, and the
            payment is rejected -- never a synthetic settlement. This does NOT enable
            sovereign override (which would fake-settle); it only avoids a fatal boot.
            """
            try:
                return connector.connect(creds)
            except Exception as exc:  # noqa: BLE001 - boot resilience; payment path stays fail-closed
                logger.critical(
                    "FAIL-GATE [RailDispatcher]: %s (%s) rail unavailable at boot — %s. "
                    "Rail marked disconnected; payments through it remain fail-closed.",
                    bank_name, bic, exc,
                )
                return False

        # Initialize Standard Bank (sovereign treasury)
        sb_connector = StandardBankConnector(rail_type=BankingRailType.SAMOS_RTGS)
        sb_creds = {**credentials}
        sb_creds["lick_variants"] = lick_variants
        sb_creds["uv_variants"] = uv_variants
        sb_creds["channel"] = credentials.get("channel", "API_GATEWAY")
        sb_connected = _safe_connect(
            sb_connector, sb_creds, "SBZAZAJJ", "Standard Bank of South Africa"
        )
        self._connectors["SBZAZAJJ"] = sb_connector
        results["SBZAZAJJ"] = {
            "bank": "Standard Bank of South Africa",
            "connected": sb_connected,
            "status": sb_connector.connectivity_status,
            "sovereign": True,
        }

        # Initialize Capitec
        capitec_connector = CapitecConnector(rail_type=BankingRailType.SAMOS_RTGS)
        capitec_connected = _safe_connect(
            capitec_connector, credentials, "CABLZAJJ", "Capitec Bank"
        )
        self._connectors["CABLZAJJ"] = capitec_connector
        results["CABLZAJJ"] = {
            "bank": "Capitec Bank",
            "connected": capitec_connected,
            "status": capitec_connector.connectivity_status,
        }

        # Initialize other SA banks with generic SA rail connector
        for bic, info in SA_BANK_REGISTRY.items():
            if bic in ("SBZAZAJJ", "CABLZAJJ"):
                continue  # Already initialized above

            connector = SARailConnector(
                bank_name=info["name"],
                bic=bic,
                rail_type=BankingRailType.SAMOS_RTGS,
            )
            connected = _safe_connect(connector, credentials, bic, info["name"])
            self._connectors[bic] = connector
            results[bic] = {
                "bank": info["name"],
                "connected": connected,
                "status": connector.connectivity_status,
            }

        # Initialize Stanlib
        stanlib_connector = StanlibConnector(rail_type=BankingRailType.SAMOS_RTGS)
        stanlib_connected = _safe_connect(
            stanlib_connector, credentials, "SANLZAJJ", "Stanlib Asset Management"
        )
        self._connectors["SANLZAJJ"] = stanlib_connector
        results["SANLZAJJ"] = {
            "bank": "Stanlib Asset Management",
            "connected": stanlib_connected,
            "status": stanlib_connector.connectivity_status,
        }

        # Initialize Wells Fargo (US)
        wf_connector = WellsFargoConnector(rail_type=BankingRailType.FEDWIRE)
        wf_connected = _safe_connect(
            wf_connector, credentials, "WFBIUS6SXXX", "Wells Fargo Bank"
        )
        self._connectors["WFBIUS6SXXX"] = wf_connector
        results["WFBIUS6SXXX"] = {
            "bank": "Wells Fargo Bank",
            "connected": wf_connected,
            "status": wf_connector.connectivity_status,
        }

        # Initialize Bank of America (US)
        bofa_connector = BofaConnector(rail_type=BankingRailType.FEDWIRE)
        bofa_connected = _safe_connect(
            bofa_connector, credentials, "BOFAUS3NXXX", "Bank of America"
        )
        self._connectors["BOFAUS3NXXX"] = bofa_connector
        results["BOFAUS3NXXX"] = {
            "bank": "Bank of America",
            "connected": bofa_connected,
            "status": bofa_connector.connectivity_status,
        }

        # Initialize Citibank (US) — PACS.008 only, fail-gated
        citi_connector = CitibankConnector(rail_type=BankingRailType.SWIFT_PACS008)
        citi_creds = {**credentials}
        citi_creds["lick_variants"] = lick_variants
        citi_creds["uv_variants"] = uv_variants
        try:
            citi_connected = citi_connector.connect(citi_creds)
        except ConnectionError as exc:
            # FAIL-GATE stays on the Citibank rail itself: the rail is marked
            # disconnected and unusable, but one rail's missing mTLS material
            # must not abort initialization of every other rail/API surface.
            logger.critical(
                "FAIL-GATE [RailDispatcher]: Citibank rail unavailable — %s", exc
            )
            citi_connected = False
        self._connectors["CITIUS33XXX"] = citi_connector
        results["CITIUS33XXX"] = {
            "bank": "Citibank N.A.",
            "connected": citi_connected,
            "status": citi_connector.connectivity_status,
            "pacs_only": True,
            "mt103_blocked": True,
            "fail_gated": True,
        }

        # Initialize international banks
        for intl_bic, intl_info in INTERNATIONAL_BANK_REGISTRY.items():
            if intl_bic in ("CITIUS33XXX", "BOFAUS3NXXX"):
                continue
            intl_connector = InternationalConnector(
                bank_name=intl_info["name"],
                bic=intl_bic,
                country=intl_info["country"],
                currency=intl_info["currency"],
                rail_type=BankingRailType.SWIFT_GPI,
            )
            intl_connected = _safe_connect(
                intl_connector, credentials, intl_bic, intl_info["name"]
            )
            self._connectors[intl_bic] = intl_connector
            results[intl_bic] = {
                "bank": intl_info["name"],
                "connected": intl_connected,
                "status": intl_connector.connectivity_status,
                "country": intl_info["country"],
            }

        # Initialize ZIG Rail (Zimbabwe Gold)
        zig_connector = ZIGRailConnector()
        zig_connected = _safe_connect(
            zig_connector, credentials, "RBZWZWHAXXX", "Reserve Bank of Zimbabwe (ZIG)"
        )
        self._connectors["RBZWZWHAXXX"] = zig_connector
        results["RBZWZWHAXXX"] = {
            "bank": "Reserve Bank of Zimbabwe (ZIG Rail)",
            "connected": zig_connected,
            "status": zig_connector.connectivity_status,
        }

        # Initialize Euroclear
        euroclear_connector = EuroclearConnector()
        euroclear_connected = _safe_connect(
            euroclear_connector, credentials, "MGTCBEBEECL", "Euroclear Bank"
        )
        self._connectors["MGTCBEBEECL"] = euroclear_connector
        results["MGTCBEBEECL"] = {
            "bank": "Euroclear Bank",
            "connected": euroclear_connected,
            "status": euroclear_connector.connectivity_status,
        }

        # Initialize Clearstream
        clearstream_connector = ClearstreamConnector()
        clearstream_connected = _safe_connect(
            clearstream_connector, credentials, "DAKVDEFFXXX", "Clearstream Banking"
        )
        self._connectors["DAKVDEFFXXX"] = clearstream_connector
        results["DAKVDEFFXXX"] = {
            "bank": "Clearstream Banking",
            "connected": clearstream_connected,
            "status": clearstream_connector.connectivity_status,
        }

        # Initialize Investec
        investec_connector = InvestecConnector()
        investec_connected = _safe_connect(
            investec_connector, credentials, "IVESZAJJXXX", "Investec Bank"
        )
        self._connectors["IVESZAJJXXX"] = investec_connector
        results["IVESZAJJXXX"] = {
            "bank": "Investec Bank",
            "connected": investec_connected,
            "status": investec_connector.connectivity_status,
        }

        # Initialize ABSA
        absa_connector = ABSAConnector()
        absa_connected = _safe_connect(
            absa_connector, credentials, "ABSAZAJJXXX", "ABSA Bank"
        )
        self._connectors["ABSAZAJJXXX"] = absa_connector
        results["ABSAZAJJXXX"] = {
            "bank": "ABSA Bank",
            "connected": absa_connected,
            "status": absa_connector.connectivity_status,
        }

        # Initialize FNB
        fnb_connector = FNBConnector()
        fnb_connected = _safe_connect(
            fnb_connector, credentials, "FIRNZAJJXXX", "First National Bank (FNB)"
        )
        self._connectors["FIRNZAJJXXX"] = fnb_connector
        results["FIRNZAJJXXX"] = {
            "bank": "First National Bank (FNB)",
            "connected": fnb_connected,
            "status": fnb_connector.connectivity_status,
        }

        # Initialize shared SWIFT connector
        SWIFTConnectorCls = _get_swift_connector_class()
        self._swift_connector = SWIFTConnectorCls()
        try:
            self._swift_connector.connect(credentials or {})
        except Exception as exc:  # noqa: BLE001 - boot resilience
            logger.critical(
                "FAIL-GATE [RailDispatcher]: shared SWIFT connector unavailable at boot — %s. "
                "Marked disconnected; payment dispatch through it remains fail-closed.",
                exc,
            )

        self._initialized = True
        logger.info(
            "Rail dispatcher initialized: %d connectors (%d connected)",
            len(self._connectors),
            sum(1 for c in self._connectors.values() if c.connected),
        )
        return results

    def recommend_rail(self, request: PaymentRequest):
        """Policy-recommend the rail for a payment via the canonical routing matrix.

        Derives source/destination countries from the BICs and applies the
        sovereign rail-routing policy (ZA PayShap/RTC/SAMOS; US ACH/Fedwire;
        CA ACSS/Lynx; EU SEPA/TARGET2; UK FPS/TARGET2; else SWIFT MX).
        """
        from .rail_routing import recommend_rail_for_request

        return recommend_rail_for_request(request)

    def group_payments_by_rail(self, requests):
        """Group a batch of payment requests by their policy-selected rail.

        Returns ``{BankingRailType: [request, ...]}``; unroutable requests fall
        under the ``None`` key for fail-closed handling by the caller.
        """
        from .rail_routing import group_requests_by_rail

        return group_requests_by_rail(requests)

    def ingest_all_ledgers(
        self,
        statements_by_bic,
        *,
        max_workers: int = 16,
        correlation_id: Optional[str] = None,
    ):
        """Ingest bank ledger/settlement statements for **all banks in parallel**.

        Each entry of ``statements_by_bic`` maps a connector BIC to a
        :class:`~korenet_infrastructure.banking_rails.bank_ledger_ingestion.BankStatement`.
        Every bank is ingested concurrently; per-bank failures are isolated and
        returned as failed :class:`IngestionResult` rows (never raised globally).

        Ingestion is **observability only** — it emits ``StatementIngested`` /
        ``BankCreditObserved`` / ``BankDebitObserved`` (and ``ReconciliationMismatch``
        on an unbalanced statement) onto ``banking-rail-events``; it never mutates
        ledger or settlement state and never moves money.
        """
        from .bank_ledger_ingestion import ingest_ledgers_parallel

        return ingest_ledgers_parallel(
            self._connectors,
            statements_by_bic,
            max_workers=max_workers,
            correlation_id=correlation_id,
        )

    def pull_and_ingest_all(
        self,
        accounts_by_bic,
        *,
        since: Optional[str] = None,
        until: Optional[str] = None,
        max_workers: int = 16,
        correlation_id: Optional[str] = None,
    ):
        """Pull statements from every configured bank and ingest them in parallel.

        ``accounts_by_bic`` maps a connector BIC to the account number to pull.
        Each connector's :meth:`fetch_statement` is invoked concurrently; banks
        without statement retrieval implemented raise ``NotImplementedError`` and
        are **skipped explicitly** (logged), never silently no-op'd. Retrieval
        failures are isolated per bank. The successfully-pulled statements are
        then ingested via :meth:`ingest_all_ledgers`.

        Returns ``(ingestion_results, skipped, errors)`` where ``skipped`` is the
        list of BICs without retrieval wired and ``errors`` maps BIC -> message.
        """
        import uuid as _uuid
        from concurrent.futures import ThreadPoolExecutor, as_completed

        batch_corr = correlation_id or str(_uuid.uuid4())
        statements_by_bic = {}
        skipped: list[str] = []
        errors: dict[str, str] = {}

        def _pull(bic: str, account: str):
            connector = self._connectors.get(bic)
            if connector is None:
                return bic, None, "unknown-bic"
            try:
                stmt = connector.fetch_statement(account, since=since, until=until)
                return bic, stmt, None
            except NotImplementedError:
                return bic, None, "not-implemented"
            except Exception as exc:  # noqa: BLE001 - isolate one bank's retrieval
                return bic, None, f"error:{exc}"

        if accounts_by_bic:
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [
                    pool.submit(_pull, bic, account)
                    for bic, account in accounts_by_bic.items()
                ]
                for fut in as_completed(futures):
                    bic, stmt, status = fut.result()
                    if status == "not-implemented":
                        skipped.append(bic)
                        logger.warning(
                            "ledger pull skipped (no retrieval): bic=%s", bic
                        )
                    elif status is not None:
                        errors[bic] = status
                        logger.error("ledger pull failed: bic=%s %s", bic, status)
                    elif stmt is not None:
                        statements_by_bic[bic] = stmt

        results = self.ingest_all_ledgers(
            statements_by_bic, max_workers=max_workers, correlation_id=batch_corr
        )
        logger.info(
            "pull+ingest cycle | pulled=%d skipped=%d errors=%d corr=%s",
            len(statements_by_bic), len(skipped), len(errors), batch_corr,
        )
        return results, skipped, errors

    def ensure_statement_connectors(self) -> list:
        """Register statement-capable connectors **without connecting**.

        ``initialize`` connects every connector via OAuth, and one bank's auth
        failure aborts the whole cascade — leaving no connectors for read-only
        statement pulling. Registration is independent of connection: each
        connector authenticates on demand inside ``fetch_statement``. This
        registers the connectors that implement ``fetch_statement`` so the
        ledger puller can reach them regardless of the OAuth cascade.
        """
        registered: list = []
        specs = []
        try:
            from .fnb_connector import FNB_BIC, FNBConnector
            specs.append((FNB_BIC, FNBConnector))
        except Exception as exc:  # noqa: BLE001
            logger.warning("FNB connector unavailable for statement pull: %s", exc)
        try:
            from .capitec_connector import CAPITEC_BIC, CapitecConnector
            specs.append((CAPITEC_BIC, CapitecConnector))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Capitec connector unavailable for statement pull: %s", exc)
        for bic, cls in specs:
            if self._resolve_connector(bic) is not None:
                registered.append(bic)
                continue
            try:
                self._connectors[bic] = cls()
                registered.append(bic)
            except Exception as exc:  # noqa: BLE001 - one connector must not block others
                logger.warning("failed to register %s statement connector: %s", bic, exc)
        return registered

    def _resolve_connector(self, bic: str):
        """Look up a connector by BIC, tolerating 8- vs 11-char BIC forms.

        Registry/CRM BICs are often the 8-char institution form (``FIRNZAJJ``)
        while connectors are registered under the 11-char form with a branch
        suffix (``FIRNZAJJXXX``). Match on the 8-char institution root so both
        forms resolve to the same connector.
        """
        if not bic:
            return None
        connector = self._connectors.get(bic)
        if connector is not None:
            return connector
        root = bic[:8].upper()
        # Exact 8-char and common 11-char (root + XXX) forms first.
        for candidate in (root, f"{root}XXX"):
            connector = self._connectors.get(candidate)
            if connector is not None:
                return connector
        # Fall back to any registered connector sharing the 8-char root.
        for key, conn in self._connectors.items():
            if key[:8].upper() == root:
                return conn
        return None

    def pull_and_ingest_accounts(
        self,
        entries,
        *,
        since: Optional[str] = None,
        until: Optional[str] = None,
        max_workers: int = 16,
        correlation_id: Optional[str] = None,
    ):
        """Pull + ingest a list of labelled ``(bic, account, label)`` entries.

        Unlike :meth:`pull_and_ingest_all` (one account per BIC), this accepts
        **multiple accounts at the same BIC** (e.g. several Capitec accounts),
        keyed by a unique ``label``. Each connector's :meth:`fetch_statement` is
        invoked concurrently per account; banks without retrieval wired raise
        ``NotImplementedError`` and are **skipped explicitly** (logged), never
        silently no-op'd. Retrieval failures are isolated per account.

        Returns ``(ingestion_results, skipped, errors)`` where ``skipped`` is the
        list of labels without retrieval wired and ``errors`` maps label ->
        message.
        """
        import uuid as _uuid
        from concurrent.futures import ThreadPoolExecutor, as_completed

        from .bank_ledger_ingestion import BankLedgerIngestor

        batch_corr = correlation_id or str(_uuid.uuid4())
        pulled: list[tuple[str, str, Any]] = []  # (bic, label, statement)
        skipped: list[str] = []
        errors: dict[str, str] = {}

        def _pull(bic: str, account: str, label: str):
            connector = self._resolve_connector(bic)
            if connector is None:
                # No connector wired for this BIC -> retrieval unavailable. Treat
                # as an explicit skip (same class as not-implemented), not an
                # error, so large registries (e.g. CRM accounts at banks without
                # a connector) don't flood the error channel.
                return bic, label, None, "no-connector"
            try:
                stmt = connector.fetch_statement(account, since=since, until=until)
                return bic, label, stmt, None
            except NotImplementedError:
                return bic, label, None, "not-implemented"
            except Exception as exc:  # noqa: BLE001 - isolate one account's retrieval
                return bic, label, None, f"error:{exc}"

        entries = list(entries or [])
        if entries:
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [
                    pool.submit(_pull, bic, account, label)
                    for (bic, account, label) in entries
                ]
                for fut in as_completed(futures):
                    bic, label, stmt, status = fut.result()
                    if status in ("not-implemented", "no-connector"):
                        skipped.append(label)
                        logger.warning(
                            "ledger pull skipped (%s): label=%s bic=%s",
                            status, label, bic,
                        )
                    elif status is not None:
                        errors[label] = status
                        logger.error(
                            "ledger pull failed: label=%s bic=%s %s", label, bic, status
                        )
                    elif stmt is not None:
                        pulled.append((bic, label, stmt))

        # Ingest each pulled statement (supports repeated BICs) with its connector
        # identity. Per-account failures are isolated into the results list.
        ingestor = BankLedgerIngestor()
        results = []
        for bic, label, stmt in pulled:
            connector = self._resolve_connector(bic)
            bank_name = getattr(connector, "bank_name", bic) if connector else bic
            resolved_bic = getattr(connector, "bic", bic) if connector else bic
            try:
                results.append(
                    ingestor.ingest(
                        bank_name=bank_name,
                        bic=resolved_bic,
                        statement=stmt,
                        correlation_id=f"{batch_corr}:{label}",
                    )
                )
            except Exception as exc:  # noqa: BLE001 - isolate one account's ingest
                logger.error("ledger ingest failed: label=%s %s", label, exc)
                errors[label] = f"ingest-error:{exc}"

        logger.info(
            "pull+ingest accounts cycle | pulled=%d skipped=%d errors=%d corr=%s",
            len(pulled), len(skipped), len(errors), batch_corr,
        )
        return results, skipped, errors

    def dispatch_payment(
        self,
        request: PaymentRequest,
        rail_override: Optional[BankingRailType] = None,
    ) -> PaymentResponse:
        """
        Dispatch a payment to the appropriate banking rail.

        Routing logic:
        1. Look up sender BIC connector
        2. Validate beneficiary with destination bank connector
        3. Select optimal rail (or use override)
        4. Initiate payment via sender's connector
        5. Record dispatch in history

        FAIL CLOSED: Unknown BIC or validation failure = REJECTED.
        """
        if not self._initialized:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="DISPATCHER_NOT_INITIALIZED",
                status_message="Rail dispatcher not initialized",
                error_code="NOT_INITIALIZED",
                error_message="Call initialize() before dispatching payments",
            )

        sender_bic = self._resolve_connector_bic(request.sender_bic)
        if sender_bic not in self._connectors:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="UNKNOWN_SENDER_BIC",
                status_message=f"No connector for sender BIC: {sender_bic}",
                error_code="UNKNOWN_BIC",
                error_message=f"Sender BIC {sender_bic} not in connector registry",
            )

        sender_connector = self._connectors[sender_bic]

        if sender_bic.startswith("CITI") and request.uetr and request.kore_id:
            try:
                from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
                    anchor_uetr_for_credentials_gap,
                    citibank_credentials_configured,
                    register_dispatch_anchor,
                )

                if sender_connector.connected and citibank_credentials_configured():
                    register_dispatch_anchor(
                        canonical=request.uetr,
                        transaction_id=request.kore_id,
                        kore_id=request.kore_id,
                        channel=getattr(sender_connector, "_channel", "CITIDIRECT_BE"),
                        state="PENDING_DISPATCH",
                        credentials_ready=True,
                    )
                else:
                    anchor_uetr_for_credentials_gap(
                        canonical=request.uetr,
                        transaction_id=request.kore_id,
                        kore_id=request.kore_id,
                        channel=getattr(sender_connector, "_channel", "CITIDIRECT_BE"),
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Citibank UETR pre-anchor in dispatcher failed: %s", exc)

        if not sender_connector.connected:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="SENDER_NOT_CONNECTED",
                status_message=f"Sender connector {sender_bic} not connected",
                error_code="NOT_CONNECTED",
                error_message=f"Connector for {sender_bic} is not connected",
            )

        # Validate beneficiary if destination connector exists
        beneficiary_bic = request.beneficiary_bic
        if beneficiary_bic in self._connectors:
            dest_connector = self._connectors[beneficiary_bic]
            validation = dest_connector.validate_beneficiary(
                request.beneficiary_account,
                request.beneficiary_branch,
                request.beneficiary_account_type,
            )
            if not validation.get("valid", False):
                return PaymentResponse(
                    kore_id=request.kore_id,
                    uetr=request.uetr,
                    status=PaymentStatus.REJECTED,
                    rail_status="BENEFICIARY_VALIDATION_FAILED",
                    status_message=f"Beneficiary validation failed: {validation.get('errors', [])}",
                    error_code="BENEFICIARY_INVALID",
                    error_message="; ".join(validation.get("errors", [])),
                )
            normalized_branch = validation.get("normalized_branch")
            if normalized_branch and normalized_branch != request.beneficiary_branch:
                request = copy.copy(request)
                request.beneficiary_branch = normalized_branch

        # Resolve the rail: explicit override > canonical policy (when the caller
        # left the default and the source is non-SA) > existing rail_type (ZA
        # default is left for the SA connector to refine). Fail-soft.
        from .rail_routing import (
            country_from_bic,
            requires_node_desk_crossing,
            resolve_dispatch_rail,
        )

        resolved_rail = resolve_dispatch_rail(request, rail_override)
        if resolved_rail != request.rail_type:
            request = copy.copy(request)
            request.rail_type = resolved_rail
            if not rail_override:
                logger.info(
                    "Auto-routed payment %s to %s by policy",
                    request.kore_id,
                    resolved_rail.value,
                )

        # Initiate payment
        response = sender_connector.initiate_payment(request)

        # Record dispatch
        dispatch_record = {
            "dispatch_id": str(uuid.uuid4()),
            "kore_id": request.kore_id,
            "uetr": request.uetr,
            "sender_bic": sender_bic,
            "beneficiary_bic": beneficiary_bic,
            "amount": request.amount,
            "currency": request.currency,
            "rail_type": response.rail_type.value,
            "rail_payment_id": response.rail_payment_id,
            "status": response.status.value,
            # PASA rails are crossed at the PASA node desk when SA domestic.
            "node_desk_crossing": requires_node_desk_crossing(
                response.rail_type, country_from_bic(request.sender_bic)
            ),
            "dispatched_at": datetime.now(timezone.utc).isoformat(),
        }
        self._dispatch_history.append(dispatch_record)

        logger.info(
            "Payment dispatched: %s -> %s, R%.2f via %s (status: %s)",
            sender_bic,
            beneficiary_bic,
            request.amount,
            response.rail_type.value,
            response.status.value,
        )

        return response

    def get_payment_status(
        self, sender_bic: str, rail_payment_id: str
    ) -> PaymentResponse:
        """Get payment status from the sender's connector."""
        sender_bic = self._resolve_connector_bic(sender_bic)
        if sender_bic not in self._connectors:
            return PaymentResponse(
                status=PaymentStatus.FAILED,
                error_code="UNKNOWN_BIC",
                error_message=f"No connector for BIC: {sender_bic}",
            )
        return self._connectors[sender_bic].get_payment_status(rail_payment_id)

    def capture_slip(self, sender_bic: str, rail_payment_id: str) -> SlipCapture:
        """Capture bank slip from the sender's connector."""
        sender_bic = self._resolve_connector_bic(sender_bic)
        if sender_bic not in self._connectors:
            return SlipCapture(
                slip_type="ERROR",
                raw_data={"error": f"No connector for BIC: {sender_bic}"},
            )
        return self._connectors[sender_bic].capture_slip(rail_payment_id)

    def get_connector(self, bic: str) -> Optional[BankingRailConnector]:
        """Get connector for a specific BIC (supports 8/11-char SWIFT forms)."""
        return self._connectors.get(self._resolve_connector_bic(bic))

    def _resolve_connector_bic(self, bic: str) -> str:
        """Resolve BIC to a registered connector key with 8/11-char compatibility."""
        if bic in self._connectors:
            return bic
        if len(bic) >= 8:
            prefix = bic[:8]
            for reg_bic in self._connectors:
                if reg_bic.startswith(prefix):
                    return reg_bic
        return bic

    def get_swift_connector(self) -> Any:
        """Get the shared SWIFT connector instance.

        Returns the same SWIFTConnector that the dispatcher uses internally,
        so API endpoints see the same tracker data as the payment pipeline.
        """
        if self._swift_connector is None:
            SWIFTConnectorCls = _get_swift_connector_class()
            self._swift_connector = SWIFTConnectorCls()
        return self._swift_connector

    def list_connectors(self) -> Dict[str, Dict[str, Any]]:
        """List all registered connectors with their status."""
        return {
            bic: connector.health_check() for bic, connector in self._connectors.items()
        }

    def get_dispatch_history(self) -> List[Dict[str, Any]]:
        """Get dispatch history."""
        return list(self._dispatch_history)

    async def repair_routing_tables(self) -> Dict[str, Any]:
        """Re-initialise any disconnected connectors and return a repair report.

        Called by SovereignStackUnifiedOrchestrator every cycle to keep routing
        tables current.  Connectors that are already connected are left
        untouched.  Returns ``{"repaired": N}`` where N is the count of
        connectors that were reconnected in this cycle.
        """
        repaired = 0
        failed = []
        for bic, connector in self._connectors.items():
            if not connector.connected:
                try:
                    reconnected = connector.connect(self._default_credentials)
                    if reconnected:
                        repaired += 1
                        logger.info("Repaired connector %s", bic)
                    else:
                        failed.append(bic)
                        logger.warning("Connector %s reconnect returned False", bic)
                except Exception as exc:  # noqa: BLE001
                    failed.append(bic)
                    logger.warning("Connector %s repair error: %s", bic, exc)
        return {
            "repaired": repaired,
            "failed": failed,
            "total": len(self._connectors),
        }

    def health_check(self) -> Dict[str, Any]:
        """Full health check across all connectors."""
        connectors_health = self.list_connectors()
        total = len(connectors_health)
        connected = sum(
            1 for h in connectors_health.values() if h.get("connected", False)
        )

        return {
            "dispatcher": "RailDispatcher",
            "initialized": self._initialized,
            "total_connectors": total,
            "connected_connectors": connected,
            "dispatch_count": len(self._dispatch_history),
            "connectors": connectors_health,
        }
