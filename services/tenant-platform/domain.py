"""tenant.korenet.cloud — multi-tenant control-plane domain (event-sourced).

The tenancy spine of the Sovereign Financial Stack. Every other system scopes its
data and quotas to a ``Tenant``. Aligns with the Option-3 fleet standard
(multi-tenant platform + tenant provisioning) in
``config/fleet/service-inventory.option3.yaml``.

The ``Tenant`` aggregate is the fold of an immutable event stream. It owns:
  * lifecycle: PENDING -> ACTIVE -> SUSPENDED -> DEACTIVATED (fail-closed transitions)
  * isolation model: silo (dedicated) | pool (shared) | bridge (hybrid)
  * data-residency region (sovereignty / GDPR / FATF data-localisation)
  * plan tier + quotas (users, monthly transactions, API rps) — integer, exact
  * per-tenant feature flags
  * provisioning: **propose-only** — actually creating namespaces / databases /
    Key Vault scopes is a GATED runbook action, never performed in this service.

No money is handled here. Invalid transitions RAISE (``TenantError``).
"""

from __future__ import annotations

import enum
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

__all__ = [
    "TenantError", "TenantStatus", "IsolationModel", "PlanTier", "DomainEvent",
    "TenantRegistered", "TenantActivated", "PlanChanged", "QuotaSet",
    "FeatureToggled", "ResidencySet", "TenantSuspended", "TenantReactivated",
    "TenantDeactivated", "ProvisioningProposed", "Tenant",
]

_SLUG_RE = re.compile(r"^[a-z][a-z0-9-]{1,38}[a-z0-9]$")
_RESIDENCY_REGIONS = {
    "za-north", "eu-west", "eu-north", "uk-south", "us-east", "us-west",
    "uae-north", "ap-southeast", "ap-east", "sa-east",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TenantError(Exception):
    """Raised on any invalid tenant transition (fail-closed)."""


class TenantStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class IsolationModel(str, enum.Enum):
    SILO = "silo"       # dedicated infra per tenant (enterprise/sovereign)
    POOL = "pool"       # shared infra, row-level isolation
    BRIDGE = "bridge"   # shared control plane, dedicated data plane


class PlanTier(str, enum.Enum):
    STARTER = "starter"
    GROWTH = "growth"
    ENTERPRISE = "enterprise"
    SOVEREIGN = "sovereign"


# default quotas per plan tier (users, monthlyTransactions, apiRps)
_PLAN_QUOTAS: Dict[PlanTier, Dict[str, int]] = {
    PlanTier.STARTER: {"users": 1_000, "monthlyTransactions": 100_000, "apiRps": 50},
    PlanTier.GROWTH: {"users": 50_000, "monthlyTransactions": 5_000_000, "apiRps": 500},
    PlanTier.ENTERPRISE: {"users": 1_000_000, "monthlyTransactions": 200_000_000, "apiRps": 5_000},
    PlanTier.SOVEREIGN: {"users": 100_000_000, "monthlyTransactions": 10_000_000_000, "apiRps": 50_000},
}


# --------------------------------------------------------------------------- events

@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip("_")
        return f"korenet.tenant.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {k: v for k, v in self.__dict__.items()
                   if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}}
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id, "eventType": self.event_type,
            "aggregateId": self.aggregate_id, "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(), "source": "tenant-platform",
            "payload": _jsonable(payload),
        }


@dataclass(frozen=True)
class TenantRegistered(DomainEvent):
    slug: str = ""
    display_name: str = ""
    owner_kore_id: str = ""
    plan: str = PlanTier.STARTER.value
    isolation: str = IsolationModel.POOL.value
    residency: str = "eu-west"
    quotas: Dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class TenantActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class PlanChanged(DomainEvent):
    plan: str = ""
    quotas: Dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class QuotaSet(DomainEvent):
    quotas: Dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class FeatureToggled(DomainEvent):
    feature: str = ""
    enabled: bool = True


@dataclass(frozen=True)
class ResidencySet(DomainEvent):
    residency: str = ""


@dataclass(frozen=True)
class TenantSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class TenantReactivated(DomainEvent):
    pass


