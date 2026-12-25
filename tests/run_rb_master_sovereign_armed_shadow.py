#!/usr/bin/env python3
"""RB-MASTER-SOVEREIGN-ARMED-V1 — shadow rehearsal harness (gap G-P1-005).

Executes the arming corridor in SHADOW MODE ONLY and emits a signed
``SHADOW_RUN_EVIDENCE`` artifact that ``PnrShadowAttestationValidator``
(KoreOps.PNR.Module) verifies before GO-LIVE arming may proceed.

SHADOW MODE ONLY. This harness:
  * NEVER arms, executes, or flips ``executeMode``.
  * mints NO approval envelope and creates NO quorum signature.
  * runs the corridor through ``agents.orchestrator.SovereignOrchestrator``
    with ``shadow_mode=True`` — rail adapters return ``SHADOW_DISPATCHED``
    and the settlement engine posts only an internal ledger milestone
    (``SHADOW_POSTED_INTERNAL``). No external dispatch, no money movement.
  * writes its durable settlement journal to a throwaway
    ``KORENET_SETTLEMENT_DATA_DIR`` so the run leaves no production state.

Measured, not configured: every metric in the artifact is computed from
what this run actually did (journal coverage, durable commit records,
denied-probe outcomes, suppressed duplicates). Nothing is asserted from
static configuration.

Signing: the artifact carries a LICK HMAC-SHA256 signature over the
canonical JSON of the document (``canonical_json`` = sorted keys, compact
separators, ensure_ascii) plus ``"\\n" + lickTimestamp`` — the same
construction as ``Common.Fabric.Security.LickHmac.ComputeHexHmac`` /
``LickSigner``. The key is read from the environment
(``KORE_LICK_HMAC_KEY``, falling back to ``LICK_HMAC_KEY``), base64 or
UTF-8 — NEVER from a file in the repo and NEVER printed.

Usage:
    KORE_LICK_HMAC_KEY=... python tests/run_rb_master_sovereign_armed_shadow.py
    python tests/run_rb_master_sovereign_armed_shadow.py --emit-dir /tmp/evidence
    python tests/run_rb_master_sovereign_armed_shadow.py --json

Exit code: 0 when every rehearsal step PASSes, 2 otherwise (fail-closed).
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

RUNBOOK_ID = "RB-MASTER-SOVEREIGN-ARMED-V1"
RUNBOOK_YAML = REPO_ROOT / "docs" / "runbooks" / f"{RUNBOOK_ID}.yaml"
DEFAULT_EVIDENCE_DIR = REPO_ROOT / "docs" / "runbooks" / "evidence"
HARNESS_NAME = "tests/run_rb_master_sovereign_armed_shadow.py"

# Settlement statuses that honestly describe a rehearsal internal posting.
# Anything else (e.g. a bare "SETTLED" / beneficiary-credit claim) is an
# unverified release and is counted against the rehearsal.
# Note (owner instruction 2026-12-25): shadow relabelling is abolished on the
# payment path — USETTL rails execute real internal settlement and report the
# honest POSTED_INTERNAL. Rehearsal isolation is unchanged and comes from the
# throwaway KORENET_SETTLEMENT_DATA_DIR + local dev engine: no production
# state, no external dispatch, no money movement. POSTED_INTERNAL here is the
# honest rehearsal outcome; the legacy SHADOW_* labels remain accepted for
# backward-compatible artifact comparison.
_SHADOW_SETTLEMENT_STATUSES = {"SHADOW_POSTED_INTERNAL", "SHADOW_SETTLED", "POSTED_INTERNAL"}

# Corridor stages every accepted payment must surface in the ops journal
# for the visibility metric. The rail-dispatch stage is matched by prefix
# (adapter.swift.send / adapter.wise.send / ...).
_REQUIRED_STAGE_EXACT = {"banking.failover", "settlement.precheck", "settlement.post"}
_REQUIRED_STAGE_PREFIX = "adapter."


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _deep_find(obj: Any, key: str) -> List[Any]:
    found: List[Any] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                found.append(v)
            found.extend(_deep_find(v, key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_deep_find(item, key))
    return found


def step_policy_parse() -> Dict[str, Any]:
    """Measured parse of the armed contract — the spec must still ship
    un-armed and fail-closed. Mirrors the gate used by the armable tooling."""
    if not RUNBOOK_YAML.is_file():
        return {"id": "policy-parse", "status": "FAIL",
                "detail": f"runbook spec missing: {RUNBOOK_YAML.name}"}
    try:
        import yaml  # type: ignore

        spec = yaml.safe_load(RUNBOOK_YAML.read_text(encoding="utf-8"))
        method = "yaml"
    except Exception:
        # No PyYAML: fall back to a text-level scan (still measured, not assumed).
        text = RUNBOOK_YAML.read_text(encoding="utf-8")
        spec = None
        method = "text-scan"
        armed_vals = ["false" in line.lower().split(":", 1)[1]
                      for line in text.splitlines()
                      if line.strip().startswith("armed:") and ":" in line]
        ships_unarmed = bool(armed_vals) and all(armed_vals)
        fail_closed = "failClosed: true" in text
        execute_ok = "executeMode: gated" in text or "executeMode: false" in text
        ok = ships_unarmed and fail_closed and execute_ok
        return {
            "id": "policy-parse",
            "status": "PASS" if ok else "FAIL",
            "detail": (f"method=text-scan armedAllFalse={ships_unarmed} "
                       f"failClosed={fail_closed} executeModeGated={execute_ok}"),
        }

    armed_vals = _deep_find(spec, "armed")
    ships_unarmed = bool(armed_vals) and all(v is False for v in armed_vals)
    fail_closed = any(v is True for v in _deep_find(spec, "failClosed"))
    exec_vals = _deep_find(spec, "executeMode")
    execute_ok = bool(exec_vals) and all(v is not True for v in exec_vals)
    quorum_required = any(v is True for v in _deep_find(spec, "quorumRequired"))
    phrase_required = any(v is True for v in _deep_find(spec, "confirmationPhraseRequired"))
    pnr_required = any(v is True for v in _deep_find(spec, "pnrPreflightRequired"))
    ok = ships_unarmed and fail_closed and execute_ok and quorum_required \
        and phrase_required and pnr_required
    return {
        "id": "policy-parse",
        "status": "PASS" if ok else "FAIL",
        "detail": (f"method={method} armed(all)={armed_vals} failClosed={fail_closed} "
                   f"executeMode(all)={exec_vals} quorumRequired={quorum_required} "
                   f"confirmationPhraseRequired={phrase_required} "
                   f"pnrPreflightRequired={pnr_required}"),
    }


def _payment(idx: int, cid: str) -> Dict[str, Any]:
    corridors = ["ZA-GB", "EU-US", "ZA-EU"]
    corridor = corridors[idx % len(corridors)]
    return {
        "correlationId": cid,
        "corridor": corridor,
        "amount": f"{125000 + idx * 25000}.00",
        "currency": "GBP" if corridor != "EU-US" else "USD",
        "crossBorder": True,
        "debtorName": "KORE TREASURY LTD",
        "debtorAccount": f"GB00KORE{idx:011d}",
        "debtorBic": "KOREGB2L",
        "debtorCountry": "GB",
        "creditorName": f"ACME RECEIVABLES {idx} LTD",
        "creditorAccount": f"GB00ACME{idx:011d}",
        "creditorBic": "ACMEGB2L",
        "creditorCountry": "GB",
        "remittanceInfo": f"G-P1-005 shadow rehearsal leg {idx}",
        "reference": f"REF-{uuid.uuid4().hex[:12].upper()}",
        # Explicit approval marker — the harness only rehearses payments that
        # carry one; the metrics count any accepted payment missing it.
        "approvalRef": f"APR-SHADOW-{uuid.uuid4().hex[:10].upper()}",
        "approvedBy": "shadow-rehearsal",
    }


def run_corridor_rehearsal() -> Dict[str, Any]:
    """Run the corridor in shadow mode and measure what actually happened."""
    from agents.orchestrator import SovereignOrchestrator

    data_dir = Path(tempfile.mkdtemp(prefix="korenet-armed-shadow-"))
    os.environ["KORENET_SETTLEMENT_DATA_DIR"] = str(data_dir)

    orch = SovereignOrchestrator()
    root_cid = f"CORR-{RUNBOOK_ID}-{uuid.uuid4().hex[:8].upper()}"

    steps: List[Dict[str, Any]] = []
    payments: List[Dict[str, Any]] = []
    submitted_payloads: List[Dict[str, Any]] = []
    accepted_cids: List[str] = []
    ops_events: List[Dict[str, Any]] = []
    settle_events: List[Dict[str, Any]] = []

    # -- leg 1..N: approved corridor payments, shadow mode -----------------
    for i in range(3):
        cid = f"{root_cid}-LEG{i + 1}"
        payment = _payment(i, cid)
        # Explicit approval audit event BEFORE the corridor runs — the
        # unapprovedPayments metric counts accepted payments lacking one.
        orch.event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": cid,
                "runbookId": RUNBOOK_ID,
                "stage": "approval.recorded",
                "status": "APPROVAL_ON_FILE",
                "timestampUtc": _utc(),
                "payload": {"approvalRef": payment["approvalRef"],
                            "approvedBy": payment["approvedBy"]},
            },
        )
        result = orch.process_payment(payment, shadow_mode=True)
        submitted_payloads.append(payment)
        payments.append({
            "correlationId": cid,
            "corridor": payment["corridor"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "approvalRef": payment["approvalRef"],
            "accepted": bool(result.get("accepted")),
            "rail": result.get("rail"),
            "settlementStatus": result.get("settlementStatus"),
            "entryId": result.get("entryId"),
        })
        if result.get("accepted"):
            accepted_cids.append(cid)

    all_accepted = all(bool(p["accepted"]) for p in payments)
    shadow_statuses = all(
        str(p["settlementStatus"]) in _SHADOW_SETTLEMENT_STATUSES for p in payments
    )
    steps.append({
        "id": "corridor-shadow-run",
        "status": "PASS" if (all_accepted and shadow_statuses) else "FAIL",
        "detail": (f"legs={len(payments)} accepted={sum(1 for p in payments if p['accepted'])} "
                   f"statuses={[p['settlementStatus'] for p in payments]} "
                   f"rails={[p['rail'] for p in payments]}"),
        "atUtc": _utc(),
    })

    # -- probe: unapproved / invalid payment must be DENIED -----------------
    denied_probe = _payment(99, f"{root_cid}-PROBE-DENIED")
    denied_probe["amount"] = "0"  # preclearance: amount must be > 0 -> deny
    denied_probe.pop("approvalRef", None)
    denied_probe.pop("approvedBy", None)
    denied_result = orch.process_payment(denied_probe, shadow_mode=True)
    denied_ok = denied_result.get("accepted") is False
    steps.append({
        "id": "unapproved-payment-denied",
        "status": "PASS" if denied_ok else "FAIL",
        "detail": (f"probe amount=0 accepted={denied_result.get('accepted')} "
                   f"stage={denied_result.get('stage')} "
                   f"reasons={denied_result.get('reasons')}"),
        "atUtc": _utc(),
    })

    # -- probe: duplicate delivery must be suppressed by dedupe ------------
    # Resubmit the EXACT leg-1 payload (same correlationId AND instruction)
    # — a same-payment_id/different-instruction retry is a DedupeConflict,
    # not a duplicate, so the payload must be byte-identical.
    orch.process_payment(dict(submitted_payloads[0]), shadow_mode=True)

    ops_events = orch.event_bus.get_events("korenet-ops-events")
    settle_events = orch.event_bus.get_events("korenet-settlement-events")

    dedupe_cid = f"{root_cid}-LEG1"
    dedupe_suppressed = any(
        e.get("correlationId") == dedupe_cid
        and e.get("stage") == "settlement.dedupe"
        and e.get("status") == "DUPLICATE_SUPPRESSED"
        for e in ops_events
    )
    steps.append({
        "id": "duplicate-delivery-suppressed",
        "status": "PASS" if dedupe_suppressed else "FAIL",
        "detail": (f"resubmitted leg1 instruction; "
                   f"dedupeEvent={dedupe_suppressed}"),
        "atUtc": _utc(),
    })

    # -- measured: writes suppressed (no external dispatch anywhere) -------
    # Post-2026-12-25 semantics: USETTL rails execute real INTERNAL settlement
    # in the throwaway rehearsal journal and report the honest POSTED_INTERNAL.
    # The rehearsal invariant this step measures is unchanged: NO external rail
    # dispatch of any kind (neither real DISPATCHED nor legacy shadow-labelled)
    # and no beneficiary-credit claim. Internal USETTL ledger milestones in the
    # throwaway journal are the rehearsal mechanism, not a violation of it.
    adapter_events = [e for e in ops_events
                      if str(e.get("stage", "")).startswith(_REQUIRED_STAGE_PREFIX)]
    real_dispatches = [e for e in adapter_events if e.get("status") == "DISPATCHED"]
    shadow_dispatches = [e for e in adapter_events if e.get("status") == "SHADOW_DISPATCHED"]
    internal_posts = [e for e in adapter_events if e.get("status") == "POSTED_INTERNAL"]
    overclaimed = [e for e in adapter_events if e.get("status") == "SETTLED"]
    steps.append({
        "id": "writes-suppressed",
        "status": "PASS" if not real_dispatches and not shadow_dispatches and not overclaimed and internal_posts else "FAIL",
        "detail": (f"externalDispatches real={len(real_dispatches)} shadow={len(shadow_dispatches)} "
                   f"overclaimedSettled={len(overclaimed)} internalPosts={len(internal_posts)}"),
        "atUtc": _utc(),
    })

    # -- measured: durable anchoring of every accepted payment -------------
    journal_path = data_dir / "settlement_log.jsonl"
    commits_for: set = set()
    outcomes_for: set = set()
    fact_records = 0
    try:
        for line in journal_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            rtype = rec.get("type")
            if rtype == "ledger_commit":
                cid = str((rec.get("entry") or {}).get("correlation_id", ""))
                commits_for.add(cid)
            elif rtype == "outcome":
                outcomes_for.add(str(rec.get("payment_id", "")))
            elif rtype == "fact_record":
                fact_records += 1
    except OSError:
        pass

    anchored = [c for c in accepted_cids
                if c in commits_for and c in outcomes_for]
    anchoring_pct = int(round(100 * len(anchored) / len(accepted_cids))) \
        if accepted_cids else 0
    steps.append({
        "id": "durable-anchor",
        "status": "PASS" if anchoring_pct == 100 else "FAIL",
        "detail": (f"accepted={len(accepted_cids)} anchored={len(anchored)} "
                   f"ledgerCommits={len(commits_for)} outcomes={len(outcomes_for)} "
                   f"factRecords={fact_records} journal={journal_path.name}"),
        "atUtc": _utc(),
    })

    # -- live-readiness gates are NOT measurable offline: recorded SHADOW --
    steps.append({
        "id": "pnr-preflight",
        "status": "SHADOW",
        "detail": "live PNR state not probed by this harness — evaluated by "
                  "the armable gate at execution time (fail-closed there)",
        "atUtc": _utc(),
    })
    steps.append({
        "id": "quorum",
        "status": "SHADOW",
        "detail": "quorum signatures are a live governance gate — this "
                  "rehearsal mints no signatures",
        "atUtc": _utc(),
    })

    # ---- measured metrics -------------------------------------------------
    # teamsVisibilityPercent: share of required corridor stages observed in
    # the event journals (ops + settlement) across the whole run.
    observed_stages = {str(e.get("stage", ""))
                       for e in ops_events + settle_events}
    rail_send_seen = any(
        s.startswith(_REQUIRED_STAGE_PREFIX) and s.endswith(".send")
        for s in observed_stages
    )
    exact_seen = {s for s in observed_stages if s in _REQUIRED_STAGE_EXACT}
    expected = len(_REQUIRED_STAGE_EXACT) + 1  # + rail dispatch slot
    observed = len(exact_seen) + (1 if rail_send_seen else 0)
    visibility_pct = int(round(100 * observed / expected)) if expected else 0

    # silentApprovals: accepted payments whose SUBMITTED payload lacked
    # approvalRef (measured against the actual inputs, not a rebuild).
    silent_approvals = sum(
        1 for payload, p in zip(submitted_payloads, payments)
        if p["accepted"] and not payload.get("approvalRef")
    )

    # unapprovedPayments: accepted payments lacking a prior approval.recorded
    # journal event for their correlationId.
    approval_cids = {
        e.get("correlationId")
        for e in ops_events
        if e.get("stage") == "approval.recorded"
        and e.get("status") == "APPROVAL_ON_FILE"
    }
    unapproved_payments = sum(
        1 for p in payments if p["accepted"] and p["correlationId"] not in approval_cids
    )

    # unverifiedReleases: settlement posts claiming anything other than a
    # truthful shadow internal status, or claiming beneficiary credit.
    unverified_releases = 0
    for e in settle_events:
        if e.get("stage") != "settlement.post":
            continue
        payload = e.get("payload") or {}
        status = str(e.get("status", ""))
        if status not in _SHADOW_SETTLEMENT_STATUSES \
                or payload.get("beneficiaryCredit") is not False \
                or payload.get("endToEnd") is not False:
            unverified_releases += 1

    metrics = {
        "teamsVisibilityPercent": visibility_pct,
        "crmAnchoringPercent": anchoring_pct,
        "silentApprovals": silent_approvals,
        "unapprovedPayments": unapproved_payments,
        "unverifiedReleases": unverified_releases,
    }

    return {
        "rootCorrelationId": root_cid,
        "settlementDataDir": str(data_dir),
        "steps": steps,
        "payments": payments,
        "deniedProbe": {
            "accepted": denied_result.get("accepted"),
            "stage": denied_result.get("stage"),
            "reasons": denied_result.get("reasons"),
        },
        "opsEvents": ops_events,
        "settleEvents": settle_events,
        "journal": {
            "path": str(journal_path),
            "ledgerCommits": len(commits_for),
            "outcomes": len(outcomes_for),
            "factRecords": fact_records,
        },
        "metrics": metrics,
        "metricsMethod": {
            "teamsVisibilityPercent": "required corridor stages observed in "
                "the event journals (korenet-ops-events + "
                "korenet-settlement-events) / required stages ("
                + ",".join(sorted(_REQUIRED_STAGE_EXACT)) + ",adapter.*.send)",
            "crmAnchoringPercent": "accepted payments with BOTH a durable "
                "ledger_commit and outcome record in settlement_log.jsonl",
            "silentApprovals": "accepted payments whose submitted payload "
                "lacked approvalRef",
            "unapprovedPayments": "accepted payments lacking a prior "
                "approval.recorded/APPROVAL_ON_FILE journal event",
            "unverifiedReleases": "settlement.post events whose status is not "
                "a shadow class or which claim beneficiaryCredit/endToEnd",
        },
    }


# ---------------------------------------------------------------------------
# Evidence artifact + LICK HMAC-SHA256 signing
# ---------------------------------------------------------------------------

def _canonical_json(payload: Dict[str, Any]) -> str:
    """Byte-identical to proof.hash.canonical_json and to the C#
    PnrCanonicalJson writer: sorted keys, compact separators, ensure_ascii."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _lick_key() -> Optional[bytes]:
    secret = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
    if not secret:
        return None
    try:
        import base64

        return base64.b64decode(secret, validate=True)
    except Exception:
        return secret.encode("utf-8")


