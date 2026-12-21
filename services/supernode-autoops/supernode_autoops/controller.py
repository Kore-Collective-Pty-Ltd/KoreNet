"""One reconciliation cycle of the SuperNode Autonomous Operations Controller.

desired state  = config/supernodes/supernode-registry.v1.yaml (+ Part XXI matrix)
observed state = read-only probes of approved health interfaces
output         = findings, idempotent work-order proposals, tracked external
                 dependencies, improvement recommendations and a cycle report

The controller holds no authority. It executes no repair, writes nothing to
the cluster or the registry, and never touches money, settlement, ledgers,
vaults, bank instructions or arming. Restart-class repairs stay with
koreops-autorem's armed grant; everything else is a proposal that needs a
human approval in OmegaPrime.
"""

from __future__ import annotations

import hashlib
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

import yaml

from . import __version__
from .events import TOPIC_ALERTS, TOPIC_AUDIT, TOPIC_ERRORS, PublishError, build_event
from .gates import ARMED, CLEAR, GateState
from .omegaprime import CREATED, SinkError
from .probes import OK, ProbeResult, ProbeTarget, approved_targets

REGISTRY_SCHEMA = "korenet.supernode-registry/v1"
MATRIX_SCHEMA = "korenet.supernode-certification-matrix/v1"
REPORT_SCHEMA = "korenet.supernode-autoops.cycle/v1"

LIVE_STATUSES = {"LIVE_HTTP"}
NOT_LIVE_STATUSES = {
    "REPO_ONLY",
    "NOT_FOUND",
    "UNCLAIMED",
    "DEGRADED",
    "NOT_VERIFIED",
}
FINANCIAL_CATEGORIES = {"INSTITUTIONAL", "SETTLEMENT", "TREASURY"}
# Missing evidence that KoreNet engineering can investigate and collect.
# This is *not* an assertion that engineering can grant bank permissions,
# attest external identity, certify itself, or authorize production changes.
INTERNAL_EVIDENCE_DIMENSIONS = {
    "Discovery",
    "Enrollment",
    "Security",
    "Networking",
    "Trust",
    "Services",
    "Data",
    "Events",
    "AI",
    "Memory",
    "Audit",
    "Observability",
    "Resilience",
    "Governance",
    "Production",
    "Omega",
}
MQSGA_GATES = (
    "BUILD",
    "UNIT",
    "INTEGRATION",
    "SECURITY",
    "CRYPTO",
    "POLICY",
    "AUTHORIZATION",
    "RECONCILIATION",
    "FAILURE",
    "CHAOS",
    "RECOVERY",
    "SBOM",
    "CONTAINER_SCAN",
    "DEPLOYMENT",
    "POST_DEPLOYMENT",
    "AUDIT",
)
SEVERITY_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}

FULL, OBSERVE_ONLY, HALTED = "FULL", "OBSERVE_ONLY", "HALTED"


class RegistryInvalid(ValueError):
    """The desired-state registry is missing or malformed (fail closed)."""


@dataclass
class Settings:
    registry_path: Path
    matrix_path: Optional[Path] = None
    probe_suffixes: Sequence[str] = ("korenet.cloud",)
    probe_enabled: bool = True
    cert_warn_days: int = 21
    cert_critical_days: int = 7
    max_work_orders: int = 25
    work_orders_enabled: bool = True


@dataclass
class Finding:
    code: str
    nodeId: str
    severity: str
    summary: str
    workOrder: bool = False
    data: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "nodeId": self.nodeId,
            "severity": self.severity,
            "summary": self.summary,
            "workOrder": self.workOrder,
            "data": self.data,
        }


# ------------------------------------------------------------------ desired state
def load_registry(path: Path) -> dict:
    try:
        registry = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RegistryInvalid(f"cannot read registry {path}: {exc}") from exc
    if not isinstance(registry, dict) or registry.get("schema") != REGISTRY_SCHEMA:
        raise RegistryInvalid(f"registry schema must be {REGISTRY_SCHEMA}")
    if registry.get("mode") != "FAIL_CLOSED":
        raise RegistryInvalid("registry mode must be FAIL_CLOSED")
    nodes = registry.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise RegistryInvalid("registry has no nodes")
    ids = [n.get("id") for n in nodes if isinstance(n, dict)]
    if len(ids) != len(nodes) or not all(ids):
        raise RegistryInvalid("every registry node needs an id")
    dupes = sorted(i for i, c in Counter(ids).items() if c > 1)
    if dupes:
        raise RegistryInvalid(f"duplicate node ids: {dupes}")
    return registry