@dataclass(frozen=True)
class TenantDeactivated(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class ProvisioningProposed(DomainEvent):
    runbook_id: str = ""
    plan: Dict[str, Any] = field(default_factory=dict)   # what WOULD be provisioned


# --------------------------------------------------------------------------- aggregate

@dataclass
class Tenant:
    aggregate_id: str
    slug: str = ""
    display_name: str = ""
    owner_kore_id: str = ""
    status: TenantStatus = TenantStatus.PENDING
    plan: PlanTier = PlanTier.STARTER
    isolation: IsolationModel = IsolationModel.POOL
    residency: str = "eu-west"
    quotas: Dict[str, int] = field(default_factory=dict)
    features: Dict[str, bool] = field(default_factory=dict)
    provisioning_runbook: str = ""
    version: int = 0

    # -- construction ------------------------------------------------------------

    @classmethod
    def register(cls, *, slug: str, display_name: str, owner_kore_id: str,
                 plan: str = "starter", isolation: str = "pool",
                 residency: str = "eu-west", correlation_id: str,
                 aggregate_id: Optional[str] = None) -> "tuple[Tenant, TenantRegistered]":
        if not _SLUG_RE.match(slug or ""):
            raise TenantError(f"invalid tenant slug: {slug!r} (dns-safe, 3-40 chars)")
        try:
            plan_tier = PlanTier(plan)
            IsolationModel(isolation)
        except ValueError as exc:
            raise TenantError(str(exc)) from exc
        if residency not in _RESIDENCY_REGIONS:
            raise TenantError(f"unsupported residency region: {residency}")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = TenantRegistered(
            aggregate_id=agg_id, correlation_id=correlation_id, slug=slug,
            display_name=display_name, owner_kore_id=owner_kore_id, plan=plan,
            isolation=isolation, residency=residency,
            quotas=dict(_PLAN_QUOTAS[plan_tier]))
        t = cls(aggregate_id=agg_id)
        t.apply(evt)
        return t, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Tenant":
        t = cls(aggregate_id=aggregate_id)
        for e in events:
            t.apply(e)
        return t

    # -- commands ----------------------------------------------------------------

    def activate(self, *, correlation_id: str) -> TenantActivated:
        if self.status != TenantStatus.PENDING:
            raise TenantError(f"can only activate a PENDING tenant (status={self.status.value})")
        evt = TenantActivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def change_plan(self, *, plan: str, correlation_id: str) -> PlanChanged:
        self._require_live()
        try:
            tier = PlanTier(plan)
        except ValueError as exc:
            raise TenantError(str(exc)) from exc
        evt = PlanChanged(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                          plan=plan, quotas=dict(_PLAN_QUOTAS[tier]))
        self.apply(evt)
        return evt

    def set_quota(self, *, quotas: Dict[str, int], correlation_id: str) -> QuotaSet:
        self._require_live()
        for k, v in quotas.items():
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise TenantError(f"quota {k} must be a non-negative int")
        evt = QuotaSet(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                       quotas=dict(quotas))
        self.apply(evt)
        return evt

    def toggle_feature(self, *, feature: str, enabled: bool,
                       correlation_id: str) -> FeatureToggled:
        self._require_live()
        if not feature.strip():
            raise TenantError("feature name required")
        evt = FeatureToggled(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                             feature=feature, enabled=enabled)
        self.apply(evt)
        return evt

    def set_residency(self, *, residency: str, correlation_id: str) -> ResidencySet:
        if residency not in _RESIDENCY_REGIONS:
            raise TenantError(f"unsupported residency region: {residency}")
        if self.status == TenantStatus.DEACTIVATED:
            raise TenantError("tenant is deactivated")
        evt = ResidencySet(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                           residency=residency)
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> TenantSuspended:
        if self.status not in (TenantStatus.ACTIVE, TenantStatus.PENDING):
            raise TenantError(f"cannot suspend from {self.status.value}")
        evt = TenantSuspended(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                              reason=reason)
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> TenantReactivated:
        if self.status != TenantStatus.SUSPENDED:
            raise TenantError("only a SUSPENDED tenant can be reactivated")
        evt = TenantReactivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def deactivate(self, *, reason: str, correlation_id: str) -> TenantDeactivated:
        if self.status == TenantStatus.DEACTIVATED:
            raise TenantError("already deactivated")
        evt = TenantDeactivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                reason=reason)
        self.apply(evt)
        return evt

    def propose_provisioning(self, *, runbook_id: str,
                             correlation_id: str) -> ProvisioningProposed:
        """Propose infra provisioning. PROPOSE-ONLY — never provisions here."""
        if self.status == TenantStatus.DEACTIVATED:
            raise TenantError("cannot provision a deactivated tenant")
        plan = {
            "isolation": self.isolation.value,
            "residency": self.residency,
            "namespace": f"tenant-{self.slug}" if self.isolation == IsolationModel.SILO else "shared",
            "database": f"db_{self.slug}" if self.isolation != IsolationModel.POOL else "pooled",
            "keyVaultScope": f"kv-tenant-{self.slug}",
            "quotas": dict(self.quotas),
        }
        evt = ProvisioningProposed(aggregate_id=self.aggregate_id,
                                   correlation_id=correlation_id, runbook_id=runbook_id, plan=plan)
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TenantError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_TenantRegistered(self, e: TenantRegistered) -> None:
        self.slug = e.slug
        self.display_name = e.display_name
        self.owner_kore_id = e.owner_kore_id
        self.plan = PlanTier(e.plan)
        self.isolation = IsolationModel(e.isolation)
        self.residency = e.residency
        self.quotas = dict(e.quotas)
        self.status = TenantStatus.PENDING

    def _apply_TenantActivated(self, e: TenantActivated) -> None:
        self.status = TenantStatus.ACTIVE

    def _apply_PlanChanged(self, e: PlanChanged) -> None:
        self.plan = PlanTier(e.plan)
        self.quotas = dict(e.quotas)

    def _apply_QuotaSet(self, e: QuotaSet) -> None:
        self.quotas.update(e.quotas)

    def _apply_FeatureToggled(self, e: FeatureToggled) -> None:
        self.features[e.feature] = e.enabled

    def _apply_ResidencySet(self, e: ResidencySet) -> None:
        self.residency = e.residency

    def _apply_TenantSuspended(self, e: TenantSuspended) -> None:
        self.status = TenantStatus.SUSPENDED

    def _apply_TenantReactivated(self, e: TenantReactivated) -> None:
        self.status = TenantStatus.ACTIVE

    def _apply_TenantDeactivated(self, e: TenantDeactivated) -> None:
        self.status = TenantStatus.DEACTIVATED

    def _apply_ProvisioningProposed(self, e: ProvisioningProposed) -> None:
        self.provisioning_runbook = e.runbook_id

    # -- helpers -----------------------------------------------------------------

    def _require_live(self) -> None:
        if self.status not in (TenantStatus.ACTIVE, TenantStatus.PENDING):
            raise TenantError(f"tenant not modifiable in status {self.status.value}")

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "slug": self.slug,
            "displayName": self.display_name, "ownerKoreId": self.owner_kore_id,
            "status": self.status.value, "plan": self.plan.value,
            "isolation": self.isolation.value, "residency": self.residency,
            "quotas": dict(self.quotas), "features": dict(self.features),
            "provisioningRunbook": self.provisioning_runbook, "version": self.version,
        }


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