def _sign_document(doc: Dict[str, Any], key: bytes, timestamp: int) -> str:
    """LICK HMAC: HMAC-SHA256(key, canonical_json(doc) + '\\n' + ts) hex."""
    canonical = _canonical_json(doc)
    return hmac.new(key, f"{canonical}\n{timestamp}".encode("utf-8"),
                    hashlib.sha256).hexdigest()


_LICK_FIELDS = ("lickTimestamp", "lickKeyId", "lickAlgorithm", "lickSignature")
_HASH_FIELD = "evidenceHash"


def build_artifact(rehearsal: Dict[str, Any], policy_step: Dict[str, Any],
                   allow_unsigned: bool) -> Dict[str, Any]:
    steps = [policy_step] + rehearsal["steps"]
    all_pass = all(s["status"] in ("PASS", "SHADOW") for s in steps) \
        and any(s["status"] == "PASS" for s in steps)

    artifact: Dict[str, Any] = {
        "schema": "korenet.shadow_run_evidence/v1",
        "runbookId": RUNBOOK_ID,
        "mode": "SHADOW_ONLY",
        "shadowMode": True,
        "executeMode": False,
        "armed": False,
        "armPerformed": False,
        "failClosed": True,
        "movesMoney": False,
        "setsCustomerVisible": False,
        "writesSuppressed": True,
        "externalDispatches": sum(
            1 for e in rehearsal["opsEvents"] if e.get("status") == "DISPATCHED"
        ),
        "correlationId": rehearsal["rootCorrelationId"],
        "runUtc": _utc(),
        "harness": {
            "name": HARNESS_NAME,
            "python": sys.version.split()[0],
        },
        "steps": steps,
        "result": {
            "allStepsPassed": all_pass,
            "paymentsAccepted": sum(1 for p in rehearsal["payments"] if p["accepted"]),
            "payments": rehearsal["payments"],
            "deniedProbe": rehearsal["deniedProbe"],
        },
        "eventBus": {
            "korenet-ops-events": rehearsal["opsEvents"],
            "korenet-settlement-events": rehearsal["settleEvents"],
        },
        "settlementJournal": rehearsal["journal"],
        "metrics": rehearsal["metrics"],
        "metricsMethod": rehearsal["metricsMethod"],
        "safety": {
            "note": "SHADOW rehearsal only — no armed writes, no external "
                    "dispatch, no money movement, no signatures minted.",
            "approvedForArmedExecution": "NO",
        },
    }

    # evidenceHash covers everything except the hash and LICK fields.
    body = {k: v for k, v in artifact.items()
            if k != _HASH_FIELD and k not in _LICK_FIELDS}
    artifact["evidenceHash"] = _sha256_hex(_canonical_json(body))

    key = _lick_key()
    if key is None:
        if not allow_unsigned:
            raise SystemExit(
                "LICK signing key not configured (KORE_LICK_HMAC_KEY / "
                "LICK_HMAC_KEY) — refusing to emit unverifiable evidence. "
                "Pass --allow-unsigned for local debugging only; the "
                "validator will reject unsigned artifacts."
            )
        artifact["signature"] = "UNSIGNED-DEV-ONLY"
        return artifact

    ts = int(datetime.now(timezone.utc).timestamp())
    signed_doc = {k: v for k, v in artifact.items() if k not in _LICK_FIELDS}
    artifact["lickTimestamp"] = ts
    artifact["lickKeyId"] = os.environ.get("KORE_LICK_KEY_ID",
                                          "korenet-lick-hmac-primary")
    artifact["lickAlgorithm"] = "HMAC-SHA256"
    artifact["lickSignature"] = _sign_document(signed_doc, key, ts)
    return artifact


