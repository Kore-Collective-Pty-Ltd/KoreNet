#!/usr/bin/env python3
"""
KoreNet AutoHeal Remediation Controller
Version: 0.1.0
Source: autoheal-controller

Least-invasive, DRY-RUN-default controller that watches Deployments fleet-wide
and restarts unhealthy ones via a `rollout restart` equivalent: it patches the
pod-template annotation ``kubectl.kubernetes.io/restartedAt``. That annotation
change is the ONLY mutation this controller ever performs. It never deletes,
scales, or otherwise mutates workloads.

Safety posture (KoreNet doctrine):
  * DRY_RUN defaults to "true" -- nothing is mutated unless explicitly disabled.
  * Deny-list (financial / stateful workloads) always beats the allow-list.
  * Per-deployment cooldown + daily restart budget (fail-closed on exhaustion).
  * Every decision path is wrapped so a single failure never crashes the loop.
  * Structured JSON logs to stdout with correlationId, severity, timestamp.
  * Best-effort Teams + EventBus notifications; failures are swallowed.

The remediation logic is refactored into importable, unit-testable functions and
a ``RemediationController`` class that accepts injected Kubernetes API objects and
a clock, so tests run without a real cluster.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Callable, Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SOURCE = "autoheal-controller"
RESTART_ANNOTATION = "kubectl.kubernetes.io/restartedAt"
INFRA_ERROR_TOPIC = "korenet-infrastructure-errors"

# The controller must never remediate itself.
OWN_DEPLOYMENT_NAME = "autoheal-controller"
OWN_NAMESPACE = "korenet-autoheal"


# ---------------------------------------------------------------------------
# Structured logging (KoreNet doctrine)
# ---------------------------------------------------------------------------


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(ts: datetime) -> str:
    """ISO8601 UTC with a trailing Z."""
    return ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def log(severity: str, message: str, **fields: Any) -> None:
    """Emit a single structured JSON log line to stdout."""
    record = {
        "timestamp": _iso(_utc_now()),
        "severity": severity,
        "source": SOURCE,
        "message": message,
    }
    record.update({k: v for k, v in fields.items() if v is not None})
    try:
        print(json.dumps(record, default=str), flush=True)
    except Exception:  # never let logging crash the loop
        print(
            f'{{"severity":"{severity}","source":"{SOURCE}","message":"log-serialize-failed"}}',
            flush=True,
        )


# ---------------------------------------------------------------------------
# Configuration (all env-driven)
# ---------------------------------------------------------------------------


def _split_csv(value: str) -> list[str]:
    return [p.strip().lower() for p in value.split(",") if p.strip()]


def _env_bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


@dataclass
class Config:
    interval_seconds: int = 60
    dry_run: bool = True
    namespaces: list[str] = field(default_factory=lambda: ["default"])
    allow_prefixes: list[str] = field(
        default_factory=lambda: ["omega20-", "omega30-", "omega40-", "mcp-"]
    )
    deny_substrings: list[str] = field(
        default_factory=lambda: [
            "payment",
            "settlement",
            "ledger",
            "vault",
            "bitcoin",
            "besu",
            "redis",
            "swift",
            "rtgs",
            "nostro",
            "clearing",
            "treasury",
            "custody",
            "korenet-api",
            "pnr",
            "gbcc",
            "lick",
            "ull",
        ]
    )
    unhealthy_consecutive_checks: int = 3
    cooldown_seconds: int = 1800
    max_restarts_per_day: int = 3
    metrics_port: int = 9090
    health_port: int = 8088
    teams_webhook_url: Optional[str] = None
    service_bus_fqdn: Optional[str] = None

    @classmethod
    def from_env(cls) -> "Config":
        namespaces = _split_csv(os.getenv("NAMESPACES", "default")) or ["default"]
        allow = _split_csv(
            os.getenv("ALLOW_PREFIXES", "omega20-,omega30-,omega40-,mcp-")
        )
        deny = _split_csv(
            os.getenv(
                "DENY_SUBSTRINGS",
                "payment,settlement,ledger,vault,bitcoin,besu,redis,"
                "swift,rtgs,nostro,clearing,treasury,custody,korenet-api,pnr,"
                "gbcc,lick,ull",
            )
        )
        return cls(
            interval_seconds=_env_int("INTERVAL_SECONDS", 60),
            dry_run=_env_bool("DRY_RUN", "true"),
            namespaces=namespaces,
            allow_prefixes=allow,
            deny_substrings=deny,
            unhealthy_consecutive_checks=_env_int("UNHEALTHY_CONSECUTIVE_CHECKS", 3),
            cooldown_seconds=_env_int("COOLDOWN_SECONDS", 1800),
            max_restarts_per_day=_env_int("MAX_RESTARTS_PER_DAY", 3),
            metrics_port=_env_int("METRICS_PORT", 9090),
            health_port=_env_int("HEALTH_PORT", 8088),
            teams_webhook_url=os.getenv("TEAMS_WEBHOOK_URL") or None,
            service_bus_fqdn=os.getenv("SERVICE_BUS_FQDN") or None,
        )


# ---------------------------------------------------------------------------
# Pure helpers (unit-testable, no cluster required)
# ---------------------------------------------------------------------------


def deployment_key(namespace: str, name: str) -> str:
    return f"{namespace}/{name}"


def is_in_scope(name: str, namespace: str, config: Config) -> bool:
    """Return True if a deployment may be remediated.

    Rules (in precedence order):
      1. The controller's own deployment / namespace is never in scope.
      2. A deny substring matched in the (lowercased) name OR namespace excludes
         it -- deny always beats allow.
      3. An allow prefix on the (lowercased) name is required to be in scope.
    """
    lname = (name or "").lower()
    lns = (namespace or "").lower()

    # 1. Never touch ourselves.
    if lname == OWN_DEPLOYMENT_NAME or lns == OWN_NAMESPACE:
        return False

    # 2. Deny beats allow (match against name OR namespace).
    for token in config.deny_substrings:
        if token and (token in lname or token in lns):
            return False

    # 3. Allow prefix required.
    for prefix in config.allow_prefixes:
        if prefix and lname.startswith(prefix):
            return True

    return False


def is_unhealthy(deployment: Any) -> bool:
    """A deployment is unhealthy when it wants replicas but not all are ready.

    Accepts either a kubernetes client model object or a plain object exposing
    ``.spec.replicas`` and ``.status.ready_replicas``.
    """
    spec = getattr(deployment, "spec", None)
    status = getattr(deployment, "status", None)
    desired = getattr(spec, "replicas", None) if spec is not None else None
    ready = getattr(status, "ready_replicas", None) if status is not None else None

    if not desired or desired <= 0:
        return False
    return (ready or 0) < desired


# ---------------------------------------------------------------------------
# Per-deployment mutable state
# ---------------------------------------------------------------------------


@dataclass
class DeploymentState:
    consecutive_unhealthy: int = 0
    last_restart_at: Optional[datetime] = None
    restart_times: list[datetime] = field(default_factory=list)

    def prune_restarts(self, now: datetime) -> None:
        cutoff = now - timedelta(days=1)
        self.restart_times = [t for t in self.restart_times if t > cutoff]


# ---------------------------------------------------------------------------
# Prometheus metrics (best-effort; no-op stubs if lib missing)
# ---------------------------------------------------------------------------


class _NoopMetric:
    def labels(self, *_a: Any, **_k: Any) -> "_NoopMetric":
        return self

    def inc(self, *_a: Any, **_k: Any) -> None:
        return None

    def set(self, *_a: Any, **_k: Any) -> None:
        return None


@dataclass
class Metrics:
    restarts_total: Any = field(default_factory=_NoopMetric)
    dryrun_would_restart_total: Any = field(default_factory=_NoopMetric)
    budget_exhausted_total: Any = field(default_factory=_NoopMetric)
    unhealthy_deployments: Any = field(default_factory=_NoopMetric)

    @classmethod
    def create(cls) -> "Metrics":
        try:
            from prometheus_client import Counter, Gauge

            return cls(
                restarts_total=Counter(
                    "autoheal_restarts_total",
                    "Total deployments actually restarted",
                ),
                dryrun_would_restart_total=Counter(
                    "autoheal_dryrun_would_restart_total",
                    "Total restarts that would have happened in dry-run mode",
                ),
                budget_exhausted_total=Counter(
                    "autoheal_budget_exhausted_total",
                    "Total times a deployment hit its daily restart budget",
                ),
                unhealthy_deployments=Gauge(
                    "autoheal_unhealthy_deployments",
                    "Number of in-scope unhealthy deployments observed last loop",
                ),
            )
        except Exception as exc:  # pragma: no cover - only if lib absent
            log("MEDIUM", "prometheus-client-unavailable", detail=str(exc))
            return cls()


def start_metrics_server(port: int) -> None:
    try:
        from prometheus_client import start_http_server

        start_http_server(port)
        log("LOW", "metrics-server-started", port=port)
    except Exception as exc:  # pragma: no cover
        log("MEDIUM", "metrics-server-failed", port=port, detail=str(exc))


# ---------------------------------------------------------------------------
# Health server (/healthz + /readyz)
# ---------------------------------------------------------------------------


class HealthState:
    def __init__(self) -> None:
        self.ready = False


def _make_health_handler(state: HealthState) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (http.server API)
            if self.path == "/healthz":
                self._respond(200, "ok")
            elif self.path == "/readyz":
                self._respond(
                    200 if state.ready else 503, "ready" if state.ready else "not-ready"
                )
            else:
                self._respond(404, "not-found")

        def _respond(self, code: int, body: str) -> None:
            payload = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_a: Any) -> None:  # silence default access logs
            return None

    return Handler


def start_health_server(port: int, state: HealthState) -> None:
    def _serve() -> None:
        try:
            server = HTTPServer(("0.0.0.0", port), _make_health_handler(state))
            log("LOW", "health-server-started", port=port)
            server.serve_forever()
        except Exception as exc:  # pragma: no cover
            log("HIGH", "health-server-failed", port=port, detail=str(exc))

    threading.Thread(target=_serve, name="health-server", daemon=True).start()


# ---------------------------------------------------------------------------
# Notification sinks (best-effort; must never raise into the loop)
# ---------------------------------------------------------------------------


def send_teams_alert(
    webhook_url: Optional[str], text: str, correlation_id: str
) -> None:
    if not webhook_url:
        return
    try:
        import requests

        requests.post(
            webhook_url,
            json={"text": f"[{SOURCE}] {text} (correlationId={correlation_id})"},
            timeout=5,
        )
    except Exception as exc:  # swallow -- alerting is best-effort
        log(
            "MEDIUM",
            "teams-alert-failed",
            correlationId=correlation_id,
            detail=str(exc),
        )


def publish_event(service_bus_fqdn: Optional[str], envelope: dict[str, Any]) -> None:
    if not service_bus_fqdn:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        credential = DefaultAzureCredential()
        client = ServiceBusClient(service_bus_fqdn, credential)
        with client:
            sender = client.get_topic_sender(topic_name=INFRA_ERROR_TOPIC)
            with sender:
                sender.send_messages(
                    ServiceBusMessage(json.dumps(envelope, default=str))
                )
    except Exception as exc:  # swallow -- eventing is best-effort
        log(
            "MEDIUM",
            "eventbus-publish-failed",
            correlationId=envelope.get("correlationId"),
            detail=str(exc),
        )


# ---------------------------------------------------------------------------
# Controller
# ---------------------------------------------------------------------------


class RemediationController:
    """Watches deployments and remediates unhealthy, in-scope ones.

    All external dependencies are injected so the controller is fully testable
    without a cluster:
      * ``apps_api``  -- object with ``list_namespaced_deployment`` and
        ``patch_namespaced_deployment``.
      * ``clock``     -- callable returning a timezone-aware ``datetime``.
      * ``alert``     -- callable ``(text, correlation_id) -> None``.
      * ``publish``   -- callable ``(envelope) -> None``.
      * ``metrics``   -- :class:`Metrics` instance.
    """

    def __init__(
        self,
        apps_api: Any,
        config: Config,
        clock: Callable[[], datetime] = _utc_now,
        alert: Optional[Callable[[str, str], None]] = None,
        publish: Optional[Callable[[dict[str, Any]], None]] = None,
        metrics: Optional[Metrics] = None,
    ) -> None:
        self.apps_api = apps_api
        self.config = config
        self.clock = clock
        self.alert = alert or (lambda _t, _c: None)
        self.publish = publish or (lambda _e: None)
        self.metrics = metrics or Metrics()
        self.state: dict[str, DeploymentState] = {}

    # -- state helpers ------------------------------------------------------

    def _state_for(self, key: str) -> DeploymentState:
        return self.state.setdefault(key, DeploymentState())

    # -- listing ------------------------------------------------------------

    def _list_deployments(self, namespace: str) -> list[Any]:
        try:
            resp = self.apps_api.list_namespaced_deployment(namespace)
            return list(getattr(resp, "items", []) or [])
        except Exception as exc:
            log("HIGH", "list-deployments-failed", namespace=namespace, detail=str(exc))
            return []

    # -- decision + action --------------------------------------------------

    def process_deployment(self, deployment: Any) -> Optional[str]:
        """Evaluate one deployment. Returns the action taken, or None.

        Possible actions: ``dryrun_would_restart``, ``restarted``,
        ``budget_exhausted``. Fail-closed: any exception is logged HIGH and the
        deployment is skipped without mutation.
        """
        try:
            meta = getattr(deployment, "metadata", None)
            name = getattr(meta, "name", None) if meta is not None else None
            namespace = getattr(meta, "namespace", None) if meta is not None else None
            if not name or not namespace:
                return None

            if not is_in_scope(name, namespace, self.config):
                return None

            key = deployment_key(namespace, name)
            st = self._state_for(key)
            now = self.clock()

            if not is_unhealthy(deployment):
                st.consecutive_unhealthy = 0
                return None

            st.consecutive_unhealthy += 1
            if st.consecutive_unhealthy < self.config.unhealthy_consecutive_checks:
                log(
                    "LOW",
                    "unhealthy-observed",
                    namespace=namespace,
                    deployment=name,
                    consecutive=st.consecutive_unhealthy,
                    required=self.config.unhealthy_consecutive_checks,
                )
                return None

            return self._remediate(namespace, name, key, st, now)
        except Exception as exc:  # fail-closed -- never crash the loop
            correlation_id = str(uuid.uuid4())
            log(
                "HIGH",
                "process-deployment-failed",
                correlationId=correlation_id,
                detail=str(exc),
            )
            self._emit_alert_and_event(
                correlation_id=correlation_id,
                severity="HIGH",
                namespace=getattr(
                    getattr(deployment, "metadata", None), "namespace", "unknown"
                ),
                name=getattr(getattr(deployment, "metadata", None), "name", "unknown"),
                action="error",
                reason=f"process-failed: {exc}",
            )
            return None

    def _remediate(
        self,
        namespace: str,
        name: str,
        key: str,
        st: DeploymentState,
        now: datetime,
    ) -> Optional[str]:
        correlation_id = str(uuid.uuid4())

        # Cooldown gate.
        if st.last_restart_at is not None:
            elapsed = (now - st.last_restart_at).total_seconds()
            if elapsed < self.config.cooldown_seconds:
                log(
                    "LOW",
                    "cooldown-active",
                    correlationId=correlation_id,
                    namespace=namespace,
                    deployment=name,
                    remaining_seconds=int(self.config.cooldown_seconds - elapsed),
                )
                return None

        # Daily budget gate (rolling 24h). Fail-closed on exhaustion.
        st.prune_restarts(now)
        if len(st.restart_times) >= self.config.max_restarts_per_day:
            reason = "restart-budget-exhausted"
            log(
                "HIGH",
                reason,
                correlationId=correlation_id,
                namespace=namespace,
                deployment=name,
                restarts_last_24h=len(st.restart_times),
                budget=self.config.max_restarts_per_day,
            )
            self.metrics.budget_exhausted_total.inc()
            self._emit_alert_and_event(
                correlation_id=correlation_id,
                severity="HIGH",
                namespace=namespace,
                name=name,
                action="budget_exhausted",
                reason=reason,
            )
            return "budget_exhausted"

        reason = "readyReplicas-below-desired"
        restarted_at = _iso(now)

        if self.config.dry_run:
            log(
                "MEDIUM",
                f"WOULD restart {namespace}/{name} reason={reason} correlationId={correlation_id}",
                correlationId=correlation_id,
                namespace=namespace,
                deployment=name,
                action="dryrun_would_restart",
                reason=reason,
            )
            self.metrics.dryrun_would_restart_total.inc()
            self._emit_alert_and_event(
                correlation_id=correlation_id,
                severity="MEDIUM",
                namespace=namespace,
                name=name,
                action="dryrun_would_restart",
                reason=reason,
            )
            return "dryrun_would_restart"

        # Live remediation: patch the pod-template restart annotation only.
        try:
            body = {
                "spec": {
                    "template": {
                        "metadata": {"annotations": {RESTART_ANNOTATION: restarted_at}}
                    }
                }
            }
            self.apps_api.patch_namespaced_deployment(
                name=name, namespace=namespace, body=body
            )
        except Exception as exc:  # fail-closed on the mutation itself
            log(
                "HIGH",
                "restart-patch-failed",
                correlationId=correlation_id,
                namespace=namespace,
                deployment=name,
                detail=str(exc),
            )
            self._emit_alert_and_event(
                correlation_id=correlation_id,
                severity="HIGH",
                namespace=namespace,
                name=name,
                action="error",
                reason=f"patch-failed: {exc}",
            )
            return None

        st.last_restart_at = now
        st.restart_times.append(now)
        st.consecutive_unhealthy = 0
        log(
            "MEDIUM",
            f"restarted {namespace}/{name} reason={reason} correlationId={correlation_id}",
            correlationId=correlation_id,
            namespace=namespace,
            deployment=name,
            action="restarted",
            reason=reason,
            restartedAt=restarted_at,
        )
        self.metrics.restarts_total.inc()
        self._emit_alert_and_event(
            correlation_id=correlation_id,
            severity="MEDIUM",
            namespace=namespace,
            name=name,
            action="restarted",
            reason=reason,
        )
        return "restarted"

    # -- notifications ------------------------------------------------------

    def _emit_alert_and_event(
        self,
        correlation_id: str,
        severity: str,
        namespace: str,
        name: str,
        action: str,
        reason: str,
    ) -> None:
        text = f"{action} {namespace}/{name} reason={reason}"
        try:
            self.alert(text, correlation_id)
        except Exception as exc:  # pragma: no cover - alert sink is best-effort
            log(
                "MEDIUM",
                "alert-sink-failed",
                correlationId=correlation_id,
                detail=str(exc),
            )

        envelope = {
            "correlationId": correlation_id,
            "severity": severity,
            "source": SOURCE,
            "timestamp": _iso(self.clock()),
            "eventType": "autoheal.remediation",
            "namespace": namespace,
            "deployment": name,
            "action": action,
            "reason": reason,
        }
        try:
            self.publish(envelope)
        except Exception as exc:  # pragma: no cover - event sink is best-effort
            log(
                "MEDIUM",
                "event-sink-failed",
                correlationId=correlation_id,
                detail=str(exc),
            )

    # -- single scan --------------------------------------------------------

    def run_once(self) -> int:
        """Run a single evaluation pass over all configured namespaces.

        Returns the number of in-scope unhealthy deployments observed.
        """
        unhealthy_seen = 0
        for namespace in self.config.namespaces:
            for deployment in self._list_deployments(namespace):
                meta = getattr(deployment, "metadata", None)
                name = getattr(meta, "name", None) if meta is not None else None
                ns = getattr(meta, "namespace", None) if meta is not None else namespace
                if (
                    name
                    and is_in_scope(name, ns, self.config)
                    and is_unhealthy(deployment)
                ):
                    unhealthy_seen += 1
                self.process_deployment(deployment)
        self.metrics.unhealthy_deployments.set(unhealthy_seen)
        return unhealthy_seen

    # -- main loop ----------------------------------------------------------

    def run_forever(self, stop_after: Optional[int] = None) -> None:
        iterations = 0
        while True:
            try:
                self.run_once()
            except Exception as exc:  # fail-closed -- loop must never die
                log("HIGH", "run-once-failed", detail=str(exc))
            iterations += 1
            if stop_after is not None and iterations >= stop_after:
                return
            time.sleep(self.config.interval_seconds)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------


def _build_apps_api() -> Any:
    from kubernetes import client
    from kubernetes import config as k8s_config

    k8s_config.load_incluster_config()
    return client.AppsV1Api()


def main() -> int:
    config = Config.from_env()
    log(
        "LOW",
        "starting",
        dry_run=config.dry_run,
        namespaces=config.namespaces,
        interval_seconds=config.interval_seconds,
        allow_prefixes=config.allow_prefixes,
        deny_substrings=config.deny_substrings,
        cooldown_seconds=config.cooldown_seconds,
        max_restarts_per_day=config.max_restarts_per_day,
    )

    health = HealthState()
    start_health_server(config.health_port, health)
    start_metrics_server(config.metrics_port)
    metrics = Metrics.create()

    try:
        apps_api = _build_apps_api()
    except Exception as exc:  # fatal: without a client we cannot function
        log("CRITICAL", "incluster-config-failed", detail=str(exc))
        return 1

    health.ready = True
    log("LOW", "ready")

    controller = RemediationController(
        apps_api=apps_api,
        config=config,
        clock=_utc_now,
        alert=lambda text, cid: send_teams_alert(config.teams_webhook_url, text, cid),
        publish=lambda env: publish_event(config.service_bus_fqdn, env),
        metrics=metrics,
    )
    controller.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
