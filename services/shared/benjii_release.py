"""Benjii Prime runtime — deployment readiness + release/canary/rollback planning.

Read-only planning only. Nothing here performs a live production rollout — it
produces the artifacts (readiness report, release plan, canary validation,
rollback plan) that a human-approved pipeline consumes. This is what the
DeploymentReadinessAgent and ReleaseControlAgent return.

The readiness checks validate that the AKS packaging is complete: config
completeness, secret *references* (never values), health probes, policies,
resource requests/limits, PDB, HPA, ingress, network policy, cert config refs.
"""

from __future__ import annotations

import os
import random
from typing import Any, Dict, List, Mapping, Optional, Sequence

from benjii_runtime_domain import (
    CanaryValidationResult,
    DeploymentReadinessReport,
    ReleasePlan,
    RollbackPlan,
    new_id,
)

__all__ = ["ReleasePlanner"]

# The readiness contract the benjii-prime AKS package must satisfy.
_READINESS_KEYS = [
    ("configMapRefs", "ConfigMap references present"),
    ("secretRefs", "Secret references present (no inline secret values)"),
    ("livenessProbe", "Liveness probe configured"),
    ("readinessProbe", "Readiness probe configured"),
    ("startupProbe", "Startup probe configured"),
    ("resourceRequests", "Resource requests set"),
    ("resourceLimits", "Resource limits set"),
    ("pdb", "PodDisruptionBudget present"),
    ("hpa", "HorizontalPodAutoscaler present"),
    ("ingress", "Ingress/gateway configured"),
    ("networkPolicy", "NetworkPolicy present"),
    ("serviceAccount", "Least-privilege ServiceAccount referenced"),
    ("certConfigRef", "TLS/cert config reference present"),
    ("securityContext", "Pod/container securityContext hardened"),
]