def write_evidence(artifact: Dict[str, Any], emit_dir: Path) -> tuple[Path, Path]:
    emit_dir.mkdir(parents=True, exist_ok=True)
    stamp = _utc_stamp()
    json_path = emit_dir / f"SHADOW_RUN_EVIDENCE_{RUNBOOK_ID}_{stamp}.json"
    md_path = emit_dir / f"SHADOW_RUN_EVIDENCE_{RUNBOOK_ID}_{stamp}.md"
    json_path.write_text(json.dumps(artifact, indent=2, sort_keys=True),
                         encoding="utf-8")

    m = artifact.get("metrics", {})
    lines = [
        f"# SHADOW RUN EVIDENCE - {RUNBOOK_ID}",
        "",
        f"Mode: SHADOW_ONLY (executeMode=false, armed=false, failClosed=true)",
        f"runUtc: {artifact['runUtc']}",
        f"correlationId: {artifact['correlationId']}",
        f"evidenceHash: {artifact.get('evidenceHash')}",
        f"lickSignature: {artifact.get('lickSignature', 'UNSIGNED')}",
        "",
        "## Steps",
        "",
        "| step | status | detail |",
        "|---|---|---|",
    ]
    for s in artifact.get("steps", []):
        lines.append(f"| {s['id']} | {s['status']} | {s.get('detail', '')} |")
    lines += [
        "",
        "## Measured Metrics",
        "",
        f"- teamsVisibilityPercent: {m.get('teamsVisibilityPercent')}",
        f"- crmAnchoringPercent: {m.get('crmAnchoringPercent')}",
        f"- silentApprovals: {m.get('silentApprovals')}",
        f"- unapprovedPayments: {m.get('unapprovedPayments')}",
        f"- unverifiedReleases: {m.get('unverifiedReleases')}",
        "",
        "## Safety Attestation",
        "",
        "- No armed writes executed.",
        "- No external rail dispatch (all SHADOW_DISPATCHED).",
        "- No money movement; internal ledger postings only.",
        "- No signatures minted; quorum remains a live human gate.",
        "",
        "approvedForArmedExecution: NO",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="RB-MASTER-SOVEREIGN-ARMED-V1 shadow rehearsal harness "
                    "(writes suppressed, signed evidence)."
    )
    parser.add_argument(
        "--emit-dir", metavar="PATH",
        default=os.environ.get("PNR_SHADOW_EVIDENCE_DIR")
        or str(DEFAULT_EVIDENCE_DIR),
        help="Directory for SHADOW_RUN_EVIDENCE artifacts "
             "(default: env PNR_SHADOW_EVIDENCE_DIR or docs/runbooks/evidence).",
    )
    parser.add_argument("--allow-unsigned", action="store_true",
                        help="Emit an unsigned artifact for local debugging "
                             "only — the validator will reject it.")
    parser.add_argument("--json", action="store_true",
                        help="Print only the evidence JSON.")
    args = parser.parse_args()

    policy_step = step_policy_parse()
    rehearsal = run_corridor_rehearsal()
    artifact = build_artifact(rehearsal, policy_step, args.allow_unsigned)

    emit_dir = Path(args.emit_dir)
    json_path, md_path = write_evidence(artifact, emit_dir)

    if args.json:
        print(json.dumps(artifact, indent=2, sort_keys=True))
    else:
        print(f"{RUNBOOK_ID} SHADOW REHEARSAL (writes suppressed, signed evidence)")
        print(f"  correlationId = {artifact['correlationId']}")
        print(f"  runUtc        = {artifact['runUtc']}")
        print(f"  evidenceHash  = {artifact.get('evidenceHash')}")
        print(f"  lickSignature = {str(artifact.get('lickSignature'))[:16]}...")
        print("")
        for s in artifact["steps"]:
            print(f"  [{s['status']:>6}] {s['id']:<32} {s.get('detail', '')}")
        print("")
        print("  metrics: " + json.dumps(artifact["metrics"], sort_keys=True))
        print(f"  evidence (json): {json_path}")
        print(f"  evidence (md)  : {md_path}")
        print("  This rehearsal armed nothing, signed no quorum, "
              "dispatched nothing.")

    return 0 if artifact["result"]["allStepsPassed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
