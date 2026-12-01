"""GO / CONDITIONAL_GO / HOLD / NO_GO / ROLLBACK decisions from receipts.

Decision rules (per site, then bundle):
  * ROLLBACK - the site's deployment/rollout failed, the shared contracts failed
    (whole bundle), or a site already carrying traffic has drifted, lost health
    or no longer runs the built artifact.
  * NO_GO    - any applicable criterion FAILED.
  * GO       - every goWhen criterion PASSED.
  * CONDITIONAL_GO - everything PASSED except trafficReceiptPresent: verified and
    eligible for the gated ENABLE_ONLY_VERIFIED_TRAFFIC stage.
  * HOLD     - evidence is missing or stale.
Deployment GO never implies financial finality; that is evaluated per
transaction by ``domain.evaluate_financial_finality``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence

from korenet_infrastructure.release777.assessment import (
    FAILED,
    MISSING,
    SATISFIED,
    Assessment,
    assess,
)
from korenet_infrastructure.release777.findings import Finding
from korenet_infrastructure.release777.manifest import has_errors
from korenet_infrastructure.release777.receipts import (
    FAIL,
    PASS,
    REVOKED,
    ChainKey,
    Receipt,
    ReceiptStore,
)
from korenet_infrastructure.release777.stages import (
    BUNDLE,
    DEPLOY_STAGE_BY_UNIT,
    DIGEST_STAGE,
    EXTERNAL_EVIDENCE_KIND,
    NON_SITE_UNITS,
    PAYROLL,
    PUBLISH_STAGE,
    READBACK_STAGE,
    SHARED,
    STAGE_SPECS,
    SYNC_STAGE,
    TRAFFIC_STAGE,
    TREASURY,
    expand,
    site_keys,
)

GO = "GO"
CONDITIONAL_GO = "CONDITIONAL_GO"
HOLD = "HOLD"
NO_GO = "NO_GO"
ROLLBACK = "ROLLBACK"
DEFAULT_MAX_EVIDENCE_AGE = timedelta(hours=24)
_CLOCK_SKEW = timedelta(minutes=5)
# pendingLiveEvidence items that are outputs of ENABLE_ONLY_VERIFIED_TRAFFIC and
# PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT respectively.
POST_DECISION_EVIDENCE = frozenset(
    {"traffic-enable receipts", "signed multi-site GO LIVE receipt"}
)


def _combine(*items: Assessment) -> str:
    states = [item.state for item in items]
    if FAILED in states:
        return FAILED
    if all(state == SATISFIED for state in states):
        return SATISFIED
    return MISSING


def _criterion(state: str, reason: str) -> Dict[str, str]:
    return {"state": state, "reason": reason}


class _Context:
    def __init__(
        self,
        manifest: Mapping[str, Any],
        receipts: Sequence[Receipt],
        now: datetime,
        max_age: timedelta,
    ):
        self.manifest = manifest
        self.heads: Dict[ChainKey, Receipt] = ReceiptStore.heads(list(receipts))
        self.now = now
        self.max_age = max_age

    def head(self, kind: str, scope: str, stage: str) -> Optional[Receipt]:
        return self.heads.get((kind, scope, stage, ""))

    def assess(self, kind: str, scope: str, stage: str) -> Assessment:
        return assess(self.head(kind, scope, stage), self.manifest)

    def fresh(self, receipt: Optional[Receipt]) -> Optional[str]:
        if receipt is None or receipt.status == REVOKED:
            return "missing"
        age = self.now - receipt.issued_at
        if age < -_CLOCK_SKEW:
            return f"{receipt.receiptId} is dated in the future"
        if age > self.max_age:
            return f"{receipt.receiptId} is older than {self.max_age}"
        return None


def _unit_status(ctx: _Context, unit: str) -> Dict[str, Any]:
    """All requirements scoped to a non-site unit across the install sequence."""
    details: Dict[str, Any] = {}
    for stage_name in ctx.manifest["installSequence"]:
        for req in expand(STAGE_SPECS[stage_name].requirements, ctx.manifest):
            if req.scope == unit:
                details[f"{stage_name}:{req.kind}"] = ctx.assess(
                    req.kind, unit, stage_name
                ).to_dict()
    states = [d["state"] for d in details.values()]
    deploy_stage = DEPLOY_STAGE_BY_UNIT[unit]
    deploy_failed = any(
        ctx.assess(kind, unit, deploy_stage).state == FAILED
        for kind in ("deployment-receipts", "rollout-receipts")
    )
    state = (
        FAILED
        if FAILED in states
        else SATISFIED if states and all(s == SATISFIED for s in states) else MISSING
    )
    return {"state": state, "deployFailed": deploy_failed, "requirements": details}


def _dependencies(manifest: Mapping[str, Any], site: str) -> List[str]:
    deps = [SHARED]
    if site in manifest["ownership"].get("Payroll", []):
        deps.append(PAYROLL)
    if any(
        "treasury" in str(domain).lower()
        for domain in manifest["targets"][site]["domains"]
    ):
        deps.append(TREASURY)
    return deps


def _external_evidence(ctx: _Context) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for item in ctx.manifest["pendingLiveEvidence"]:
        head = ctx.heads.get((EXTERNAL_EVIDENCE_KIND, BUNDLE, "*", item))
        out[item] = assess(head, ctx.manifest).to_dict()
    return out


def _pre_traffic_requirements(ctx: _Context, site: str) -> Dict[str, str]:
    """State of every site- and bundle-scoped requirement before the traffic stage."""
    states: Dict[str, str] = {}
    for stage_name in ctx.manifest["installSequence"]:
        if stage_name in (TRAFFIC_STAGE, PUBLISH_STAGE):
            continue
        for req in expand(STAGE_SPECS[stage_name].requirements, ctx.manifest):
            if req.scope in (site, BUNDLE):
                key = f"{stage_name}:{req.kind}:{req.scope}"
                states[key] = ctx.assess(req.kind, req.scope, stage_name).state
    return states


def _site_decision(
    ctx: _Context,
    site: str,
    units: Mapping[str, Dict[str, Any]],
    external_state: str,
    schema_ok: bool,
) -> Dict[str, Any]:
    deploy_stage = DEPLOY_STAGE_BY_UNIT[site]
    dep = ctx.assess("deployment-receipts", site, deploy_stage)
    roll = ctx.assess("rollout-receipts", site, deploy_stage)
    health = ctx.assess("runtime-health", site, READBACK_STAGE)
    readback = ctx.assess("production-readback", site, READBACK_STAGE)
    drift = ctx.assess("drift-reports", site, READBACK_STAGE)
    digest = ctx.assess("artifact-digests", site, DIGEST_STAGE)
    sync = ctx.assess("cross-system-sync", BUNDLE, SYNC_STAGE)
    traffic = ctx.assess("traffic-enable-receipts", site, TRAFFIC_STAGE)

    digest_head = ctx.head("artifact-digests", site, DIGEST_STAGE)
    drift_head = ctx.head("drift-reports", site, READBACK_STAGE)
    if (
        digest_head
        and drift_head
        and digest_head.status == PASS
        and drift_head.status == PASS
    ):
        built, running = digest_head.evidence.get(
            "artifactDigest"
        ), drift_head.evidence.get("runtimeDigest")
        digest_state = (
            SATISFIED if built == running and digest.state == SATISFIED else FAILED
        )
        digest_reason = f"artifact {built} vs runtime {running}"
    else:
        digest_state, digest_reason = (
            FAILED if digest.state == FAILED else MISSING
        ), "digest evidence incomplete"

    stale = [
        problem
        for problem in (
            ctx.fresh(ctx.head(kind, site, READBACK_STAGE))
            for kind in ("runtime-health", "production-readback", "drift-reports")
        )
        if problem
    ]

    deps = _dependencies(ctx.manifest, site)
    scoped_failures = [
        receipt.receiptId
        for (kind, scope, stage, _), receipt in ctx.heads.items()
        if scope in (site, BUNDLE) and receipt.status == FAIL
    ]
    # Every requirement for this site and the bundle up to (not including) the
    # traffic stage must be verified - out-of-order or skipped stages never count.
    own = _pre_traffic_requirements(ctx, site)
    own_missing = sorted(name for name, state in own.items() if state == MISSING)
    own_failed = sorted(name for name, state in own.items() if state == FAILED)
    dep_states = {unit: units[unit]["state"] for unit in deps}
    detail = (
        f"failed receipts {scoped_failures}; failed requirements {own_failed}; "
        f"missing requirements {own_missing}; dependencies {dep_states}"
    )
    if scoped_failures or own_failed or FAILED in dep_states.values() or not schema_ok:
        applicable = _criterion(FAILED, detail)
    elif not own_missing and all(state == SATISFIED for state in dep_states.values()):
        applicable = _criterion(SATISFIED, detail)
    else:
        applicable = _criterion(MISSING, detail)

    available = {
        "allApplicableChecksPass": applicable,
        "authoritativeSourcesCurrent": _criterion(
            MISSING if stale else SATISFIED, "; ".join(stale) or "current"
        ),
        "schemaValidationPass": _criterion(
            SATISFIED if schema_ok else FAILED, "manifest validation"
        ),
        "artifactDigestEqualsRuntimeDigest": _criterion(digest_state, digest_reason),
        "sourceRuntimeDriftEquals0": _criterion(drift.state, drift.reason),
        "healthReady": _criterion(health.state, health.reason),
        "productionReadbackPass": _criterion(readback.state, readback.reason),
        "crossSystemSyncPass": _criterion(sync.state, sync.reason),
        "requiredExternalEvidencePresent": _criterion(
            external_state, "pendingLiveEvidence receipts"
        ),
        "deploymentReceiptPresent": _criterion(
            _combine(dep, roll), f"deploy {dep.reason}; rollout {roll.reason}"
        ),
        "trafficReceiptPresent": _criterion(traffic.state, traffic.reason),
    }
    criteria = {name: available[name] for name in ctx.manifest["goNoGo"]["goWhen"]}

    rollback_reasons: List[str] = []
    if FAILED in (dep.state, roll.state):
        rollback_reasons.append("site deployment or rollout failed")
    if units[SHARED]["deployFailed"]:
        rollback_reasons.append("shared contract deployment failed (whole bundle)")
    if traffic.state == SATISFIED and FAILED in (
        drift.state,
        health.state,
        digest_state,
    ):
        rollback_reasons.append(
            "live site drifted, lost health or runs an unverified artifact"
        )

    states = {name: c["state"] for name, c in criteria.items()}
    if rollback_reasons:
        decision = ROLLBACK
    elif FAILED in states.values():
        decision = NO_GO
    elif all(state == SATISFIED for state in states.values()):
        decision = GO
    elif all(
        state == SATISFIED
        for name, state in states.items()
        if name != "trafficReceiptPresent"
    ):
        decision = CONDITIONAL_GO
    else:
        decision = HOLD

    return {
        "site": site,
        "host": ctx.manifest["targets"][site]["host"],
        "decision": decision,
        "dependencies": deps,
        "rollbackReasons": rollback_reasons,
        "criteria": criteria,
    }


def evaluate_go_no_go(
    manifest: Mapping[str, Any],
    receipts: Sequence[Receipt],
    findings: Sequence[Finding],
    *,
    now: Optional[datetime] = None,
    max_evidence_age: timedelta = DEFAULT_MAX_EVIDENCE_AGE,
) -> Dict[str, Any]:
    ctx = _Context(
        manifest, receipts, now or datetime.now(timezone.utc), max_evidence_age
    )
    schema_ok = not has_errors(list(findings))
    units = {unit: _unit_status(ctx, unit) for unit in NON_SITE_UNITS}
    external = _external_evidence(ctx)
    # Items produced by the traffic and publish stages cannot gate the decision
    # that precedes them; they are required only for publication.
    pre_decision = {
        k: v for k, v in external.items() if k not in POST_DECISION_EVIDENCE
    }
    ext_states = [v["state"] for v in pre_decision.values()]
    external_state = (
        FAILED
        if FAILED in ext_states
        else SATISFIED if all(s == SATISFIED for s in ext_states) else MISSING
    )

    sites = {
        site: _site_decision(ctx, site, units, external_state, schema_ok)
        for site in site_keys(manifest)
    }
    decisions = [s["decision"] for s in sites.values()]
    if units[SHARED]["deployFailed"] or ROLLBACK in decisions:
        bundle = ROLLBACK
    elif NO_GO in decisions:
        bundle = NO_GO
    elif all(d == GO for d in decisions):
        bundle = GO
    elif all(d in (GO, CONDITIONAL_GO) for d in decisions):
        bundle = CONDITIONAL_GO
    else:
        bundle = HOLD

    deployment_executed = all(
        ctx.assess(kind, unit, stage).state == SATISFIED
        for unit, stage in DEPLOY_STAGE_BY_UNIT.items()
        if stage in manifest["installSequence"]
        for kind in ("deployment-receipts", "rollout-receipts")
    )
    production_verified = all(
        s["criteria"].get(name, {"state": SATISFIED})["state"] == SATISFIED
        for s in sites.values()
        for name in (
            "healthReady",
            "productionReadbackPass",
            "sourceRuntimeDriftEquals0",
        )
    )
    published = (
        bundle == GO
        and ctx.assess("go-live-receipts", BUNDLE, PUBLISH_STAGE).state == SATISFIED
        and all(
            external[item]["state"] == SATISFIED
            for item in POST_DECISION_EVIDENCE
            if item in external
        )
    )

    return {
        "publicationId": manifest["package"]["publicationId"],
        "evaluatedAtUtc": ctx.now.isoformat(),
        "maxEvidenceAgeSeconds": int(max_evidence_age.total_seconds()),
        "bundleDecision": bundle,
        "currentDecision": "LIVE_GO_LIVE_RECEIPT_PUBLISHED" if published else bundle,
        "deploymentExecuted": deployment_executed,
        "productionVerified": production_verified,
        "goLivePublished": published,
        "schemaValidationPass": schema_ok,
        "financialFinality": {
            "rule": manifest["goNoGo"]["financialFinality"],
            "impliedByDeployment": False,
            "evaluatedPer": "transaction",
        },
        "sites": sites,
        "units": units,
        "externalEvidence": external,
        "pendingLiveEvidence": [
            item for item, a in external.items() if a["state"] != SATISFIED
        ],
    }
