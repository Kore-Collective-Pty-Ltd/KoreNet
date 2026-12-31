"""Bank-specific Infinity pre-settlement engines (real readiness wiring).

Replaces the generated per-bank scaffold placeholders with a shared honest
readiness engine. Each bank engine carries a BankProfile (BIC, corridor vault,
SSI/nostro refs, rail subscription) and evaluates the five Infinity checks
against committed corridor/prefunding configuration plus optional live signals
fed in by the caller (e.g. the bank's agent-node readiness payload).

Evidence discipline:
- ``config-declared``  — value read from a committed config (vault pairing,
                         prefunding registry). Declared, not bank-confirmed.
- ``live-verified``    — supplied at evaluation time by a real upstream signal
                         (agent-node Service Bus connectivity, attested vault
                         balance). Only caller-provided signals qualify.
- ``unverified``       — no config and no live signal.

A check passes only when its evidence supports it:
- liquidity/corridor/nostro pass on a committed pairing entry
  (config-declared) unless the entry is flagged ``stub_status``.
- rail availability passes ONLY on a live ``service_bus_connected`` signal —
  config alone never proves the rail is up.
- prefunding passes ONLY when the registry entry is ``BANK_CONFIRMED`` —
  owner-declared pre-funding honestly degrades the engine until a bank
  attestation exists.
"""

from __future__ import annotations

import logging
import os
import re
import uuid
from dataclasses import dataclass, field, fields, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

# Owner-instructed escape hatch: when INFINITY_CORRIDORS_DISABLED is truthy,
# the Infinity corridor/prefund gate is bypassed so rails keep operating
# without it. A bypassed evaluation is honestly labelled INFINITY_BYPASSED —
# it restores rail flow but is never readiness evidence and never counts as
# verification-passed.
INFINITY_DISABLE_ENV = "INFINITY_CORRIDORS_DISABLED"
INFINITY_BYPASSED = "INFINITY_BYPASSED"

from korenet_infrastructure.engines.infinity_engine import (
    InfinityCheckResult,
    InfinityEngine,
    InfinityStatus,
)
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict

logger = logging.getLogger("KoreNet.BankInfinityEngine")

REPO = Path(__file__).resolve().parents[2]
DEFAULT_PAIRING_CONFIG = (
    REPO / "config" / "vaults" / "sovereign-activated-corridor-vault-pairing.yaml"
)
DEFAULT_PREFUND_REGISTRY = (
    REPO / "config" / "prefunding" / "sa-infinity-prefunding.v1.yaml"
)


@dataclass(frozen=True)
class BankProfile:
    """Static per-bank wiring constants for an Infinity engine."""

    bank_name: str
    bic: str
    currency: str
    corridor_vault_id: str
    ssi_ref: str
    nostro_ref: str
    rail_subscription: str
    prefund_id: str
    stub_status: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