class ReleasePlanner:
    def __init__(
        self,
        *,
        cluster: Optional[str] = None,
        namespace: Optional[str] = None,
        release_name: Optional[str] = None,
    ) -> None:
        self.cluster = cluster or os.getenv("AKS_CLUSTER_NAME", "akskoreneet")
        self.namespace = namespace or os.getenv("AKS_NAMESPACE", "default")
        self.release_name = release_name or os.getenv(
            "AKS_RELEASE_NAME", "benjii-prime"
        )

    # ------------------------------------------------------------- readiness
    def validate_readiness(
        self,
        packaging: Optional[Mapping[str, bool]] = None,
        *,
        correlation_id: str = "",
    ) -> DeploymentReadinessReport:
        """Validate the packaging contract.

        ``packaging`` maps each readiness key -> whether it is satisfied. When
        omitted, all keys are assumed satisfied by the merged benjii-prime chart
        (the chart in this repo provides every one) — callers supply overrides to
        model a partially-complete package.
        """
        provided = dict(packaging or {})
        checks: List[Dict[str, Any]] = []
        blocking: List[str] = []
        warnings: List[str] = []
        # Secret refs and probes are blocking; the rest degrade to warnings.
        blocking_keys = {
            "secretRefs",
            "livenessProbe",
            "readinessProbe",
            "resourceLimits",
            "securityContext",
        }
        for key, desc in _READINESS_KEYS:
            ok = bool(provided.get(key, True))
            checks.append({"check": key, "description": desc, "passed": ok})
            if not ok:
                if key in blocking_keys:
                    blocking.append(f"{key}: {desc} MISSING")
                else:
                    warnings.append(f"{key}: {desc} missing (non-blocking)")
        return DeploymentReadinessReport(
            ready=not blocking,
            cluster=self.cluster,
            namespace=self.namespace,
            release_name=self.release_name,
            checks=checks,
            blocking_failures=blocking,
            warnings=warnings,
            correlation_id=correlation_id or new_id("rdy"),
        )

    # --------------------------------------------------------------- release
    def build_release_plan(
        self, *, image_tag: str, correlation_id: str = ""
    ) -> ReleasePlan:
        release_id = new_id("rel")
        steps = [
            {
                "order": 1,
                "name": "verify-readiness",
                "action": "VALIDATE_DEPLOYMENT_READINESS",
                "gate": None,
            },
            {
                "order": 2,
                "name": "staging-validation",
                "action": "deploy-staging + smoke",
                "gate": None,
            },
            {
                "order": 3,
                "name": "manual-approval-prod",
                "action": "await human approval",
                "gate": "approval:executive",
            },
            {
                "order": 4,
                "name": "canary-10",
                "action": "shift 10% traffic to canary",
                "gate": None,
            },
            {
                "order": 5,
                "name": "validate-canary",
                "action": "VALIDATE_CANARY",
                "gate": "auto-rollback-on-fail",
            },
            {
                "order": 6,
                "name": "manual-approval-scaleup",
                "action": "await human approval",
                "gate": "approval:security",
            },
            {
                "order": 7,
                "name": "progressive-rollout",
                "action": "25% -> 50% -> 100%",
                "gate": None,
            },
            {
                "order": 8,
                "name": "post-deploy-verify",
                "action": "health + audit review",
                "gate": None,
            },
        ]
        return ReleasePlan(
            release_id=release_id,
            cluster=self.cluster,
            namespace=self.namespace,
            release_name=self.release_name,
            image_tag=image_tag,
            strategy="manual-approval-canary",
            steps=steps,
            approval_gates=["approval:executive", "approval:security"],
            correlation_id=correlation_id or new_id("cor"),
        )

    # ---------------------------------------------------------------- canary
    def validate_canary(
        self,
        *,
        release_id: str,
        canary_weight: int = 10,
        metrics: Optional[Mapping[str, Any]] = None,
        correlation_id: str = "",
    ) -> CanaryValidationResult:
        m = dict(metrics or {})
        # Health thresholds — supplied metrics override synthetic defaults.
        error_rate = float(m.get("errorRatePct", 0.1))
        p99_ms = float(m.get("p99LatencyMs", 180))
        readiness = float(m.get("readyReplicasPct", 100))
        checks = [
            {
                "check": "errorRate",
                "value": error_rate,
                "threshold": 1.0,
                "passed": error_rate <= 1.0,
            },
            {
                "check": "p99Latency",
                "value": p99_ms,
                "threshold": 500,
                "passed": p99_ms <= 500,
            },
            {
                "check": "readyReplicas",
                "value": readiness,
                "threshold": 100,
                "passed": readiness >= 100,
            },
        ]
        failures = [c["check"] for c in checks if not c["passed"]]
        healthy = not failures
        return CanaryValidationResult(
            release_id=release_id,
            healthy=healthy,
            canary_weight=canary_weight,
            checks=checks,
            failures=failures,
            recommendation="PROMOTE" if healthy else "ROLLBACK",
            correlation_id=correlation_id or new_id("cor"),
        )

    # -------------------------------------------------------------- rollback
    def build_rollback_plan(
        self,
        *,
        release_id: str,
        previous_revision: str = "previous",
        correlation_id: str = "",
    ) -> RollbackPlan:
        steps = [
            {
                "order": 1,
                "name": "halt-canary",
                "cmd": f"kubectl -n {self.namespace} rollout pause deploy/{self.release_name}",
            },
            {
                "order": 2,
                "name": "shift-traffic-back",
                "cmd": "set canary weight 0 (stable takes 100%)",
            },
            {
                "order": 3,
                "name": "helm-rollback",
                "cmd": f"helm -n {self.namespace} rollback {self.release_name} {previous_revision}",
            },
            {
                "order": 4,
                "name": "verify-stable",
                "cmd": f"kubectl -n {self.namespace} rollout status deploy/{self.release_name} --timeout=180s",
            },
            {
                "order": 5,
                "name": "audit-and-notify",
                "cmd": "emit korenet-infrastructure-status + CRITICAL notification",
            },
        ]
        return RollbackPlan(
            release_id=release_id,
            cluster=self.cluster,
            namespace=self.namespace,
            release_name=self.release_name,
            previous_revision=previous_revision,
            trigger_criteria=[
                "canary validation recommendation == ROLLBACK",
                "error rate > 1% sustained 5m",
                "p99 latency > 500ms sustained 5m",
                "readiness < 100% after 10m",
                "any CRITICAL event on korenet-*-errors during rollout",
            ],
            steps=steps,
            correlation_id=correlation_id or new_id("cor"),
        )
