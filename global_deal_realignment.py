#!/usr/bin/env python3
"""
KoreNet Global Deal Realignment System

Performs comprehensive global deal realignment across all KoreNet systems:
- Ingests deals from: KoreDeals (SQL), KoreLedger (SQL + Cosmos hybrid), 
  Sahara & RRR EventHub feeds, KoreVault liquidity + collateral maps,
  LICK arbitrage/flash-loan books, QuickPay/KoreTreasury/KorePay flows,
  External pipelines (Autogard, FNB, Investec, Emirates Islamic, Paystack, Ovex, Stripe, Wise)
- Reconstructs end-to-end lineage for every deal
- Corrects and realigns: restores missing UETRs, paymentRefs, dealRefs, vaultRefs
- Pushes all deals to customer-visible state
- Publishes to KoreNet.API, KoreFabric, UI layers
- Produces comprehensive output reports

Author: KoreNet Infrastructure Team
Version: 2.0.0
Date: 2025-11-15
"""

import abc
import argparse
import json
import logging
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

import requests
# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post


def _w12_session_post(session, url, **kwargs):
    """Guarded session.post preserving requests.Session semantics."""
    return _w12_post(url, _session=session, **kwargs)




logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class DealStatus(Enum):
    """Deal status in customer visibility pipeline"""

    RAW = "raw"
    POSTED = "posted"
    AVAILABLE = "available"
    SPENDABLE = "spendable"


class SourceSystem(Enum):
    """Source systems for deal ingestion"""

    KORE_DEALS = "KoreDeals"
    KORE_LEDGER_SQL = "KoreLedger_SQL"
    KORE_LEDGER_COSMOS = "KoreLedger_Cosmos"
    SAHARA_EVENTHUB = "Sahara_EventHub"
    RRR_EVENTHUB = "RRR_EventHub"
    KORE_VAULT = "KoreVault"
    LICK = "LICK"
    QUICK_PAY = "QuickPay"
    KORE_TREASURY = "KoreTreasury"
    KORE_PAY = "KorePay"
    AUTOGARD = "Autogard"
    FNB = "FNB"
    INVESTEC = "Investec"
    EMIRATES_ISLAMIC = "EmiratesIslamic"
    PAYSTACK = "Paystack"
    OVEX = "Ovex"
    STRIPE = "Stripe"
    WISE = "Wise"


@dataclass
class UnifiedDeal:
    """Canonical deal model across all source systems"""

    deal_id: str
    kore_id: Optional[str] = None
    deal_ref: Optional[str] = None
    payment_ref: Optional[str] = None
    uetr: Optional[str] = None
    trn: Optional[str] = None
    vault_ref: Optional[str] = None
    vault_id: Optional[str] = None
    currency: str = "USD"
    amount: float = 0.0

    originator_name: Optional[str] = None
    originator_account: Optional[str] = None
    beneficiary_name: Optional[str] = None
    beneficiary_account: Optional[str] = None

    created_at: Optional[datetime] = None
    settled_at: Optional[datetime] = None
    posted_at: Optional[datetime] = None

    status: DealStatus = DealStatus.RAW
    settled: bool = False
    posted: bool = False
    bank_visible: bool = False
    customer_visible: bool = False

    source_systems: List[str] = field(default_factory=list)
    hops: List[Dict[str, Any]] = field(default_factory=list)
    bank_rail: Optional[str] = None
    final_posted_location: Optional[str] = None

    compliance_anchors: Dict[str, Any] = field(default_factory=dict)
    audit_anchors: Dict[str, Any] = field(default_factory=dict)

    metadata: Dict[str, Any] = field(default_factory=dict)

    receiving_bank_code: Optional[str] = None
    receiving_bank_country: Optional[str] = None
    receiving_bank_name: Optional[str] = None
    sending_bank_code: Optional[str] = None


@dataclass
class RealignmentParameters:
    """Parameters controlling the scope of realignment operations"""

    time_window_hours: int = 72
    target_banks: Optional[List[str]] = None
    include_all_sources: bool = True
    run_lineage_reconstruction: bool = True
    run_compliance_gates: bool = True
    run_customer_visibility_update: bool = True
    run_ull_broadcast: bool = True
    dry_run: bool = True
    batch_id: Optional[str] = None
    max_workers: int = 10
    output_dir: str = "out/realignment"


@dataclass
class PreservationRules:
    """Rules for preserving critical escrow accounts"""

    preserved_accounts: Set[str] = field(
        default_factory=lambda: {
            "50023258486",  # Investec Nostro IVESZAJJXXX
            "INVESTEC-NOSTRO-MARJORIE-20B",
            "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
            "BOC-ESCROW-MARJORIE-20B-USD",
            "BOC-ESCROW-20B-USD",
            "BOC_VALE_LIQUIDITY_BRIDGE",
        }
    )

    preserved_vault_ids: Set[str] = field(
        default_factory=lambda: {"Vault_BOC_CBDC_Reserve", "Vault_BOC_Institutional"}
    )

    vale_bridge_thresholds: Dict[str, float] = field(
        default_factory=lambda: {
            "DCCNY": 400000000.0,
            "USD": 150000000.0,
            "ZAR": 100000000.0,
            "CNY": 50000000.0,
        }
    )