def _load_yaml(path: Path) -> Dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _corridor_entries(
    path: Path = DEFAULT_PAIRING_CONFIG,
) -> tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Index corridor entries by BIC (first wins) and by vault id (all)."""
    data = _load_yaml(path)
    by_bic: Dict[str, Dict[str, Any]] = {}
    by_vault: Dict[str, Dict[str, Any]] = {}
    all_items: List[Dict[str, Any]] = []
    for key in (
        "corridorVaults",
        "corridors",
        "banks",
        "primaryCorridors",
        "nostroCorridors",
        "hubToCorridors",
    ):
        for item in data.get(key) or []:
            if isinstance(item, dict):
                all_items.append(item)
    if not all_items:
        for value in data.values():
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict) and item.get("swift"):
                        all_items.append(item)
    for item in all_items:
        swift = (item.get("swift") or item.get("bic") or "").upper()
        vault = item.get("vault_id") or ""
        if swift:
            by_bic.setdefault(swift, item)
        if vault:
            by_vault.setdefault(vault, item)
    return by_bic, by_vault


def _prefund_entries(
    path: Path = DEFAULT_PREFUND_REGISTRY,
) -> Dict[str, Dict[str, Any]]:
    data = _load_yaml(path)
    return {
        e["prefund_id"]: e for e in (data.get("entries") or []) if e.get("prefund_id")
    }


def _store_name(class_name: str) -> str:
    return re.sub(r"(?<![A-Z])(?=[A-Z])", "_", class_name).lower()


@dataclass
class BankInfinityItem:
    """Generic service-contract item carried by every Infinity bank engine."""

    item_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:10]}")
    bank_name: str = ""
    service_type: str = "Infinity Engine"
    name: str = ""
    category: str = ""
    description: str = "Infinity pre-settlement engine item"
    value: float = 0.0
    priority: int = 1
    status: str = "ACTIVE"
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    # Descriptive service-contract fields, not bank attestation or readiness.
    bank_name: str = ""
    service_type: str = "Infinity Engine"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "bank_name": self.bank_name,
            "service_type": self.service_type,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "value": self.value,
            "priority": self.priority,
            "status": self.status,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "bank_name": self.bank_name,
            "service_type": self.service_type,
        }


class BankInfinityEngine:
    """Shared real wiring for per-bank Infinity pre-settlement engines."""

    implementation_class = "bank-infinity-engine"
    readiness_authority = "config-declared+live-verified"
    profile = BankProfile(
        bank_name="",
        bic="",
        currency="",
        corridor_vault_id="",
        ssi_ref="",
        nostro_ref="",
        rail_subscription="",
        prefund_id="",
    )

    def __init__(
        self,
        corridor_config: Optional[Path] = None,
        prefund_registry: Optional[Path] = None,
    ) -> None:
        self._engine = InfinityEngine()
        self._corridors, self._corridors_by_vault = _corridor_entries(
            corridor_config or DEFAULT_PAIRING_CONFIG
        )
        self._prefunds = _prefund_entries(prefund_registry or DEFAULT_PREFUND_REGISTRY)
        self._evaluations: List[Dict[str, Any]] = []
        self._items = ScaffoldPersistedDict(
            _store_name(type(self).__name__), BankInfinityItem, id_field="item_id"
        )
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._operation_count = 0

    def create(self, **kwargs: Any) -> BankInfinityItem:
        valid_fields = {f.name for f in fields(BankInfinityItem)} - {
            "item_id",
            "bank_name",
            "service_type",
            "created_at",
            "updated_at",
            "bank_name",
            "service_type",
        }
        item = BankInfinityItem(
            bank_name=self.profile.bank_name,
            service_type="Infinity Engine",
            **{k: v for k, v in kwargs.items() if k in valid_fields},
        )
        self._items[item.item_id] = item
        self._operation_count += 1
        return item

    def _with_profile_labels(self, item: BankInfinityItem) -> BankInfinityItem:
        # Older persisted records lack the new descriptive fields. Project the
        # configured label on reads without mutating storage or readiness data.
        if item.bank_name and item.service_type:
            return item
        return replace(
            item,
            bank_name=item.bank_name or self.profile.bank_name,
            service_type=item.service_type or "Infinity Engine",
        )

    def get(self, item_id: str) -> Optional[BankInfinityItem]:
        item = self._items.get(item_id)
        return self._with_profile_labels(item) if item is not None else None

    def list_all(self) -> List[BankInfinityItem]:
        return [self._with_profile_labels(item) for item in self._items.values()]

    def _check(
        self,
        name: str,
        passed: bool,
        evidence_class: str,
        detail: str,
    ) -> Dict[str, Any]:
        base = InfinityCheckResult(name, passed, detail).to_dict()
        base["evidence_class"] = evidence_class
        return base

    def validate_readiness(
        self,
        transaction: Optional[Dict[str, Any]] = None,
        live_signals: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Evaluate the five Infinity checks for this bank.

        ``live_signals`` keys (all optional, caller-supplied real probes):
          service_bus_connected: bool — bank agent-node AMQP link state
          liquidity_ok: bool         — live liquidity probe result
          nostro_ok: bool            — live nostro balance probe result
        """
        transaction = transaction or {}
        live = live_signals or {}
        profile = self.profile

        if (os.getenv(INFINITY_DISABLE_ENV) or "").strip().lower() in (
            "1",
            "true",
            "yes",
        ):
            result = {
                "status": INFINITY_BYPASSED,
                "ready": False,
                "rails_operational": True,
                "bank": profile.bank_name,
                "bic": profile.bic,
                "currency": profile.currency,
                "engine": type(self).__name__,
                "classification": self.implementation_class,
                "readiness_authority": "bypassed-by-owner-flag",
                "verification_pass_eligible": False,
                "kore_id": transaction.get("kore_id", ""),
                "uetr": transaction.get("uetr", ""),
                "checks": [],
                "passed_count": 0,
                "total_checks": 0,
                "blocking": [],
                "bypass": {
                    "flag": INFINITY_DISABLE_ENV,
                    "effect": "Infinity corridor/prefund gate disabled — rails restored without Infinity checks",
                    "honesty": "bypass is not readiness evidence",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            logger.warning(
                "%s: Infinity gate bypassed for %s via %s — rails operating without corridor/prefund checks",
                type(self).__name__,
                profile.bic,
                INFINITY_DISABLE_ENV,
            )
            return result

        corridor = self._corridors.get(profile.bic.upper())
        if (
            corridor
            and profile.corridor_vault_id
            and corridor.get("vault_id") != profile.corridor_vault_id
        ):
            # BIC collision (e.g. RMB shares FIRNZAJJ routing) — re-resolve by vault id.
            corridor = self._corridors_by_vault.get(profile.corridor_vault_id)
        prefund = self._prefunds.get(profile.prefund_id)
        checks: List[Dict[str, Any]] = []

        # 1. Liquidity — pairing entry must declare a liquidity pool;
        #    a live probe may confirm sufficiency.
        pool_ok = bool(corridor and corridor.get("liquidity_pool_id"))
        if live.get("liquidity_ok") is True:
            checks.append(
                self._check(
                    "liquidity_availability",
                    True,
                    "live-verified",
                    "Live liquidity probe sufficient",
                )
            )
        elif pool_ok:
            checks.append(
                self._check(
                    "liquidity_availability",
                    True,
                    "config-declared",
                    f"Liquidity pool declared: {corridor['liquidity_pool_id']} (not live-verified)",
                )
            )
        else:
            checks.append(
                self._check(
                    "liquidity_availability",
                    False,
                    "unverified",
                    "No liquidity pool declared for corridor",
                )
            )

        # 2. Corridor readiness — committed pairing entry, non-stub.
        if corridor and not corridor.get("stub_status") and not profile.stub_status:
            checks.append(
                self._check(
                    "corridor_readiness",
                    True,
                    "config-declared",
                    f"Corridor pairing active: {corridor.get('vault_id')}",
                )
            )
        elif corridor:
            checks.append(
                self._check(
                    "corridor_readiness",
                    False,
                    "config-declared",
                    "Corridor entry is a stub pending onboarding",
                )
            )
        else:
            checks.append(
                self._check(
                    "corridor_readiness",
                    False,
                    "unverified",
                    f"No corridor pairing entry for {profile.bic}",
                )
            )

        # 3. Rail availability — only a live agent-node signal counts.
        if live.get("service_bus_connected") is True:
            checks.append(
                self._check(
                    "rail_availability",
                    True,
                    "live-verified",
                    f"Agent-node connected on subscription {profile.rail_subscription}",
                )
            )
        elif live.get("service_bus_connected") is False:
            checks.append(
                self._check(
                    "rail_availability",
                    False,
                    "live-verified",
                    "Agent-node reports serviceBusConnected:false",
                )
            )
        else:
            checks.append(
                self._check(
                    "rail_availability",
                    False,
                    "unverified",
                    f"No live rail signal (subscription {profile.rail_subscription} declared only)",
                )
            )

        # 4. Nostro sufficiency — pairing nostro_ref declared; live can upgrade.
        nostro_declared = bool(corridor and corridor.get("nostro_ref"))
        if live.get("nostro_ok") is True:
            checks.append(
                self._check(
                    "nostro_sufficiency",
                    True,
                    "live-verified",
                    "Live nostro balance probe sufficient",
                )
            )
        elif nostro_declared:
            checks.append(
                self._check(
                    "nostro_sufficiency",
                    True,
                    "config-declared",
                    f"Nostro declared: {corridor['nostro_ref']} (balance not live-verified)",
                )
            )
        else:
            checks.append(
                self._check(
                    "nostro_sufficiency",
                    False,
                    "unverified",
                    "No nostro reference declared",
                )
            )

        # 5. Prefunding — only BANK_CONFIRMED satisfies.
        if prefund and prefund.get("status") == "BANK_CONFIRMED":
            checks.append(
                self._check(
                    "prefunding_status",
                    True,
                    "live-verified",
                    f"Prefunding bank-confirmed: {profile.prefund_id}",
                )
            )
        elif prefund:
            status = prefund.get("status", "UNKNOWN")
            checks.append(
                self._check(
                    "prefunding_status",
                    False,
                    "config-declared",
                    f"Prefunding {status}: {profile.prefund_id} (bank-confirmed required)",
                )
            )
        else:
            checks.append(
                self._check(
                    "prefunding_status",
                    False,
                    "unverified",
                    f"No prefunding registry entry for {profile.prefund_id}",
                )
            )

        passed = sum(1 for c in checks if c["passed"])
        if passed == len(checks):
            status = InfinityStatus.READY
        elif passed == 0:
            status = InfinityStatus.BLOCKED
        else:
            status = InfinityStatus.DEGRADED

        result = {
            "status": status.value,
            "ready": status is InfinityStatus.READY,
            "bank": profile.bank_name,
            "bic": profile.bic,
            "currency": profile.currency,
            "engine": type(self).__name__,
            "classification": self.implementation_class,
            "readiness_authority": self.readiness_authority,
            "verification_pass_eligible": status is InfinityStatus.READY,
            "kore_id": transaction.get("kore_id", ""),
            "uetr": transaction.get("uetr", ""),
            "checks": checks,
            "passed_count": passed,
            "total_checks": len(checks),
            "blocking": [c["check_name"] for c in checks if not c["passed"]],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self._evaluations.append(result)
        logger.info(
            "%s readiness for %s: %s (%d/%d, blocking=%s)",
            type(self).__name__,
            profile.bic,
            status.value,
            passed,
            len(checks),
            ",".join(result["blocking"]) or "none",
        )
        return result

    def get_dashboard(self) -> Dict[str, Any]:
        latest = self._evaluations[-1] if self._evaluations else None
        items = self.list_all()
        status_breakdown: Dict[str, int] = {}
        for i in items:
            status_breakdown[i.status] = status_breakdown.get(i.status, 0) + 1
        return {
            "service": type(self).__name__,
            "bank": self.profile.bank_name,
            "bic": self.profile.bic,
            "classification": self.implementation_class,
            "evaluations": len(self._evaluations),
            "latest_status": latest["status"] if latest else "NOT_EVALUATED",
            "latest_blocking": latest["blocking"] if latest else [],
            "total": len(items),
            "operation_count": self._operation_count,
            "initialized_at": self._initialized_at,
            "items": [i.to_dict() for i in items],
            "status_breakdown": status_breakdown,
        }
