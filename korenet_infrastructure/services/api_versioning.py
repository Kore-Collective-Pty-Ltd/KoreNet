"""
KoreNet API Versioning Middleware

API version negotiation, deprecation management, and backward compatibility.

Features:
- URL-based versioning (/api/v1/, /api/v2/)
- Header-based version negotiation (Accept-Version)
- Deprecation headers (Sunset, Deprecation)
- Version lifecycle management (alpha → beta → stable → deprecated → retired)
- Feature flag per version
- Migration guides between versions
- Client version tracking and analytics
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger("KoreNet.APIVersioning")


class VersionStage(Enum):
    """Lifecycle stage of an API version."""
    ALPHA = "ALPHA"
    BETA = "BETA"
    STABLE = "STABLE"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


class ChangeType(Enum):
    """Type of API change."""
    BREAKING = "BREAKING"
    NON_BREAKING = "NON_BREAKING"
    DEPRECATION = "DEPRECATION"
    NEW_FEATURE = "NEW_FEATURE"
    BUG_FIX = "BUG_FIX"


@dataclass
class APIEndpoint:
    """An API endpoint definition."""
    path: str = ""
    method: str = "GET"
    description: str = ""
    introduced_in: str = ""
    deprecated_in: str = ""
    removed_in: str = ""
    replacement: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "method": self.method,
            "description": self.description,
            "introduced_in": self.introduced_in,
            "deprecated_in": self.deprecated_in,
            "removed_in": self.removed_in,
            "replacement": self.replacement,
        }


@dataclass
class APIVersion:
    """An API version definition."""
    version_id: str = field(default_factory=lambda: f"VER-{uuid.uuid4().hex[:8]}")
    version: str = "v1"
    stage: VersionStage = VersionStage.STABLE
    release_date: str = ""
    sunset_date: str = ""
    endpoints: List[APIEndpoint] = field(default_factory=list)
    features: Set[str] = field(default_factory=set)
    changelog: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version_id": self.version_id,
            "version": self.version,
            "stage": self.stage.value,
            "release_date": self.release_date,
            "sunset_date": self.sunset_date,
            "endpoint_count": len(self.endpoints),
            "features": sorted(self.features),
            "changelog_entries": len(self.changelog),
            "created_at": self.created_at,
        }


@dataclass
class ClientUsage:
    """Track client API version usage."""
    client_id: str = ""
    version: str = ""
    last_seen: str = ""
    request_count: int = 0
    endpoints_used: Set[str] = field(default_factory=set)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "client_id": self.client_id,
            "version": self.version,
            "last_seen": self.last_seen,
            "request_count": self.request_count,
            "endpoints_used_count": len(self.endpoints_used),
        }


class APIVersioningManager:
    """Manages API versioning, deprecation, and migration."""

    def __init__(self) -> None:
        self._versions: Dict[str, APIVersion] = {}
        self._client_usage: Dict[str, ClientUsage] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._setup_default_versions()
        logger.info("APIVersioningManager initialized")

    def _setup_default_versions(self) -> None:
        """Set up default KoreNet API versions."""
        now = datetime.now(timezone.utc)

        # v1 — current stable
        v1 = APIVersion(
            version="v1",
            stage=VersionStage.STABLE,
            release_date="2026-01-01T00:00:00+00:00",
            features={
                "payments", "bic_validation", "banking_rails", "onboarding",
                "topology", "swift", "monitoring", "fx_settlement",
                "auth", "webhooks", "batch_payments", "audit_log",
                "scheduling", "compliance", "grpc", "rate_limiting",
                "pipeline", "vault", "redis_rate", "webhook_delivery",
                "tenant_isolation", "compliance_rules", "grpc_proto",
                "cicd", "observability", "security", "load_testing",
                "sarb_pasa_certification",
            },
            changelog=[
                {"version": "7777.7.7", "date": "2026-03-01", "type": "STABLE", "description": "Production release with all SA banking features"},
            ],
        )
        v1.endpoints = [
            APIEndpoint(path="/api/v1/payments", method="POST", description="Process payment", introduced_in="v1"),
            APIEndpoint(path="/api/v1/health", method="GET", description="Health check", introduced_in="v1"),
            APIEndpoint(path="/api/v1/auth/login", method="POST", description="Authentication", introduced_in="v1"),
            APIEndpoint(path="/api/v1/certification/start-all-sa", method="POST", description="Start SA certifications", introduced_in="v1"),
            APIEndpoint(path="/api/v1/banking/rails", method="GET", description="List banking rails", introduced_in="v1"),
        ]
        self._versions["v1"] = v1

        # v2 — planned next major
        v2 = APIVersion(
            version="v2",
            stage=VersionStage.ALPHA,
            release_date=(now + timedelta(days=90)).isoformat(),
            features={
                *v1.features,
                "alembic_migrations", "hsm_key_management", "api_versioning",
                "event_streaming", "circuit_breaker", "reconciliation_scheduler",
                "regulatory_reporting", "disaster_recovery",
            },
            changelog=[
                {"version": "8.0.0-alpha", "date": now.strftime("%Y-%m-%d"), "type": "ALPHA", "description": "Round 7 features: migrations, HSM, versioning, streaming, circuit breaker, reconciliation, regulatory reporting, DR"},
            ],
        )
        self._versions["v2"] = v2

    def register_version(
        self,
        version: str,
        stage: str = "ALPHA",
        features: Optional[List[str]] = None,
    ) -> APIVersion:
        """Register a new API version."""
        try:
            vs = VersionStage(stage)
        except ValueError:
            vs = VersionStage.ALPHA

        now = datetime.now(timezone.utc)
        ver = APIVersion(
            version=version,
            stage=vs,
            release_date=now.isoformat(),
            features=set(features or []),
        )
        self._versions[version] = ver
        logger.info("Registered API version %s (%s)", version, vs.value)
        return ver

    def deprecate_version(self, version: str, sunset_days: int = 180) -> APIVersion:
        """Deprecate an API version with a sunset date."""
        ver = self._versions.get(version)
        if not ver:
            raise ValueError(f"Version {version} not found")

        now = datetime.now(timezone.utc)
        ver.stage = VersionStage.DEPRECATED
        ver.sunset_date = (now + timedelta(days=sunset_days)).isoformat()
        ver.changelog.append({
            "version": version,
            "date": now.strftime("%Y-%m-%d"),
            "type": "DEPRECATION",
            "description": f"Deprecated with sunset in {sunset_days} days",
        })

        logger.info("Deprecated API version %s (sunset: %d days)", version, sunset_days)
        return ver

    def retire_version(self, version: str) -> APIVersion:
        """Retire an API version (no longer served)."""
        ver = self._versions.get(version)
        if not ver:
            raise ValueError(f"Version {version} not found")

        ver.stage = VersionStage.RETIRED
        ver.changelog.append({
            "version": version,
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "type": "RETIRED",
            "description": "Version retired and no longer served",
        })

        logger.info("Retired API version %s", version)
        return ver

    def resolve_version(self, requested: str = "", accept_header: str = "") -> str:
        """Resolve the API version from request (URL path or Accept-Version header)."""
        # Try URL path first
        if requested and requested in self._versions:
            ver = self._versions[requested]
            if ver.stage != VersionStage.RETIRED:
                return requested

        # Try Accept-Version header
        if accept_header and accept_header in self._versions:
            ver = self._versions[accept_header]
            if ver.stage != VersionStage.RETIRED:
                return accept_header

        # Default to latest stable
        stable = [v for v in self._versions.values() if v.stage == VersionStage.STABLE]
        if stable:
            return sorted(stable, key=lambda v: v.release_date)[-1].version

        return "v1"

    def get_deprecation_headers(self, version: str) -> Dict[str, str]:
        """Get HTTP deprecation headers for a version."""
        ver = self._versions.get(version)
        if not ver:
            return {}

        headers: Dict[str, str] = {}
        if ver.stage == VersionStage.DEPRECATED:
            headers["Deprecation"] = "true"
            if ver.sunset_date:
                headers["Sunset"] = ver.sunset_date
            headers["Link"] = '</api/v2/>; rel="successor-version"'

        return headers

    def track_client_usage(self, client_id: str, version: str, endpoint: str) -> None:
        """Track a client's API version usage."""
        key = f"{client_id}:{version}"
        if key not in self._client_usage:
            self._client_usage[key] = ClientUsage(
                client_id=client_id,
                version=version,
            )

        usage = self._client_usage[key]
        usage.last_seen = datetime.now(timezone.utc).isoformat()
        usage.request_count += 1
        usage.endpoints_used.add(endpoint)

    def get_version(self, version: str) -> Optional[APIVersion]:
        """Get version details."""
        return self._versions.get(version)

    def list_versions(self) -> List[APIVersion]:
        """List all API versions."""
        return sorted(self._versions.values(), key=lambda v: v.version)

    def get_migration_guide(self, from_version: str, to_version: str) -> Dict[str, Any]:
        """Get migration guide between two API versions."""
        from_ver = self._versions.get(from_version)
        to_ver = self._versions.get(to_version)

        if not from_ver or not to_ver:
            return {"error": "One or both versions not found"}

        new_features = to_ver.features - from_ver.features
        removed_features = from_ver.features - to_ver.features

        return {
            "from_version": from_version,
            "to_version": to_version,
            "new_features": sorted(new_features),
            "removed_features": sorted(removed_features),
            "retained_features": len(from_ver.features & to_ver.features),
            "breaking_changes": len(removed_features) > 0,
            "migration_steps": [
                f"Update API base URL from /api/{from_version}/ to /api/{to_version}/",
                *[f"New feature available: {f}" for f in sorted(new_features)[:5]],
                *[f"Feature removed: {f}" for f in sorted(removed_features)],
            ],
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Get API versioning dashboard data."""
        versions = list(self._versions.values())
        return {
            "total_versions": len(versions),
            "stable": sum(1 for v in versions if v.stage == VersionStage.STABLE),
            "deprecated": sum(1 for v in versions if v.stage == VersionStage.DEPRECATED),
            "alpha_beta": sum(1 for v in versions if v.stage in (VersionStage.ALPHA, VersionStage.BETA)),
            "retired": sum(1 for v in versions if v.stage == VersionStage.RETIRED),
            "versions": {v.version: {"stage": v.stage.value, "features": len(v.features)} for v in versions},
            "total_clients_tracked": len(set(u.client_id for u in self._client_usage.values())),
            "total_requests_tracked": sum(u.request_count for u in self._client_usage.values()),
            "initialized_at": self._initialized_at,
        }
