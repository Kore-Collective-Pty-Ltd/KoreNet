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
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .absa_connector import ABSAConnector
from .bank_zero_connector import BankZeroConnector
from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)
from .bmo_connector import BMOConnector
from .bny_mellon_connector import BNYMellonConnector
from .bofa_connector import BofaConnector
from .capital_one_connector import CapitalOneConnector
from .capitec_connector import CapitecConnector
from .cibc_connector import CIBCConnector
from .citibank_connector import CitibankConnector
from .clearstream_connector import ClearstreamConnector
from .csob_sk_connector import CsobSkConnector
from .desjardins_connector import DesjardinsConnector
from .euroclear_connector import EuroclearConnector
from .fnb_connector import FNBConnector
from .goldman_sachs_connector import GoldmanSachsConnector
from .hsbc_canada_connector import HSBCCanadaConnector
from .international_connector import INTERNATIONAL_BANK_REGISTRY, InternationalConnector
from .investec_connector import InvestecConnector
from .jpmorgan_connector import JPMorganConnector
from .national_bank_connector import NationalBankConnector
from .nedbank_connector import NedbankConnector
from .pnc_connector import PNCConnector
from .rbc_connector import RBCConnector
from .sa_rail_connector import SA_UNIVERSAL_BRANCH_CODES, SARailConnector
from .scotiabank_connector import ScotiabankConnector
from .standard_bank_connector import StandardBankConnector
from .stanlib_connector import StanlibConnector
from .state_street_connector import StateStreetConnector
from .td_bank_us_connector import TDBankUSConnector
from .td_canada_connector import TDCanadaConnector
from .truist_connector import TruistConnector
from .tyme_bank_connector import TymeBankConnector
from .us_bancorp_connector import USBancorpConnector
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
        "connector": "NedbankConnector",
        "status": "INTEGRATION_READY",
    },
    "IVESZAJJ": {
        "name": "Investec Bank",
        "branch": "580105",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
    },
    "CBZAZAJJ": {
        "name": "TymeBank",
        "branch": "678910",
        "connector": "TymeBankConnector",
        "status": "INTEGRATION_READY",
    },
    "ZERMZAJJ": {
        "name": "Bank Zero",
        "branch": "888000",
        "connector": "BankZeroConnector",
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

        def _safe_connect(
            connector: Any, creds: Dict[str, Any], bank_label: str
        ) -> bool:
            # A single rail's auth/mTLS failure marks that rail disconnected
            # (fail-closed for its OWN use) but must NEVER abort initialization of
            # every other rail or the whole API surface (9k+ routes). Mirrors the
            # pre-existing Citibank fail-gate below.
            try:
                return bool(connector.connect(creds))
            except Exception as exc:  # noqa: BLE001 - isolate per-rail failures
                logger.critical(
                    "FAIL-GATE [RailDispatcher]: %s rail unavailable during init - %s",
                    bank_label,
                    exc,
                )
                return False

        # Initialize Standard Bank (sovereign treasury)
        sb_connector = StandardBankConnector(rail_type=BankingRailType.SAMOS_RTGS)
        sb_creds = {**credentials}
        sb_creds["lick_variants"] = lick_variants
        sb_creds["uv_variants"] = uv_variants
        sb_creds["channel"] = credentials.get("channel", "API_GATEWAY")
        sb_connected = _safe_connect(
            sb_connector, sb_creds, "Standard Bank of South Africa"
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
            capitec_connector, credentials, "Capitec Bank"
        )
        self._connectors["CABLZAJJ"] = capitec_connector
        results["CABLZAJJ"] = {
            "bank": "Capitec Bank",
            "connected": capitec_connected,
            "status": capitec_connector.connectivity_status,
        }

        # Initialize other SA banks with their dedicated connector where available,
        # else the generic SA rail connector.
        for bic, info in SA_BANK_REGISTRY.items():
            if bic in ("SBZAZAJJ", "CABLZAJJ"):
                continue  # Already initialized above

            if bic == "NEDSZAJJ":
                connector = NedbankConnector(rail_type=BankingRailType.SAMOS_RTGS)
            elif bic == "CBZAZAJJ":
                connector = TymeBankConnector(rail_type=BankingRailType.SAMOS_RTGS)
            elif bic == "ZERMZAJJ":
                connector = BankZeroConnector(rail_type=BankingRailType.SAMOS_RTGS)
            else:
                connector = SARailConnector(
                    bank_name=info["name"],
                    bic=bic,
                    rail_type=BankingRailType.SAMOS_RTGS,
                )
            connected = _safe_connect(connector, credentials, info["name"])
            self._connectors[bic] = connector
            results[bic] = {
                "bank": info["name"],
                "connected": connected,
                "status": connector.connectivity_status,
            }

        # Initialize Stanlib
        stanlib_connector = StanlibConnector(rail_type=BankingRailType.SAMOS_RTGS)
        stanlib_connected = _safe_connect(
            stanlib_connector, credentials, "Stanlib Asset Management"
        )
        self._connectors["SANLZAJJ"] = stanlib_connector
        results["SANLZAJJ"] = {
            "bank": "Stanlib Asset Management",
            "connected": stanlib_connected,
            "status": stanlib_connector.connectivity_status,
        }

        # Initialize Wells Fargo (US)
        wf_connector = WellsFargoConnector(rail_type=BankingRailType.FEDWIRE)
        wf_connected = _safe_connect(wf_connector, credentials, "Wells Fargo Bank")
        self._connectors["WFBIUS6SXXX"] = wf_connector
        results["WFBIUS6SXXX"] = {
            "bank": "Wells Fargo Bank",
            "connected": wf_connected,
            "status": wf_connector.connectivity_status,
        }

        # Initialize Bank of America (US)
        bofa_connector = BofaConnector(rail_type=BankingRailType.FEDWIRE)
        bofa_connected = _safe_connect(bofa_connector, credentials, "Bank of America")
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

        # Initialize international banks. Major US banks use their dedicated
        # connector class (Fedwire default); everyone else uses the generic
        # InternationalConnector (SWIFT gpi). Banks initialized explicitly above
        # (Citi, BofA, Wells Fargo) are skipped so they are not overwritten.
        us_dedicated = {
            "CHASUS33XXX": JPMorganConnector,
            "GSCMUS33XXX": GoldmanSachsConnector,
            "USBKUS44XXX": USBancorpConnector,
            "PNCCUS33XXX": PNCConnector,
            "SNTRUS3AXXX": TruistConnector,
            "HIBKUS3EXXX": CapitalOneConnector,
            "TDOMUS33XXX": TDBankUSConnector,
            "IRVTUS3NXXX": BNYMellonConnector,
            "SBOSUS33XXX": StateStreetConnector,
        }
        # Major Canadian banks (Big Six + Desjardins + HSBC Canada) use their
        # dedicated connector class with Lynx RTGS as the default rail (Bank of
        # Canada high-value, real-time final settlement); cross-border still
        # falls back to SWIFT gpi / pacs.008 on the connector itself.
        ca_dedicated = {
            "ROYCCAT2XXX": RBCConnector,
            "TDOMCATTXXX": TDCanadaConnector,
            "NOSCCATTXXX": ScotiabankConnector,
            "BOFMCAM2XXX": BMOConnector,
            "CIBCCATTXXX": CIBCConnector,
            "BNDCCAMMXXX": NationalBankConnector,
            "CCDQCAMMXXX": DesjardinsConnector,
            "HKBCCATTXXX": HSBCCanadaConnector,
        }
        for intl_bic, intl_info in INTERNATIONAL_BANK_REGISTRY.items():
            if intl_bic in ("CITIUS33XXX", "BOFAUS3NXXX", "WFBIUS6SXXX"):
                continue
            dedicated_cls = us_dedicated.get(intl_bic)
            ca_cls = ca_dedicated.get(intl_bic)
            if dedicated_cls is not None:
                intl_connector = dedicated_cls(rail_type=BankingRailType.FEDWIRE)
            elif ca_cls is not None:
                intl_connector = ca_cls(rail_type=BankingRailType.LYNX)
            else:
                intl_connector = InternationalConnector(
                    bank_name=intl_info["name"],
                    bic=intl_bic,
                    country=intl_info["country"],
                    currency=intl_info["currency"],
                    rail_type=BankingRailType.SWIFT_GPI,
                )
            intl_connected = _safe_connect(
                intl_connector, credentials, intl_info["name"]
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
            zig_connector, credentials, "Reserve Bank of Zimbabwe (ZIG Rail)"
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
            euroclear_connector, credentials, "Euroclear Bank"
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
            clearstream_connector, credentials, "Clearstream Banking"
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
            investec_connector, credentials, "Investec Bank"
        )
        self._connectors["IVESZAJJXXX"] = investec_connector
        results["IVESZAJJXXX"] = {
            "bank": "Investec Bank",
            "connected": investec_connected,
            "status": investec_connector.connectivity_status,
        }

        # Initialize ABSA
        absa_connector = ABSAConnector()
        absa_connected = _safe_connect(absa_connector, credentials, "ABSA Bank")
        self._connectors["ABSAZAJJXXX"] = absa_connector
        results["ABSAZAJJXXX"] = {
            "bank": "ABSA Bank",
            "connected": absa_connected,
            "status": absa_connector.connectivity_status,
        }

        # Initialize FNB
        fnb_connector = FNBConnector()
        fnb_connected = _safe_connect(
            fnb_connector, credentials, "First National Bank (FNB)"
        )
        self._connectors["FIRNZAJJXXX"] = fnb_connector
        results["FIRNZAJJXXX"] = {
            "bank": "First National Bank (FNB)",
            "connected": fnb_connected,
            "status": fnb_connector.connectivity_status,
        }

        # Initialize shared SWIFT connector.
        # Reuse an instance already handed out via get_swift_connector() so
        # callers that captured the connector before initialize() ran (e.g.
        # API endpoint wiring during a deferred/background warm-up) share the
        # SAME tracker-bearing instance the payment pipeline uses.
        if self._swift_connector is None:
            SWIFTConnectorCls = _get_swift_connector_class()
            self._swift_connector = SWIFTConnectorCls()
        _safe_connect(self._swift_connector, credentials or {}, "SWIFT")

        self._initialized = True
        logger.info(
            "Rail dispatcher initialized: %d connectors (%d connected)",
            len(self._connectors),
            sum(1 for c in self._connectors.values() if c.connected),
        )
        return results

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

        # Apply rail override if specified (copy to avoid mutating caller's object)
        if rail_override:
            request = copy.copy(request)
            request.rail_type = rail_override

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

    def ensure_statement_connectors(self) -> List[str]:
        """Register available statement readers without connecting payment rails."""
        for connector_type, bic in (
            (FNBConnector, "FIRNZAJJXXX"),
            (CapitecConnector, "CABLZAJJ"),
            (CsobSkConnector, "CEKOSKBX"),
        ):
            if self.get_connector(bic) is None:
                self._connectors[bic] = connector_type()
        return list(self._connectors)

    def ingest_all_ledgers(
        self, statements_by_bic, *, max_workers=16, correlation_id=None
    ):
        """Publish statement observations through the existing ingestion service."""
        from .bank_ledger_ingestion import ingest_ledgers_parallel

        connectors = {bic: self.get_connector(bic) for bic in statements_by_bic}
        return ingest_ledgers_parallel(
            connectors,
            statements_by_bic,
            max_workers=max_workers,
            correlation_id=correlation_id,
        )

    def pull_and_ingest_all(
        self,
        accounts_by_bic,
        *,
        since=None,
        until=None,
        max_workers=16,
        correlation_id=None,
    ):
        """Fetch configured statements, distinguishing unavailable readers from errors."""
        from .bank_ledger_ingestion import BankStatement, _default_publish

        correlation_id = correlation_id or str(uuid.uuid4())
        statements, skipped, errors = {}, [], {}
        for bic, account in accounts_by_bic.items():
            connector = self.get_connector(bic)
            if connector is None:
                skipped.append(bic)
                continue
            try:
                statement = connector.fetch_statement(account, since=since, until=until)
                if (
                    not isinstance(statement, BankStatement)
                    or statement.account != account
                ):
                    raise ValueError(
                        "Returned statement does not match the requested account"
                    )
                statements[bic] = statement
            except NotImplementedError:
                skipped.append(bic)
            except Exception as exc:
                errors[bic] = type(exc).__name__
                timestamp = datetime.now(timezone.utc).isoformat()
                failure = {
                    "eventType": "BankStatementRetrievalFailed",
                    "correlationId": correlation_id,
                    "causationId": correlation_id,
                    "timestamp": timestamp,
                    "timestampUtc": timestamp,
                    "severity": "HIGH",
                    "source": "banking-rail-dispatcher",
                    "bic": bic,
                    "exceptionType": type(exc).__name__,
                }
                logger.error(json.dumps(failure))
                _default_publish("korenet-infrastructure-errors", failure)
        results = self.ingest_all_ledgers(
            statements, max_workers=max_workers, correlation_id=correlation_id
        )
        return results, skipped, errors

    def pull_and_ingest_accounts(
        self, accounts, *, since=None, until=None, max_workers=16, correlation_id=None
    ):
        """Retain each account's outcome even when several share the same BIC."""
        accounts = list(accounts)
        labels = [label for _, _, label in accounts]
        if len(set(labels)) != len(labels):
            raise ValueError("Account result labels must be unique")
        correlation_id = correlation_id or str(uuid.uuid4())
        results, skipped, errors = [], [], {}
        for bic, account, label in accounts:
            pulled, unavailable, failed = self.pull_and_ingest_all(
                {bic: account},
                since=since,
                until=until,
                max_workers=max_workers,
                correlation_id=correlation_id,
            )
            results.extend(pulled)
            if unavailable:
                skipped.append(label)
            if failed:
                errors[label] = failed[bic]
        return results, skipped, errors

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
