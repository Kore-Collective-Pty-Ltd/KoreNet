"""KoreNet autonomous self-healing operations controller.

Continuously watches pods in its target namespace, classifies their health,
and (when self-healing is enabled) performs a `kubectl rollout restart`
equivalent on the owning Deployment of any pod stuck in a genuinely failed
state (CrashLoopBackOff, ImagePull failures, config errors, etc.).

Design notes
------------
* Pure decision logic (``evaluate_pod`` / ``HealDecisionEngine``) is decoupled
  from the Kubernetes client so it is fully unit-testable without a cluster.
* Heavy/optional imports (kubernetes, azure-servicebus) are guarded so the
  module imports cleanly in a test/dev environment that lacks them.
* Structured JSON logs always carry ``correlationId``, ``severity``,
  ``timestamp`` and ``source`` (KoreNet doctrine). Errors are never silenced;
  when an Azure Service Bus connection is configured they are also published to
  the mapped error topic.
* Strong guardrails prevent restart storms: per-deployment cooldown, a maximum
  number of heals inside a rolling window, an exclude list, a minimum restart
  threshold before CrashLoopBackOff is treated as actionable, and the
  controller never restarts its own Deployment.
"""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Iterable, Optional

SOURCE = "korenet-ops-controller"

# --- Failure reasons we treat as actionable (container waiting/terminated) ---
FATAL_WAITING_REASONS = {
    "CrashLoopBackOff",
    "ImagePullBackOff",
    "ErrImagePull",
    "CreateContainerConfigError",
    "CreateContainerError",
    "RunContainerError",
    "InvalidImageName",
}


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_set(name: str) -> set[str]:
    raw = os.environ.get(name, "")
    return {item.strip() for item in raw.split(",") if item.strip()}


@dataclass(frozen=True)
class Config:
    namespace: str
    pod_label_selector: str
    self_heal_enabled: bool
    dry_run: bool
    poll_interval_s: int
    cooldown_s: int
    max_heals_per_window: int
    heal_window_s: int
    min_crashloop_restarts: int
    exclude_deployments: frozenset[str]
    own_deployment: str
    health_port: int
    servicebus_connection: Optional[str]
    servicebus_topic: str

    @staticmethod
    def from_env() -> "Config":
        ns = (
            os.environ.get("TARGET_NAMESPACE")
            or _read_in_cluster_namespace()
            or "default"
        )
        return Config(
            namespace=ns,
            pod_label_selector=os.environ.get("POD_LABEL_SELECTOR", ""),
            self_heal_enabled=_env_bool("SELF_HEAL_ENABLED", True),
            dry_run=_env_bool("DRY_RUN", False),
            poll_interval_s=_env_int("POLL_INTERVAL_S", 30),
            cooldown_s=_env_int("HEAL_COOLDOWN_S", 300),
            max_heals_per_window=_env_int("MAX_HEALS_PER_WINDOW", 3),
            heal_window_s=_env_int("HEAL_WINDOW_S", 3600),
            min_crashloop_restarts=_env_int("MIN_CRASHLOOP_RESTARTS", 3),
            exclude_deployments=frozenset(_env_set("EXCLUDE_DEPLOYMENTS")),
            own_deployment=os.environ.get("OWN_DEPLOYMENT", "korenet-ops"),
            health_port=_env_int("HEALTH_PORT", 8080),
            servicebus_connection=os.environ.get("KORENET_SERVICE_BUS_CONNECTION")
            or None,
            servicebus_topic=os.environ.get(
                "KORENET_ERROR_TOPIC", "korenet-infrastructure-errors"
            ),
        )


def _read_in_cluster_namespace() -> Optional[str]:
    path = "/var/run/secrets/kubernetes.io/serviceaccount/namespace"
    try:
        with open(path, "r", encoding="utf-8") as handle:
            value = handle.read().strip()
            return value or None
    except OSError:
        return None


# --------------------------------------------------------------------------- #
# Structured logging
# --------------------------------------------------------------------------- #
def log(severity: str, message: str, correlation_id: str, **context: Any) -> None:
    """Emit a single structured JSON log line to stdout."""
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity.upper(),
        "source": SOURCE,
        "correlationId": correlation_id,
        "message": message,
    }
    if context:
        record["context"] = context
    sys.stdout.write(json.dumps(record, default=str) + "\n")
    sys.stdout.flush()


