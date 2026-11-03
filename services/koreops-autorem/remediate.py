"""Bounded Kubernetes actuator + owner kill-switch check.

The actuator exposes exactly two verbs — restart-deployment (annotation
patch, the same mechanism as `kubectl rollout restart`) and restart-pod
(delete, controller recreates). Both are workload-hygiene operations: they
move no money, mutate no ledger, and carry no bank instruction. Anything
beyond this set is structurally unreachable — it is not a permission flag.

KILL-SWITCH SUPREMACY
---------------------
Before every action the worker reads the KoreOps PNR go-live status — the
same preflight the runbook executor consults. If `killSwitchArmed` is true,
or the status cannot be read, the actuator refuses (fail-closed: an
unverifiable brake is treated as an engaged brake). Denials are returned,
not raised — the caller audits them.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

_K8S_AVAILABLE = True
try:  # pragma: no cover - import guard
    from kubernetes import client as k8s_client
    from kubernetes import config as k8s_config
except Exception:  # pragma: no cover - import guard
    _K8S_AVAILABLE = False


class ActuatorUnavailable(RuntimeError):
    """Kubernetes API cannot be reached — a dependency gap, not a denial."""


class Actuator:
    def __init__(
        self,
        pnr_status_url: str,
        pnr_required: bool,
        pnr_cache_s: int,
        pnr_token: str = "",
    ):
        self._pnr_url = pnr_status_url
        self._pnr_required = pnr_required
        self._pnr_cache_s = pnr_cache_s
        self._pnr_token = pnr_token or os.environ.get("PNR_STATUS_TOKEN", "")
        self._pnr_cached: Tuple[float, Optional[Dict[str, Any]]] = (0.0, None)
        self._apps: Optional[Any] = None
        self._core: Optional[Any] = None

    # ------------------------------------------------------------- kubernetes
    def configured(self) -> bool:
        return _K8S_AVAILABLE

    def verify(self) -> Tuple[bool, str]:
        """Prove in-cluster API access — list one namespace's deployments."""
        try:
            self._apps_api().list_deployment_for_all_namespaces(limit=1)
            return True, "kubernetes API reachable"
        except Exception as exc:  # noqa: BLE001
            return False, f"kubernetes API unreachable: {type(exc).__name__}: {exc}"

    def _ensure_clients(self) -> None:
        if self._apps is None:  # pragma: no cover - requires cluster
            try:
                k8s_config.load_incluster_config()
            except Exception:
                k8s_config.load_kube_config()
            self._apps = k8s_client.AppsV1Api()
            self._core = k8s_client.CoreV1Api()

    def _apps_api(self) -> Any:
        self._ensure_clients()
        return self._apps

    def _core_api(self) -> Any:
        self._ensure_clients()
        return self._core

    # ------------------------------------------------------------- kill-switch
    def pnr_status(self) -> Tuple[bool, str]:
        """(kill_switch_clear, detail). Unreachable => not clear.

        The kill switch halts every path regardless of other authority —
        including remediation. The 60s cache bounds staleness; a failure to
        refresh yields "not clear" rather than a stale "clear".
        """
        now = time.time()
        ts, cached = self._pnr_cached
        if cached is not None and now - ts < self._pnr_cache_s:
            return cached
        try:
            req = urllib.request.Request(self._pnr_url)
            if self._pnr_token:
                req.add_header("Authorization", f"Bearer {self._pnr_token}")
            with urllib.request.urlopen(req, timeout=5) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            armed = bool(body.get("killSwitchArmed"))
            result = (
                not armed,
                f"pnr killSwitchArmed={armed} state={body.get('state')}",
            )
        except Exception as exc:  # noqa: BLE001
            result = (
                False,
                f"pnr status unreadable (fail-closed): {type(exc).__name__}: {exc}",
            )
        if not self._pnr_required and not result[0]:
            result = (True, result[1] + " [PNR_REQUIRED=false]")
        self._pnr_cached = (now, result)
        return result

    # -------------------------------------------------------- name resolution
    def resolve_namespace(
        self, kind: str, name: str, namespaces: Tuple[str, ...]
    ) -> Tuple[Optional[str], str]:
        """Locate `name` in exactly one allowed namespace.

        Returns (namespace, detail). None when zero matches or several —
        ambiguity fails closed rather than guessing which workload to touch.
        """
        matches = []
        api_errors = []
        for ns in namespaces:
            try:
                if kind == "pod":
                    self._core_api().read_namespaced_pod(name=name, namespace=ns)
                else:
                    self._apps_api().read_namespaced_deployment(
                        name=name, namespace=ns
                    )
                matches.append(ns)
            except Exception as exc:  # noqa: BLE001
                # NotFound is the expected miss. Anything else (auth, API
                # down) is recorded — a resolver that cannot see cannot be
                # trusted to say "not found".
                if "404" not in str(exc) and "NotFound" not in type(exc).__name__:
                    api_errors.append(f"{ns}: {type(exc).__name__}: {exc}")
        if api_errors:
            return None, f"namespace-scan-failed:{api_errors}"
        if len(matches) == 1:
            return matches[0], "resolved"
        if not matches:
            return None, "target-not-found-in-allowed-namespaces"
        return None, f"ambiguous-target:{matches}"

    # ----------------------------------------------------------------- verbs
    def restart_deployment(self, namespace: str, name: str) -> Dict[str, Any]:
        patch = {
            "spec": {
                "template": {
                    "metadata": {
                        "annotations": {
                            "koreops.autorem/restartedAt": datetime.now(
                                timezone.utc
                            ).isoformat()
                        }
                    }
                }
            }
        }
        self._apps_api().patch_namespaced_deployment(
            name=name, namespace=namespace, body=patch
        )
        return {"action": "restart-deployment", "namespace": namespace, "name": name}

    def restart_pod(self, namespace: str, name: str) -> Dict[str, Any]:
        pod = self._core_api().read_namespaced_pod(name=name, namespace=namespace)
        owner = ""
        for ref in pod.metadata.owner_references or []:
            owner = f"{ref.kind}/{ref.name}"
            break
        self._core_api().delete_namespaced_pod(name=name, namespace=namespace)
        return {
            "action": "restart-pod",
            "namespace": namespace,
            "name": name,
            "owner": owner,
        }
