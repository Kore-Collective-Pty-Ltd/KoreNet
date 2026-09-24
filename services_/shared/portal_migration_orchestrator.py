"""Portal migration orchestration for KoreNet file-backed portal registries."""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

try:
    import urllib.error
    import urllib.request
except ImportError:  # pragma: no cover
    urllib = None  # type: ignore

logger = logging.getLogger("KoreNet.PortalMigrationOrchestrator")

STATE_FILE = "migration_state.json"
DEFAULT_INTERNAL_TOKEN_HEADER = "X-Portal-Migration-Token"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _structured_log(
    event: str,
    *,
    service: str,
    correlation_id: str,
    severity: str = "INFO",
    **fields: Any,
) -> None:
    payload = {
        "timestamp": _utc_now(),
        "event": event,
        "severity": severity,
        "source": service,
        "correlationId": correlation_id,
        **fields,
    }
    line = json.dumps(payload, default=str)
    if severity in ("ERROR", "CRITICAL"):
        logger.error(line)
    elif severity == "WARNING":
        logger.warning(line)
    else:
        logger.info(line)


def statefulset_ordinal(hostname: str | None = None) -> int:
    """Parse StatefulSet pod ordinal from HOSTNAME (e.g. ncd-portal-1 -> 1)."""
    host = (hostname or os.environ.get("HOSTNAME", "") or "").strip()
    m = re.search(r"-(\d+)$", host)
    return int(m.group(1)) if m else 0


def leader_pod_dns(
    service_name: str,
    namespace: str | None = None,
    leader_ordinal: int = 0,
    port: int = 8080,
) -> str:
    ns = namespace or os.environ.get("POD_NAMESPACE", "default")
    return (
        f"http://{service_name}-{leader_ordinal}."
        f"{service_name}-headless.{ns}.svc.cluster.local:{port}"
    )


@dataclass
class MigrationStep:
    step_id: str
    order: int
    description: str
    run: Callable[[], Dict[str, Any]]
    requires_leader: bool = False


@dataclass
class MigrationState:
    schema_version: int = 1
    service: str = ""
    correlation_id: str = ""
    pod_hostname: str = ""
    pod_ordinal: int = 0
    is_leader: bool = True
    applied_steps: List[str] = field(default_factory=list)
    last_run_at: Optional[str] = None
    last_verification: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "service": self.service,
            "correlation_id": self.correlation_id,
            "pod_hostname": self.pod_hostname,
            "pod_ordinal": self.pod_ordinal,
            "is_leader": self.is_leader,
            "applied_steps": list(self.applied_steps),
            "last_run_at": self.last_run_at,
            "last_verification": self.last_verification,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MigrationState:
        return cls(
            schema_version=int(data.get("schema_version", 1)),
            service=str(data.get("service", "")),
            correlation_id=str(data.get("correlation_id", "")),
            pod_hostname=str(data.get("pod_hostname", "")),
            pod_ordinal=int(data.get("pod_ordinal", 0)),
            is_leader=bool(data.get("is_leader", True)),
            applied_steps=list(data.get("applied_steps") or []),
            last_run_at=data.get("last_run_at"),
            last_verification=dict(data.get("last_verification") or {}),
        )


