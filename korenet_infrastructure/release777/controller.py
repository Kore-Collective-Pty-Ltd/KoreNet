"""Evidence controller: the manifest's DISCOVER .. RECOMPUTE_GO_LIVE flow.

Gates are derived from evidence on every run, so satisfied gates clear
automatically, partial evidence clears only the gates it satisfies, and a gate
that was satisfied but no longer is (drift, revocation, staleness) is reported
as REOPENED and routed to the mapped error topic. SAFE_APPLY records evidence
only; deployments, traffic and publication remain gated runbook proposals.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from korenet_infrastructure.release777.approvals import ApprovalPolicy, load_policy
from korenet_infrastructure.release777.findings import Finding
from korenet_infrastructure.release777.gonogo import (
    DEFAULT_MAX_EVIDENCE_AGE,
    evaluate_go_no_go,
)
from korenet_infrastructure.release777.manifest import validate_manifest
from korenet_infrastructure.release777.plan import COMPLETE, evaluate_plan
from korenet_infrastructure.release777.receipts import (
    Receipt,
    ReceiptError,
    ReceiptStore,
    is_replay,
    validate_receipt,
)

logger = logging.getLogger("KoreNet.Release777.EvidenceController")

SOURCE = "release777-evidence-controller"
AUDIT_TOPIC = "control-plane-events"
INFRA_TOPIC = "korenet-infrastructure-errors"
_UNIT_TOPICS = {
    "unit:TREASURY": "korenet-settlement-errors",
    "unit:PAYROLL": "korenet-payment-errors",
}

Publisher = Callable[[str, Dict[str, Any]], bool]


class ControllerError(RuntimeError):
    """The controller refused to proceed (fail-closed)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def build_report(
    manifest: Mapping[str, Any],
    receipts: Sequence[Receipt],
    findings: Sequence[Finding],
    *,
    correlation_id: str,
    now: datetime,
    max_evidence_age: timedelta = DEFAULT_MAX_EVIDENCE_AGE,
    approval_policy: Optional[ApprovalPolicy] = None,
) -> Dict[str, Any]:
    go_no_go = evaluate_go_no_go(
        manifest, receipts, findings, now=now, max_evidence_age=max_evidence_age
    )
    plan = evaluate_plan(
        manifest,
        receipts,
        findings,
        correlation_id=correlation_id,
        go_no_go=go_no_go,
        approval_policy=approval_policy,
    )
    return {
        "correlationId": correlation_id,
        "manifestDigest": manifest.get("manifestDigest"),
        "findings": [f.to_dict() for f in findings],
        "goNoGo": go_no_go,
        "plan": plan,
    }


def gate_snapshot(report: Mapping[str, Any]) -> Dict[str, bool]:
    gates: Dict[str, bool] = {}
    gng = report["goNoGo"]
    for site, data in gng["sites"].items():
        for name, criterion in data["criteria"].items():
            gates[f"site:{site}:{name}"] = criterion["state"] == "PASS"
    for unit, data in gng["units"].items():
        gates[f"unit:{unit}"] = data["state"] == "PASS"
    for item, data in gng["externalEvidence"].items():
        gates[f"evidence:{item}"] = data["state"] == "PASS"
    for stage in report["plan"]["stages"]:
        gates[f"stage:{stage['stage']}"] = stage["status"] == COMPLETE
    return gates


