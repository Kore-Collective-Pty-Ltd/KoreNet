"""Domain models for the KoreNet Connector Hub.

A connector advertises what it can do, how it authenticates, what it emits, and
who owns it. Everything here is immutable and serialisable so a registration can
be published to the mesh catalogue without further processing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Iterable, Mapping, Sequence

SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)

# A secret reference must point at a resolver, never carry the value inline.
SECRET_REF_RE = re.compile(
    r"^(keyvault|kv|workload-identity|managed-identity|env):[A-Za-z0-9._/-]+$"
)

_INLINE_SECRET_HINTS = (
    "-----BEGIN",
    "AccountKey=",
    "SharedAccessKey=",
    "password=",
    "pwd=",
)


class InvalidConnectorSpec(ValueError):
    """Raised when a connector specification violates a hub invariant."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def parse_semver(version: str) -> tuple[int, int, int, str]:
    """Parse a semantic version into a sortable tuple.

    A release sorts above any pre-release of the same version, which is why the
    pre-release slot uses a sentinel that compares last.
    """
    match = SEMVER_RE.match(version or "")
    if not match:
        raise InvalidConnectorSpec(f"version must be semver, got {version!r}")
    return (
        int(match["major"]),
        int(match["minor"]),
        int(match["patch"]),
        match["pre"] or "~",
    )


class AuthType(str, Enum):
    """How a connector authenticates to its upstream."""

    NONE = "none"
    API_KEY = "api_key"
    BASIC = "basic"
    OAUTH2_CLIENT_CREDENTIALS = "oauth2_client_credentials"
    MANAGED_IDENTITY = "managed_identity"
    WORKLOAD_IDENTITY = "workload_identity"
    MTLS = "mtls"
    HMAC_LICK = "hmac_lick"
    CERTIFICATE = "certificate"

    @classmethod
    def parse(cls, value: Any) -> "AuthType":
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().lower())
        except ValueError as exc:
            raise InvalidConnectorSpec(f"unknown auth type {value!r}") from exc