def load_matrix(path: Optional[Path]) -> Optional[dict]:
    if path is None or not Path(path).is_file():
        return None
    import json

    try:
        matrix = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RegistryInvalid(
            f"cannot parse certification matrix {path}: {type(exc).__name__}"
        ) from exc
    if not isinstance(matrix, dict):
        raise RegistryInvalid("certification matrix must be an object")
    return matrix


# ------------------------------------------------------------------ assessment
def reconcile_matrix(registry: dict, matrix: Optional[dict]) -> List[Finding]:
    if matrix is None:
        return [
            Finding(
                "CERTIFICATION_MATRIX_MISSING",
                "*",
                "MEDIUM",
                "Part XXI certification matrix not available to the controller",
                workOrder=True,
            )
        ]
    if matrix.get("schema") != MATRIX_SCHEMA:
        return [
            Finding(
                "CERTIFICATION_MATRIX_SCHEMA", "*", "MEDIUM", "matrix schema mismatch"
            )
        ]
    rows = matrix.get("nodes")
    if not isinstance(rows, list) or any(
        not isinstance(r, dict) or not r.get("id") for r in rows
    ):
        return [
            Finding(
                "CERTIFICATION_MATRIX_STALE",
                "*",
                "HIGH",
                "certification matrix contains missing or malformed node entries",
                workOrder=True,
            )
        ]
    reg_nodes = {n["id"]: n for n in registry["nodes"]}
    mat_nodes = {n["id"]: n for n in rows}
    reg_ids, mat_ids = set(reg_nodes), set(mat_nodes)
    # A same-size matrix can still be stale: changed hosting, status or class
    # must never silently inherit a previous node's certification.
    drift = []
    for node_id in sorted(reg_ids & mat_ids):
        desired, reported = reg_nodes[node_id], mat_nodes[node_id]
        for key in ("displayName", "category", "hosting", "status", "federationGroup"):
            if (desired.get(key) or None) != (reported.get(key) or None):
                drift.append({"nodeId": node_id, "field": key})
        if (desired.get("institution") or {}).get("bic") != reported.get("bic"):
            drift.append({"nodeId": node_id, "field": "bic"})
        if not isinstance(reported.get("outstandingDimensions"), list):
            drift.append({"nodeId": node_id, "field": "outstandingDimensions"})
    counts = Counter(r.get("certification") for r in rows)
    summary = matrix.get("summary") or {}
    if (
        len(rows) != len(mat_nodes)
        or summary.get("nodes") != len(rows)
        or (summary.get("byCertification") != dict(counts))
    ):
        drift.append({"nodeId": "*", "field": "matrixSummaryOrDuplicates"})
    mqsga = matrix.get("mqsga") or {}
    audit_summary = mqsga.get("summary") or {}
    if (
        mqsga.get("gates") != list(MQSGA_GATES)
        or audit_summary.get("required") != len(rows)
        or audit_summary.get("notEvidenced") != len(rows)
        or audit_summary.get("independentlyVerified") != 0
        or mqsga.get("offlineVerification")
        != "NOT_POSSIBLE: requires authenticated durable audit store"
    ):
        drift.append({"nodeId": "*", "field": "mqsgaPolicyOrSummary"})
    for row in rows:
        audit = row.get("mqsga") or {}
        if (
            row.get("certification") != "NOT_CERTIFIED"
            or audit.get("subjectId") != row.get("id")
            or audit.get("status") != "NOT_EVIDENCED"
            or audit.get("auditId") is not None
            or audit.get("outcome") is not None
            or audit.get("auditComplete") is not False
            or audit.get("sealVerified") is not False
            or audit.get("independentAuditorVerified") is not False
            or audit.get("deployedDigestVerified") is not False
            or audit.get("persistenceVerified") is not False
            or audit.get("gateVerdicts") != {g: "NOT_RUN" for g in MQSGA_GATES}
        ):
            drift.append({"nodeId": row.get("id"), "field": "mqsgaUntrustedAssertion"})
    if reg_ids != mat_ids or drift:
        return [
            Finding(
                "CERTIFICATION_MATRIX_STALE",
                "*",
                "HIGH",
                "certification matrix identity, node metadata or summary is out of sync; "
                "rerun Scripts/build_supernode_certification_matrix.py",
                workOrder=True,
                data={
                    "missingFromMatrix": sorted(reg_ids - mat_ids),
                    "unknownInMatrix": sorted(mat_ids - reg_ids),
                    "drift": drift,
                },
            )
        ]
    return []