class PortalMigrationOrchestrator:
    """Ordered idempotent migrations with StatefulSet leader registry sync."""

    def __init__(
        self,
        *,
        service: str,
        data_dir: str,
        steps: List[MigrationStep],
        correlation_id: str | None = None,
        hostname: str | None = None,
        leader_ordinal: int | None = None,
        headless_service: str | None = None,
        namespace: str | None = None,
        http_port: int = 8080,
        registry_filename: str | None = None,
        backup_min_instruments: int = 0,
        internal_token: str | None = None,
    ) -> None:
        self.service = service
        self.data_dir = data_dir
        self.steps = sorted(steps, key=lambda s: s.order)
        self.correlation_id = (
            correlation_id
            or os.environ.get("CORRELATION_ID")
            or f"MIG-{service.upper()}-"
            f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        )
        self.hostname = hostname or os.environ.get("HOSTNAME", "local")
        self.pod_ordinal = statefulset_ordinal(self.hostname)
        self.leader_ordinal = (
            leader_ordinal
            if leader_ordinal is not None
            else int(os.environ.get("MIGRATION_LEADER_ORDINAL", "0"))
        )
        self.is_leader = self.pod_ordinal == self.leader_ordinal
        self.headless_service = headless_service or os.environ.get(
            "MIGRATION_HEADLESS_SERVICE", ""
        )
        self.namespace = namespace or os.environ.get("POD_NAMESPACE", "default")
        self.http_port = http_port
        self.registry_path = (
            os.path.join(data_dir, registry_filename)
            if registry_filename
            else None
        )
        self.backup_min_instruments = backup_min_instruments
        self.internal_token = internal_token or os.environ.get(
            "PORTAL_MIGRATION_INTERNAL_TOKEN", ""
        )
        self.state_path = os.path.join(data_dir, STATE_FILE)
        os.makedirs(data_dir, exist_ok=True)

    def _load_state(self) -> MigrationState:
        if not os.path.isfile(self.state_path):
            return MigrationState(
                service=self.service,
                correlation_id=self.correlation_id,
                pod_hostname=self.hostname,
                pod_ordinal=self.pod_ordinal,
                is_leader=self.is_leader,
            )
        try:
            with open(self.state_path, "r", encoding="utf-8") as fh:
                return MigrationState.from_dict(json.load(fh))
        except Exception as exc:
            _structured_log(
                "migration_state_load_failed",
                service=self.service,
                correlation_id=self.correlation_id,
                severity="WARNING",
                error=str(exc),
            )
            return MigrationState(
                service=self.service,
                correlation_id=self.correlation_id,
                pod_hostname=self.hostname,
                pod_ordinal=self.pod_ordinal,
                is_leader=self.is_leader,
            )

    def _save_state(self, state: MigrationState) -> None:
        state.last_run_at = _utc_now()
        state.pod_hostname = self.hostname
        state.pod_ordinal = self.pod_ordinal
        state.is_leader = self.is_leader
        state.correlation_id = self.correlation_id
        with open(self.state_path, "w", encoding="utf-8") as fh:
            json.dump(state.to_dict(), fh, indent=2)

    def registry_instrument_count(self) -> int:
        if not self.registry_path or not os.path.isfile(self.registry_path):
            return 0
        try:
            with open(self.registry_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return len(data) if isinstance(data, list) else 0
        except Exception:
            return 0

    def fetch_leader_registry_snapshot(self) -> Optional[List[dict]]:
        if not self.headless_service or urllib is None:
            return None
        base = leader_pod_dns(
            self.headless_service,
            self.namespace,
            self.leader_ordinal,
            self.http_port,
        )
        url = f"{base}/api/internal/migration/registry-snapshot"
        req = urllib.request.Request(url, method="GET")
        if self.internal_token:
            req.add_header(DEFAULT_INTERNAL_TOKEN_HEADER, self.internal_token)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            instruments = body.get("instruments")
            if isinstance(instruments, list):
                return instruments
        except Exception as exc:
            _structured_log(
                "leader_registry_fetch_failed",
                service=self.service,
                correlation_id=self.correlation_id,
                severity="WARNING",
                leader_url=url,
                error=str(exc),
            )
        return None

    def apply_leader_snapshot(self, instruments: List[dict]) -> Dict[str, Any]:
        if not self.registry_path:
            return {"ok": False, "reason": "no_registry_path"}
        local_count = self.registry_instrument_count()
        leader_count = len(instruments)
        if local_count >= leader_count:
            return {
                "ok": True,
                "action": "skipped",
                "local_count": local_count,
                "leader_count": leader_count,
            }
        tmp = self.registry_path + ".leader-sync.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(instruments, fh, indent=2, default=str)
        os.replace(tmp, self.registry_path)
        return {
            "ok": True,
            "action": "synced",
            "local_count_before": local_count,
            "leader_count": leader_count,
        }

    def verify_post_migration(self) -> Dict[str, Any]:
        count = self.registry_instrument_count()
        warnings: List[str] = []
        # Hard fail only when registry is empty but a non-zero minimum was configured.
        ok = count > 0 or self.backup_min_instruments <= 0
        if count == 0 and self.backup_min_instruments > 0:
            warnings.append("registry empty but backup source expects instruments")
        elif (
            self.backup_min_instruments > 0
            and count < self.backup_min_instruments
        ):
            warnings.append(
                f"instrument_count {count} below catalog reference "
                f"{self.backup_min_instruments} (non-blocking)"
            )
        return {
            "ok": ok,
            "instrument_count": count,
            "backup_minimum": self.backup_min_instruments,
            "is_leader": self.is_leader,
            "pod_ordinal": self.pod_ordinal,
            "warnings": warnings,
        }

    def run_startup(self) -> Dict[str, Any]:
        state = self._load_state()
        report: Dict[str, Any] = {
            "service": self.service,
            "correlationId": self.correlation_id,
            "hostname": self.hostname,
            "pod_ordinal": self.pod_ordinal,
            "is_leader": self.is_leader,
            "steps": [],
            "verification": {},
            "ok": True,
        }

        _structured_log(
            "portal_migration_startup_begin",
            service=self.service,
            correlation_id=self.correlation_id,
            pod_ordinal=self.pod_ordinal,
            is_leader=self.is_leader,
        )

        for step in self.steps:
            if step.requires_leader and not self.is_leader:
                report["steps"].append(
                    {
                        "step_id": step.step_id,
                        "status": "skipped",
                        "reason": "follower_pod",
                    }
                )
                continue
            force_rerun = step.step_id in (
                "sync_registry_from_leader",
                "seed_registry_from_isin_backup",
            ) and (
                self.registry_instrument_count() == 0
                or (
                    step.step_id == "sync_registry_from_leader" and not self.is_leader
                )
            )
            if step.step_id in state.applied_steps and not force_rerun:
                report["steps"].append(
                    {"step_id": step.step_id, "status": "already_applied"}
                )
                continue
            try:
                evidence = step.run() or {}
                state.applied_steps.append(step.step_id)
                report["steps"].append(
                    {
                        "step_id": step.step_id,
                        "status": "applied",
                        "evidence": evidence,
                    }
                )
                _structured_log(
                    "portal_migration_step_applied",
                    service=self.service,
                    correlation_id=self.correlation_id,
                    step_id=step.step_id,
                    evidence=evidence,
                )
            except Exception as exc:
                report["ok"] = False
                report["steps"].append(
                    {
                        "step_id": step.step_id,
                        "status": "failed",
                        "error": str(exc),
                    }
                )
                _structured_log(
                    "portal_migration_step_failed",
                    service=self.service,
                    correlation_id=self.correlation_id,
                    severity="ERROR",
                    step_id=step.step_id,
                    error=str(exc),
                )
                break

        verification = self.verify_post_migration()
        state.last_verification = verification
        report["verification"] = verification
        if not verification.get("ok", True):
            report["ok"] = False

        self._save_state(state)
        report["applied_steps"] = list(state.applied_steps)

        _structured_log(
            "portal_migration_startup_complete",
            service=self.service,
            correlation_id=self.correlation_id,
            ok=report["ok"],
            instrument_count=verification.get("instrument_count", 0),
            applied_steps=state.applied_steps,
        )
        return report

    def write_evidence(self, report: Dict[str, Any], evidence_dir: str) -> str:
        os.makedirs(evidence_dir, exist_ok=True)
        fname = f"portal-migration-{self.service}-{self.correlation_id}.json"
        path = os.path.join(evidence_dir, fname)
        payload = {**report, "timestamp": _utc_now()}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, default=str)
        return path


def new_correlation_id(prefix: str = "MIG") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16].upper()}"