class HealthState(str, Enum):
    """Reported health of a registered connector."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

    @classmethod
    def parse(cls, value: Any) -> "HealthState":
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            return cls.UNKNOWN


class SchemaFormat(str, Enum):
    JSON_SCHEMA = "json_schema"
    OPENAPI = "openapi"
    AVRO = "avro"
    PROTOBUF = "protobuf"
    GRAPHQL = "graphql"


class Direction(str, Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    BIDIRECTIONAL = "bidirectional"


@dataclass(frozen=True, slots=True)
class Capability:
    """One advertised capability, versioned independently of the connector."""

    name: str
    version: str = "1.0.0"
    operations: tuple[str, ...] = ()
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvalidConnectorSpec("capability name must not be empty")
        parse_semver(self.version)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "operations": list(self.operations),
            "description": self.description,
        }


@dataclass(frozen=True, slots=True)
class SchemaDefinition:
    name: str
    format: SchemaFormat = SchemaFormat.JSON_SCHEMA
    ref: str = ""
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "format": self.format.value,
            "ref": self.ref,
            "contentHash": self.content_hash,
        }


@dataclass(frozen=True, slots=True)
class EventContract:
    """A topic the connector produces to or consumes from."""

    topic: str
    direction: Direction = Direction.OUTBOUND
    schema_ref: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic": self.topic,
            "direction": self.direction.value,
            "schemaRef": self.schema_ref,
        }


@dataclass(frozen=True, slots=True)
class TelemetryContract:
    metrics: tuple[str, ...] = ()
    traces: tuple[str, ...] = ()
    logs: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": list(self.metrics),
            "traces": list(self.traces),
            "logs": list(self.logs),
        }


@dataclass(frozen=True, slots=True)
class Ownership:
    team: str = ""
    contact: str = ""
    tier: str = "standard"

    def to_dict(self) -> dict[str, Any]:
        return {"team": self.team, "contact": self.contact, "tier": self.tier}


@dataclass(frozen=True, slots=True)
class SecurityScope:
    """Scopes required, and references to where credentials live.

    ``secret_refs`` holds *references only*. A value that looks like an inline
    credential is rejected at construction time rather than being stored and
    later leaked through the catalogue.
    """

    scopes: frozenset[str] = frozenset()
    secret_refs: tuple[str, ...] = ()
    requires_mtls: bool = False
    requires_lick_signature: bool = False

    def __post_init__(self) -> None:
        for ref in self.secret_refs:
            if any(hint.lower() in ref.lower() for hint in _INLINE_SECRET_HINTS):
                raise InvalidConnectorSpec(
                    "secret_refs must not contain inline credentials"
                )
            if not SECRET_REF_RE.match(ref):
                raise InvalidConnectorSpec(
                    f"secret ref {ref!r} must be scheme-qualified "
                    "(keyvault:/kv:/workload-identity:/managed-identity:/env:)"
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "scopes": sorted(self.scopes),
            "secretRefs": list(self.secret_refs),
            "requiresMtls": self.requires_mtls,
            "requiresLickSignature": self.requires_lick_signature,
        }


def _as_tuple(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,) if value.strip() else ()
    if isinstance(value, Iterable):
        return tuple(x for x in (str(i).strip() for i in value) if x)
    return ()


@dataclass(frozen=True, slots=True)
class ConnectorSpec:
    """The full advertised description of a connector."""

    key: str
    version: str
    kind: str = "generic"
    auth_type: AuthType = AuthType.NONE
    endpoint: str | None = None
    capabilities: tuple[Capability, ...] = ()
    schemas: tuple[SchemaDefinition, ...] = ()
    event_contracts: tuple[EventContract, ...] = ()
    telemetry: TelemetryContract = field(default_factory=TelemetryContract)
    security: SecurityScope = field(default_factory=SecurityScope)
    ownership: Ownership = field(default_factory=Ownership)
    dependencies: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.key.strip():
            raise InvalidConnectorSpec("connector key must not be empty")
        parse_semver(self.version)
        if self.key in self.dependencies:
            raise InvalidConnectorSpec(
                f"connector {self.key!r} cannot depend on itself"
            )
        if self.auth_type is not AuthType.NONE and not self.security.secret_refs:
            if self.auth_type not in (
                AuthType.WORKLOAD_IDENTITY,
                AuthType.MANAGED_IDENTITY,
            ):
                raise InvalidConnectorSpec(
                    f"connector {self.key!r} declares auth {self.auth_type.value} "
                    "but advertises no secret reference"
                )

    @property
    def semver(self) -> tuple[int, int, int, str]:
        return parse_semver(self.version)

    def capability_names(self) -> frozenset[str]:
        return frozenset(c.name for c in self.capabilities)

    def operations(self) -> frozenset[str]:
        return frozenset(op for c in self.capabilities for op in c.operations)

    def supports(self, capability: str, operation: str | None = None) -> bool:
        for cap in self.capabilities:
            if cap.name != capability:
                continue
            return operation is None or operation in cap.operations
        return False

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "version": self.version,
            "kind": self.kind,
            "authType": self.auth_type.value,
            "endpoint": self.endpoint,
            "capabilities": [c.to_dict() for c in self.capabilities],
            "schemas": [s.to_dict() for s in self.schemas],
            "eventContracts": [e.to_dict() for e in self.event_contracts],
            "telemetry": self.telemetry.to_dict(),
            "security": self.security.to_dict(),
            "ownership": self.ownership.to_dict(),
            "dependencies": list(self.dependencies),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "ConnectorSpec":
        caps = tuple(
            Capability(
                name=str(c.get("name", "")),
                version=str(c.get("version", "1.0.0")),
                operations=_as_tuple(c.get("operations")),
                description=str(c.get("description", "")),
            )
            for c in raw.get("capabilities", ())
            if isinstance(c, Mapping)
        )
        schemas = tuple(
            SchemaDefinition(
                name=str(s.get("name", "")),
                format=SchemaFormat(str(s.get("format", "json_schema")).lower()),
                ref=str(s.get("ref", "")),
                content_hash=str(s.get("contentHash", s.get("content_hash", ""))),
            )
            for s in raw.get("schemas", ())
            if isinstance(s, Mapping)
        )
        events = tuple(
            EventContract(
                topic=str(e.get("topic", "")),
                direction=Direction(str(e.get("direction", "outbound")).lower()),
                schema_ref=str(e.get("schemaRef", e.get("schema_ref", ""))),
            )
            for e in raw.get("eventContracts", raw.get("event_contracts", ()))
            if isinstance(e, Mapping)
        )
        tel_raw = raw.get("telemetry") or {}
        sec_raw = raw.get("security") or {}
        own_raw = raw.get("ownership") or {}
        return cls(
            key=str(raw.get("key", "")).strip(),
            version=str(raw.get("version", "")).strip(),
            kind=str(raw.get("kind", "generic")),
            auth_type=AuthType.parse(raw.get("authType", raw.get("auth_type", "none"))),
            endpoint=(str(raw["endpoint"]) if raw.get("endpoint") else None),
            capabilities=caps,
            schemas=schemas,
            event_contracts=events,
            telemetry=TelemetryContract(
                metrics=_as_tuple(tel_raw.get("metrics")),
                traces=_as_tuple(tel_raw.get("traces")),
                logs=_as_tuple(tel_raw.get("logs")),
            ),
            security=SecurityScope(
                scopes=frozenset(_as_tuple(sec_raw.get("scopes"))),
                secret_refs=_as_tuple(
                    sec_raw.get("secretRefs", sec_raw.get("secret_refs"))
                ),
                requires_mtls=bool(
                    sec_raw.get("requiresMtls", sec_raw.get("requires_mtls", False))
                ),
                requires_lick_signature=bool(
                    sec_raw.get(
                        "requiresLickSignature",
                        sec_raw.get("requires_lick_signature", False),
                    )
                ),
            ),
            ownership=Ownership(
                team=str(own_raw.get("team", "")),
                contact=str(own_raw.get("contact", "")),
                tier=str(own_raw.get("tier", "standard")),
            ),
            dependencies=_as_tuple(raw.get("dependencies")),
            metadata=dict(raw.get("metadata") or {}),
        )


@dataclass(frozen=True, slots=True)
class Registration:
    """A connector spec plus its live registry state."""

    spec: ConnectorSpec
    registered_at: datetime = field(default_factory=_utcnow)
    health: HealthState = HealthState.UNKNOWN
    health_checked_at: datetime | None = None
    health_detail: str = ""

    @property
    def key(self) -> str:
        return self.spec.key

    @property
    def version(self) -> str:
        return self.spec.version

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec": self.spec.to_dict(),
            "registeredAt": self.registered_at.isoformat(),
            "health": self.health.value,
            "healthCheckedAt": (
                self.health_checked_at.isoformat() if self.health_checked_at else None
            ),
            "healthDetail": self.health_detail,
        }


@dataclass(frozen=True, slots=True)
class DiscoveryQuery:
    """Filter for connector discovery. All supplied criteria must match."""

    capability: str | None = None
    operation: str | None = None
    kind: str | None = None
    auth_type: AuthType | None = None
    topic: str | None = None
    healthy_only: bool = False
    tier: str | None = None

    def matches(self, reg: Registration) -> bool:
        spec = reg.spec
        if self.capability and not spec.supports(self.capability, self.operation):
            return False
        if (
            self.operation
            and not self.capability
            and self.operation not in spec.operations()
        ):
            return False
        if self.kind and spec.kind != self.kind:
            return False
        if self.auth_type and spec.auth_type is not self.auth_type:
            return False
        if self.topic and not any(e.topic == self.topic for e in spec.event_contracts):
            return False
        if self.tier and spec.ownership.tier != self.tier:
            return False
        if self.healthy_only and reg.health is not HealthState.HEALTHY:
            return False
        return True


__all__ = [
    "AuthType",
    "Capability",
    "ConnectorSpec",
    "Direction",
    "DiscoveryQuery",
    "EventContract",
    "HealthState",
    "InvalidConnectorSpec",
    "Ownership",
    "Registration",
    "SchemaDefinition",
    "SchemaFormat",
    "SecurityScope",
    "TelemetryContract",
    "parse_semver",
]