def certification_gap_findings(registry: dict, matrix: Optional[dict]) -> List[Finding]:
    """Queue one scoped evidence-remediation proposal per *internal* uncertified node.

    Never infer evidence from HTTP reachability. Bank-issued authorization,
    settlement finality and external Kore.ai credentials remain external work.
    Proposed work orders cannot issue approval or perform a state change.
    """
    if not matrix:
        return []
    policy = registry.get("remediationPolicy") or {}
    # Consume the registry's evidence lanes but *never* expand the controller's
    # hard safety boundary if a corrupted policy lists bank/settlement rights.
    engineering_dimensions = INTERNAL_EVIDENCE_DIMENSIONS.intersection(
        policy.get("engineeringEvidenceDimensions", INTERNAL_EVIDENCE_DIMENSIONS)
    )
    reg_nodes = {n["id"]: n for n in registry["nodes"]}
    findings = []
    for row in matrix.get("nodes") or []:
        node = reg_nodes.get(row["id"])
        if node is None or node.get("hosting") == "EXTERNAL_OPERATOR":
            continue
        if row.get("certification") == "CERTIFIED":
            continue
        missing = row.get("outstandingDimensions") or []
        internal = sorted(d for d in missing if d in engineering_dimensions)
        external = sorted(d for d in missing if d not in INTERNAL_EVIDENCE_DIMENSIONS)
        audit_pending = (row.get("mqsga") or {}).get("status") != "CONTROLS_VERIFIED"
        # A node with all engineering dimensions resolved still needs its
        # independently sealed MQSGA audit before production certification.
        if not internal and not audit_pending:
            continue
        findings.append(
            Finding(
                "SUPERNODE_EVIDENCE_BACKLOG",
                row["id"],
                "MEDIUM",
                f"{len(internal)} engineering-observable certification gaps "
                f"and MQSGA independent audit require source receipts "
                f"(not self-certification)",
                workOrder=True,
                data={
                    "engineeringDimensions": internal,
                    "externallyControlledDimensions": external,
                    "certification": row.get("certification", "UNKNOWN"),
                    "hosting": node.get("hosting"),
                    "category": node.get("category"),
                    "requiredMethod": "Observe -> verify provenance -> attach receipts -> "
                    "review certification; preserve bank/external approval boundaries",
                    "mqsga": row.get("mqsga") or {},
                },
            )
        )
    return findings


def assess_probes(
    registry: dict, results: Sequence[ProbeResult], settings: Settings
) -> List[Finding]:
    nodes = {n["id"]: n for n in registry["nodes"]}
    findings: List[Finding] = []
    for r in results:
        node = nodes.get(r.nodeId, {})
        status = node.get("status")
        if status in LIVE_STATUSES and r.outcome != OK:
            findings.append(
                Finding(
                    "LIVE_NODE_PROBE_FAILED",
                    r.nodeId,
                    "HIGH",
                    f"registry records {status} but GET https://{r.host}{r.path} "
                    f"returned {r.outcome} ({r.detail})",
                    workOrder=True,
                    data={"probe": r.as_dict(), "registryStatus": status},
                )
            )
        elif status in NOT_LIVE_STATUSES and r.outcome == OK:
            findings.append(
                Finding(
                    "PROBE_OK_REGISTRY_NOT_LIVE",
                    r.nodeId,
                    "MEDIUM",
                    f"registry records {status} but the health interface answered "
                    f"{r.httpStatus}; record the PUBLIC_PROBE evidence by PR "
                    "(diagnostic only, not certification)",
                    workOrder=True,
                    data={"probe": r.as_dict(), "registryStatus": status},
                )
            )
        if (
            r.certDaysRemaining is not None
            and r.certDaysRemaining < settings.cert_warn_days
        ):
            sev = (
                "CRITICAL"
                if r.certDaysRemaining < settings.cert_critical_days
                else "HIGH"
            )
            findings.append(
                Finding(
                    "TLS_CERT_EXPIRING",
                    r.nodeId,
                    sev,
                    f"{r.host} certificate expires {r.certNotAfter} "
                    f"({r.certDaysRemaining} days)",
                    workOrder=True,
                    data={"host": r.host, "certNotAfter": r.certNotAfter},
                )
            )
    return findings