# --------------------------------------------------------------------------- #
# Pure health evaluation (unit-testable, no kube client required)
# --------------------------------------------------------------------------- #
@dataclass
class PodHealth:
    name: str
    healthy: bool
    reason: str
    restart_count: int
    actionable: bool


def evaluate_pod(pod: dict[str, Any], min_crashloop_restarts: int) -> PodHealth:
    """Classify a pod from a plain dict snapshot.

    ``pod`` shape::

        {
          "name": str,
          "phase": str,                # Pending/Running/Succeeded/Failed
          "deletion_timestamp": str|None,
          "container_statuses": [
            {
              "name": str,
              "ready": bool,
              "restart_count": int,
              "waiting_reason": str|None,
              "terminated_exit_code": int|None,
            }, ...
          ],
        }
    """
    name = pod.get("name", "<unknown>")
    phase = pod.get("phase", "Unknown")

    # Pods that are terminating or completed are never "unhealthy".
    if pod.get("deletion_timestamp"):
        return PodHealth(name, True, "Terminating", 0, False)
    if phase == "Succeeded":
        return PodHealth(name, True, "Succeeded", 0, False)

    statuses = pod.get("container_statuses") or []
    max_restarts = max((cs.get("restart_count", 0) for cs in statuses), default=0)

    for cs in statuses:
        reason = cs.get("waiting_reason")
        if reason in FATAL_WAITING_REASONS:
            restarts = cs.get("restart_count", 0)
            # CrashLoopBackOff is only actionable once it has restarted enough
            # times to be confident it is a persistent fault, not a slow start.
            actionable = True
            if reason == "CrashLoopBackOff":
                actionable = restarts >= min_crashloop_restarts
            return PodHealth(name, False, reason, restarts, actionable)

    if phase == "Failed":
        return PodHealth(name, False, "Failed", max_restarts, True)

    not_ready = [cs for cs in statuses if not cs.get("ready", False)]
    if statuses and not_ready and phase == "Running":
        # Running but never became ready and is flapping.
        if max_restarts >= min_crashloop_restarts:
            return PodHealth(name, False, "NotReady", max_restarts, True)
        return PodHealth(name, False, "NotReady", max_restarts, False)

    return PodHealth(name, True, phase, max_restarts, False)


# --------------------------------------------------------------------------- #
# Heal decision engine with cooldown / rate limiting
# --------------------------------------------------------------------------- #
@dataclass
class _HealState:
    history: list[float] = field(default_factory=list)


class HealDecisionEngine:
    """Decides whether a Deployment may be healed right now."""

    def __init__(self, config: Config, clock: Callable[[], float] = time.monotonic):
        self._config = config
        self._clock = clock
        self._state: dict[str, _HealState] = {}

    def _prune(self, state: _HealState, now: float) -> None:
        window = self._config.heal_window_s
        state.history = [t for t in state.history if now - t <= window]

    def should_heal(self, deployment: str) -> tuple[bool, str]:
        cfg = self._config
        if deployment in cfg.exclude_deployments:
            return False, "excluded"
        if deployment == cfg.own_deployment:
            return False, "self"

        now = self._clock()
        state = self._state.setdefault(deployment, _HealState())
        self._prune(state, now)

        if state.history:
            since_last = now - state.history[-1]
            if since_last < cfg.cooldown_s:
                return False, f"cooldown({int(cfg.cooldown_s - since_last)}s)"
        if len(state.history) >= cfg.max_heals_per_window:
            return False, "rate-limited"
        return True, "ok"

    def record_heal(self, deployment: str) -> None:
        now = self._clock()
        state = self._state.setdefault(deployment, _HealState())
        state.history.append(now)
        self._prune(state, now)


# --------------------------------------------------------------------------- #
# Health / readiness HTTP server
# --------------------------------------------------------------------------- #
class _HealthState:
    def __init__(self) -> None:
        self.ready = False
        self.last_loop_ts = 0.0
        self.loops = 0
        self.heals = 0
        self.lock = threading.Lock()

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {
                "ready": self.ready,
                "lastLoopEpoch": self.last_loop_ts,
                "loops": self.loops,
                "heals": self.heals,
            }