class EvidenceController:
    def __init__(
        self,
        manifest: Mapping[str, Any],
        store: ReceiptStore,
        *,
        findings: Optional[Sequence[Finding]] = None,
        base_dir: Optional[str] = None,
        publisher: Optional[Publisher] = None,
        clock: Callable[[], datetime] = _now,
        max_evidence_age: timedelta = DEFAULT_MAX_EVIDENCE_AGE,
        approval_policy: Optional[ApprovalPolicy] = None,
    ) -> None:
        self.manifest = manifest
        self.store = store
        self.findings = (
            list(findings)
            if findings is not None
            else validate_manifest(manifest, base_dir)
        )
        self._publisher = publisher
        self._clock = clock
        self._max_age = max_evidence_age
        # Loaded once so a missing or malformed policy fails at construction.
        self._policy = approval_policy or load_policy()
        self._state_path = store.root / "gate-state.json"
        self._deliveries: List[Dict[str, Any]] = []
        self._bind_store_to_manifest()

    def _bind_store_to_manifest(self) -> None:
        """A store holds evidence for exactly one sealed manifest.

        A resealed manifest (e.g. a changed host) must start a new store, so
        evidence gathered for the old targets can never verify the new ones.
        """
        binding = self.store.root / "manifest-binding.json"
        digest = self.manifest.get("manifestDigest")
        publication = self.manifest["package"]["publicationId"]
        if binding.exists():
            try:
                bound = json.loads(binding.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ControllerError(f"store binding unreadable: {exc}") from exc
            if bound.get("manifestDigest") != digest:
                raise ControllerError(
                    f"store {self.store.root} is bound to manifest "
                    f"{bound.get('manifestDigest')}, not {digest}; use a new store"
                )
            return
        tmp = binding.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(
                {"manifestDigest": digest, "publicationId": publication}, indent=2
            ),
            encoding="utf-8",
        )
        os.replace(tmp, binding)

    # ------------------------------------------------------------------ events
    def _emit(
        self,
        topic: str,
        event_type: str,
        correlation_id: str,
        severity: str,
        data: Mapping[str, Any],
    ) -> None:
        event = {
            "eventId": str(uuid.uuid4()),
            "eventType": event_type,
            "correlationId": correlation_id,
            "severity": severity,
            "source": SOURCE,
            "topic": topic,
            "timestamp": self._clock().isoformat(),
            "publicationId": self.manifest["package"]["publicationId"],
            "data": dict(data),
        }
        log = logger.warning if severity in ("HIGH", "CRITICAL") else logger.info
        log(json.dumps(event, default=str))
        delivered = False
        mode = "LOG_ONLY"
        if self._publisher is not None:
            mode = "PUBLISHER"
            try:
                delivered = bool(self._publisher(topic, event))
            except (
                Exception
            ) as exc:  # noqa: BLE001 - delivery failure is recorded, never swallowed
                logger.error(
                    json.dumps(
                        {
                            "eventType": "release777.delivery.failed",
                            "topic": topic,
                            "error": str(exc),
                        }
                    )
                )
        if self._publisher is not None and not delivered:
            logger.error(
                json.dumps(
                    {
                        "eventType": "release777.delivery.failed",
                        "topic": topic,
                        "event": event_type,
                    }
                )
            )
        self._deliveries.append(
            {
                "topic": topic,
                "eventType": event_type,
                "delivered": delivered,
                "mode": mode,
            }
        )

    def _fail(
        self, correlation_id: str, code: str, message: str, trace: List[Dict[str, Any]]
    ) -> ControllerError:
        trace.append(
            {"step": "ABORT", "status": "FAILED", "code": code, "detail": message}
        )
        self._emit(
            INFRA_TOPIC,
            "release777.controller.error",
            correlation_id,
            "HIGH",
            {
                "error": {"code": code, "message": message, "category": "infra"},
                "trace": trace,
            },
        )
        return ControllerError(f"{code}: {message}")

    # ------------------------------------------------------------------ state
    def _load_gates(self) -> Dict[str, bool]:
        if not self._state_path.exists():
            return {}
        try:
            data = json.loads(self._state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ReceiptError(f"gate state unreadable: {exc}") from exc
        return {str(k): bool(v) for k, v in data.get("gates", {}).items()}

    def _save_gates(self, gates: Mapping[str, bool], correlation_id: str) -> None:
        payload = {
            "publicationId": self.manifest["package"]["publicationId"],
            "correlationId": correlation_id,
            "updatedAtUtc": self._clock().isoformat(),
            "gates": dict(sorted(gates.items())),
        }
        tmp = self._state_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp, self._state_path)

    def report(self, correlation_id: str) -> Dict[str, Any]:
        return build_report(
            self.manifest,
            self.store.all(),
            self.findings,
            correlation_id=correlation_id,
            now=self._clock(),
            max_evidence_age=self._max_age,
            approval_policy=self._policy,
        )

    # ------------------------------------------------------------------ flow
    def handle(
        self, trigger: str, *, correlation_id: str, receipt: Optional[Receipt] = None
    ) -> Dict[str, Any]:
        self._deliveries = []
        trace: List[Dict[str, Any]] = []

        def step(name: str, status: str = "OK", **detail: Any) -> None:
            trace.append({"step": name, "status": status, **detail})

        try:
            uuid.UUID(correlation_id)
        except ValueError as exc:
            raise ControllerError("correlationId must be a UUID") from exc
        if trigger not in self.manifest["evidenceController"]["triggers"]:
            raise self._fail(
                correlation_id,
                "UNKNOWN_TRIGGER",
                f"{trigger!r} is not a manifest trigger",
                trace,
            )

        try:
            existing = self.store.all()
            heads = ReceiptStore.heads(existing)
            previous_gates = self._load_gates()
        except ReceiptError as exc:
            raise self._fail(
                correlation_id, "STORE_INTEGRITY", str(exc), trace
            ) from exc
        step("DISCOVER", receipts=len(existing), chains=len(heads), trigger=trigger)

        step("RETRIEVE", receiptId=receipt.receiptId if receipt else None)
        if receipt is not None:
            errors = validate_receipt(receipt, self.manifest)
            if errors:
                raise self._fail(
                    correlation_id, "RECEIPT_INVALID", "; ".join(errors), trace
                )
        step("NORMALIZE", evidenceSha256=receipt.evidenceSha256 if receipt else None)

        # A replay of an already-recorded request (same idempotency key and
        # meaning, but a new issue time / predecessor) resolves to the stored
        # receipt - the same rule ReceiptStore.add applies.
        duplicate = False
        if receipt is not None:
            prior = next(
                (r for r in existing if r.idempotencyKey == receipt.idempotencyKey),
                None,
            )
            if prior is not None:
                if not is_replay(prior, receipt):
                    raise self._fail(
                        correlation_id,
                        "RECEIPT_CONFLICT",
                        f"idempotencyKey {receipt.idempotencyKey!r} already recorded "
                        f"as {prior.receiptId} with different content",
                        trace,
                    )
                receipt, duplicate = prior, True
        if receipt is not None and not duplicate:
            head = heads.get(receipt.chain_key)
            expected = head.receiptId if head else None
            if receipt.predecessorReceiptId != expected:
                raise self._fail(
                    correlation_id,
                    "RECEIPT_LINEAGE",
                    f"predecessor must be {expected!r}, got {receipt.predecessorReceiptId!r}",
                    trace,
                )
        step(
            "CORRELATE",
            chain=list(receipt.chain_key) if receipt else None,
            duplicate=duplicate,
        )

        before = build_report(
            self.manifest,
            existing,
            self.findings,
            correlation_id=correlation_id,
            now=self._clock(),
            max_evidence_age=self._max_age,
            approval_policy=self._policy,
        )
        step(
            "IDENTIFY_GAPS",
            pendingLiveEvidence=len(before["goNoGo"]["pendingLiveEvidence"]),
            nextStage=before["plan"]["nextStage"],
        )

        candidate = existing + (
            [receipt] if receipt is not None and not duplicate else []
        )
        try:
            shadow = build_report(
                self.manifest,
                candidate,
                self.findings,
                correlation_id=correlation_id,
                now=self._clock(),
                max_evidence_age=self._max_age,
                approval_policy=self._policy,
            )
        except ReceiptError as exc:
            raise self._fail(
                correlation_id, "SHADOW_VALIDATION", str(exc), trace
            ) from exc
        step("SHADOW_VALIDATE", bundleDecision=shadow["goNoGo"]["bundleDecision"])

        created = False
        if receipt is not None:
            try:
                receipt, created = self.store.add(receipt)
            except ReceiptError as exc:
                raise self._fail(correlation_id, "SAFE_APPLY", str(exc), trace) from exc
        step(
            "SAFE_APPLY_IF_AUTHORIZED",
            applied="evidence-receipt" if created else "none",
            gatedActions="proposed-only",
        )

        try:
            authoritative = self.store.all()
        except ReceiptError as exc:
            raise self._fail(
                correlation_id, "READBACK_INTEGRITY", str(exc), trace
            ) from exc
        if receipt is not None and not any(
            r.receiptId == receipt.receiptId
            and r.evidenceSha256 == receipt.evidenceSha256
            for r in authoritative
        ):
            raise self._fail(
                correlation_id,
                "READBACK_MISSING",
                f"{receipt.receiptId} not read back",
                trace,
            )
        step("AUTHORITATIVE_READBACK", receipts=len(authoritative))

        report = build_report(
            self.manifest,
            authoritative,
            self.findings,
            correlation_id=correlation_id,
            now=self._clock(),
            max_evidence_age=self._max_age,
            approval_policy=self._policy,
        )
        shadow_view = {s: d["decision"] for s, d in shadow["goNoGo"]["sites"].items()}
        live_view = {s: d["decision"] for s, d in report["goNoGo"]["sites"].items()}
        if shadow_view != live_view:
            raise self._fail(
                correlation_id,
                "RETEST_DIVERGED",
                f"shadow {shadow_view} != readback {live_view}",
                trace,
            )
        step("RETEST", decisions=live_view)

        if receipt is not None:
            self._emit(
                AUDIT_TOPIC,
                "release777.evidence.recorded",
                correlation_id,
                "LOW",
                {
                    "receiptId": receipt.receiptId,
                    "kind": receipt.kind,
                    "scope": receipt.scope,
                    "stage": receipt.stage,
                    "status": receipt.status,
                    "created": created,
                },
            )
        step("PUBLISH_EVIDENCE", events=len(self._deliveries))

        gates = gate_snapshot(report)
        cleared = sorted(
            g for g, ok in gates.items() if ok and not previous_gates.get(g, False)
        )
        reopened = sorted(
            g for g, ok in gates.items() if not ok and previous_gates.get(g, False)
        )
        for gate in reopened:
            topic = _UNIT_TOPICS.get(gate, INFRA_TOPIC)
            self._emit(
                topic,
                "release777.gate.reopened",
                correlation_id,
                "HIGH",
                {"gate": gate, "trigger": trigger},
            )
        if cleared:
            self._emit(
                AUDIT_TOPIC,
                "release777.gates.cleared",
                correlation_id,
                "LOW",
                {"gates": cleared},
            )
        step("CROSS_SYSTEM_SYNC", cleared=len(cleared), reopened=len(reopened))

        self._save_gates(gates, correlation_id)
        gng = report["goNoGo"]
        severity = "HIGH" if gng["bundleDecision"] in ("NO_GO", "ROLLBACK") else "LOW"
        self._emit(
            INFRA_TOPIC if severity == "HIGH" else AUDIT_TOPIC,
            "release777.gonogo.recomputed",
            correlation_id,
            severity,
            {
                "bundleDecision": gng["bundleDecision"],
                "sites": live_view,
                "nextStage": report["plan"]["nextStage"],
                "deploymentExecuted": gng["deploymentExecuted"],
                "productionVerified": gng["productionVerified"],
            },
        )
        step("RECOMPUTE_GO_LIVE", bundleDecision=gng["bundleDecision"])

        return {
            "correlationId": correlation_id,
            "trigger": trigger,
            "receiptId": receipt.receiptId if receipt else None,
            "created": created,
            "trace": trace,
            "gatesCleared": cleared,
            "gatesReopened": reopened,
            "eventDelivery": list(self._deliveries),
            "report": report,
        }