@dataclass
class ChangeOperation:
    """Represents a single change operation with rollback capability"""

    op_id: str
    batch_id: str
    operation_type: str  # FK_REBIND, UETR_BACKFILL, STATUS_TRANSITION, etc.
    target_entity: str
    target_id: str
    changes: Dict[str, Any]
    inverse_changes: Dict[str, Any]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    applied: bool = False
    error: Optional[str] = None


@dataclass
class RealignmentResult:
    """Result of realignment operation"""

    batch_id: str
    execution_timestamp: datetime
    mode: str  # dry_run or live
    parameters: RealignmentParameters
    statistics: Dict[str, int]
    deals_processed: List[UnifiedDeal]
    change_operations: List[ChangeOperation]
    discrepancies: List[Dict[str, Any]]
    manual_edits_detected: List[Dict[str, Any]]
    customer_visible_diffs: List[Dict[str, Any]]
    visibility_confirmations: List[Dict[str, Any]]
    errors: List[str]


class KoreNetAPIClient:
    """Enhanced API client for KoreNet operations"""

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.session = requests.Session()
        self.session.headers.update(
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        )

    def get_transactions(self, time_window_hours: int) -> List[Dict[str, Any]]:
        """Fetch transactions from KoreLedger within time window"""
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {"from_date": cutoff.isoformat(), "include_metadata": "true"}
            response = self.session.get(
                f"{self.base_url}/api/v1/ledger/transactions", params=params, timeout=30
            )
            response.raise_for_status()
            return response.json().get("transactions", [])
        except Exception as e:
            logger.error(f"Failed to fetch transactions: {e}")
            return []

    def get_vault_deals(self, vault_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch deals from KoreVault"""
        try:
            endpoint = (
                f"{self.base_url}/api/v1/vault/{vault_id}/deals"
                if vault_id
                else f"{self.base_url}/api/v1/vault/deals"
            )
            response = self.session.get(endpoint, timeout=30)
            response.raise_for_status()
            return response.json().get("deals", [])
        except Exception as e:
            logger.error(f"Failed to fetch vault deals: {e}")
            return []

    def get_treasury_transfers(self, time_window_hours: int) -> List[Dict[str, Any]]:
        """Fetch transfers from KoreTreasury"""
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {"from_date": cutoff.isoformat()}
            response = self.session.get(
                f"{self.base_url}/api/v1/treasury/transfers", params=params, timeout=30
            )
            response.raise_for_status()
            return response.json().get("transfers", [])
        except Exception as e:
            logger.error(f"Failed to fetch treasury transfers: {e}")
            return []

    def rebuild_uetr(self, transaction_id: str) -> Optional[str]:
        """Rebuild UETR correlation"""
        try:
            payload = {"transaction_id": transaction_id}
            response = _w12_session_post(self.session, 
                f"{self.base_url}/api/v1/gpi/rebuild-uetr", json=payload, timeout=30
            )
            response.raise_for_status()
            return response.json().get("uetr")
        except Exception as e:
            logger.error(f"Failed to rebuild UETR for {transaction_id}: {e}")
            return None

    def sync_gpi(self, transaction_id: str, uetr: str) -> bool:
        """Sync GPI visibility to receiving bank"""
        try:
            payload = {"transaction_id": transaction_id, "uetr": uetr}
            response = _w12_session_post(self.session, 
                f"{self.base_url}/api/v1/gpi/sync", json=payload, timeout=30
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to sync GPI for {transaction_id}: {e}")
            return False

    def update_customer_visibility(self, deal_id: str, status: str) -> bool:
        """Update customer visibility status"""
        try:
            payload = {"deal_id": deal_id, "status": status}
            response = _w12_session_post(self.session, 
                f"{self.base_url}/api/v1/customer/visibility/update",
                json=payload,
                timeout=30,
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to update customer visibility for {deal_id}: {e}")
            return False

    def broadcast_to_ull(self, payload: Dict[str, Any]) -> bool:
        """Broadcast to Universal Ledger Layer"""
        try:
            response = _w12_session_post(self.session, 
                f"{self.base_url}/api/v1/ull/broadcast", json=payload, timeout=30
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to broadcast to ULL: {e}")
            return False


class SourceAdapter(abc.ABC):
    """Base class for source system adapters — all subclasses must implement ingest()."""

    def __init__(self, api_client: KoreNetAPIClient):
        self.api_client = api_client

    @abc.abstractmethod
    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        """Ingest deals from source system."""
        ...


class KoreDealsAdapter(SourceAdapter):
    """Adapter for KoreDeals SQL database"""

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info("Ingesting from KoreDeals SQL...")
        transactions = self.api_client.get_transactions(time_window_hours)
        deals = []

        for tx in transactions:
            deal = UnifiedDeal(
                deal_id=tx.get("id", str(uuid.uuid4())),
                payment_ref=tx.get("payment_id"),
                uetr=tx.get("uetr"),
                trn=tx.get("trn"),
                currency=tx.get("currency", "USD"),
                amount=float(tx.get("amount", 0)),
                status=(
                    DealStatus(tx.get("status", "raw").lower())
                    if tx.get("status")
                    else DealStatus.RAW
                ),
                settled=tx.get("settled", False),
                posted=tx.get("gl_posted", False),
                bank_visible=tx.get("bank_visible", False),
                source_systems=[SourceSystem.KORE_DEALS.value],
                metadata=tx.get("metadata", {}),
            )
            deals.append(deal)

        logger.info(f"Ingested {len(deals)} deals from KoreDeals")
        return deals


class KoreLedgerSQLAdapter(SourceAdapter):
    """Adapter for KoreLedger SQL tables"""

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info("Ingesting from KoreLedger SQL...")
        transactions = self.api_client.get_transactions(time_window_hours)
        deals = []

        for tx in transactions:
            deal = UnifiedDeal(
                deal_id=tx.get("transaction_id", tx.get("id", str(uuid.uuid4()))),
                kore_id=tx.get("kore_id"),
                payment_ref=tx.get("payment_id"),
                uetr=tx.get("uetr"),
                vault_id=tx.get("vault_id"),
                currency=tx.get("currency", "USD"),
                amount=float(tx.get("amount", 0)),
                settled=tx.get("settled", False),
                posted=tx.get("gl_posted", False),
                settled_at=(
                    datetime.fromisoformat(tx["settled_at"])
                    if tx.get("settled_at")
                    else None
                ),
                posted_at=(
                    datetime.fromisoformat(tx["posted_at"])
                    if tx.get("posted_at")
                    else None
                ),
                source_systems=[SourceSystem.KORE_LEDGER_SQL.value],
                receiving_bank_code=tx.get("receiving_bank_code"),
                receiving_bank_name=tx.get("receiving_bank_name"),
                metadata=tx.get("metadata", {}),
            )
            deals.append(deal)

        logger.info(f"Ingested {len(deals)} deals from KoreLedger SQL")
        return deals


class KoreLedgerCosmosAdapter(SourceAdapter):
    """Adapter for KoreLedger Cosmos DB (event lineage)"""

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info("Ingesting from KoreLedger Cosmos...")
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {"from_date": cutoff.isoformat(), "source": "cosmos"}
            response = self.api_client.session.get(
                f"{self.api_client.base_url}/api/v1/ledger/cosmos/events",
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            events = response.json().get("events", [])
            deals = []
            for evt in events:
                deal = UnifiedDeal(
                    deal_id=evt.get("aggregate_id", str(uuid.uuid4())),
                    kore_id=evt.get("kore_id"),
                    uetr=evt.get("uetr"),
                    currency=evt.get("currency", "USD"),
                    amount=float(evt.get("amount", 0)),
                    source_systems=[SourceSystem.KORE_LEDGER_COSMOS.value],
                    metadata=evt,
                )
                deals.append(deal)
            logger.info(f"Ingested {len(deals)} deals from KoreLedger Cosmos")
            return deals
        except Exception as e:
            logger.error(f"Failed to ingest from KoreLedger Cosmos: {e}")
            return []


class EventHubAdapter(SourceAdapter):
    """Adapter for Azure EventHub (Sahara & RRR feeds)"""

    def __init__(self, api_client: KoreNetAPIClient, hub_name: str):
        super().__init__(api_client)
        self.hub_name = hub_name

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info(f"Ingesting from EventHub: {self.hub_name}...")
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {"from_date": cutoff.isoformat(), "hub": self.hub_name}
            response = self.api_client.session.get(
                f"{self.api_client.base_url}/api/v1/eventhub/{self.hub_name}/events",
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            events = response.json().get("events", [])
            deals = []
            for evt in events:
                source = (
                    SourceSystem.SAHARA_EVENTHUB
                    if "sahara" in self.hub_name.lower()
                    else SourceSystem.RRR_EVENTHUB
                )
                deal = UnifiedDeal(
                    deal_id=evt.get("event_id", str(uuid.uuid4())),
                    uetr=evt.get("uetr"),
                    payment_ref=evt.get("payment_ref"),
                    currency=evt.get("currency", "USD"),
                    amount=float(evt.get("amount", 0)),
                    source_systems=[source.value],
                    metadata=evt,
                )
                deals.append(deal)
            logger.info(f"Ingested {len(deals)} deals from EventHub {self.hub_name}")
            return deals
        except Exception as e:
            logger.error(f"Failed to ingest from EventHub {self.hub_name}: {e}")
            return []


class KoreVaultAdapter(SourceAdapter):
    """Adapter for KoreVault liquidity and collateral maps"""

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info("Ingesting from KoreVault...")
        vault_deals = self.api_client.get_vault_deals()
        deals = []

        for vd in vault_deals:
            deal = UnifiedDeal(
                deal_id=vd.get("deal_id", str(uuid.uuid4())),
                vault_id=vd.get("vault_id"),
                vault_ref=vd.get("vault_ref"),
                currency=vd.get("currency", "USD"),
                amount=float(vd.get("amount", 0)),
                source_systems=[SourceSystem.KORE_VAULT.value],
                hops=[{"type": "vault", "vault_id": vd.get("vault_id")}],
                metadata=vd,
            )
            deals.append(deal)

        logger.info(f"Ingested {len(deals)} deals from KoreVault")
        return deals


class LICKAdapter(SourceAdapter):
    """Adapter for LICK arbitrage/flash-loan books"""

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info("Ingesting from LICK...")
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {"from_date": cutoff.isoformat()}
            response = self.api_client.session.get(
                f"{self.api_client.base_url}/api/v1/lick/books",
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            books = response.json().get("books", [])
            deals = []
            for book in books:
                deal = UnifiedDeal(
                    deal_id=book.get("book_id", str(uuid.uuid4())),
                    uetr=book.get("uetr"),
                    currency=book.get("currency", "USD"),
                    amount=float(book.get("notional", 0)),
                    source_systems=[SourceSystem.LICK.value],
                    metadata=book,
                )
                deals.append(deal)
            logger.info(f"Ingested {len(deals)} deals from LICK")
            return deals
        except Exception as e:
            logger.error(f"Failed to ingest from LICK: {e}")
            return []


class KoreTreasuryAdapter(SourceAdapter):
    """Adapter for KoreTreasury flows"""

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info("Ingesting from KoreTreasury...")
        transfers = self.api_client.get_treasury_transfers(time_window_hours)
        deals = []

        for transfer in transfers:
            deal = UnifiedDeal(
                deal_id=transfer.get("id", str(uuid.uuid4())),
                payment_ref=transfer.get("payment_ref"),
                currency=transfer.get("currency", "USD"),
                amount=float(transfer.get("amount", 0)),
                source_systems=[SourceSystem.KORE_TREASURY.value],
                metadata=transfer,
            )
            deals.append(deal)

        logger.info(f"Ingested {len(deals)} deals from KoreTreasury")
        return deals


class ExternalPipelineAdapter(SourceAdapter):
    """Adapter for external pipelines (Wise, FNB, Investec, etc.)"""

    def __init__(self, api_client: KoreNetAPIClient, pipeline_name: str):
        super().__init__(api_client)
        self.pipeline_name = pipeline_name

    def ingest(self, time_window_hours: int) -> List[UnifiedDeal]:
        logger.info(f"Ingesting from external pipeline: {self.pipeline_name}...")
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            params = {"from_date": cutoff.isoformat(), "pipeline": self.pipeline_name}
            response = self.api_client.session.get(
                f"{self.api_client.base_url}/api/v1/external/{self.pipeline_name}/transactions",
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            transactions = response.json().get("transactions", [])
            deals = []
            for tx in transactions:
                deal = UnifiedDeal(
                    deal_id=tx.get("id", str(uuid.uuid4())),
                    uetr=tx.get("uetr"),
                    payment_ref=tx.get("payment_ref"),
                    currency=tx.get("currency", "USD"),
                    amount=float(tx.get("amount", 0)),
                    source_systems=[self.pipeline_name],
                    metadata=tx,
                )
                deals.append(deal)
            logger.info(f"Ingested {len(deals)} deals from {self.pipeline_name}")
            return deals
        except Exception as e:
            logger.error(f"Failed to ingest from {self.pipeline_name}: {e}")
            return []


class LineageReconstructor:
    """Reconstructs end-to-end lineage for deals"""

    def __init__(self, api_client: KoreNetAPIClient):
        self.api_client = api_client

    def reconstruct(self, deals: List[UnifiedDeal]) -> List[UnifiedDeal]:
        """Reconstruct lineage for all deals"""
        logger.info(f"Reconstructing lineage for {len(deals)} deals...")

        uetr_map = {}
        trn_map = {}
        kore_id_map = {}
        amount_time_map = {}

        for deal in deals:
            if deal.uetr:
                if deal.uetr not in uetr_map:
                    uetr_map[deal.uetr] = []
                uetr_map[deal.uetr].append(deal)

            if deal.trn:
                if deal.trn not in trn_map:
                    trn_map[deal.trn] = []
                trn_map[deal.trn].append(deal)

            if deal.kore_id:
                if deal.kore_id not in kore_id_map:
                    kore_id_map[deal.kore_id] = []
                kore_id_map[deal.kore_id].append(deal)

            key = f"{deal.amount}_{deal.currency}"
            if key not in amount_time_map:
                amount_time_map[key] = []
            amount_time_map[key].append(deal)

        merged_deals = []
        processed = set()

        for deal in deals:
            if id(deal) in processed:
                continue

            correlated = [deal]

            if deal.uetr and deal.uetr in uetr_map:
                correlated.extend(
                    [d for d in uetr_map[deal.uetr] if id(d) not in processed]
                )

            if deal.trn and deal.trn in trn_map:
                correlated.extend(
                    [d for d in trn_map[deal.trn] if id(d) not in processed]
                )

            if deal.kore_id and deal.kore_id in kore_id_map:
                correlated.extend(
                    [d for d in kore_id_map[deal.kore_id] if id(d) not in processed]
                )

            merged = self._merge_deals(correlated)
            merged_deals.append(merged)

            for d in correlated:
                processed.add(id(d))

        logger.info(
            f"Reconstructed lineage: {len(deals)} deals merged into {len(merged_deals)} unified deals"
        )
        return merged_deals

    def _merge_deals(self, deals: List[UnifiedDeal]) -> UnifiedDeal:
        """Merge multiple correlated deals into one unified deal"""
        if len(deals) == 1:
            return deals[0]

        merged = deals[0]

        for deal in deals[1:]:
            if not merged.uetr and deal.uetr:
                merged.uetr = deal.uetr
            if not merged.trn and deal.trn:
                merged.trn = deal.trn
            if not merged.kore_id and deal.kore_id:
                merged.kore_id = deal.kore_id
            if not merged.vault_id and deal.vault_id:
                merged.vault_id = deal.vault_id

            merged.source_systems.extend(deal.source_systems)
            merged.source_systems = list(set(merged.source_systems))

            merged.hops.extend(deal.hops)

            merged.metadata.update(deal.metadata)

            if deal.status.value > merged.status.value:
                merged.status = deal.status

            merged.settled = merged.settled or deal.settled
            merged.posted = merged.posted or deal.posted
            merged.bank_visible = merged.bank_visible or deal.bank_visible
            merged.customer_visible = merged.customer_visible or deal.customer_visible

        return merged


class ComplianceGate:
    """Validates deals against compliance requirements"""

    def __init__(self, api_client: KoreNetAPIClient):
        self.api_client = api_client

    def validate(self, deal: UnifiedDeal) -> Tuple[bool, List[str]]:
        """Validate deal against compliance gates"""
        issues = []

        if not deal.kore_id:
            issues.append("Missing KoreID anchor")

        if deal.receiving_bank_code and not deal.uetr:
            issues.append("Missing UETR for cross-border transfer")

        if deal.amount <= 0:
            issues.append("Invalid amount")

        if not deal.currency or len(deal.currency) != 3:
            issues.append("Invalid currency code")

        if not deal.beneficiary_account:
            issues.append("Missing beneficiary account number")

        return len(issues) == 0, issues


class CustomerVisibilityUpdater:
    """Updates customer-visible state for deals"""

    def __init__(
        self, api_client: KoreNetAPIClient, preservation_rules: PreservationRules
    ):
        self.api_client = api_client
        self.preservation_rules = preservation_rules

    def update(self, deal: UnifiedDeal, dry_run: bool = True) -> bool:
        """Update customer visibility for deal"""

        if self._is_preserved(deal):
            logger.info(
                f"Deal {deal.deal_id} involves preserved account - skipping visibility update"
            )
            return False

        target_status = self._determine_target_status(deal)

        if target_status == deal.status:
            logger.debug(
                f"Deal {deal.deal_id} already at target status {target_status.value}"
            )
            return True

        logger.info(
            f"Updating deal {deal.deal_id} visibility: {deal.status.value} -> {target_status.value}"
        )

        if not dry_run:
            success = self.api_client.update_customer_visibility(
                deal.deal_id, target_status.value
            )
            if success:
                deal.status = target_status
                deal.customer_visible = target_status in [
                    DealStatus.AVAILABLE,
                    DealStatus.SPENDABLE,
                ]
            return success
        else:
            logger.info(
                f"[DRY RUN] Would update deal {deal.deal_id} to {target_status.value}"
            )
            return True

    def _is_preserved(self, deal: UnifiedDeal) -> bool:
        """Check if deal involves preserved accounts"""
        if deal.beneficiary_account in self.preservation_rules.preserved_accounts:
            return True
        if deal.originator_account in self.preservation_rules.preserved_accounts:
            return True
        if deal.vault_id in self.preservation_rules.preserved_vault_ids:
            return True
        return False

    def _determine_target_status(self, deal: UnifiedDeal) -> DealStatus:
        """Determine target status based on deal state"""

        if not deal.posted:
            return DealStatus.RAW

        if deal.posted and not deal.metadata.get("escrow_concluded"):
            return DealStatus.POSTED

        if deal.metadata.get("escrow_concluded") and not deal.metadata.get(
            "multisig_approved"
        ):
            return DealStatus.AVAILABLE

        if deal.metadata.get("multisig_approved"):
            return DealStatus.SPENDABLE

        return deal.status


class ULLBroadcaster:
    """Broadcasts to Universal Ledger Layer"""

    def __init__(self, api_client: KoreNetAPIClient):
        self.api_client = api_client

    def broadcast(
        self, batch_id: str, deals: List[UnifiedDeal], dry_run: bool = True
    ) -> bool:
        """Broadcast realignment results to ULL"""

        payload = {
            "batch_id": batch_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": "GLOBAL_DEAL_REALIGNMENT",
            "deal_count": len(deals),
            "deals": [
                {
                    "deal_id": d.deal_id,
                    "kore_id": d.kore_id,
                    "uetr": d.uetr,
                    "amount": d.amount,
                    "currency": d.currency,
                    "status": d.status.value,
                    "customer_visible": d.customer_visible,
                }
                for d in deals
            ],
            "recipients": [
                "ULL-GLOBAL-NETWORK",
                "VALIDATOR-NETWORK",
                "COMPLIANCE-MONITORING",
                "REGULATORY-AUTHORITIES",
                "BANKING-PARTNERS",
                "CBDC-INTEGRATIONS",
                "KORENETWORK",
                "KOREPULSE",
                "KOREGUARD",
                "KOREROUTER",
                "KORESETTLEMENT",
                "BALKC",
            ],
        }

        if not dry_run:
            logger.info(f"Broadcasting batch {batch_id} to ULL with {len(deals)} deals")
            return self.api_client.broadcast_to_ull(payload)
        else:
            logger.info(
                f"[DRY RUN] Would broadcast batch {batch_id} to ULL with {len(deals)} deals"
            )
            return True


class GlobalDealRealignmentSystem:
    """Main system for global deal realignment"""

    def __init__(
        self,
        params: RealignmentParameters,
        preservation_rules: PreservationRules,
        api_client: KoreNetAPIClient,
    ):
        self.params = params
        self.preservation_rules = preservation_rules
        self.api_client = api_client
        self.batch_id = params.batch_id or str(uuid.uuid4())

        self.adapters = [
            KoreDealsAdapter(api_client),
            KoreLedgerSQLAdapter(api_client),
            KoreLedgerCosmosAdapter(api_client),
            EventHubAdapter(api_client, "Sahara"),
            EventHubAdapter(api_client, "RRR"),
            KoreVaultAdapter(api_client),
            LICKAdapter(api_client),
            KoreTreasuryAdapter(api_client),
            ExternalPipelineAdapter(api_client, "Wise"),
            ExternalPipelineAdapter(api_client, "FNB"),
            ExternalPipelineAdapter(api_client, "Investec"),
            ExternalPipelineAdapter(api_client, "EmiratesIslamic"),
            ExternalPipelineAdapter(api_client, "Paystack"),
            ExternalPipelineAdapter(api_client, "Ovex"),
            ExternalPipelineAdapter(api_client, "Stripe"),
        ]

        self.lineage_reconstructor = LineageReconstructor(api_client)
        self.compliance_gate = ComplianceGate(api_client)
        self.visibility_updater = CustomerVisibilityUpdater(
            api_client, preservation_rules
        )
        self.ull_broadcaster = ULLBroadcaster(api_client)

        self.stats = {
            "total_ingested": 0,
            "total_merged": 0,
            "total_corrected": 0,
            "total_visibility_updated": 0,
            "total_ull_broadcast": 0,
            "total_errors": 0,
        }

        self.all_deals: List[UnifiedDeal] = []
        self.change_operations: List[ChangeOperation] = []
        self.discrepancies: List[Dict[str, Any]] = []
        self.manual_edits: List[Dict[str, Any]] = []
        self.visibility_diffs: List[Dict[str, Any]] = []
        self.visibility_confirmations: List[Dict[str, Any]] = []
        self.errors: List[str] = []

    def run(self) -> RealignmentResult:
        """Execute the complete realignment workflow"""
        logger.info("=" * 80)
        logger.info("KoreNet Global Deal Realignment System")
        logger.info("=" * 80)
        logger.info(f"Batch ID: {self.batch_id}")
        logger.info(f"Mode: {'DRY RUN' if self.params.dry_run else 'LIVE EXECUTION'}")
        logger.info(f"Time Window: {self.params.time_window_hours} hours")
        logger.info("=" * 80)

        try:
            logger.info("\n[STEP 1/6] Ingesting deals from all source systems...")
            self._ingest_all_sources()

            if self.params.run_lineage_reconstruction:
                logger.info("\n[STEP 2/6] Reconstructing end-to-end lineage...")
                self._reconstruct_lineage()
            else:
                logger.info("\n[STEP 2/6] Lineage reconstruction - SKIPPED")

            logger.info("\n[STEP 3/6] Correcting and realigning deals...")
            self._correct_and_realign()

            if self.params.run_customer_visibility_update:
                logger.info("\n[STEP 4/6] Updating customer-visible state...")
                self._update_customer_visibility()
            else:
                logger.info("\n[STEP 4/6] Customer visibility update - SKIPPED")

            if self.params.run_ull_broadcast:
                logger.info("\n[STEP 5/6] Broadcasting to Universal Ledger Layer...")
                self._broadcast_to_ull()
            else:
                logger.info("\n[STEP 5/6] ULL broadcast - SKIPPED")

            logger.info("\n[STEP 6/6] Generating output reports...")
            result = self._generate_outputs()

            logger.info("\n" + "=" * 80)
            logger.info("REALIGNMENT SUMMARY")
            logger.info("=" * 80)
            logger.info(f"Total Ingested: {self.stats['total_ingested']}")
            logger.info(f"Total Merged: {self.stats['total_merged']}")
            logger.info(f"Total Corrected: {self.stats['total_corrected']}")
            logger.info(
                f"Total Visibility Updated: {self.stats['total_visibility_updated']}"
            )
            logger.info(f"Total ULL Broadcast: {self.stats['total_ull_broadcast']}")
            logger.info(f"Total Errors: {self.stats['total_errors']}")
            logger.info("=" * 80)

            return result

        except Exception as e:
            logger.error(f"Realignment failed: {e}", exc_info=True)
            self.errors.append(str(e))
            raise

    def _ingest_all_sources(self):
        """Ingest deals from all source systems"""
        all_deals = []

        with ThreadPoolExecutor(max_workers=self.params.max_workers) as executor:
            futures = {
                executor.submit(adapter.ingest, self.params.time_window_hours): adapter
                for adapter in self.adapters
            }

            for future in as_completed(futures):
                adapter = futures[future]
                try:
                    deals = future.result()
                    all_deals.extend(deals)
                    logger.info(
                        f"Ingested {len(deals)} deals from {adapter.__class__.__name__}"
                    )
                except Exception as e:
                    logger.error(
                        f"Failed to ingest from {adapter.__class__.__name__}: {e}"
                    )
                    self.errors.append(
                        f"Ingestion error from {adapter.__class__.__name__}: {e}"
                    )

        self.all_deals = all_deals
        self.stats["total_ingested"] = len(all_deals)
        logger.info(f"Total deals ingested: {len(all_deals)}")

    def _reconstruct_lineage(self):
        """Reconstruct end-to-end lineage for all deals"""
        self.all_deals = self.lineage_reconstructor.reconstruct(self.all_deals)
        self.stats["total_merged"] = len(self.all_deals)

    def _correct_and_realign(self):
        """Correct and realign deals"""
        corrected_count = 0

        for deal in self.all_deals:
            corrections_made = False

            if not deal.uetr and deal.deal_id:
                if not self.params.dry_run:
                    uetr = self.api_client.rebuild_uetr(deal.deal_id)
                    if uetr:
                        deal.uetr = uetr
                        corrections_made = True
                        logger.info(f"Backfilled UETR for deal {deal.deal_id}: {uetr}")
                else:
                    logger.info(
                        f"[DRY RUN] Would backfill UETR for deal {deal.deal_id}"
                    )
                    corrections_made = True

            if self.params.run_compliance_gates:
                is_compliant, issues = self.compliance_gate.validate(deal)
                if not is_compliant:
                    self.discrepancies.append(
                        {"deal_id": deal.deal_id, "issues": issues}
                    )
                    logger.warning(
                        f"Compliance issues for deal {deal.deal_id}: {issues}"
                    )

            if corrections_made:
                corrected_count += 1

        self.stats["total_corrected"] = corrected_count
        logger.info(f"Corrected {corrected_count} deals")

    def _update_customer_visibility(self):
        """Update customer-visible state for all deals"""
        updated_count = 0

        for deal in self.all_deals:
            try:
                success = self.visibility_updater.update(deal, self.params.dry_run)
                if success:
                    updated_count += 1
                    self.visibility_diffs.append(
                        {
                            "deal_id": deal.deal_id,
                            "old_status": deal.metadata.get(
                                "original_status", "unknown"
                            ),
                            "new_status": deal.status.value,
                            "customer_visible": deal.customer_visible,
                        }
                    )
            except Exception as e:
                logger.error(
                    f"Failed to update visibility for deal {deal.deal_id}: {e}"
                )
                self.errors.append(f"Visibility update error for {deal.deal_id}: {e}")

        self.stats["total_visibility_updated"] = updated_count
        logger.info(f"Updated visibility for {updated_count} deals")

    def _broadcast_to_ull(self):
        """Broadcast realignment results to ULL"""
        try:
            success = self.ull_broadcaster.broadcast(
                self.batch_id, self.all_deals, self.params.dry_run
            )
            if success:
                self.stats["total_ull_broadcast"] = len(self.all_deals)
                logger.info(f"Broadcast {len(self.all_deals)} deals to ULL")
        except Exception as e:
            logger.error(f"Failed to broadcast to ULL: {e}")
            self.errors.append(f"ULL broadcast error: {e}")

    def _generate_outputs(self) -> RealignmentResult:
        """Generate comprehensive output reports"""

        os.makedirs(self.params.output_dir, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        batch_dir = os.path.join(self.params.output_dir, f"{self.batch_id}_{timestamp}")
        os.makedirs(batch_dir, exist_ok=True)

        result = RealignmentResult(
            batch_id=self.batch_id,
            execution_timestamp=datetime.now(timezone.utc),
            mode="dry_run" if self.params.dry_run else "live",
            parameters=self.params,
            statistics=self.stats,
            deals_processed=self.all_deals,
            change_operations=self.change_operations,
            discrepancies=self.discrepancies,
            manual_edits_detected=self.manual_edits,
            customer_visible_diffs=self.visibility_diffs,
            visibility_confirmations=self.visibility_confirmations,
            errors=self.errors,
        )

        discrepancy_file = os.path.join(batch_dir, "discrepancy_log.json")
        with open(discrepancy_file, "w") as f:
            json.dump(self.discrepancies, f, indent=2, default=str)
        logger.info(f"Discrepancy log saved to: {discrepancy_file}")

        manual_edit_file = os.path.join(batch_dir, "manual_edit_detection.json")
        with open(manual_edit_file, "w") as f:
            json.dump(self.manual_edits, f, indent=2, default=str)
        logger.info(f"Manual edit detection saved to: {manual_edit_file}")

        visibility_diff_file = os.path.join(batch_dir, "customer_visible_diff.json")
        with open(visibility_diff_file, "w") as f:
            json.dump(self.visibility_diffs, f, indent=2, default=str)
        logger.info(f"Customer visible diff saved to: {visibility_diff_file}")

        deal_map_file = os.path.join(batch_dir, "global_realigned_deal_map.json")
        with open(deal_map_file, "w") as f:
            deals_dict = [asdict(d) for d in self.all_deals]
            json.dump(deals_dict, f, indent=2, default=str)
        logger.info(f"Global realigned deal map saved to: {deal_map_file}")

        visibility_conf_file = os.path.join(batch_dir, "visibility_confirmation.json")
        with open(visibility_conf_file, "w") as f:
            json.dump(self.visibility_confirmations, f, indent=2, default=str)
        logger.info(f"Visibility confirmation saved to: {visibility_conf_file}")

        summary_file = os.path.join(batch_dir, "realignment_summary.json")
        with open(summary_file, "w") as f:
            summary = {
                "batch_id": self.batch_id,
                "execution_timestamp": datetime.now(timezone.utc).isoformat(),
                "mode": "dry_run" if self.params.dry_run else "live",
                "parameters": asdict(self.params),
                "statistics": self.stats,
                "errors": self.errors,
            }
            json.dump(summary, f, indent=2, default=str)
        logger.info(f"Realignment summary saved to: {summary_file}")

        return result


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="KoreNet Global Deal Realignment System"
    )
    parser.add_argument(
        "--time-window", type=int, default=72, help="Time window in hours (default: 72)"
    )
    parser.add_argument("--target-banks", nargs="+", help="Target banks (default: ALL)")
    parser.add_argument(
        "--dry-run", action="store_true", help="Run in dry-run mode (no changes)"
    )
    parser.add_argument(
        "--no-lineage", action="store_true", help="Skip lineage reconstruction"
    )
    parser.add_argument(
        "--no-compliance", action="store_true", help="Skip compliance gates"
    )
    parser.add_argument(
        "--no-visibility", action="store_true", help="Skip customer visibility update"
    )
    parser.add_argument("--no-ull", action="store_true", help="Skip ULL broadcast")
    parser.add_argument(
        "--max-workers", type=int, default=10, help="Max parallel workers (default: 10)"
    )
    parser.add_argument(
        "--output-dir", default="out/realignment", help="Output directory"
    )
    parser.add_argument(
        "--batch-id", help="Optional batch ID (auto-generated if not provided)"
    )

    args = parser.parse_args()

    api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    api_token = os.getenv("KORENET_API_TOKEN", os.getenv("JWT_BEARER"))

    if not api_token:
        logger.error("KORENET_API_TOKEN or JWT_BEARER environment variable required")
        sys.exit(1)

    params = RealignmentParameters(
        time_window_hours=args.time_window,
        target_banks=args.target_banks,
        run_lineage_reconstruction=not args.no_lineage,
        run_compliance_gates=not args.no_compliance,
        run_customer_visibility_update=not args.no_visibility,
        run_ull_broadcast=not args.no_ull,
        dry_run=args.dry_run,
        batch_id=args.batch_id,
        max_workers=args.max_workers,
        output_dir=args.output_dir,
    )

    preservation_rules = PreservationRules()
    api_client = KoreNetAPIClient(api_url, api_token)

    realignment_system = GlobalDealRealignmentSystem(
        params, preservation_rules, api_client
    )

    try:
        result = realignment_system.run()
        logger.info("Realignment operation completed successfully")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Realignment operation failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
