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

import asyncio
import copy
import hashlib
import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .abn_amro_connector import ABNAmroConnector
from .absa_connector import ABSAConnector
from .agent_node_connector import AgentNodeConnector, agent_node_url_for
from .bank_zero_connector import BankZeroConnector
from .barclays_connector import BarclaysConnector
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
from .credential_guard import scrub_credential_env
from .csob_sk_connector import CsobSkConnector
from .desjardins_connector import DesjardinsConnector
from .deutsche_bank_connector import DeutscheBankConnector
from .euroclear_connector import EuroclearConnector
from .fnb_connector import FNBConnector
from .goldman_sachs_connector import GoldmanSachsConnector
from .hsbc_canada_connector import HSBCCanadaConnector
from .international_connector import INTERNATIONAL_BANK_REGISTRY, InternationalConnector
from .investec_connector import InvestecConnector
from .jpmorgan_connector import JPMorganConnector
from .korenet_sa_connector import KoreNetSAConnector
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

# BankStatementRetrievalFailed emit throttle. A fresh RailDispatcher is
# constructed per orchestrator/ledger-puller cycle, so throttle state is
# module-level (keyed by BIC). First failure per BIC emits immediately;
# repeats of the same exception class are suppressed and counted until the
# heartbeat interval elapses (default 1h, override via
# RAIL_STATEMENT_FAIL_HEARTBEAT_SECONDS).
_STATEMENT_FAIL_EMIT: Dict[str, Dict[str, Any]] = {}
_STATEMENT_FAIL_HEARTBEAT_SECONDS = float(
    os.environ.get("RAIL_STATEMENT_FAIL_HEARTBEAT_SECONDS", "3600")
)

# BIC to connector mapping for SA banks
SA_BANK_REGISTRY: Dict[str, Dict[str, str]] = {
    "SBZAZAJJ": {
        "name": "Standard Bank of South Africa",
        "branch": "051001",
        "connector": "StandardBankConnector",
        # Static registry label only — live status comes from
        # connector.connectivity_status after connect(). Must never claim
        # SOVEREIGN_CONNECTED here: that status is only truthful after auth
        # and health actually verified.
        "status": "INTEGRATION_READY",
        "agent_node_slug": "standardbank",
        "api_base_url": "https://api.standardbank.co.za/open-banking/v3.1",
        # Matches StandardBankApi__H2H__AuthUrl on korenet-korenet-api.
        "auth_url": "https://api.standardbank.co.za/oauth2/token",
    },
    "CABLZAJJ": {
        "name": "Capitec Bank",
        "branch": "470010",
        "connector": "CapitecConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "capitec",
        "api_base_url": "https://api.capitecbank.co.za/open-banking/v1",
        "auth_url": "https://api.capitecbank.co.za/oauth2/token",
    },
    "FIRNZAJJ": {
        "name": "FirstRand Bank / FNB",
        "branch": "250655",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "fnb-bank",
        "api_base_url": "https://api.p.fnb.co.za/apigateway",
        "auth_url": "https://api.p.fnb.co.za/apigateway/oauth2/token/v2",
        # FNB's token endpoint rejects unknown scope claims (invalid_scope) —
        # omit the scope field for this bank.
        "oauth_scope": "",
    },
    "ABSAZAJJ": {
        "name": "Absa Bank",
        "branch": "632005",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "absa",
        "api_base_url": "https://api.absa.africa/payments/v1",
        "auth_url": "https://api.absa.africa/oauth2/token",
    },
    "NEDSZAJJ": {
        "name": "Nedbank",
        "branch": "198765",
        "connector": "NedbankConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "nedbank",
        "api_base_url": "https://api.nedbank.co.za/apimarket/v3",
        "auth_url": "https://api.nedbank.co.za/oauth2/token",
    },
    "IVESZAJJ": {
        "name": "Investec Bank",
        "branch": "580105",
        "connector": "SARailConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "investec",
        "api_base_url": "https://openapi.investec.com/za/pb/v1",
        "auth_url": "https://openapi.investec.com/identity/v2/oauth2/token",
    },
    "CBZAZAJJ": {
        "name": "TymeBank",
        "branch": "678910",
        "connector": "TymeBankConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "tymebank",
        "api_base_url": "https://api.tymebank.co.za/v1",
        "auth_url": "https://api.tymebank.co.za/oauth2/token",
    },
    "ZERMZAJJ": {
        "name": "Bank Zero",
        "branch": "888000",
        "connector": "BankZeroConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "zerobank",
        "api_base_url": "https://api.bankzero.co.za/v1",
        "auth_url": "https://api.bankzero.co.za/oauth2/token",
    },
    "SANLZAJJ": {
        "name": "Stanlib Asset Management",
        "branch": "051001",
        "connector": "StanlibConnector",
        "status": "INTEGRATION_READY",
        "agent_node_slug": "stanlib",
        "api_base_url": "https://api.stanlib.com/open-banking/v1",
    },
    # KoreNet's own synthetic sender BIC — not a bank. Resolves to
    # KoreNetSAConnector, which submits SA domestic rails to the KoreNet API
    # (service-JWT auth). No agent_node_slug: there is no bank agent node for
    # KoreNet itself, so agent-node transport requests fail closed.
    "KORENETZAXXX": {
        "name": "KoreNet SA Settlement Hub",
        "branch": "",
        "connector": "KoreNetSAConnector",
        "status": "INTEGRATION_READY",
        "api_base_url": "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080/api/v1",
    },
}

# Per-bank environment-variable prefix for connector credentials. Dedicated
# connector classes already read these envs directly; this map lets the
# dispatcher inject the same per-bank credentials into the generic
# SARailConnector (and any connector that takes creds via connect()) instead
# of forcing every bank onto a single shared KORENET_CLIENT_* pair.
SA_BANK_ENV_PREFIX: Dict[str, str] = {
    "SBZAZAJJ": "STANDARD_BANK",
    "CABLZAJJ": "CAPITEC",
    "FIRNZAJJ": "FNB",
    "ABSAZAJJ": "ABSA",
    "NEDSZAJJ": "NEDBANK",
    "IVESZAJJ": "INVESTEC",
    "CBZAZAJJ": "TYME_BANK",
    "ZERMZAJJ": "BANK_ZERO",
    "SANLZAJJ": "STANLIB",
    "KORENETZAXXX": "KORENET_SA",
}


_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


def _connector_transport(connector: Any) -> str:
    """Actual transport used by a connector instance."""
    explicit = getattr(connector, "transport", None) or getattr(
        connector, "rail_transport", None
    )
    if explicit:
        return str(explicit).strip().lower()
    return "agent-node" if isinstance(connector, AgentNodeConnector) else "direct"