def external_dependencies(registry: dict) -> List[Dict[str, Any]]:
    deps = []
    for node in registry["nodes"]:
        for b in node.get("blockers") or []:
            owner = str(b.get("owner", "UNKNOWN"))
            deps.append(
                {
                    "nodeId": node["id"],
                    "owner": owner,
                    "requirement": b.get("requirement", ""),
                    "registryStatus": node.get("status"),
                    "internallyActionable": owner.lower().startswith("engineering"),
                    "state": "OPEN",
                }
            )
    return deps


def blocker_findings(deps: Sequence[Dict[str, Any]]) -> List[Finding]:
    return [
        Finding(
            "ENGINEERING_BLOCKER_OPEN",
            d["nodeId"],
            "LOW",
            f"engineering-owned blocker: {d['requirement']}",
            workOrder=True,
            data={"requirement": d["requirement"]},
        )
        for d in deps
        if d["internallyActionable"]
    ]


def recommendations(
    registry: dict, matrix: Optional[dict], results: Sequence[ProbeResult]
) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []
    if matrix:
        gaps = Counter(
            dim
            for n in matrix.get("nodes") or []
            for dim in n.get("outstandingDimensions") or []
        )
        for dim, count in gaps.most_common(5):
            recs.append(
                {
                    "area": "certification",
                    "recommendation": f"Collect {dim} evidence: outstanding on {count} nodes",
                    "basis": "certification-matrix.v1.json outstandingDimensions",
                }
            )
        live_no_obs = sorted(
            n["id"]
            for n in matrix.get("nodes") or []
            if n.get("status") in LIVE_STATUSES
            and (n.get("dimensions") or {}).get("Observability") != "PASS"
        )
        if live_no_obs:
            recs.append(
                {
                    "area": "telemetry",
                    "recommendation": "Record metrics/alert evidence for live nodes "
                    "without Observability evidence",
                    "nodes": live_no_obs,
                    "basis": "matrix Observability dimension",
                }
            )
    slow = sorted(
        (r.nodeId for r in results if r.outcome == OK and (r.latencyMs or 0) > 2000)
    )
    if slow:
        recs.append(
            {
                "area": "latency",
                "recommendation": "Investigate health interfaces slower than 2s",
                "nodes": slow,
                "basis": "probe latencyMs this cycle",
            }
        )
    unprobed = sorted(
        n["id"]
        for n in registry["nodes"]
        if n.get("status") in LIVE_STATUSES and not n.get("host")
    )
    if unprobed:
        recs.append(
            {
                "area": "observability",
                "recommendation": "Declare an approved health host for live nodes "
                "the controller cannot probe",
                "nodes": unprobed,
                "basis": "registry host field",
            }
        )
    return recs


def work_order_id(node_id: str, code: str, discriminator: str = "") -> str:
    digest = hashlib.sha256(
        (f"{node_id}|{code}" + (f"|{discriminator}" if discriminator else "")).encode(
            "utf-8"
        )
    ).hexdigest()
    return f"AUTOOPS-{digest[:16].upper()}"