def _make_health_handler(state: _HealthState) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _write(self, code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 (http.server API)
            snap = state.snapshot()
            if self.path == "/readyz":
                self._write(200 if snap["ready"] else 503, snap)
            elif self.path in ("/healthz", "/livez", "/metrics", "/"):
                self._write(200, snap)
            else:
                self._write(404, {"error": "not found"})

        def log_message(self, *_args: Any) -> None:  # silence default logging
            return

    return Handler


def start_health_server(state: _HealthState, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("0.0.0.0", port), _make_health_handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


# --------------------------------------------------------------------------- #
# Optional Azure Service Bus error publishing
# --------------------------------------------------------------------------- #
def publish_error_event(
    config: Config, correlation_id: str, severity: str, payload: dict[str, Any]
) -> None:
    """Publish an error event to the mapped Service Bus topic if configured.

    Always best-effort: failure to publish is itself logged but never raised,
    so the control loop keeps running.
    """
    if not config.servicebus_connection:
        return
    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage  # type: ignore

        event = {
            "correlationId": correlation_id,
            "severity": severity.upper(),
            "topic": config.servicebus_topic,
            "source": SOURCE,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": payload,
        }
        with ServiceBusClient.from_connection_string(
            config.servicebus_connection
        ) as client:
            sender = client.get_topic_sender(topic_name=config.servicebus_topic)
            with sender:
                sender.send_messages(ServiceBusMessage(json.dumps(event)))
    except Exception as exc:  # noqa: BLE001 - never break the loop on telemetry
        log(
            "WARN",
            "failed to publish error event to Service Bus",
            correlation_id,
            error=str(exc),
            topic=config.servicebus_topic,
        )


# --------------------------------------------------------------------------- #
# Kubernetes adapter
# --------------------------------------------------------------------------- #
class KubernetesAdapter:
    """Thin wrapper around the Kubernetes client used by the control loop."""

    def __init__(self) -> None:
        from kubernetes import client, config as kube_config  # type: ignore

        try:
            kube_config.load_incluster_config()
        except Exception:  # noqa: BLE001 - fall back to local kubeconfig
            kube_config.load_kube_config()
        self._core = client.CoreV1Api()
        self._apps = client.AppsV1Api()

    def list_pods(self, namespace: str, label_selector: str) -> list[dict[str, Any]]:
        kwargs: dict[str, Any] = {}
        if label_selector:
            kwargs["label_selector"] = label_selector
        pods = self._core.list_namespaced_pod(namespace, **kwargs).items
        return [self._pod_to_dict(pod) for pod in pods]

    @staticmethod
    def _pod_to_dict(pod: Any) -> dict[str, Any]:
        container_statuses = []
        for cs in pod.status.container_statuses or []:
            waiting_reason = None
            terminated_exit = None
            if cs.state and cs.state.waiting:
                waiting_reason = cs.state.waiting.reason
            if cs.state and cs.state.terminated:
                terminated_exit = cs.state.terminated.exit_code
            container_statuses.append(
                {
                    "name": cs.name,
                    "ready": bool(cs.ready),
                    "restart_count": int(cs.restart_count or 0),
                    "waiting_reason": waiting_reason,
                    "terminated_exit_code": terminated_exit,
                }
            )
        return {
            "name": pod.metadata.name,
            "phase": pod.status.phase,
            "deletion_timestamp": pod.metadata.deletion_timestamp,
            "owner_references": [
                {"kind": ref.kind, "name": ref.name}
                for ref in (pod.metadata.owner_references or [])
            ],
            "container_statuses": container_statuses,
        }

    def resolve_deployment(
        self, namespace: str, pod: dict[str, Any]
    ) -> Optional[str]:
        for ref in pod.get("owner_references", []):
            if ref["kind"] == "ReplicaSet":
                try:
                    rs = self._apps.read_namespaced_replica_set(ref["name"], namespace)
                except Exception:  # noqa: BLE001
                    return None
                for owner in rs.metadata.owner_references or []:
                    if owner.kind == "Deployment":
                        return owner.name
            elif ref["kind"] == "Deployment":
                return ref["name"]
        return None

    def rollout_restart(self, namespace: str, deployment: str) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        body = {
            "spec": {
                "template": {
                    "metadata": {
                        "annotations": {
                            "korenet.io/restartedAt": stamp,
                            "kubectl.kubernetes.io/restartedAt": stamp,
                        }
                    }
                }
            }
        }
        self._apps.patch_namespaced_deployment(deployment, namespace, body)


# --------------------------------------------------------------------------- #
# Control loop
# --------------------------------------------------------------------------- #
class Controller:
    def __init__(
        self,
        config: Config,
        adapter: Any,
        engine: HealDecisionEngine,
        health: _HealthState,
    ) -> None:
        self._config = config
        self._adapter = adapter
        self._engine = engine
        self._health = health
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run_once(self, correlation_id: str) -> None:
        cfg = self._config
        pods = self._adapter.list_pods(cfg.namespace, cfg.pod_label_selector)
        unhealthy: dict[str, PodHealth] = {}

        for pod in pods:
            health = evaluate_pod(pod, cfg.min_crashloop_restarts)
            if health.healthy or not health.actionable:
                continue
            deployment = self._adapter.resolve_deployment(cfg.namespace, pod)
            if not deployment:
                log(
                    "WARN",
                    "actionable unhealthy pod has no owning Deployment",
                    correlation_id,
                    pod=health.name,
                    reason=health.reason,
                )
                continue
            # Keep the worst (highest restart) pod per deployment for reporting.
            existing = unhealthy.get(deployment)
            if existing is None or health.restart_count > existing.restart_count:
                unhealthy[deployment] = health

        for deployment, health in unhealthy.items():
            allowed, why = self._engine.should_heal(deployment)
            if not allowed:
                log(
                    "INFO",
                    "heal suppressed",
                    correlation_id,
                    deployment=deployment,
                    reason=health.reason,
                    decision=why,
                )
                continue

            if not cfg.self_heal_enabled or cfg.dry_run:
                log(
                    "WARN",
                    "unhealthy deployment detected (no action: heal disabled or dry-run)",
                    correlation_id,
                    deployment=deployment,
                    podReason=health.reason,
                    restarts=health.restart_count,
                    selfHealEnabled=cfg.self_heal_enabled,
                    dryRun=cfg.dry_run,
                )
                continue

            try:
                self._adapter.rollout_restart(cfg.namespace, deployment)
                self._engine.record_heal(deployment)
                with self._health.lock:
                    self._health.heals += 1
                log(
                    "HIGH",
                    "self-heal: rollout restart issued",
                    correlation_id,
                    deployment=deployment,
                    podReason=health.reason,
                    restarts=health.restart_count,
                )
            except Exception as exc:  # noqa: BLE001
                log(
                    "HIGH",
                    "self-heal rollout restart FAILED",
                    correlation_id,
                    deployment=deployment,
                    error=str(exc),
                )
                publish_error_event(
                    cfg,
                    correlation_id,
                    "HIGH",
                    {
                        "code": "SELF_HEAL_FAILED",
                        "message": str(exc),
                        "category": "infrastructure",
                        "deployment": deployment,
                    },
                )

        with self._health.lock:
            self._health.loops += 1
            self._health.last_loop_ts = time.time()
            self._health.ready = True

    def run_forever(self) -> None:
        log(
            "INFO",
            "controller starting",
            str(uuid.uuid4()),
            namespace=self._config.namespace,
            selfHealEnabled=self._config.self_heal_enabled,
            dryRun=self._config.dry_run,
            pollIntervalS=self._config.poll_interval_s,
        )
        while not self._stop.is_set():
            correlation_id = str(uuid.uuid4())
            try:
                self.run_once(correlation_id)
            except Exception as exc:  # noqa: BLE001 - loop must survive
                log(
                    "HIGH",
                    "control loop iteration failed",
                    correlation_id,
                    error=str(exc),
                )
                publish_error_event(
                    self._config,
                    correlation_id,
                    "HIGH",
                    {
                        "code": "CONTROL_LOOP_ERROR",
                        "message": str(exc),
                        "category": "infrastructure",
                    },
                )
            self._stop.wait(self._config.poll_interval_s)
        log("INFO", "controller stopped", str(uuid.uuid4()))


def main() -> int:
    config = Config.from_env()
    health = _HealthState()
    start_health_server(health, config.health_port)

    try:
        adapter: Any = KubernetesAdapter()
    except Exception as exc:  # noqa: BLE001
        cid = str(uuid.uuid4())
        log("CRITICAL", "failed to initialise Kubernetes client", cid, error=str(exc))
        publish_error_event(
            config,
            cid,
            "CRITICAL",
            {
                "code": "KUBE_INIT_FAILED",
                "message": str(exc),
                "category": "infrastructure",
            },
        )
        return 1

    engine = HealDecisionEngine(config)
    controller = Controller(config, adapter, engine, health)

    def _handle_signal(signum: int, _frame: Any) -> None:
        log("INFO", f"received signal {signum}, shutting down", str(uuid.uuid4()))
        controller.stop()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    controller.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())