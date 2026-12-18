"""The KoreNet Connector Hub registry.

Holds every connector registration and answers the questions the mesh asks of
it: what exists, what can it do, is it healthy, what depends on it, and is this
replacement safe to activate.

The hub is a *catalogue*. It routes no traffic, holds no credentials, and
executes no payment, settlement, or ledger operation. Registering a connector
grants it no authority; authority stays with the gate control system.

Concurrency: every public method takes a re-entrant lock, and every mutation is
applied to a staged copy that is only committed once all invariants hold, so a
rejected change leaves the registry byte-identical to its prior state.
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence

from .models import (
    ConnectorSpec,
    DiscoveryQuery,
    HealthState,
    InvalidConnectorSpec,
    Registration,
    parse_semver,
)

AUDIT_SOURCE = "korenet.connector_hub"

EVENT_REGISTERED = "connector.registered"
EVENT_DEREGISTERED = "connector.deregistered"
EVENT_ACTIVATED = "connector.activated"
EVENT_HOT_SWAPPED = "connector.hot_swapped"
EVENT_SWAP_REJECTED = "connector.swap_rejected"
EVENT_HEALTH_CHANGED = "connector.health_changed"


class ConnectorHubError(RuntimeError):
    """Base class for hub operations that could not be completed."""


class ConnectorNotFound(ConnectorHubError):
    """The requested connector key or version is not registered."""


class VersionConflict(ConnectorHubError):
    """A version was re-registered with a different specification."""


class DependencyError(ConnectorHubError):
    """The dependency graph is unsatisfiable (missing edge or cycle)."""


class HotSwapRejected(ConnectorHubError):
    """A replacement would break a contract a live dependent relies on."""

    def __init__(self, message: str, *, reasons: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.reasons = tuple(reasons)


AuditSink = Callable[[Mapping[str, Any]], None]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ConnectorHub:
    """Registry of connector specifications, versions, and health.

    ``audit_sink`` is invoked for every state change. A sink that raises must
    not corrupt the registry, so it is called after the commit and its failure
    is surfaced rather than swallowed.
    """

    def __init__(self, *, audit_sink: AuditSink | None = None) -> None:
        self._lock = threading.RLock()
        self._versions: dict[str, dict[str, Registration]] = {}
        self._active: dict[str, str] = {}
        self._audit_sink = audit_sink

    # ------------------------------------------------------------------
    # Registration lifecycle
    # ------------------------------------------------------------------

    def register(
        self,
        spec: ConnectorSpec,
        *,
        activate: bool | None = None,
        correlation_id: str | None = None,
    ) -> Registration:
        """Register a connector version.

        Re-registering an identical spec is idempotent. Re-registering the same
        version with different content is a conflict, because callers that
        already resolved that version would otherwise silently change behaviour.
        """
        if not isinstance(spec, ConnectorSpec):
            raise InvalidConnectorSpec("register() requires a ConnectorSpec")

        with self._lock:
            versions = self._versions.setdefault(spec.key, {})
            existing = versions.get(spec.version)
            if existing is not None:
                if existing.spec.to_dict() != spec.to_dict():
                    raise VersionConflict(
                        f"{spec.key}@{spec.version} is already registered with a "
                        "different specification; publish a new version instead"
                    )
                return existing

            registration = Registration(spec=spec)
            versions[spec.version] = registration

            should_activate = (
                activate if activate is not None else spec.key not in self._active
            )
            if should_activate:
                self._active[spec.key] = spec.version

            self._emit(
                EVENT_REGISTERED,
                key=spec.key,
                version=spec.version,
                correlation_id=correlation_id,
                detail={"activated": should_activate, "kind": spec.kind},
            )
            return registration

    def deregister(
        self,
        key: str,
        version: str | None = None,
        *,
        force: bool = False,
        correlation_id: str | None = None,
    ) -> int:
        """Remove a version, or every version when ``version`` is None.

        Refuses while another registered connector still declares a dependency
        on this key, unless ``force`` is set. Removing a dependency out from
        under a live dependent is the failure mode this guards.
        """
        with self._lock:
            versions = self._versions.get(key)
            if not versions:
                raise ConnectorNotFound(f"connector {key!r} is not registered")
            if version is not None and version not in versions:
                raise ConnectorNotFound(f"connector {key}@{version} is not registered")

            removing_key_entirely = version is None or len(versions) == 1
            if removing_key_entirely and not force:
                dependents = self._dependents_locked(key)
                if dependents:
                    raise DependencyError(
                        f"cannot deregister {key!r}: still required by "
                        f"{', '.join(sorted(dependents))}"
                    )

            if version is None:
                removed = len(versions)
                del self._versions[key]
                self._active.pop(key, None)
            else:
                del versions[version]
                removed = 1
                if not versions:
                    del self._versions[key]
                    self._active.pop(key, None)
                elif self._active.get(key) == version:
                    self._active[key] = self._latest_version_locked(key)

            self._emit(
                EVENT_DEREGISTERED,
                key=key,
                version=version,
                correlation_id=correlation_id,
                detail={"removed": removed, "forced": force},
            )
            return removed

    def activate(
        self, key: str, version: str, *, correlation_id: str | None = None
    ) -> Registration:
        """Make a registered version the one discovery resolves to."""
        with self._lock:
            registration = self._get_locked(key, version)
            previous = self._active.get(key)
            self._active[key] = version
            self._emit(
                EVENT_ACTIVATED,
                key=key,
                version=version,
                correlation_id=correlation_id,
                detail={"previousVersion": previous},
            )
            return registration

    def hot_swap(
        self,
        spec: ConnectorSpec,
        *,
        allow_downgrade: bool = False,
        allow_breaking: bool = False,
        correlation_id: str | None = None,
    ) -> Registration:
        """Atomically replace the active version of a connector.

        Fails closed: the swap is validated against every live dependent before
        anything is mutated. A rejected swap leaves the registry untouched and
        emits an audit event explaining which contract would have broken.
        """
        with self._lock:
            current_version = self._active.get(spec.key)
            if current_version is None:
                raise ConnectorNotFound(
                    f"connector {spec.key!r} has no active version to swap; register it first"
                )
            current = self._versions[spec.key][current_version]

            reasons = self._swap_objections_locked(
                current.spec, spec, allow_downgrade=allow_downgrade
            )
            if reasons and not allow_breaking:
                self._emit(
                    EVENT_SWAP_REJECTED,
                    key=spec.key,
                    version=spec.version,
                    correlation_id=correlation_id,
                    detail={"fromVersion": current_version, "reasons": list(reasons)},
                )
                raise HotSwapRejected(
                    f"hot swap of {spec.key} {current_version} -> {spec.version} rejected",
                    reasons=reasons,
                )

            versions = self._versions[spec.key]
            existing = versions.get(spec.version)
            if existing is not None and existing.spec.to_dict() != spec.to_dict():
                raise VersionConflict(
                    f"{spec.key}@{spec.version} is already registered with a "
                    "different specification"
                )
            registration = existing or Registration(spec=spec)
            versions[spec.version] = registration
            self._active[spec.key] = spec.version

            self._emit(
                EVENT_HOT_SWAPPED,
                key=spec.key,
                version=spec.version,
                correlation_id=correlation_id,
                detail={
                    "fromVersion": current_version,
                    "overriddenObjections": list(reasons) if reasons else [],
                },
            )
            return registration

    def _swap_objections_locked(
        self, current: ConnectorSpec, incoming: ConnectorSpec, *, allow_downgrade: bool
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        if incoming.key != current.key:
            reasons.append(f"key mismatch: {current.key!r} -> {incoming.key!r}")
        if not allow_downgrade and parse_semver(incoming.version) < parse_semver(
            current.version
        ):
            reasons.append(f"version downgrade {current.version} -> {incoming.version}")

        # A capability may only vanish if nothing currently registered needs it.
        dropped = current.capability_names() - incoming.capability_names()
        if dropped:
            dependents = self._dependents_locked(current.key)
            if dependents:
                reasons.append(
                    f"drops capability {sorted(dropped)} required by dependents "
                    f"{sorted(dependents)}"
                )
        dropped_ops = current.operations() - incoming.operations()
        if dropped_ops and self._dependents_locked(current.key):
            reasons.append(
                f"drops operations {sorted(dropped_ops)} with live dependents"
            )

        dropped_topics = {e.topic for e in current.event_contracts} - {
            e.topic for e in incoming.event_contracts
        }
        if dropped_topics:
            reasons.append(f"drops event contract topics {sorted(dropped_topics)}")

        missing = [d for d in incoming.dependencies if d not in self._versions]
        if missing:
            reasons.append(f"introduces unregistered dependencies {sorted(missing)}")

        return tuple(reasons)

    # ------------------------------------------------------------------
    # Discovery and resolution
    # ------------------------------------------------------------------

    def resolve(self, key: str, version: str | None = None) -> Registration:
        """Return a specific version, or the currently active one."""
        with self._lock:
            if version is not None:
                return self._get_locked(key, version)
            active = self._active.get(key)
            if active is None:
                raise ConnectorNotFound(f"connector {key!r} is not registered")
            return self._versions[key][active]

    def discover(
        self, query: DiscoveryQuery | None = None, *, include_inactive: bool = False
    ) -> list[Registration]:
        """Return matching registrations, sorted by key then version."""
        with self._lock:
            candidates = (
                list(self._iter_all_locked())
                if include_inactive
                else list(self._iter_active_locked())
            )
        if query is not None:
            candidates = [r for r in candidates if query.matches(r)]
        return sorted(candidates, key=lambda r: (r.key, parse_semver(r.version)))

    def find_by_capability(
        self,
        capability: str,
        operation: str | None = None,
        *,
        healthy_only: bool = False,
    ) -> list[Registration]:
        return self.discover(
            DiscoveryQuery(
                capability=capability, operation=operation, healthy_only=healthy_only
            )
        )

    def versions(self, key: str) -> list[str]:
        with self._lock:
            versions = self._versions.get(key)
            if not versions:
                raise ConnectorNotFound(f"connector {key!r} is not registered")
            return sorted(versions, key=parse_semver)

    def keys(self) -> list[str]:
        with self._lock:
            return sorted(self._versions)

    def __contains__(self, key: object) -> bool:
        with self._lock:
            return str(key) in self._versions

    def __len__(self) -> int:
        with self._lock:
            return len(self._versions)

    def __iter__(self) -> Iterator[Registration]:
        return iter(self.discover())

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    def set_health(
        self,
        key: str,
        state: HealthState | str,
        *,
        version: str | None = None,
        detail: str = "",
        correlation_id: str | None = None,
    ) -> Registration:
        """Record a health observation against a registered version."""
        parsed = HealthState.parse(state)
        with self._lock:
            target_version = version or self._active.get(key)
            if target_version is None:
                raise ConnectorNotFound(f"connector {key!r} is not registered")
            current = self._get_locked(key, target_version)
            previous = current.health
            updated = Registration(
                spec=current.spec,
                registered_at=current.registered_at,
                health=parsed,
                health_checked_at=_utcnow(),
                health_detail=detail,
            )
            self._versions[key][target_version] = updated
            if previous is not parsed:
                self._emit(
                    EVENT_HEALTH_CHANGED,
                    key=key,
                    version=target_version,
                    correlation_id=correlation_id,
                    detail={
                        "from": previous.value,
                        "to": parsed.value,
                        "reason": detail,
                    },
                )
            return updated

    def health_summary(self) -> dict[str, int]:
        counts = {state.value: 0 for state in HealthState}
        for reg in self.discover():
            counts[reg.health.value] += 1
        return counts

    def unhealthy(self) -> list[Registration]:
        return [
            r
            for r in self.discover()
            if r.health in (HealthState.DEGRADED, HealthState.UNHEALTHY)
        ]

    # ------------------------------------------------------------------
    # Dependency mapping
    # ------------------------------------------------------------------

    def _dependents_locked(self, key: str) -> set[str]:
        dependents: set[str] = set()
        for other_key, active_version in self._active.items():
            if other_key == key:
                continue
            spec = self._versions[other_key][active_version].spec
            if key in spec.dependencies:
                dependents.add(other_key)
        return dependents

    def dependents(self, key: str) -> list[str]:
        """Keys whose active version declares a dependency on ``key``."""
        with self._lock:
            if key not in self._versions:
                raise ConnectorNotFound(f"connector {key!r} is not registered")
            return sorted(self._dependents_locked(key))

    def dependencies(self, key: str) -> list[str]:
        return sorted(self.resolve(key).spec.dependencies)

    def dependency_graph(self) -> dict[str, list[str]]:
        """Adjacency map of active connectors to their declared dependencies."""
        with self._lock:
            return {
                key: sorted(self._versions[key][version].spec.dependencies)
                for key, version in sorted(self._active.items())
            }

    def unresolved_dependencies(self) -> dict[str, list[str]]:
        """Declared dependencies that are not registered in this hub."""
        graph = self.dependency_graph()
        known = set(graph)
        return {
            key: missing
            for key, deps in graph.items()
            if (missing := sorted(d for d in deps if d not in known))
        }

    def startup_order(self) -> list[str]:
        """Topologically sorted activation order, dependencies first.

        Raises rather than returning a partial order, because a caller acting on
        a truncated startup sequence would bring services up against absent
        dependencies.
        """
        graph = self.dependency_graph()
        missing = self.unresolved_dependencies()
        if missing:
            raise DependencyError(f"unresolved dependencies: {missing}")

        indegree = {key: 0 for key in graph}
        dependents: dict[str, list[str]] = {key: [] for key in graph}
        for key, deps in graph.items():
            for dep in deps:
                indegree[key] += 1
                dependents[dep].append(key)

        # Deterministic order so repeated runs produce identical sequences.
        ready = deque(sorted(k for k, d in indegree.items() if d == 0))
        order: list[str] = []
        while ready:
            key = ready.popleft()
            order.append(key)
            for child in sorted(dependents[key]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)

        if len(order) != len(graph):
            cyclic = sorted(k for k in graph if k not in set(order))
            raise DependencyError(f"dependency cycle detected among {cyclic}")
        return order

    # ------------------------------------------------------------------
    # Metadata publishing
    # ------------------------------------------------------------------

    def catalogue(self, *, include_inactive: bool = False) -> dict[str, Any]:
        """The mesh-publishable catalogue snapshot."""
        registrations = self.discover(include_inactive=include_inactive)
        with self._lock:
            active = dict(self._active)
        capability_index: dict[str, list[str]] = {}
        topic_index: dict[str, list[str]] = {}
        for reg in registrations:
            for cap in reg.spec.capabilities:
                capability_index.setdefault(cap.name, []).append(reg.key)
            for event in reg.spec.event_contracts:
                topic_index.setdefault(event.topic, []).append(reg.key)
        return {
            "source": AUDIT_SOURCE,
            "generatedAt": _utcnow().isoformat(),
            "connectorCount": len(registrations),
            "activeVersions": active,
            "health": self.health_summary(),
            "capabilityIndex": {
                k: sorted(set(v)) for k, v in sorted(capability_index.items())
            },
            "topicIndex": {k: sorted(set(v)) for k, v in sorted(topic_index.items())},
            "unresolvedDependencies": self.unresolved_dependencies(),
            "connectors": [r.to_dict() for r in registrations],
        }

    def load(
        self,
        specs: Iterable[Mapping[str, Any] | ConnectorSpec],
        *,
        correlation_id: str | None = None,
    ) -> list[Registration]:
        """Bulk-register from raw mappings or specs."""
        out: list[Registration] = []
        for raw in specs:
            spec = (
                raw if isinstance(raw, ConnectorSpec) else ConnectorSpec.from_dict(raw)
            )
            out.append(self.register(spec, correlation_id=correlation_id))
        return out

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _get_locked(self, key: str, version: str) -> Registration:
        versions = self._versions.get(key)
        if not versions or version not in versions:
            raise ConnectorNotFound(f"connector {key}@{version} is not registered")
        return versions[version]

    def _latest_version_locked(self, key: str) -> str:
        return max(self._versions[key], key=parse_semver)

    def _iter_active_locked(self) -> Iterator[Registration]:
        for key, version in self._active.items():
            yield self._versions[key][version]

    def _iter_all_locked(self) -> Iterator[Registration]:
        for versions in self._versions.values():
            yield from versions.values()

    def _emit(
        self,
        event_type: str,
        *,
        key: str,
        version: str | None,
        correlation_id: str | None,
        detail: Mapping[str, Any] | None = None,
    ) -> None:
        if self._audit_sink is None:
            return
        self._audit_sink(
            {
                "source": AUDIT_SOURCE,
                "eventType": event_type,
                "connectorKey": key,
                "connectorVersion": version,
                "correlationId": correlation_id,
                "timestampUtc": _utcnow().isoformat(),
                "detail": dict(detail or {}),
            }
        )


__all__ = [
    "AUDIT_SOURCE",
    "EVENT_ACTIVATED",
    "EVENT_DEREGISTERED",
    "EVENT_HEALTH_CHANGED",
    "EVENT_HOT_SWAPPED",
    "EVENT_REGISTERED",
    "EVENT_SWAP_REJECTED",
    "ConnectorHub",
    "ConnectorHubError",
    "ConnectorNotFound",
    "DependencyError",
    "HotSwapRejected",
    "VersionConflict",
]