def to_work_order(f: Finding, registry: dict) -> Dict[str, Any]:
    node = next((n for n in registry["nodes"] if n["id"] == f.nodeId), {})
    financial = node.get("category") in FINANCIAL_CATEGORIES
    risk = (
        "HIGH"
        if financial or f.severity in ("HIGH", "CRITICAL")
        else ("MEDIUM" if f.severity == "MEDIUM" else "LOW")
    )
    acceptance = {
        "LIVE_NODE_PROBE_FAILED": "Approved health interface returns 2xx, or registry "
        "status corrected by PR with evidence",
        "PROBE_OK_REGISTRY_NOT_LIVE": "Registry PR records the PUBLIC_PROBE evidence "
        "and matrix regenerated",
        "TLS_CERT_EXPIRING": "Certificate renewed through the certificate control "
        "plane; probe shows >= warn threshold",
        "CERTIFICATION_MATRIX_STALE": "build_supernode_certification_matrix.py --check passes",
        "ENGINEERING_BLOCKER_OPEN": "Blocker removed from the registry with evidence",
        "SUPERNODE_EVIDENCE_BACKLOG": (
            "Attach operator/source-authenticated receipts for the listed engineering "
            "dimensions, run the certification generator, and obtain independent "
            "review. Do not certify bank-side, settlement, or external claims."
        ),
        "CERTIFICATION_MATRIX_MISSING": "Generate and review Part XXI matrix; CI --check passes",
    }.get(f.code, "Finding no longer reported by the controller")
    return {
        "workOrderId": work_order_id(
            f.nodeId,
            f.code,
            (
                str(f.data.get("requirement", ""))
                if f.code == "ENGINEERING_BLOCKER_OPEN"
                else ""
            ),
        ),
        "nodeId": f.nodeId,
        "code": f.code,
        "severity": f.severity,
        "risk": risk,
        "missionType": (
            "infrastructure" if f.code == "TLS_CERT_EXPIRING" else "operational"
        ),
        "priority": 100 + 100 * SEVERITY_RANK.get(f.severity, 0),
        "title": f"[SuperNode AutoOps] {f.code} {f.nodeId}",
        "description": f.summary
        + ". Proposal only: requires human approval in OmegaPrime. "
        "Restart-class repairs remain with koreops-autorem.",
        "observed": f.summary[:400],
        "desired": acceptance,
        "acceptance": acceptance,
        "state": "PENDING",
        "evidenceRequirements": (
            f.data if f.code == "SUPERNODE_EVIDENCE_BACKLOG" else {}
        ),
        "mqsga": {
            "required": bool((registry.get("remediationPolicy") or {}).get("mqsga")),
            "state": "NOT_EVIDENCED",
            "auditKind": "PreDeployment",
            "postDeploymentAuditKind": "PostDeployment",
            "requiredGates": list(MQSGA_GATES),
            "auditId": None,
            "sealVerified": False,
            "auditorIndependentVerified": False,
            "deployedDigestVerified": False,
            "releaseCondition": "ControlsVerified from independently verified, durable and "
            "seal-valid MQSGA audit; producer cannot self-certify",
        },
    }