def _resolve_bank_credentials(bic: str, base: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge generic dispatcher credentials with per-bank env credentials.

    Per-bank env vars ({PREFIX}_CLIENT_ID / _CLIENT_SECRET / _AUTH_URL /
    _TOKEN_URL / _API_BASE / _API_BASE_URL / _CERT_PATH) override the generic
    KORENET_CLIENT_* pair for that BIC only. Where env is absent, per-bank
    endpoint defaults from SA_BANK_REGISTRY apply so connectors never fall
    back to the shared (dead) KoreNet auth host. Credentials still fall back
    to the generic pair when no per-bank secret is present — fail-closed
    behaviour is unchanged.
    """
    env = os.environ
    creds = dict(base)
    prefix = SA_BANK_ENV_PREFIX.get(bic)
    if prefix:
        # G-P0-010 fail-closed credential-shape guard: any {PREFIX}_*
        # credential env that is a placeholder literal, too short, pure
        # repeated characters, or byte-identical to a sibling credential
        # (e.g. FNB_CLIENT_ID == FNB_CLIENT_SECRET) is treated as unset —
        # popped from the environment and never injected into creds, so the
        # rail falls back to the generic pair / fails closed exactly like a
        # REPLACE_ME sentinel. Logs env names + rule names only, never
        # values, and never raises for one bank's bad credential set.
        scrub_credential_env(env, scope=f"rail-dispatch:{bic}", only_prefixes=[prefix])
    registry = SA_BANK_REGISTRY.get(bic, {})
    overrides = {
        "client_id": env.get(f"{prefix}_CLIENT_ID") if prefix else None,
        "client_secret": env.get(f"{prefix}_CLIENT_SECRET") if prefix else None,
        "api_base_url": (
            (env.get(f"{prefix}_API_BASE") or env.get(f"{prefix}_API_BASE_URL"))
            if prefix
            else None
        )
        or registry.get("api_base_url"),
        "token_url": (
            (env.get(f"{prefix}_AUTH_URL") or env.get(f"{prefix}_TOKEN_URL"))
            if prefix
            else None
        )
        or registry.get("auth_url"),
        # Dedicated connectors (e.g. StandardBankConnector) read "auth_url"
        # while the generic SARailConnector reads "token_url" — emit both.
        "auth_url": (
            (env.get(f"{prefix}_AUTH_URL") or env.get(f"{prefix}_TOKEN_URL"))
            if prefix
            else None
        )
        or registry.get("auth_url"),
        "agent_node_url": (env.get(f"{prefix}_AGENT_NODE_URL") if prefix else None)
        or (
            agent_node_url_for(registry["agent_node_slug"])
            if registry.get("agent_node_slug")
            else None
        ),
        "cert_path": env.get(f"{prefix}_CERT_PATH") if prefix else None,
    }
    for key, value in overrides.items():
        if value:
            creds[key] = value
    # OAuth scope: {PREFIX}_OAUTH_SCOPE env wins; otherwise the registry
    # default applies. An explicit empty string means "omit scope" (banks
    # like FNB return invalid_scope for unknown scope claims); omitted from
    # creds entirely means "keep the connector default".
    scope = (
        env[f"{prefix}_OAUTH_SCOPE"]
        if prefix and f"{prefix}_OAUTH_SCOPE" in env
        else registry.get("oauth_scope")
    )
    if scope is not None:
        creds["oauth_scope"] = scope
    return creds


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
        # Per-transaction transport selection: ``_connectors`` keeps the
        # policy-selected primary for health/back-compat, while
        # ``_rail_transports``/``_rail_transport_builders`` let dispatch_payment
        # choose direct vs agent-node per PaymentRequest without rebuilding the
        # whole registry.
        self._rail_transports: Dict[str, Dict[str, BankingRailConnector]] = {}
        self._rail_transport_builders: Dict[str, Dict[str, Any]] = {}
        self._rail_transport_policy = (
            os.environ.get("KORENET_RAIL_TRANSPORT", "direct").strip().lower()
        )
        self._transport_build_lock = threading.Lock()
        self._transport_build_locks: Dict[tuple, threading.Lock] = {}
        self._transport_build_failures: Dict[tuple, float] = {}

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

        def _safe_construct(factory: Any, bank_label: str) -> Any:
            # Same isolation for __init__: a constructor that raises (missing
            # config, env reads, etc.) must not prevent every later connector
            # from registering. Returns None on failure; the caller skips
            # registration but records the rail as unavailable.
            try:
                return factory()
            except Exception as exc:  # noqa: BLE001 - isolate per-rail failures
                logger.critical(
                    "FAIL-GATE [RailDispatcher]: %s connector construction failed - %s",
                    bank_label,
                    exc,
                )
                return None

        def _register(
            bic: str, connector: Any, connected: bool, bank_label: str, **extra: Any
        ) -> None:
            # Record the rail even when construction failed: None -> CONSTRUCTION_FAILED
            # so callers see the rail exists-but-unavailable rather than no-connector.
            if connector is None:
                results[bic] = {
                    "bank": bank_label,
                    "connected": False,
                    "status": "CONSTRUCTION_FAILED",
                    **extra,
                }
                return
            self._connectors[bic] = connector
            results[bic] = {
                "bank": bank_label,
                "connected": connected,
                "status": connector.connectivity_status,
                **extra,
            }

        # Rail transport selection:
        #   direct     — bank HTTPS connectors only (default; unchanged)
        #   agent-node — SA rails terminate at each bank's in-cluster agent
        #                node (RTN): instruction -> ICI -> RTN evidence ->
        #                universal-settlement -> ledger-sync workers/mesh/QGM
        #   hybrid     — direct first; if the bank API is unreachable the
        #                agent node is tried and only replaces the connector
        #                when it actually connects
        transport = os.environ.get("KORENET_RAIL_TRANSPORT", "direct").strip().lower()
        self._rail_transport_policy = transport or "direct"

        def _builder_for(factory: Any, creds: Dict[str, Any], bank_label: str):
            def _build() -> tuple:
                conn = _safe_construct(factory, bank_label)
                ok = (
                    _safe_connect(conn, dict(creds), bank_label)
                    if conn is not None
                    else False
                )
                return conn, ok

            return _build

        def _remember_primary(bic: str, connector: Any) -> None:
            if connector is not None:
                self._rail_transports.setdefault(bic, {})[
                    _connector_transport(connector)
                ] = connector

        def _agent_node_connect(
            bic: str, info: Dict[str, Any], creds: Dict[str, Any], bank_label: str
        ) -> tuple:
            if not info.get("agent_node_slug"):
                return None, False
            conn = _safe_construct(
                lambda: AgentNodeConnector(
                    bank_name=info["name"],
                    bic=bic,
                    rail_type=BankingRailType.SAMOS_RTGS,
                    agent_node_url=creds.get("agent_node_url", ""),
                ),
                bank_label,
            )
            if conn is None:
                return None, False
            return conn, _safe_connect(conn, creds, bank_label)

        def _connect_sa_rail(
            bic: str, direct_factory: Any, bank_label: str, creds: Dict[str, Any]
        ) -> tuple:
            info = SA_BANK_REGISTRY.get(bic, {})
            # Register lazy per-transport builders so dispatch_payment can honor
            # a per-transaction transport without paying connect() cost for
            # every alternate at initialize() time.
            self._rail_transport_builders.setdefault(bic, {})["direct"] = (
                _builder_for(direct_factory, creds, bank_label)
            )
            if info.get("agent_node_slug"):
                self._rail_transport_builders.setdefault(bic, {})[
                    "agent-node"
                ] = lambda bic=bic, info=info, creds=creds, bank_label=bank_label: (
                    _agent_node_connect(bic, info, dict(creds), bank_label)
                )
            if transport == "agent-node":
                connector, connected = _agent_node_connect(
                    bic, info, creds, bank_label
                )
                _remember_primary(bic, connector)
                return connector, connected
            connector = _safe_construct(direct_factory, bank_label)
            connected = (
                _safe_connect(connector, creds, bank_label)
                if connector is not None
                else False
            )
            if transport == "hybrid" and not connected:
                an_conn, an_ok = _agent_node_connect(bic, info, creds, bank_label)
                if an_ok:
                    connector, connected = an_conn, an_ok
            _remember_primary(bic, connector)
            return connector, connected

        # Initialize Standard Bank (sovereign treasury)
        sb_creds = _resolve_bank_credentials("SBZAZAJJ", credentials)
        sb_creds["lick_variants"] = lick_variants
        sb_creds["uv_variants"] = uv_variants
        sb_creds["channel"] = credentials.get("channel", "API_GATEWAY")
        sb_connector, sb_connected = _connect_sa_rail(
            "SBZAZAJJ",
            lambda: StandardBankConnector(rail_type=BankingRailType.SAMOS_RTGS),
            "Standard Bank of South Africa",
            sb_creds,
        )
        _register(
            "SBZAZAJJ",
            sb_connector,
            sb_connected,
            "Standard Bank of South Africa",
            sovereign=True,
        )

        # Initialize Capitec
        capitec_connector, capitec_connected = _connect_sa_rail(
            "CABLZAJJ",
            lambda: CapitecConnector(rail_type=BankingRailType.SAMOS_RTGS),
            "Capitec Bank",
            _resolve_bank_credentials("CABLZAJJ", credentials),
        )
        _register("CABLZAJJ", capitec_connector, capitec_connected, "Capitec Bank")

        # Initialize other SA banks with their dedicated connector where available,
        # else the generic SA rail connector.
        for bic, info in SA_BANK_REGISTRY.items():
            if bic in ("SBZAZAJJ", "CABLZAJJ", "SANLZAJJ"):
                continue  # Already initialized above / dedicated block below

            if bic == "NEDSZAJJ":
                factory = lambda: NedbankConnector(rail_type=BankingRailType.SAMOS_RTGS)
            elif bic == "CBZAZAJJ":
                factory = lambda: TymeBankConnector(
                    rail_type=BankingRailType.SAMOS_RTGS
                )
            elif bic == "ZERMZAJJ":
                factory = lambda: BankZeroConnector(
                    rail_type=BankingRailType.SAMOS_RTGS
                )
            elif bic == "KORENETZAXXX":
                factory = lambda: KoreNetSAConnector(
                    bank_name=info["name"],
                    bic=bic,
                    rail_type=BankingRailType.RTC,
                )
            else:
                factory = lambda bic=bic, info=info: SARailConnector(
                    bank_name=info["name"],
                    bic=bic,
                    rail_type=BankingRailType.SAMOS_RTGS,
                )
            connector, connected = _connect_sa_rail(
                bic,
                factory,
                info["name"],
                _resolve_bank_credentials(bic, credentials),
            )
            _register(bic, connector, connected, info["name"])

        # Initialize Stanlib (dedicated connector; skipped in the generic SA loop)
        stanlib_connector, stanlib_connected = _connect_sa_rail(
            "SANLZAJJ",
            lambda: StanlibConnector(rail_type=BankingRailType.SAMOS_RTGS),
            "Stanlib Asset Management",
            _resolve_bank_credentials("SANLZAJJ", credentials),
        )
        _register(
            "SANLZAJJ",
            stanlib_connector,
            stanlib_connected,
            "Stanlib Asset Management",
        )

        # Initialize Barclays (GB). The direct API-key rail is primary under
        # direct/hybrid transport; the in-cluster barclays-agent-node remains
        # the explicit agent-node transport and hybrid fallback. The escrow
        # debtor BIC BUKBGB22 aliases to the selected connector.
        barclays_creds = _resolve_bank_credentials("BARCGB22", credentials)
        barclays_creds.setdefault("agent_node_url", agent_node_url_for("barclays"))

        def _barclays_agent_node():
            return _safe_construct(
                lambda: AgentNodeConnector(
                    bank_name="Barclays Bank",
                    bic="BARCGB22",
                    rail_type=BankingRailType.SWIFT_PACS008,
                    agent_node_url=barclays_creds["agent_node_url"],
                ),
                "Barclays Bank",
            )

        def _barclays_agent_build() -> tuple:
            conn = _barclays_agent_node()
            return conn, (
                _safe_connect(conn, dict(barclays_creds), "Barclays Bank")
                if conn is not None
                else False
            )

        self._rail_transport_builders.setdefault("BARCGB22", {})["direct"] = (
            _builder_for(
                lambda: BarclaysConnector(rail_type=BankingRailType.CHAPS),
                barclays_creds,
                "Barclays Bank",
            )
        )
        self._rail_transport_builders.setdefault("BARCGB22", {})[
            "agent-node"
        ] = _barclays_agent_build

        if transport == "agent-node":
            barclays_connector = _barclays_agent_node()
        else:
            barclays_connector = _safe_construct(
                lambda: BarclaysConnector(rail_type=BankingRailType.CHAPS),
                "Barclays Bank",
            )
        barclays_connected = (
            _safe_connect(barclays_connector, barclays_creds, "Barclays Bank")
            if barclays_connector is not None
            else False
        )
        if transport == "hybrid" and not barclays_connected:
            _barclays_node = _barclays_agent_node()
            _barclays_node_connected = (
                _safe_connect(_barclays_node, barclays_creds, "Barclays Bank")
                if _barclays_node is not None
                else False
            )
            if _barclays_node_connected:
                barclays_connector = _barclays_node
                barclays_connected = True
        _register("BARCGB22", barclays_connector, barclays_connected, "Barclays Bank")
        _remember_primary("BARCGB22", barclays_connector)
        if barclays_connector is not None:
            self._connectors["BUKBGB22"] = barclays_connector
            self._rail_transports.setdefault("BUKBGB22", {})[
                _connector_transport(barclays_connector)
            ] = barclays_connector

        # Initialize Deutsche Bank (DE). The API-key rail is primary for the
        # held API credential; deutsche-bank-agent-node remains the explicit
        # agent-node transport and hybrid fallback.
        deutsche_creds = dict(credentials)
        deutsche_creds.setdefault("agent_node_url", agent_node_url_for("deutsche-bank"))

        def _deutsche_agent_node():
            return _safe_construct(
                lambda: AgentNodeConnector(
                    bank_name="Deutsche Bank",
                    bic="DEUTDEFF",
                    rail_type=BankingRailType.SWIFT_PACS008,
                    agent_node_url=deutsche_creds["agent_node_url"],
                    validation_profile="obu",
                ),
                "Deutsche Bank",
            )

        def _deutsche_agent_build() -> tuple:
            conn = _deutsche_agent_node()
            return conn, (
                _safe_connect(conn, dict(deutsche_creds), "Deutsche Bank")
                if conn is not None
                else False
            )

        self._rail_transport_builders.setdefault("DEUTDEFF", {})["direct"] = (
            _builder_for(
                lambda: DeutscheBankConnector(rail_type=BankingRailType.SEPA_SCT),
                deutsche_creds,
                "Deutsche Bank",
            )
        )
        self._rail_transport_builders.setdefault("DEUTDEFF", {})[
            "agent-node"
        ] = _deutsche_agent_build

        if transport == "agent-node":
            deutsche_connector = _deutsche_agent_node()
        else:
            deutsche_connector = _safe_construct(
                lambda: DeutscheBankConnector(rail_type=BankingRailType.SEPA_SCT),
                "Deutsche Bank",
            )
        deutsche_connected = (
            _safe_connect(deutsche_connector, deutsche_creds, "Deutsche Bank")
            if deutsche_connector is not None
            else False
        )
        if transport == "hybrid" and not deutsche_connected:
            _deutsche_node = _deutsche_agent_node()
            _deutsche_node_connected = (
                _safe_connect(_deutsche_node, deutsche_creds, "Deutsche Bank")
                if _deutsche_node is not None
                else False
            )
            if _deutsche_node_connected:
                deutsche_connector = _deutsche_node
                deutsche_connected = True
        _register(
            "DEUTDEFF",
            deutsche_connector,
            deutsche_connected,
            "Deutsche Bank",
            country="DE",
        )
        _remember_primary("DEUTDEFF", deutsche_connector)

        # Initialize Modhumoti (BD, OBU) — staged transactions terminate at
        # the in-cluster modhumoti-agent-node (RTN). Registered as destination
        # connector for beneficiary validation on the Barclays corridor.
        modhumoti_creds = _resolve_bank_credentials("MODHBDDH", credentials)
        modhumoti_creds.setdefault("agent_node_url", agent_node_url_for("modhumoti"))

        def _modhumoti_agent_build() -> tuple:
            conn = _safe_construct(
                lambda: AgentNodeConnector(
                    bank_name="Modhumoti Bank PLC",
                    bic="MODHBDDH",
                    rail_type=BankingRailType.SWIFT_PACS008,
                    agent_node_url=modhumoti_creds["agent_node_url"],
                    validation_profile="obu",
                ),
                "Modhumoti Bank PLC",
            )
            return conn, (
                _safe_connect(conn, dict(modhumoti_creds), "Modhumoti Bank PLC")
                if conn is not None
                else False
            )

        self._rail_transport_builders.setdefault("MODHBDDH", {})[
            "agent-node"
        ] = _modhumoti_agent_build

        modhumoti_connector, modhumoti_connected = _modhumoti_agent_build()
        _register("MODHBDDH", modhumoti_connector, modhumoti_connected, "Modhumoti Bank PLC")
        _remember_primary("MODHBDDH", modhumoti_connector)

        # Across-the-board agent-node connectors — every deployed bank-agent
        # node (RTN) gets a staged-transaction connector keyed by its BIC.
        # Non-SA BICs use the OBU validation profile; SA BICs already
        # registered above are skipped.
        _AGENT_NODE_BIC_SLUG = {
            # Major SA banks — these BICs are also SA_BANK_REGISTRY keys; the
            # mesh-forward creditor lookup only consults this map, so without
            # them the beneficiary-side agent node never sees the inbound leg
            # and no CREDIT_EVIDENCE can be classified.
            "SBZAZAJJ": "standardbank",
            "CABLZAJJ": "capitec",
            "FIRNZAJJ": "fnb-bank",
            "ABSAZAJJ": "absa",
            "NEDSZAJJ": "nedbank",
            "IVESZAJJ": "investec",
            "CBZAZAJJ": "tymebank",
            "ZERMZAJJ": "zerobank",
            "SANLZAJJ": "stanlib",
            # Southern Africa (ZA + neighbours)
            "AFRCZAJJ": "african-bank",
            "BIDVZAJJ": "bidvest",
            "DISCZAJJ": "discovery",
            "LOYDZA2X": "discovery",
            "EMLMZAJJ": "eml-mutual",
            "GRIDZAJJ": "grindrod",
            "ITHLZAJJ": "ithala",
            "LISAZAJJ": "mercantile",
            "POSKZAJJ": "postbank",
            "SARBZAJP": "sarb",
            "SASFZAJJ": "sasfin",
            "UBANZAJJ": "ubank",
            # Uganda
            "BARCUGKX": "absa-uganda",
            "UGBAUGKA": "bank-of-uganda",
            "CITIUGKA": "citibank-uganda",
            "DFCUUGKA": "dfcu-uganda",
            "EQBLUGKA": "equity-uganda",
            "SBICUGKX": "stanbic-uganda",
            # UK / Europe / Nordics
            "HBUKGB4B": "hsbc-uk",
            "LOYDGB2L": "lloyds",
            "INGBNL2A": "ing",
            "RABONL2U": "rabobank",
            "DEUTDEFF": "deutsche-bank",
            "EFGBLULL": "efg",
            "CEKOSKBX": "csob-sk",
            # North America
            "BOFAUS3N": "bank-of-america",
            "IRVTUS3N": "bny-mellon",
            "CSCHUS6S": "charles-schwab-ny",
            "CITIUS33": "citibank-ny",
            "TRUSUS33": "truist",
            "TDOMCATT": "td-bank",
            # Middle East / Asia-Pacific
            "EBILAEAD": "emirates-nbd",
            "SGBDBHB2": "sgbd",
            "BNORPHMM": "bdo",
            "BKCHCNBJ": "bank-of-china",
            "HSBCHKHH": "hsbc-hong-kong",
            "MHCBJPJT": "mizuho",
            "BOTKJPJT": "mufg",
            "SMBCJPJT": "smbc",
            "ANZBAU3M": "anz",
            "CTBAAU2S": "commonwealth-bank",
            "WPACAU2S": "westpac",
            # Switzerland
            "UBSWCHZH": "ubs",
            "ZKBKCHZZ": "zurich-kantonalbank",
            # Asset management (live BIC differs from SA registry SANLZAJJ)
            "SLIBZAJJ": "stanlib",
            # Global rollout — new RTNs deployed for held-account banks and
            # regional anchors (BW/NA/ZM/MZ/AO/MU/MV/ZW/TG + securities CSDs).
            "FMBZBWGA": "fnb-botswana",
            "MEBLAEAD": "emirates-islamic",
            "BNDCCAMM": "national-bank-canada",
            "CIBCCATT": "cibc",
            "RBZWZWHAXXX": "rbz",
            "MGTCBEBEECL": "euroclear",
            "DAKVDEFFXXX": "clearstream",
            "ECOCTGTG": "ecobank-togo",
            "SBICZMLX": "stanbic-zambia",
            "FIRNNANX": "fnb-namibia",
            "BIMOMZMX": "bim-mozambique",
            "BAODAOLU": "bai-angola",
            "MCBLMUMU": "mcb-mauritius",
            "BMLBMVMV": "bml-maldives",
            "WFBIUS6S": "wells-fargo",
            # Correspondent network
            "BOMLAEAD": "mashreq",
        }
        # Publish to module scope so connectors can resolve creditor-node
        # slugs for mesh-forward delivery after initialize() has run.
        globals()["_AGENT_NODE_BIC_SLUG"] = _AGENT_NODE_BIC_SLUG
        _SA_BICS = {bic for bic in SA_BANK_REGISTRY}
        # Initialize Wells Fargo (US)
        wf_connector = _safe_construct(
            lambda: WellsFargoConnector(rail_type=BankingRailType.FEDWIRE),
            "Wells Fargo Bank",
        )
        wf_connected = (
            _safe_connect(wf_connector, credentials, "Wells Fargo Bank")
            if wf_connector is not None
            else False
        )
        _register("WFBIUS6SXXX", wf_connector, wf_connected, "Wells Fargo Bank")

        # Initialize Bank of America (US)
        bofa_connector = _safe_construct(
            lambda: BofaConnector(rail_type=BankingRailType.FEDWIRE),
            "Bank of America",
        )
        bofa_connected = (
            _safe_connect(bofa_connector, credentials, "Bank of America")
            if bofa_connector is not None
            else False
        )
        _register("BOFAUS3NXXX", bofa_connector, bofa_connected, "Bank of America")

        # Initialize Citibank (US) — PACS.008 only, fail-gated
        citi_connector = _safe_construct(
            lambda: CitibankConnector(rail_type=BankingRailType.SWIFT_PACS008),
            "Citibank N.A.",
        )
        citi_creds = {**credentials}
        citi_creds["lick_variants"] = lick_variants
        citi_creds["uv_variants"] = uv_variants
        citi_connected = False
        if citi_connector is not None:
            try:
                citi_connected = citi_connector.connect(citi_creds)
            except ConnectionError as exc:
                # FAIL-GATE stays on the Citibank rail itself: the rail is marked
                # disconnected and unusable, but one rail's missing mTLS material
                # must not abort initialization of every other rail/API surface.
                logger.critical(
                    "FAIL-GATE [RailDispatcher]: Citibank rail unavailable — %s", exc
                )
        _register(
            "CITIUS33XXX",
            citi_connector,
            citi_connected,
            "Citibank N.A.",
            pacs_only=True,
            mt103_blocked=True,
            fail_gated=True,
        )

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
            if intl_bic == "ABNANL2AXXX":
                # ABN AMRO: EBICS (H005) channel + Business Account API
                # fallback; inherits SWIFT gpi dispatch otherwise.
                intl_factory = lambda: ABNAmroConnector()
            elif intl_bic == "BARCGB2LXXX":
                intl_factory = lambda: BarclaysConnector(
                    rail_type=BankingRailType.SWIFT_PACS008
                )
            elif intl_bic == "DEUTDEFFXXX":
                intl_factory = lambda: DeutscheBankConnector(
                    rail_type=BankingRailType.SWIFT_PACS008
                )
            elif dedicated_cls is not None:
                intl_factory = lambda cls=dedicated_cls: cls(
                    rail_type=BankingRailType.FEDWIRE
                )
            elif ca_cls is not None:
                intl_factory = lambda cls=ca_cls: cls(rail_type=BankingRailType.LYNX)
            else:
                intl_factory = lambda bic=intl_bic, info=intl_info: (
                    InternationalConnector(
                        bank_name=info["name"],
                        bic=bic,
                        country=info["country"],
                        currency=info["currency"],
                        rail_type=BankingRailType.SWIFT_GPI,
                    )
                )
            intl_connector = _safe_construct(intl_factory, intl_info["name"])
            intl_connected = (
                _safe_connect(intl_connector, credentials, intl_info["name"])
                if intl_connector is not None
                else False
            )
            _register(
                intl_bic,
                intl_connector,
                intl_connected,
                intl_info["name"],
                country=intl_info["country"],
            )

        # Initialize ZIG Rail (Zimbabwe Gold)
        zig_connector = _safe_construct(
            ZIGRailConnector, "Reserve Bank of Zimbabwe (ZIG Rail)"
        )
        zig_connected = (
            _safe_connect(
                zig_connector, credentials, "Reserve Bank of Zimbabwe (ZIG Rail)"
            )
            if zig_connector is not None
            else False
        )
        _register(
            "RBZWZWHAXXX",
            zig_connector,
            zig_connected,
            "Reserve Bank of Zimbabwe (ZIG Rail)",
        )

        # Initialize Euroclear
        euroclear_connector = _safe_construct(EuroclearConnector, "Euroclear Bank")
        euroclear_connected = (
            _safe_connect(euroclear_connector, credentials, "Euroclear Bank")
            if euroclear_connector is not None
            else False
        )
        _register(
            "MGTCBEBEECL",
            euroclear_connector,
            euroclear_connected,
            "Euroclear Bank",
        )

        # Initialize Clearstream
        clearstream_connector = _safe_construct(
            ClearstreamConnector, "Clearstream Banking"
        )
        clearstream_connected = (
            _safe_connect(clearstream_connector, credentials, "Clearstream Banking")
            if clearstream_connector is not None
            else False
        )
        _register(
            "DAKVDEFFXXX",
            clearstream_connector,
            clearstream_connected,
            "Clearstream Banking",
        )

        # Initialize Investec
        investec_connector = _safe_construct(InvestecConnector, "Investec Bank")
        investec_connected = (
            _safe_connect(investec_connector, credentials, "Investec Bank")
            if investec_connector is not None
            else False
        )
        _register(
            "IVESZAJJXXX",
            investec_connector,
            investec_connected,
            "Investec Bank",
        )
        self._rail_transport_builders.setdefault("IVESZAJJ", {})["direct"] = (
            _builder_for(lambda: InvestecConnector(), credentials, "Investec Bank")
        )

        # Initialize ABSA
        absa_connector = _safe_construct(ABSAConnector, "ABSA Bank")
        absa_connected = (
            _safe_connect(absa_connector, credentials, "ABSA Bank")
            if absa_connector is not None
            else False
        )
        _register("ABSAZAJJXXX", absa_connector, absa_connected, "ABSA Bank")
        self._rail_transport_builders.setdefault("ABSAZAJJ", {})["direct"] = (
            _builder_for(lambda: ABSAConnector(), credentials, "ABSA Bank")
        )

        # Initialize FNB
        fnb_connector = _safe_construct(FNBConnector, "First National Bank (FNB)")
        fnb_connected = (
            _safe_connect(fnb_connector, credentials, "First National Bank (FNB)")
            if fnb_connector is not None
            else False
        )
        _register(
            "FIRNZAJJXXX",
            fnb_connector,
            fnb_connected,
            "First National Bank (FNB)",
        )
        self._rail_transport_builders.setdefault("FIRNZAJJ", {})["direct"] = (
            _builder_for(
                lambda: FNBConnector(), credentials, "First National Bank (FNB)"
            )
        )

        # Initialize shared SWIFT connector.
        # Reuse an instance already handed out via get_swift_connector() so
        # callers that captured the connector before initialize() ran (e.g.
        # API endpoint wiring during a deferred/background warm-up) share the
        # SAME tracker-bearing instance the payment pipeline uses.
        if self._swift_connector is None:
            SWIFTConnectorCls = _get_swift_connector_class()
            self._swift_connector = _safe_construct(SWIFTConnectorCls, "SWIFT")
        if self._swift_connector is not None:
            _safe_connect(self._swift_connector, credentials or {}, "SWIFT")

        # Register agent-node connectors AFTER all direct registrations so a
        # live node replaces a failed direct connector (never the reverse).
        for bic, slug in _AGENT_NODE_BIC_SLUG.items():
            if bic in _SA_BICS:
                continue
            _existing = self._connectors.get(bic)
            if _existing is not None and getattr(_existing, "connected", False):
                continue
            creds = _resolve_bank_credentials(bic, credentials)
            node_url = (
                f"http://{slug}-agent-node.korenet.svc.cluster.local"
                if slug == "csob-sk"
                else agent_node_url_for(slug)
            )
            creds.setdefault("agent_node_url", node_url)
            profile = "sa" if bic.endswith("AJJ") else "obu"
            conn, ok = _agent_node_connect(
                bic,
                {"name": f"{slug}-agent-node", "agent_node_slug": slug},
                creds,
                f"{slug} (agent-node)",
            )
            if _existing is not None and not ok:
                continue
            if conn is not None and hasattr(conn, "_validation_profile"):
                conn._validation_profile = profile
            _register(bic, conn, ok, f"{slug} (agent-node)")

        # Alias stale/11-char BIC keys to their live agent-node connectors —
        # must run AFTER all direct registrations so live connectors win
        # (same remediation as the BUKBGB22 -> BARCGB22 alias above).
        for _alias, _target in {
            "SANLZAJJ": "SLIBZAJJ",
            "WFBIUS6SXXX": "WFBIUS6S",
            "CITIUS33XXX": "CITIUS33",
            "BOFAUS3NXXX": "BOFAUS3N",
            "ABSAZAJJXXX": "ABSAZAJJ",
            "FIRNZAJJXXX": "FIRNZAJJ",
            "CABLZAJJXXX": "CABLZAJJ",
            "NEDSZAJJXXX": "NEDSZAJJ",
            "SBZAZAJJXXX": "SBZAZAJJ",
            "IVESZAJJXXX": "IVESZAJJ",
        }.items():
            _t = self._connectors.get(_target)
            _existing = self._connectors.get(_alias)
            if _existing is not None and getattr(_existing, "connected", False):
                continue
            if _t is not None and getattr(_t, "connected", False):
                self._connectors[_alias] = _t
                if _alias in results and not results[_alias].get("connected"):
                    results[_alias] = {
                        "bank": results[_alias].get("bank", _target),
                        "connected": True,
                        "status": getattr(_t, "connectivity_status", "CONNECTED"),
                        "aliasedTo": _target,
                    }

        # Reverse shadow fix: for SA banks the 8-char registry key holds the
        # generic SARailConnector while the dedicated bank connector
        # (FNBConnector/ABSAConnector/InvestecConnector — real
        # paymentExecution/RTC/ISO20022 surfaces) sits under the 11-char key.
        # dispatch_payment resolves the exact 8-char key first, so the generic
        # connector shadowed the real one (FIRNZAJJ dispatches went to the
        # PASA node-desk submit endpoint and 404'd instead of reaching
        # FNBConnector). Promote the dedicated connector to the 8-char key
        # when it is connected and the current occupant is the generic SA
        # rail connector. Agent-node/hybrid transports are unaffected: their
        # occupant is AgentNodeConnector, not SARailConnector.
        for _short, _long in (
            ("FIRNZAJJ", "FIRNZAJJXXX"),
            ("ABSAZAJJ", "ABSAZAJJXXX"),
            ("IVESZAJJ", "IVESZAJJXXX"),
        ):
            _dedicated = self._connectors.get(_long)
            _current = self._connectors.get(_short)
            if (
                _dedicated is not None
                and getattr(_dedicated, "connected", False)
                and isinstance(_current, SARailConnector)
            ):
                self._connectors[_short] = _dedicated
<<<<<<< origin/main
                _remember_primary(_short, _dedicated)
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                if _short in results:
                    results[_short] = {
                        "bank": results[_short].get("bank", _short),
                        "connected": True,
                        "status": getattr(
                            _dedicated, "connectivity_status", "CONNECTED"
                        ),
                        "promotedFrom": _long,
                    }

        self._initialized = True
        logger.info(
            "Rail dispatcher initialized: %d connectors (%d connected)",
            len(self._connectors),
            sum(1 for c in self._connectors.values() if c.connected),
        )
        return results

    @staticmethod
    def _normalize_transport(value: Any) -> str:
        normalized = str(value or "").strip().lower().replace("_", "-")
        aliases = {
            "agentnode": "agent-node",
            "agent": "agent-node",
            "node": "agent-node",
            "bank-api": "direct",
            "api": "direct",
            "auto": "hybrid",
            "fallback": "hybrid",
            # Live nostro rails are the bank-side direct connectors; keep the
            # alias explicit so callers can request the default rail honestly.
            "nostro": "direct",
            "live-nostro": "direct",
            "live": "direct",
            "bank-rail": "direct",
        }
        return aliases.get(normalized, normalized)

    def _requested_transport(self, request: PaymentRequest) -> str:
        """Resolve the transport requested for this transaction.

        Explicit ``PaymentRequest.transport`` wins, then explicit metadata
        overrides, then the dispatcher policy. The result is always one of
        ``direct`` / ``agent-node`` / ``hybrid``.
        """
        metadata = getattr(request, "metadata", None) or {}
        candidates = (
            getattr(request, "transport", ""),
            metadata.get("rail_transport"),
            metadata.get("agent_node_transport"),
            metadata.get("transport"),
        )
        for value in candidates:
            normalized = self._normalize_transport(value)
            if normalized in {"direct", "agent-node", "hybrid"}:
                return normalized
        policy = self._normalize_transport(self._rail_transport_policy or "direct")
        return policy if policy in {"direct", "agent-node", "hybrid"} else "direct"

    def _transport_registry_key(self, bic: str) -> str:
        """Map a request BIC (8/11-char or alias) to its transport registry key."""
        resolved = self._resolve_connector_bic(bic)
        candidates = [resolved]
        if len(resolved) >= 8:
            candidates.append(resolved[:8])
        for key in candidates:
            if (
                key in self._rail_transport_builders
                or key in self._rail_transports
            ):
                return key
        prefix = resolved[:8] if len(resolved) >= 8 else resolved
        known_keys = set(self._rail_transport_builders) | set(
            self._rail_transports
        )
        for key in known_keys:
            if key.startswith(prefix) or (
                len(key) >= 8 and prefix.startswith(key[:8])
            ):
                return key
        return resolved

    def _existing_connectors_for_transport(
        self, bic: str, transport: str
    ) -> List[BankingRailConnector]:
        """Return already-registered connectors matching ``transport`` for ``bic``."""
        resolved = self._resolve_connector_bic(bic)
        registry_key = self._transport_registry_key(bic)
        ordered: List[str] = []
        for key in (resolved, registry_key):
            if key and key not in ordered:
                ordered.append(key)
            if key and len(key) >= 8:
                short = key[:8]
                if short not in ordered:
                    ordered.append(short)
        prefix = resolved[:8] if len(resolved) >= 8 else resolved
        for key in self._connectors:
            if key in ordered:
                continue
            if key.startswith(prefix) or (
                len(key) >= 8 and prefix.startswith(key[:8])
            ):
                ordered.append(key)
        matches: List[BankingRailConnector] = []
        seen = set()
        for key in ordered:
            if key in seen:
                continue
            seen.add(key)
            connector = self._connectors.get(key)
            if connector is not None and _connector_transport(connector) == transport:
                matches.append(connector)
        return matches

    def _connector_for_transport(
        self, bic: str, transport: str
    ) -> Optional[BankingRailConnector]:
        """Resolve (building/reconnecting lazily if needed) a connector for one transport."""
        transport = self._normalize_transport(transport)
        if transport not in {"direct", "agent-node"}:
            return None
        registry_key = self._transport_registry_key(bic)
        transports = self._rail_transports.setdefault(registry_key, {})

        # Prefer a live connector already registered for this BIC: reverse-shadow
        # promotion can replace the generic direct connector after initialize(),
        # so the lazy cache must not pin the older generic instance.
        existing = self._existing_connectors_for_transport(bic, transport)
        connected = next(
            (conn for conn in existing if getattr(conn, "connected", False)),
            None,
        )
        if connected is not None:
            transports[transport] = connected
            return connected
        cached = transports.get(transport)
        if cached is not None and getattr(cached, "connected", False):
            return cached

        builder = (self._rail_transport_builders.get(registry_key) or {}).get(
            transport
        )
        failure_key = (registry_key, transport)
        last_failure = self._transport_build_failures.get(failure_key, 0.0)
        if (
            builder is None
            and existing
            and (time.monotonic() - last_failure) >= 60.0
        ):
            # No lazy builder registered for this transport: retry the existing
            # connector at most once per minute rather than on every payment.
            candidate = existing[0]
            try:
                if candidate.connect(self._default_credentials):
                    transports[transport] = candidate
                    self._transport_build_failures.pop(failure_key, None)
                    return candidate
            except Exception as exc:  # noqa: BLE001 - transport stays unavailable
                logger.warning(
                    "Rail transport reconnect failed bic=%s transport=%s: %s",
                    bic,
                    transport,
                    exc,
                )
            self._transport_build_failures[failure_key] = time.monotonic()
            return None
        if builder is None:
            return None
        if (time.monotonic() - last_failure) < 60.0:
            return None

        with self._transport_build_lock:
            lock = self._transport_build_locks.setdefault(
                failure_key, threading.Lock()
            )
        with lock:
            cached = transports.get(transport)
            if cached is not None and getattr(cached, "connected", False):
                return cached
            existing = self._existing_connectors_for_transport(bic, transport)
            connected = next(
                (conn for conn in existing if getattr(conn, "connected", False)),
                None,
            )
            if connected is not None:
                transports[transport] = connected
                return connected
            try:
                connector, connected_ok = builder()
            except Exception as exc:  # noqa: BLE001 - isolate transport build
                logger.warning(
                    "Rail transport build failed bic=%s transport=%s: %s",
                    bic,
                    transport,
                    exc,
                )
                connector, connected_ok = None, False
            if connector is not None and connected_ok:
                transports[transport] = connector
                self._transport_build_failures.pop(failure_key, None)
                return connector
            self._transport_build_failures[failure_key] = time.monotonic()
            return None

    def _select_sender_connector(
        self, request: PaymentRequest, sender_bic: str
    ) -> tuple[Optional[BankingRailConnector], str]:
        """Pick the sender connector for this transaction's requested transport."""
        requested = self._requested_transport(request)
        if requested in {"direct", "agent-node"}:
            connector = self._connector_for_transport(sender_bic, requested)
            return connector, requested if connector is not None else ""
        # hybrid/auto: direct first, agent-node only when direct is unavailable.
        for transport in ("direct", "agent-node"):
            connector = self._connector_for_transport(sender_bic, transport)
            if connector is not None:
                return connector, transport
        return None, requested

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

        # Resolve the transport for THIS transaction before claiming the leg.
        # ``transport_used`` is the actual connector transport (direct or
        # agent-node), never the ambient env value.
        sender_connector, transport_used = self._select_sender_connector(
            request, sender_bic
        )
        if sender_connector is None or not getattr(
            sender_connector, "connected", False
        ):
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="TRANSPORT_UNAVAILABLE",
                status_message=(
                    f"No connected {transport_used or self._requested_transport(request)} "
                    f"transport for sender BIC {sender_bic}"
                ),
                transport=transport_used,
                error_code="TRANSPORT_UNAVAILABLE",
                error_message=(
                    f"Requested transport unavailable for {sender_bic}: "
                    f"{self._requested_transport(request)}"
                ),
            )

        # --- Durable payment-idempotency claim (W10-INFRA-ORCH) -------------
        # Claim BEFORE transport. payment_id = stable economic identity only
        # (UETR / kore_id / economic-field hash) — never timestamps or run ids.
        # The full instruction (amount included) is claimed so any mutation
        # raises PaymentConflict (fail-closed). Guard unavailability also
        # fails closed: an unguarded money dispatch is never sent.
        idem = _payment_idempotency()
        if idem is None:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="IDEMPOTENCY_GUARD_UNAVAILABLE",
                status_message="Durable payment idempotency guard unavailable; refusing dispatch",
                error_code="IDEMPOTENCY_UNAVAILABLE",
                error_message="payment_idempotency module could not be loaded (Scripts/ absent or opted out)",
            )
        pid_source = request.uetr or request.kore_id
        if pid_source:
            leg_payment_id = f"RDP:{pid_source}"
        else:
            eco = "|".join(
                [
                    sender_bic,
                    beneficiary_bic,
                    request.beneficiary_account,
                    f"{request.amount:.2f}",
                    request.currency,
                    request.payment_reference,
                    request.rail_type.value,
                ]
            )
            leg_payment_id = (
                "RDP-ECO:" + hashlib.sha256(eco.encode("utf-8")).hexdigest()[:24]
            )
        leg_instruction = {
            "rail": "banking_rails.dispatch_payment",
            "rail_type": request.rail_type.value,
            "sender_bic": sender_bic,
            "sender_account": request.sender_account,
            "sender_name": request.sender_name,
            "beneficiary_bic": beneficiary_bic,
            "beneficiary_account": request.beneficiary_account,
            "beneficiary_name": request.beneficiary_name,
            "amount": f"{request.amount:.2f}",
            "currency": request.currency,
            "payment_reference": request.payment_reference,
            "remittance_info": request.remittance_info,
            "urgency": request.urgency,
            "transport": transport_used,
        }
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, leg_payment_id, leg_instruction, channel="rail_dispatcher"
        )
        if claim is None or getattr(claim, "status", None) != "proceed":
            cstatus = (
                getattr(claim, "status", "error") if claim is not None else "error"
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status=f"IDEMPOTENT_{str(cstatus).upper()}",
                status_message=(
                    f"Payment leg {leg_payment_id} not dispatched: "
                    f"{getattr(claim, 'detail', '') or claim_err}"
                ),
                error_code="IDEMPOTENT_BLOCKED",
                error_message=f"claim status={cstatus} {getattr(claim, 'detail', '')}",
            )

        # Initiate payment
        try:
            response = sender_connector.initiate_payment(request)
        except ValueError as exc:
            idem.finish_leg(
                guard,
                leg_payment_id,
                leg_instruction,
                idem.STATUS_REJECTED,
                detail=str(exc),
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="RAIL_NOT_ALLOWED",
                status_message=str(exc),
                error_code="RAIL_NOT_ALLOWED",
                error_message=str(exc),
            )
        except Exception as exc:  # noqa: BLE001 - post-claim failure is indeterminate
            idem.finish_leg(
                guard,
                leg_payment_id,
                leg_instruction,
                idem.STATUS_INDETERMINATE,
                detail=f"initiate_payment raised {type(exc).__name__}: {exc}",
            )
            raise

        # Stamp the actual per-transaction transport on the response. Connector
        # internals may add rail-specific raw fields, but the dispatcher is the
        # authority for which transport carried this instruction.
        actual_transport = transport_used or _connector_transport(sender_connector)
        response.transport = actual_transport
        if isinstance(response.raw_response, dict):
            response.raw_response.setdefault("transport", actual_transport)

        # Record leg outcome: accepted-by-bank statuses are acknowledged;
        # REJECTED is a definitive refusal; FAILED/TIMEOUT/CANCELLED are
        # ambiguous post-submit -> indeterminate (never auto-resubmit).
        _accepted = {
            PaymentStatus.CREATED,
            PaymentStatus.VALIDATING,
            PaymentStatus.AUTHORIZED,
            PaymentStatus.SUBMITTED,
            PaymentStatus.DISPATCHED,
            PaymentStatus.ACKNOWLEDGED,
            PaymentStatus.PROCESSING,
            PaymentStatus.SETTLING,
            PaymentStatus.SETTLED,
            PaymentStatus.CONFIRMED,
            PaymentStatus.COMPLETED,
        }
        if response.status == PaymentStatus.REJECTED:
            _outcome = idem.STATUS_REJECTED
        elif response.status in _accepted:
            _outcome = idem.STATUS_ACKNOWLEDGED
        else:
            _outcome = idem.STATUS_INDETERMINATE
        idem.finish_leg(
            guard,
            leg_payment_id,
            leg_instruction,
            _outcome,
            detail=f"status={response.status.value} rail_status={response.rail_status}",
        )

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
            "transport": response.transport,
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
            (StandardBankConnector, "SBZAZAJJ"),
            (InvestecConnector, "IVESZAJJXXX"),
            (ABSAConnector, "ABSAZAJJXXX"),
            (NedbankConnector, "NEDSZAJJ"),
            (TymeBankConnector, "CBZAZAJJ"),
            (BankZeroConnector, "ZERMZAJJ"),
        ):
            if self.get_connector(bic) is None:
                try:
                    self._connectors[bic] = connector_type()
                except (
                    Exception
                ) as exc:  # noqa: BLE001 - isolate per-connector failures
                    logger.critical(
                        "FAIL-GATE [RailDispatcher]: statement connector %s "
                        "construction failed — %s",
                        bic,
                        exc,
                    )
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
        from .bank_ledger_ingestion import (
            BankStatement,
            _default_publish,
            _resolve_bank_id,
        )

        correlation_id = correlation_id or str(uuid.uuid4())
        statements, skipped, errors = {}, [], {}
        for bic, account in accounts_by_bic.items():
            connector = self._statement_connector(bic)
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
                    "bankId": _resolve_bank_id(bic),
                    "exceptionType": type(exc).__name__,
                }
                logger.error(json.dumps(failure))
                state = _STATEMENT_FAIL_EMIT.setdefault(
                    bic, {"sig": None, "last_emit": 0.0, "suppressed": 0}
                )
                sig = type(exc).__name__
                now = time.monotonic()
                if (
                    state["sig"] != sig
                    or (now - state["last_emit"]) >= _STATEMENT_FAIL_HEARTBEAT_SECONDS
                ):
                    state["sig"] = sig
                    state["last_emit"] = now
                    failure["suppressedCount"] = state["suppressed"]
                    state["suppressed"] = 0
                    try:
                        _default_publish("korenet-infrastructure-errors", failure)
                    except Exception as pub_exc:  # noqa: BLE001
                        # Error routing must not kill the pull it observes:
                        # the failure is already recorded via logger.error
                        # and errors[bic]; a Service Bus outage is reported,
                        # not fatal.
                        logger.error(
                            "error-routing publish failed topic=%s bic=%s: %s",
                            "korenet-infrastructure-errors",
                            bic,
                            pub_exc,
                        )
                else:
                    state["suppressed"] += 1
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

    @staticmethod
    def _has_statement_reader(connector: Optional[BankingRailConnector]) -> bool:
        if connector is None or getattr(connector, "fetch_statement", None) is None:
            return False
        # Stubs and duck-typed connectors expose fetch_statement on the
        # instance only; class-level lookup must not crash on them.
        class_reader = getattr(type(connector), "fetch_statement", None)
        return (
            class_reader is not BankingRailConnector.fetch_statement
            or class_reader is None
        )

    def _statement_connector(self, bic: str) -> Optional[BankingRailConnector]:
        """Resolve a BIC to a connector that actually implements fetch_statement.

        An 8-char registry key can shadow a statement-capable 11-char connector
        (e.g. ``FIRNZAJJ`` -> generic SARailConnector while ``FIRNZAJJXXX`` ->
        FNBConnector). For ledger pulls, prefer the connector with a real
        statement reader sharing the same BIC prefix. Falls back to the
        resolved connector (base NotImplementedError -> explicit skip).
        """
        connector = self.get_connector(bic)
        if self._has_statement_reader(connector):
            return connector
        prefix = bic[:8] if len(bic) >= 8 else bic
        for reg_bic, alt in self._connectors.items():
            if (
                reg_bic != bic
                and reg_bic.startswith(prefix)
                and self._has_statement_reader(alt)
            ):
                return alt
        return connector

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

    def connector_objects(self) -> Dict[str, BankingRailConnector]:
        """Return registered connector objects for read-only evidence probing.

        The returned mapping is a shallow copy so callers cannot mutate the
        dispatcher registry itself. Connector objects remain the live objects;
        evidence probes read configuration/identity fields but must not invoke
        payment submission methods.
        """
        return dict(self._connectors)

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
        # connect() is synchronous blocking I/O (mTLS handshake to bank
        # endpoints). Called inline it starves the event loop — health probes
        # time out and liveness restarts the pod. Run it off-loop in a thread
        # with a hard per-connector budget instead.
        timeout_s = float(os.getenv("RAIL_RECONNECT_TIMEOUT_S", "10"))
        for bic, connector in self._connectors.items():
            if not connector.connected:
                try:
                    reconnected = await asyncio.wait_for(
                        asyncio.to_thread(connector.connect, self._default_credentials),
                        timeout=timeout_s,
                    )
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
