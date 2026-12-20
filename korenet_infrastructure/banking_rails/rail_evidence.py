"""Evidence-based banking-rail health probing.

Connector ``connected`` flags are cached, self-reported state. Rail health here
means externally verifiable evidence: transport, authentication, application
readiness, and — only when an explicit non-value technical probe is configured —
a rail round trip.

The prober never submits payment instructions. It never treats KoreNet's own
health endpoints, sovereign overrides, cached tokens, simulator bodies, or a
bare HTTP 200 as proof of external rail connectivity.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import socket
import ssl
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

import requests

logger = logging.getLogger("KoreNet.BankingRails.Evidence")


class RailHealthState(str, Enum):
    """Canonical rail-health verdicts exposed to operations."""

    UNCONFIGURED = "UNCONFIGURED"
    UNREACHABLE = "UNREACHABLE"
    AUTH_FAILED = "AUTH_FAILED"
    APP_UNPROVEN = "APP_UNPROVEN"
    TECHNICALLY_PROVEN = "TECHNICALLY_PROVEN"
    SETTLEMENT_PROVEN = "SETTLEMENT_PROVEN"
    SYNTHETIC_ONLY = "SYNTHETIC_ONLY"
    STALE = "STALE"
    FAIL_CLOSED = "FAIL_CLOSED"


_STATE_RANK = {
    RailHealthState.UNCONFIGURED: 0,
    RailHealthState.UNREACHABLE: 1,
    RailHealthState.AUTH_FAILED: 2,
    RailHealthState.APP_UNPROVEN: 3,
    RailHealthState.TECHNICALLY_PROVEN: 4,
    RailHealthState.SETTLEMENT_PROVEN: 5,
    RailHealthState.SYNTHETIC_ONLY: 0,
    RailHealthState.STALE: 0,
    RailHealthState.FAIL_CLOSED: 0,
}

_FAILURE_STATES = {
    RailHealthState.UNCONFIGURED,
    RailHealthState.UNREACHABLE,
    RailHealthState.AUTH_FAILED,
    RailHealthState.APP_UNPROVEN,
    RailHealthState.SYNTHETIC_ONLY,
    RailHealthState.STALE,
    RailHealthState.FAIL_CLOSED,
}

_SELF_HOSTS = {
    "api.korenet.cloud",
    "auth.korenet.cloud",
    "korenet.cloud",
    "www.korenet.cloud",
}

_SYNTHETIC_MARKERS = (
    "mock",
    "simulation",
    "simulated",
    "synthetic",
    "placeholder",
    "dummy",
    "fallback",
    "sovereign_override",
)

_HEALTHY_WORDS = {"ok", "healthy", "up", "ready", "connected", "operational", "pass"}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso() -> str:
    return _utc_now().isoformat()


def _parse_ts(value: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _json_loads(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return value


def canonical_sha256(payload: Dict[str, Any]) -> str:
    """Canonical hash for evidence integrity comparisons."""
    clean = {
        k: v for k, v in payload.items() if k not in {"evidenceHash", "evidenceRef"}
    }
    encoded = json.dumps(clean, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def sanitize_url(url: str) -> str:
    """Return a URL safe for evidence: no query string, fragment or userinfo."""
    if not url:
        return ""
    candidate = url if "://" in url else f"https://{url}"
    parsed = urlparse(candidate)
    host = parsed.hostname or ""
    if not host:
        return ""
    port = f":{parsed.port}" if parsed.port else ""
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme}://{host}{port}{path}"


def _host(url: str) -> str:
    return (urlparse(url if "://" in url else f"https://{url}").hostname or "").lower()


def _is_self_referential(url: str) -> bool:
    host = _host(url)
    if host in _SELF_HOSTS or host.endswith(".korenet.cloud"):
        return True
    if host in {"korenet-api", "korenet-korenet-api", "bank-core-gateway"}:
        return True
    return host.startswith("korenet-korenet-api.") or host.startswith("korenet-api.")


def _is_agent_node_url(url: str) -> bool:
    host = _host(url)
    return "agent-node" in host or host.endswith(".svc.cluster.local")


def _truthy_env(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class RailEvidenceConfig:
    """Runtime controls for rail evidence probing."""

    timeout_seconds: float = 4.0
    proof_max_age_seconds: int = 900
    auth_probe_enabled: bool = True
    application_probe_enabled: bool = True
    roundtrip_enabled: bool = False
    publish_events: bool = True
    event_topic: str = "rail-events"

    @classmethod
    def from_environment(cls) -> "RailEvidenceConfig":
        try:
            timeout = float(os.environ.get("RAIL_EVIDENCE_TIMEOUT_SECONDS", "4"))
        except ValueError:
            timeout = 4.0
        try:
            max_age = int(os.environ.get("RAIL_EVIDENCE_MAX_AGE_SECONDS", "900"))
        except ValueError:
            max_age = 900
        return cls(
            timeout_seconds=max(1.0, timeout),
            proof_max_age_seconds=max(30, max_age),
            auth_probe_enabled=_truthy_env("RAIL_EVIDENCE_AUTH_PROBE_ENABLED", True),
            application_probe_enabled=_truthy_env(
                "RAIL_EVIDENCE_APPLICATION_PROBE_ENABLED", True
            ),
            roundtrip_enabled=_truthy_env("RAIL_EVIDENCE_ROUNDTRIP_ENABLED", False),
            publish_events=_truthy_env("RAIL_EVIDENCE_PUBLISH_EVENTS", True),
            event_topic=os.environ.get("RAIL_EVIDENCE_EVENT_TOPIC", "rail-events"),
        )


class RailEvidenceService:
    """Probe connectors and persist immutable rail-health evidence."""

    evidence_metric_type = "rail_health_evidence"

    def __init__(
        self,
        connectors: Optional[Dict[str, Any]] = None,
        *,
        database: Any = None,
        event_publisher: Optional[
            Callable[[str, Dict[str, Any]], Dict[str, Any]]
        ] = None,
        config: Optional[RailEvidenceConfig] = None,
    ) -> None:
        self._connectors = connectors or {}
        self._database = database
        self._event_publisher = event_publisher
        self.config = config or RailEvidenceConfig.from_environment()
        self._latest: Dict[str, Dict[str, Any]] = {}

    def set_connectors(self, connectors: Dict[str, Any]) -> None:
        self._connectors = connectors or {}

    def probe(
        self,
        bic: str,
        *,
        include_round_trip: bool = False,
        correlation_id: str = "",
    ) -> Dict[str, Any]:
        """Run a live non-financial evidence probe for one connector."""
        connector = self._connectors.get(bic)
        correlation_id = correlation_id or str(uuid.uuid4())
        started = _utc_now()
        try:
            evidence = self._probe_connector(
                bic,
                connector,
                correlation_id=correlation_id,
                include_round_trip=include_round_trip,
            )
        except (
            Exception
        ) as exc:  # noqa: BLE001 - evidence must fail closed, never raise
            logger.exception("rail evidence probe crashed for %s", bic)
            evidence = self._base_evidence(
                bic, connector, correlation_id, correlation_id
            )
            evidence.update(
                state=RailHealthState.FAIL_CLOSED.value,
                failureReason=f"probe exception: {type(exc).__name__}",
                transport=self._empty_layer("not executed"),
                auth=self._empty_layer("not executed"),
                application=self._empty_layer("not executed"),
                roundTrip=self._empty_layer("not executed"),
            )
        evidence["durationMs"] = max(
            0, int((_utc_now() - started).total_seconds() * 1000)
        )
        self._finalize_and_store(evidence)
        return evidence

    def probe_many(
        self,
        bics: Optional[Iterable[str]] = None,
        *,
        include_round_trip: bool = False,
    ) -> Dict[str, Any]:
        """Probe selected connectors and emit one aggregate operational event."""
        correlation_id = str(uuid.uuid4())
        selected = list(bics or self._connectors.keys())
        evidence = [
            self.probe(
                bic,
                include_round_trip=include_round_trip,
                correlation_id=correlation_id,
            )
            for bic in selected
        ]
        summary = self._summary_from_evidence(evidence, correlation_id=correlation_id)
        self._publish_summary(summary)
        return summary

    def latest(
        self, bic: str, *, max_age_seconds: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        """Return latest persisted evidence, marked STALE when outside the proof window."""
        evidence = self._latest.get(bic) or self._load_latest_from_store(bic)
        if evidence is None:
            return None
        return self._apply_proof_age(dict(evidence), max_age_seconds=max_age_seconds)

    def _apply_proof_age(
        self, result: Dict[str, Any], max_age_seconds: Optional[int] = None
    ) -> Dict[str, Any]:
        proof_age = self._proof_age_seconds(result)
        max_age = max_age_seconds or self.config.proof_max_age_seconds
        result["proofAgeSeconds"] = proof_age
        if proof_age is not None and proof_age > max_age:
            result["state"] = RailHealthState.STALE.value
            result["failureReason"] = (
                f"evidence is stale: proofAgeSeconds={proof_age} exceeds {max_age}s"
            )
        return result

    def history(self, bic: str, *, limit: int = 20) -> List[Dict[str, Any]]:
        """Return persisted evidence history for a BIC, newest first."""
        rows = self._load_history_from_store(bic, limit=limit)
        if rows:
            return rows
        latest = self._latest.get(bic)
        return [latest] if latest else []

    def summary(
        self,
        *,
        refresh: bool = False,
        bics: Optional[Iterable[str]] = None,
        include_round_trip: bool = False,
    ) -> Dict[str, Any]:
        """Return aggregate evidence health, optionally running fresh probes."""
        selected = list(bics or self._connectors.keys())
        if refresh:
            return self.probe_many(selected, include_round_trip=include_round_trip)
        correlation_id = str(uuid.uuid4())
        # Batch-load persisted rows once — per-BIC lookups would otherwise
        # re-run the same SELECT 1000 for every connector (N fresh SQL
        # connections, N full scans), which pushed this endpoint past 120s.
        store_rows = self._load_evidence_rows(limit=1000)
        persisted: Dict[str, Dict[str, Any]] = {}
        for row in store_rows:
            ev = row.get("evidence") if isinstance(row, dict) else None
            if isinstance(ev, dict):
                row_bic = ev.get("bankBic")
                if row_bic and row_bic not in persisted:
                    persisted[row_bic] = ev
        evidence: List[Dict[str, Any]] = []
        for bic in selected:
            item = self._latest.get(bic) or persisted.get(bic)
            if item is None:
                item = self._missing_evidence_snapshot(bic, correlation_id)
            else:
                item = self._apply_proof_age(dict(item))
            evidence.append(item)
        return self._summary_from_evidence(evidence, correlation_id=correlation_id)

    def _probe_connector(
        self,
        bic: str,
        connector: Any,
        *,
        correlation_id: str,
        include_round_trip: bool,
    ) -> Dict[str, Any]:
        evidence = self._base_evidence(bic, connector, correlation_id, correlation_id)
        if connector is None:
            evidence["state"] = RailHealthState.UNCONFIGURED.value
            evidence["failureReason"] = "no connector object registered for BIC"
            return evidence

        endpoint, endpoint_source = self._resolve_endpoint(connector, bic)
        evidence["endpoint"] = {
            "url": sanitize_url(endpoint),
            "source": endpoint_source,
            "selfReferential": _is_self_referential(endpoint) if endpoint else False,
            "agentNode": _is_agent_node_url(endpoint) if endpoint else False,
        }
        evidence["transport"] = self._empty_layer("not executed")
        evidence["auth"] = self._empty_layer("not executed")
        evidence["application"] = self._empty_layer("not executed")
        evidence["roundTrip"] = self._empty_layer("not configured")

        connectivity_status = str(getattr(connector, "_connectivity_status", "") or "")
        token = str(
            getattr(connector, "_oauth_token", "")
            or getattr(connector, "_token", "")
            or ""
        )
        evidence["connectorObserved"] = {
            "connected": bool(getattr(connector, "_connected", False)),
            "connectivityStatus": connectivity_status,
            "cachedTokenPresent": bool(token),
            "sovereignOverrideToken": token == "SOVEREIGN_OVERRIDE",
        }
        if token == "SOVEREIGN_OVERRIDE" or "SOVEREIGN" in connectivity_status.upper():
            evidence["fallback"] = True
        if "CONSTRUCTION_FAILED" in connectivity_status.upper():
            evidence["state"] = RailHealthState.FAIL_CLOSED.value
            evidence["failureReason"] = (
                f"connector construction failed: {connectivity_status}"
            )
            return evidence

        if not endpoint:
            evidence["state"] = RailHealthState.UNCONFIGURED.value
            evidence["failureReason"] = "no external rail endpoint configured"
            return evidence

        if evidence["endpoint"]["selfReferential"]:
            evidence["state"] = RailHealthState.FAIL_CLOSED.value
            evidence["failureReason"] = (
                "configured endpoint is KoreNet itself; self-health is not external rail evidence"
            )
            return evidence

        transport = self._probe_transport(endpoint, connector)
        evidence["transport"] = transport
        evidence["transportProof"] = bool(transport.get("proof"))
        if not evidence["transportProof"]:
            evidence["state"] = RailHealthState.UNREACHABLE.value
            evidence["failureReason"] = str(
                transport.get("error") or "transport proof failed"
            )
            return evidence

        auth = self._probe_auth(connector, bic, endpoint)
        evidence["auth"] = auth
        evidence["authProof"] = bool(auth.get("proof"))
        if auth.get("missingCredentialMaterial"):
            evidence["state"] = RailHealthState.UNCONFIGURED.value
            evidence["failureReason"] = "no usable rail credential material configured"
            return evidence
        if auth.get("required") and not evidence["authProof"]:
            evidence["state"] = RailHealthState.AUTH_FAILED.value
            evidence["failureReason"] = str(
                auth.get("error") or "authentication proof failed"
            )
            return evidence

        access_token = str(auth.pop("_accessToken", "") or "")
        application = self._probe_application(
            connector, endpoint, auth, access_token=access_token
        )
        evidence["application"] = application
        evidence["applicationProof"] = bool(application.get("proof"))
        evidence["synthetic"] = bool(
            evidence["synthetic"] or application.get("synthetic")
        )
        evidence["fallback"] = bool(evidence["fallback"] or application.get("fallback"))
        if application.get("authRejected"):
            evidence["authProof"] = False
            evidence["state"] = RailHealthState.AUTH_FAILED.value
            evidence["failureReason"] = str(
                application.get("error") or "rail application rejected authentication"
            )
            return evidence
        if application.get("selfReferential"):
            evidence["state"] = RailHealthState.FAIL_CLOSED.value
            evidence["failureReason"] = (
                "application response is KoreNet self-health, not rail evidence"
            )
            return evidence
        if evidence["synthetic"]:
            evidence["state"] = RailHealthState.SYNTHETIC_ONLY.value
            evidence["failureReason"] = (
                "synthetic/mock/fallback markers present in rail evidence"
            )
            return evidence
        roundtrip = self._probe_roundtrip(
            connector,
            bic,
            endpoint,
            auth,
            include_round_trip=include_round_trip,
            access_token=access_token,
        )
        evidence["roundTrip"] = roundtrip
        evidence["roundTripProof"] = bool(roundtrip.get("proof"))
        if evidence["roundTripProof"]:
            if not evidence["applicationProof"]:
                application["proof"] = True
                application["schemaValid"] = True
                application["proofDerivation"] = "technical_roundtrip"
                application["error"] = None
                evidence["application"] = application
                evidence["applicationProof"] = True
            evidence["state"] = RailHealthState.TECHNICALLY_PROVEN.value
            evidence["failureReason"] = None
            return evidence

        evidence["state"] = RailHealthState.APP_UNPROVEN.value
        if not evidence["applicationProof"]:
            evidence["failureReason"] = str(
                application.get("error") or "application readiness unproven"
            )
            return evidence
        evidence["failureReason"] = str(
            roundtrip.get("error")
            or "application readiness proven, but no valueless rail round-trip proof exists"
        )
        return evidence

    def _resolve_endpoint(self, connector: Any, bic: str) -> Tuple[str, str]:
        for attr, source in (
            ("_api_base_url", "connector.api_base_url"),
            ("api_base_url", "connector.api_base_url"),
            ("_base_url", "connector.base_url"),
            ("base_url", "connector.base_url"),
            ("_agent_node_url", "connector.agent_node_url"),
            ("agent_node_url", "connector.agent_node_url"),
        ):
            value = str(getattr(connector, attr, "") or "").strip()
            if value:
                return value, source
        try:
            from .rail_dispatcher import SA_BANK_REGISTRY

            registry_url = str(
                SA_BANK_REGISTRY.get(bic[:8], {}).get("api_base_url") or ""
            ).strip()
            if registry_url:
                return registry_url, "sa_bank_registry"
        except Exception:  # noqa: BLE001 - registry is a hint, never required
            pass
        return "", "missing"

    def _probe_transport(self, endpoint: str, connector: Any) -> Dict[str, Any]:
        url = sanitize_url(endpoint)
        parsed = urlparse(url if "://" in url else f"https://{url}")
        scheme = parsed.scheme or "https"
        host = parsed.hostname or ""
        port = parsed.port or (443 if scheme == "https" else 80)
        result: Dict[str, Any] = {
            "checked": True,
            "proof": False,
            "scheme": scheme,
            "host": host,
            "port": port,
            "dns": {"ok": False, "addresses": []},
            "tcp": {"ok": False},
            "tls": {"ok": False, "required": scheme == "https"},
            "mtls": {
                "configured": False,
                "clientCertPresent": False,
                "clientKeyPresent": False,
            },
            "agentNodeTransport": _is_agent_node_url(endpoint),
        }
        if not host:
            result["error"] = "endpoint host missing"
            return result
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            addresses = sorted({item[4][0] for item in infos})
            result["dns"] = {"ok": bool(addresses), "addresses": addresses[:5]}
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"DNS resolution failed: {type(exc).__name__}"
            return result
        try:
            with socket.create_connection(
                (host, port), timeout=self.config.timeout_seconds
            ):
                result["tcp"] = {"ok": True}
        except Exception as exc:  # noqa: BLE001
            result["tcp"] = {"ok": False, "error": type(exc).__name__}
            result["error"] = f"TCP connect failed: {type(exc).__name__}"
            return result

        mtls_cert: Tuple[str, str] | Tuple[()] = ()
        try:
            resolver = getattr(connector, "_resolve_mtls_cert", None)
            mtls_cert = resolver() if callable(resolver) else ()
        except Exception:  # noqa: BLE001
            mtls_cert = ()
        result["mtls"] = {
            "configured": bool(mtls_cert),
            "clientCertPresent": bool(mtls_cert),
            "clientKeyPresent": bool(mtls_cert),
        }

        if scheme == "https":
            try:
                context = ssl.create_default_context()
                with socket.create_connection(
                    (host, port), timeout=self.config.timeout_seconds
                ) as sock:
                    with context.wrap_socket(sock, server_hostname=host) as tls_sock:
                        cert = tls_sock.getpeercert(binary_form=True)
                        parsed_cert = tls_sock.getpeercert() or {}
                        result["tls"] = {
                            "ok": True,
                            "required": True,
                            "version": tls_sock.version() or "",
                            "cipher": (tls_sock.cipher() or ["", "", ""])[0],
                            "certificateSha256": (
                                hashlib.sha256(cert).hexdigest() if cert else ""
                            ),
                            "subject": self._cert_name(parsed_cert.get("subject")),
                            "issuer": self._cert_name(parsed_cert.get("issuer")),
                            "notAfter": parsed_cert.get("notAfter", ""),
                        }
            except Exception as exc:  # noqa: BLE001
                result["tls"] = {
                    "ok": False,
                    "required": True,
                    "error": type(exc).__name__,
                }
                result["error"] = f"TLS validation failed: {type(exc).__name__}"
                return result
        else:
            result["tls"] = {
                "ok": False,
                "required": False,
                "plaintextHttp": True,
                "acceptableOnlyForAgentNode": result["agentNodeTransport"],
            }
            if not result["agentNodeTransport"]:
                result["error"] = (
                    "plaintext HTTP is not acceptable for an external rail endpoint"
                )
                return result

        result["proof"] = bool(
            result["dns"].get("ok")
            and result["tcp"].get("ok")
            and (scheme != "https" or result["tls"].get("ok"))
        )
        return result

    @staticmethod
    def _cert_name(value: Any) -> str:
        try:
            parts: List[str] = []
            for rdn in value or []:
                for key, item in rdn:
                    parts.append(f"{key}={item}")
            return ",".join(parts)
        except Exception:  # noqa: BLE001
            return ""

    def _probe_auth(self, connector: Any, bic: str, endpoint: str) -> Dict[str, Any]:
        token_url = self._resolve_token_url(connector, bic)
        client_id = str(getattr(connector, "_client_id", "") or "")
        client_secret = str(getattr(connector, "_client_secret", "") or "")
        api_key = str(
            getattr(connector, "_api_key", "")
            or getattr(connector, "api_key", "")
            or ""
        )
        cached_token = str(
            getattr(connector, "_oauth_token", "")
            or getattr(connector, "_token", "")
            or ""
        )
        mtls_present = bool(self._mtls_present(connector))
        result: Dict[str, Any] = {
            "checked": True,
            "proof": False,
            "required": True,
            "method": "none",
            "endpoint": sanitize_url(token_url),
            "credentialMaterial": {
                "clientIdPresent": bool(client_id),
                "clientSecretPresent": bool(client_secret),
                "apiKeyPresent": bool(api_key),
                "cachedTokenPresent": bool(cached_token),
                "cachedTokenIsSovereignOverride": cached_token == "SOVEREIGN_OVERRIDE",
                "mtlsPresent": mtls_present,
            },
        }
        if cached_token == "SOVEREIGN_OVERRIDE":
            result["error"] = (
                "cached token is a sovereign override, not external authentication evidence"
            )
            return result

        if token_url and client_id and client_secret:
            result["method"] = "oauth2_client_credentials"
            if not self.config.auth_probe_enabled:
                result["error"] = "OAuth proof disabled by configuration"
                return result
            form = {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            }
            scope = getattr(connector, "_oauth_scope", None)
            if scope:
                form["scope"] = str(scope)
            try:
                response = requests.post(
                    token_url,
                    data=form,
                    timeout=self.config.timeout_seconds,
                    verify=True,
                    cert=self._mtls_cert_or_none(connector),
                    headers={"Accept": "application/json"},
                )
                body = response.text or ""
                result["httpStatus"] = response.status_code
                result["responseHash"] = hashlib.sha256(
                    body.encode("utf-8", "replace")
                ).hexdigest()
                if response.status_code in (401, 403):
                    result["error"] = (
                        f"OAuth rejected credentials with HTTP {response.status_code}"
                    )
                    return result
                if not response.ok:
                    result["error"] = (
                        f"OAuth token endpoint returned HTTP {response.status_code}"
                    )
                    return result
                payload = _json_loads(body)
                if not isinstance(payload, dict) or not payload.get("access_token"):
                    result["error"] = "OAuth response did not contain an access_token"
                    return result
                result.update(
                    proof=True,
                    tokenType=str(payload.get("token_type") or ""),
                    expiresInSeconds=payload.get("expires_in"),
                    scopePresent=bool(payload.get("scope")),
                    _accessToken=str(payload.get("access_token") or ""),
                )
                return result
            except Exception as exc:  # noqa: BLE001
                result["error"] = f"OAuth probe failed: {type(exc).__name__}"
                return result

        if api_key:
            result["method"] = "api_key"
            result["proof"] = True
            result["proofScope"] = (
                "credential material present; validated by application probe"
            )
            return result
        if mtls_present:
            result["method"] = "mtls"
            result["proof"] = True
            result["proofScope"] = (
                "client certificate material present; validated by application probe"
            )
            return result
        if _is_agent_node_url(endpoint):
            result["method"] = "agent_node_trust_boundary"
            result["proof"] = True
            result["proofScope"] = (
                "in-cluster agent-node transport; external bank auth must be proven by node evidence"
            )
            return result

        result["missingCredentialMaterial"] = True
        result["error"] = (
            "no OAuth client credentials, API key, mTLS certificate or agent-node trust boundary"
        )
        return result

    def _resolve_token_url(self, connector: Any, bic: str) -> str:
        for attr in ("_auth_url", "auth_url", "_token_url", "token_url"):
            value = str(getattr(connector, attr, "") or "").strip()
            if value:
                return value
        try:
            from .rail_dispatcher import SA_BANK_REGISTRY

            return str(SA_BANK_REGISTRY.get(bic[:8], {}).get("auth_url") or "").strip()
        except Exception:  # noqa: BLE001
            return ""

    @staticmethod
    def _mtls_present(connector: Any) -> bool:
        try:
            resolver = getattr(connector, "_resolve_mtls_cert", None)
            return bool(resolver() if callable(resolver) else ())
        except Exception:  # noqa: BLE001
            return False

    @staticmethod
    def _mtls_cert_or_none(connector: Any) -> Any:
        try:
            resolver = getattr(connector, "_resolve_mtls_cert", None)
            cert = resolver() if callable(resolver) else ()
            return cert or None
        except Exception:  # noqa: BLE001
            return None

    def _probe_application(
        self,
        connector: Any,
        endpoint: str,
        auth: Dict[str, Any],
        *,
        access_token: str = "",
    ) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "checked": True,
            "proof": False,
            "schemaValid": False,
            "synthetic": False,
            "fallback": False,
            "selfReferential": False,
            "attempts": [],
        }
        if not self.config.application_probe_enabled:
            result["error"] = "application proof disabled by configuration"
            return result
        base = sanitize_url(endpoint).rstrip("/")
        if not base:
            result["error"] = "endpoint missing"
            return result
        headers = {"Accept": "application/json"}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        if auth.get("method") == "api_key":
            api_key = str(
                getattr(connector, "_api_key", "")
                or getattr(connector, "api_key", "")
                or ""
            )
            if api_key:
                headers["X-API-Key"] = api_key
        for path in self._application_paths(connector):
            url = f"{base}{path}"
            attempt: Dict[str, Any] = {"path": path, "url": sanitize_url(url)}
            try:
                response = requests.get(
                    url,
                    timeout=self.config.timeout_seconds,
                    verify=True,
                    cert=self._mtls_cert_or_none(connector),
                    headers=headers,
                )
                body = response.text or ""
                lower_body = body.lower()
                payload = _json_loads(body)
                attempt.update(
                    statusCode=response.status_code,
                    responseHash=hashlib.sha256(
                        body.encode("utf-8", "replace")
                    ).hexdigest(),
                    contentType=response.headers.get("content-type", ""),
                )
                result["attempts"].append(dict(attempt))
                if response.status_code in (401, 403):
                    result["authRejected"] = True
                    result["error"] = (
                        f"application endpoint rejected authentication with HTTP {response.status_code}"
                    )
                    return result
                if response.status_code == 404:
                    continue
                if not response.ok:
                    result["error"] = (
                        f"application endpoint returned HTTP {response.status_code}"
                    )
                    return result
                result["synthetic"] = any(
                    marker in lower_body for marker in _SYNTHETIC_MARKERS
                )
                result["fallback"] = (
                    "fallback" in lower_body or "sovereign_override" in lower_body
                )
                result["selfReferential"] = self._looks_like_korenet_self_health(
                    payload, body
                )
                status_value = self._extract_status_value(payload)
                schema_valid = bool(status_value and status_value in _HEALTHY_WORDS)
                if _is_agent_node_url(endpoint):
                    external_evidence = self._agent_node_external_evidence_present(
                        payload
                    )
                    expected_bic = str(
                        getattr(connector, "_bic", "")
                        or getattr(connector, "bic", "")
                        or ""
                    ).upper()
                    node_bic = ""
                    if isinstance(payload, dict):
                        bank = payload.get("bank")
                        node_bic = str(
                            (bank.get("bic") if isinstance(bank, dict) else "")
                            or payload.get("bic")
                            or ""
                        ).upper()
                    if expected_bic and node_bic and node_bic != expected_bic:
                        result.update(
                            observedStatus=status_value,
                            responseHash=attempt["responseHash"],
                            path=path,
                            bankBicMismatch=node_bic,
                            error=(
                                f"agent node serves BIC {node_bic}, expected {expected_bic}; "
                                "refusing to treat its evidence as rail proof"
                            ),
                        )
                        return result
                    if (
                        not status_value
                        and isinstance(payload, dict)
                        and payload.get("bank")
                        and external_evidence
                    ):
                        status_value = "agent-node-status"
                        schema_valid = True
                    else:
                        schema_valid = schema_valid and external_evidence
                    if not schema_valid and status_value in _HEALTHY_WORDS:
                        result["error"] = (
                            "agent-node responses carried no bank-side evidence "
                            "on any readiness/status surface"
                        )
                        continue
                result.update(
                    proof=schema_valid
                    and not result["synthetic"]
                    and not result["selfReferential"],
                    schemaValid=schema_valid,
                    observedStatus=status_value,
                    responseHash=attempt["responseHash"],
                    path=path,
                )
                if not schema_valid:
                    result["error"] = (
                        "response did not contain a valid external readiness schema"
                    )
                return result
            except Exception as exc:  # noqa: BLE001
                attempt["error"] = type(exc).__name__
                result["attempts"].append(attempt)
                result["error"] = f"application probe failed: {type(exc).__name__}"
                return result
        result["error"] = (
            result.get("error") or "no application readiness endpoint responded"
        )
        return result

    @staticmethod
    def _application_paths(connector: Any) -> List[str]:
        explicit = str(
            getattr(connector, "_health_path", "")
            or getattr(connector, "health_path", "")
            or ""
        ).strip()
        paths = [explicit] if explicit else []
        for path in (
            "/health/ready",
            "/readyz",
            "/health",
            "/status",
            "/api/v1/bank/status",
        ):
            if path not in paths:
                paths.append(path)
        return paths

    @staticmethod
    def _extract_status_value(payload: Any) -> str:
        if not isinstance(payload, dict):
            return ""
        for key in ("status", "state", "health", "readiness"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip().lower()
        for key in ("ready", "healthy", "connected"):
            if payload.get(key) is True:
                return "ready"
        return ""

    @staticmethod
    def _looks_like_korenet_self_health(payload: Any, body: str) -> bool:
        if isinstance(payload, dict):
            entries = payload.get("entries")
            if isinstance(entries, dict) and {
                "korenet",
                "sqlserver",
                "redis",
            }.intersection(entries):
                return True
            service = str(payload.get("service") or "").lower()
            if service in {"korenet-api", "korenet.api", "bank-core-gateway"}:
                return True
        lowered = (body or "").lower()
        return "teams-approval-persistence" in lowered or (
            '"korenet"' in lowered and '"sqlserver"' in lowered
        )

    @staticmethod
    def _agent_node_external_evidence_present(payload: Any) -> bool:
        """Validate that an agent node reports bank-side evidence, not only its own process health."""
        if not isinstance(payload, dict):
            return False
        evidence_keys = (
            "externalConnectivity",
            "bankConnectivity",
            "bankReachable",
            "upstreamConnectivity",
            "upstreamEvidence",
            "lastBankAckAt",
            "lastBankEvidenceAt",
            "forwarding",
            "instructions",
            "counters",
        )
        for key in evidence_keys:
            value = payload.get(key)
            if isinstance(value, dict) and any(value.values()):
                return True
            if isinstance(value, (str, int, float)) and value:
                return True
            if value is True:
                return True
        rtn = payload.get("rtn")
        if isinstance(rtn, dict) and (rtn.get("lastCallbackAt") or rtn.get("byClass")):
            return True
        return False

    def _probe_roundtrip(
        self,
        connector: Any,
        bic: str,
        endpoint: str,
        auth: Dict[str, Any],
        *,
        include_round_trip: bool,
        access_token: str = "",
    ) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "checked": False,
            "configured": False,
            "proof": False,
            "valueless": True,
        }
        technical_probe = getattr(connector, "technical_probe", None)
        if callable(technical_probe):
            result["configured"] = True
            if not (include_round_trip or self.config.roundtrip_enabled):
                result["error"] = (
                    "technical_probe configured but round-trip probing is not enabled for this invocation"
                )
                return result
            result["checked"] = True
            try:
                import inspect

                parameters = inspect.signature(technical_probe).parameters
                if "access_token" in parameters:
                    probe_result = technical_probe(access_token=access_token)
                else:
                    probe_result = technical_probe()
                if not isinstance(probe_result, dict):
                    result["error"] = (
                        "technical_probe did not return an evidence object"
                    )
                    return result
                result.update(self._validate_roundtrip_response(probe_result))
                return result
            except Exception as exc:  # noqa: BLE001
                result["error"] = f"technical_probe failed: {type(exc).__name__}"
                return result

        env_key = f"RAIL_EVIDENCE_ROUNDTRIP_PATH_{bic.upper().replace('-', '_')}"
        probe_path = os.environ.get(env_key, "").strip()
        if not probe_path:
            result["error"] = (
                "no connector technical_probe or per-BIC round-trip path configured"
            )
            return result
        if not probe_path.startswith("/"):
            probe_path = f"/{probe_path}"
        result["configured"] = True
        if not (include_round_trip or self.config.roundtrip_enabled):
            result["error"] = (
                "round-trip probe configured but not enabled for this invocation"
            )
            return result

        result["checked"] = True
        probe_id = f"RHP-{uuid.uuid4().hex[:20].upper()}"
        payload = {
            "probeId": probe_id,
            "probeType": "TECHNICAL_NO_VALUE",
            "valuelessProbe": True,
            "settlementInstruction": False,
            "amount": 0,
            "currency": "ZAR",
            "requestedAt": _utc_iso(),
        }
        url = f"{sanitize_url(endpoint).rstrip('/')}{probe_path}"
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        if auth.get("method") == "api_key":
            api_key = str(
                getattr(connector, "_api_key", "")
                or getattr(connector, "api_key", "")
                or ""
            )
            if api_key:
                headers["X-API-Key"] = api_key
        try:
            response = requests.post(
                url,
                json=payload,
                timeout=self.config.timeout_seconds,
                verify=True,
                cert=self._mtls_cert_or_none(connector),
                headers=headers,
            )
            body = response.text or ""
            parsed = _json_loads(body)
            result.update(
                httpStatus=response.status_code,
                requestHash=hashlib.sha256(
                    json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
                responseHash=hashlib.sha256(
                    body.encode("utf-8", "replace")
                ).hexdigest(),
                outboundMessageId=probe_id,
            )
            if not response.ok:
                result["error"] = (
                    f"round-trip endpoint returned HTTP {response.status_code}"
                )
                return result
            if isinstance(parsed, dict):
                result.update(
                    self._validate_roundtrip_response(
                        parsed, expected_probe_id=probe_id
                    )
                )
            else:
                result["error"] = "round-trip response was not a JSON evidence object"
            return result
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"round-trip probe failed: {type(exc).__name__}"
            return result

    @staticmethod
    def _validate_roundtrip_response(
        payload: Dict[str, Any], *, expected_probe_id: str = ""
    ) -> Dict[str, Any]:
        ack_id = str(
            payload.get("acknowledgementId")
            or payload.get("ackId")
            or payload.get("ackMessageId")
            or payload.get("messageId")
            or payload.get("probeId")
            or ""
        )
        status = str(
            payload.get("technicalStatus")
            or payload.get("ackStatus")
            or payload.get("status")
            or ""
        ).upper()
        accepted = status in {
            "TECHNICAL_ACCEPTED",
            "ACCEPTED",
            "ACKNOWLEDGED",
            "OK",
            "TECHNICAL_PROOF_ACCEPTED",
        }
        echo_ok = True
        if expected_probe_id:
            echoed = str(
                payload.get("probeId")
                or payload.get("inResponseTo")
                or payload.get("requestProbeId")
                or ""
            )
            echo_ok = not echoed or echoed == expected_probe_id
        proof = bool(ack_id and accepted and echo_ok)
        return {
            "proof": proof,
            "ackMessageId": ack_id,
            "ackStatus": status or "UNKNOWN",
            "probeEchoValid": echo_ok,
            "error": (
                None
                if proof
                else "round-trip response lacked a valid technical acknowledgement"
            ),
        }

    def _base_evidence(
        self, bic: str, connector: Any, correlation_id: str, causation_id: str
    ) -> Dict[str, Any]:
        rail_type = getattr(connector, "_rail_type", None)
        rail_value = (
            getattr(rail_type, "value", str(rail_type or ""))
            if connector is not None
            else ""
        )
        supported = []
        try:
            supported = [
                getattr(item, "value", str(item))
                for item in (
                    connector.get_supported_rails() if connector is not None else []
                )
            ]
        except Exception:  # noqa: BLE001
            supported = [rail_value] if rail_value else []
        timestamp = _utc_iso()
        return {
            "evidenceId": f"RHE-{uuid.uuid4().hex[:20].upper()}",
            "correlationId": correlation_id,
            "causationId": causation_id,
            "timestampUtc": timestamp,
            "eventType": "RailHealthEvidenceProbed",
            "event_type": "RailHealthEvidenceProbed",
            "railKey": rail_value or "UNKNOWN",
            "railTypes": supported,
            "bankBic": bic,
            "bankName": str(getattr(connector, "_bank_name", "") or ""),
            "connectorClass": type(connector).__name__ if connector is not None else "",
            "state": RailHealthState.FAIL_CLOSED.value,
            "transportProof": False,
            "authProof": False,
            "applicationProof": False,
            "roundTripProof": False,
            "settlementProof": False,
            "synthetic": False,
            "fallback": False,
            "proofAgeSeconds": 0,
            "failureReason": "probe incomplete",
            "evidenceHash": "",
            "evidenceRef": "",
        }

    @staticmethod
    def _empty_layer(reason: str) -> Dict[str, Any]:
        return {"checked": False, "proof": False, "error": reason}

    def _finalize_and_store(self, evidence: Dict[str, Any]) -> None:
        evidence["evidenceHash"] = canonical_sha256(evidence)
        evidence_ref = ""
        if self._database is not None:
            try:
                metric_id = self._database.save_monitoring_metric(
                    {
                        "metric_type": self.evidence_metric_type,
                        "value": float(
                            _STATE_RANK.get(RailHealthState(evidence["state"]), 0)
                        ),
                        "evidence": evidence,
                    }
                )
                evidence_ref = f"monitoring_metrics/{metric_id}"
            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "rail evidence persistence failed for %s: %s",
                    evidence.get("bankBic"),
                    exc,
                )
                evidence["persistenceError"] = type(exc).__name__
                evidence["state"] = RailHealthState.FAIL_CLOSED.value
                evidence["failureReason"] = (
                    "evidence persistence failed; refusing to treat probe as authoritative"
                )
                evidence["evidenceHash"] = canonical_sha256(evidence)
        evidence["evidenceRef"] = evidence_ref
        evidence["evidenceHash"] = canonical_sha256(evidence)
        self._latest[str(evidence["bankBic"])] = dict(evidence)

    def _load_latest_from_store(self, bic: str) -> Optional[Dict[str, Any]]:
        rows = self._load_evidence_rows(limit=1000)
        for item in rows:
            evidence = item.get("evidence") if isinstance(item, dict) else None
            if isinstance(evidence, dict) and evidence.get("bankBic") == bic:
                return evidence
        return None

    def _load_history_from_store(self, bic: str, *, limit: int) -> List[Dict[str, Any]]:
        rows = self._load_evidence_rows(limit=max(100, limit * 20))
        history = [
            item["evidence"]
            for item in rows
            if isinstance(item.get("evidence"), dict)
            and item["evidence"].get("bankBic") == bic
        ]
        return history[:limit]

    def _load_evidence_rows(self, *, limit: int) -> List[Dict[str, Any]]:
        if self._database is None or not hasattr(
            self._database, "get_monitoring_metrics"
        ):
            return []
        try:
            rows = self._database.get_monitoring_metrics(
                metric_type=self.evidence_metric_type,
                limit=limit,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("rail evidence read failed: %s", exc)
            return []
        parsed: List[Dict[str, Any]] = []
        for row in rows:
            data = _json_loads(row.get("data", row))
            if isinstance(data, dict):
                evidence = data.get("evidence")
                if (
                    isinstance(evidence, dict)
                    and not evidence.get("evidenceRef")
                    and row.get("metric_id")
                ):
                    evidence["evidenceRef"] = f"monitoring_metrics/{row['metric_id']}"
                parsed.append(data)
        return parsed

    def _publish_summary(self, summary: Dict[str, Any]) -> None:
        if not self.config.publish_events:
            return
        publisher = self._event_publisher or self._default_event_publisher
        if publisher is None:
            return
        try:
            summary["eventBus"] = publisher(self.config.event_topic, summary)
        except Exception as exc:  # noqa: BLE001
            logger.error("rail evidence event publish failed: %s", exc)
            summary["eventBus"] = {"status": "ERROR", "reason": type(exc).__name__}

    @staticmethod
    def _default_event_publisher(topic: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            from korenet_infrastructure.middleware.event_bus_connector import (
                EventBusConnector,
            )

            return EventBusConnector().publish(topic, payload)
        except Exception as exc:  # noqa: BLE001
            return {"status": "UNAVAILABLE", "reason": type(exc).__name__}

    def _missing_evidence_snapshot(
        self, bic: str, correlation_id: str
    ) -> Dict[str, Any]:
        connector = self._connectors.get(bic)
        evidence = self._base_evidence(bic, connector, correlation_id, correlation_id)
        evidence["state"] = RailHealthState.UNCONFIGURED.value
        evidence["failureReason"] = "no persisted rail-health evidence exists"
        evidence["evidenceHash"] = canonical_sha256(evidence)
        return evidence

    def _summary_from_evidence(
        self, evidence: List[Dict[str, Any]], *, correlation_id: str
    ) -> Dict[str, Any]:
        state_counts: Dict[str, int] = {}
        for item in evidence:
            state = str(item.get("state") or RailHealthState.FAIL_CLOSED.value)
            state_counts[state] = state_counts.get(state, 0) + 1
        failures = [
            {
                "bankBic": item.get("bankBic"),
                "state": item.get("state"),
                "failureReason": item.get("failureReason"),
                "evidenceRef": item.get("evidenceRef"),
            }
            for item in evidence
            if item.get("state") in {state.value for state in _FAILURE_STATES}
        ]
        timestamp = _utc_iso()
        proven = state_counts.get(
            RailHealthState.TECHNICALLY_PROVEN.value, 0
        ) + state_counts.get(RailHealthState.SETTLEMENT_PROVEN.value, 0)
        severity = (
            "INFO"
            if not failures
            else (
                "ERROR"
                if state_counts.get(RailHealthState.FAIL_CLOSED.value)
                else "WARNING"
            )
        )
        return {
            "eventType": "RailHealthEvidenceSummary",
            "event_type": "RailHealthEvidenceSummary",
            "severity": severity,
            "message": f"Rail evidence health: {proven}/{len(evidence)} technically or settlement proven; {len(failures)} unproven/failing",
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": timestamp,
            "total": len(evidence),
            "stateCounts": state_counts,
            "proven": proven,
            "unproven": len(evidence) - proven,
            "failures": failures,
            "rails": evidence,
        }

    @staticmethod
    def _proof_age_seconds(evidence: Dict[str, Any]) -> Optional[int]:
        ts = _parse_ts(str(evidence.get("timestampUtc") or ""))
        if ts is None:
            return None
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return max(0, int((_utc_now() - ts).total_seconds()))