# ------------------------------------------------------------------ cycle
@dataclass
class CycleResult:
    report: Dict[str, Any]
    exit_code: int


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_cycle(
    settings: Settings,
    *,
    gate: Callable[[], GateState],
    probe_fn: Callable[[ProbeTarget], ProbeResult],
    sink: Any,
    publisher: Any,
    correlation_id: Optional[str] = None,
) -> CycleResult:
    cid = correlation_id or str(uuid.uuid4())
    report: Dict[str, Any] = {
        "schema": REPORT_SCHEMA,
        "controllerVersion": __version__,
        "cycleId": cid,
        "correlationId": cid,
        "startedAt": _now(),
        "authority": "NONE: read-only observation; proposals need human approval",
        "sinks": {
            "omegaprime": (
                "CONFIGURED"
                if sink is not None and sink.configured()
                else "NOT_CONFIGURED"
            ),
            "eventBus": publisher.posture(),
        },
        "errors": [],
    }

    def emit(
        topic: str, event_type: str, payload: dict, severity: str = "INFO"
    ) -> None:
        publisher.publish(
            topic,
            build_event(
                event_type, correlation_id=cid, payload=payload, severity=severity
            ),
        )

    def fail(stage: str, exc: Exception, code: int) -> CycleResult:
        report["errors"].append(
            {"stage": stage, "error": f"{type(exc).__name__}: {exc}"}
        )
        report["completedAt"] = _now()
        try:
            emit(
                TOPIC_ERRORS,
                "korenet.supernode.autoops.cycle.failed.v1",
                {"stage": stage, "error": report["errors"][-1]["error"]},
                "HIGH",
            )
        except PublishError as pub_exc:
            report["errors"].append({"stage": "error-publish", "error": str(pub_exc)})
        return CycleResult(report, code)

    gate_state = gate()
    report["gate"] = gate_state.as_dict()
    if gate_state.state == ARMED:
        report["mode"] = HALTED
        report["completedAt"] = _now()
        try:
            emit(
                TOPIC_AUDIT,
                "korenet.supernode.autoops.cycle.halted.v1",
                {"gate": gate_state.as_dict()},
            )
        except PublishError as exc:
            return fail("publish", exc, 1)
        return CycleResult(report, 0)
    mode = (
        FULL
        if gate_state.state == CLEAR and settings.work_orders_enabled
        else OBSERVE_ONLY
    )
    report["mode"] = mode

    try:
        registry = load_registry(settings.registry_path)
    except RegistryInvalid as exc:
        return fail("registry", exc, 2)
    try:
        matrix = load_matrix(settings.matrix_path)
    except RegistryInvalid as exc:
        return fail("certification-matrix", exc, 2)
    report["registry"] = {
        "path": str(settings.registry_path),
        "version": registry.get("version"),
        "nodes": len(registry["nodes"]),
        "byStatus": dict(
            sorted(Counter(n.get("status") for n in registry["nodes"]).items())
        ),
    }
    if matrix:
        report["certification"] = matrix.get("summary")
        report["mqsga"] = {
            "summary": (matrix.get("mqsga") or {}).get("summary"),
            "source": "canonical offline MQSGA requirements; not an audit verdict",
        }

    targets = (
        approved_targets(registry, settings.probe_suffixes)
        if settings.probe_enabled
        else []
    )
    results = [probe_fn(t) for t in targets]
    report["probes"] = [r.as_dict() for r in results]

    deps = external_dependencies(registry)
    matrix_findings = reconcile_matrix(registry, matrix)
    # Never create gap-remediation work orders based on stale or malformed
    # evidence. Only the safe matrix-rebuild proposal is emitted in that case.
    gap_findings = (
        certification_gap_findings(registry, matrix) if not matrix_findings else []
    )
    findings = (
        matrix_findings
        + assess_probes(registry, results, settings)
        + blocker_findings(deps)
        + gap_findings
    )
    findings.sort(key=lambda f: (-SEVERITY_RANK.get(f.severity, 0), f.nodeId, f.code))
    report["findings"] = [f.as_dict() for f in findings]
    report["externalDependencies"] = deps
    report["recommendations"] = recommendations(
        registry, matrix if not matrix_findings else None, results
    )

    work_orders = [to_work_order(f, registry) for f in findings if f.workOrder]
    sink_ready = sink is not None and sink.configured()
    report["workOrders"] = work_orders

    # The cap bounds new proposals per cycle; already-open missions do not
    # consume it, so lower-ranked findings are reached on later cycles.
    created = 0
    try:
        for wo in work_orders:
            if mode != FULL:
                wo["state"] = "HELD_OBSERVE_ONLY"
                continue
            if not sink_ready:
                wo["state"] = "HELD_NO_SINK"
                continue
            if created >= settings.max_work_orders:
                wo["state"] = "DEFERRED_CAP"
                continue
            wo["state"], wo["workOrderId"] = sink.register(wo, cid)
            if wo["state"] != CREATED:
                continue
            created += 1
            emit(
                TOPIC_AUDIT,
                "korenet.supernode.autoops.workorder.proposed.v1",
                wo,
            )
            if SEVERITY_RANK.get(wo["severity"], 0) >= SEVERITY_RANK["HIGH"]:
                emit(
                    TOPIC_ALERTS,
                    "korenet.supernode.autoops.alert.v1",
                    {
                        k: wo[k]
                        for k in (
                            "workOrderId",
                            "nodeId",
                            "code",
                            "severity",
                            "title",
                        )
                    },
                    wo["severity"],
                )
    except SinkError as exc:
        return fail("omegaprime", exc, 1)
    except PublishError as exc:
        return fail("publish", exc, 1)

    report["summary"] = {
        "probed": len(results),
        "probeOk": sum(1 for r in results if r.outcome == OK),
        "findings": dict(sorted(Counter(f.code for f in findings).items())),
        "workOrders": dict(
            sorted(Counter(w["state"] for w in report["workOrders"]).items())
        ),
        "openExternalDependencies": sum(
            1 for d in deps if not d["internallyActionable"]
        ),
    }
    report["completedAt"] = _now()
    try:
        emit(
            TOPIC_AUDIT,
            "korenet.supernode.autoops.cycle.completed.v1",
            {"mode": mode, "gate": gate_state.as_dict(), "summary": report["summary"]},
        )
    except PublishError as exc:
        return fail("publish", exc, 1)
    return CycleResult(report, 0)
