#!/usr/bin/env python3
"""RB-PAYROLL-VAULT-PREFUND-MULTI-001 — governed payroll vault prefund implementation.

Extends the original contract stub (PREFUND_LEGS + phrase gate + readiness summary)
into a complete governed implementation wired through the same gates every other
executable script runbook in this repository uses:

  * runbook-id + exact confirmation phrase + execution-intent gates, read from the
    executor-injected environment (KORENET_RUNBOOK_ID / KORENET_CONFIRMATION_PHRASE /
    KORENET_RUNBOOK_PARAMETERS / KORENET_CORRELATION_ID) — the contract used by
    Tools/runbook-executor dispatchSimplePythonRunbook. The RS256 approval envelope,
    maker/checker topology and audit emission are enforced by the executor before
    this script is ever spawned; this script re-checks what it can check itself and
    fails closed on everything it cannot confirm.
  * dry-run by default: nothing is transmitted unless parameters.execute == true.
  * PNR preflight + kill-switch state via Scripts/pnr_preflight_check.py (fail-closed:
    network error, malformed response, non-Armed state or armed kill switch all refuse).
  * per-leg approval + bank-confirmed funding evidence, enforced by
    Scripts/vault_transfer_adapter.py — internal ledger entries NEVER suffice.
  * execution through the real primitive only: POST /api/transfer/vault-to-vault on
    KoreNet.API, with post-execution balance read-back verification. Ambiguous
    outcomes FAIL the leg and flag compensationRequired — they are never success.

Per-leg isolation policy: legs execute strictly in order with
STOP_ON_FIRST_FAILURE. One leg's failure never partially applies others: legs
after a failed/ambiguous leg are NOT ATTEMPTED, and every leg — attempted or not —
gets a compensating evidence record in the run's evidence pack, so the state of
the world is reconstructible per leg. A COMPLETED leg is never rolled back by this
script (there is no safe automatic reversal primitive — reversal is itself a
governed operation), but the evidence pack names exactly which legs completed so
the human remediation path knows precisely what to reverse.

This file remains a draft-governed artifact: the YAML runbook contract stays
status: BLOCKED until the evidence listed in
docs/runbook-amendments/RB-PAYROLL-VAULT-PREFUND-MULTI-001-unblock-draft.md is attached.
"""
from __future__ import annotations
import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

RUNBOOK_ID = "RB-PAYROLL-VAULT-PREFUND-MULTI-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "PREFUND_PAYROLL_CORRIDOR_VAULTS"

# Declared intent from the YAML contract — historical, UNRATIFIED. These are NOT
# execution inputs. Execution legs come from parameters.legs and must carry their
# own per-leg evidence; nothing in this list is ever transmitted on its own.
PREFUND_LEGS: List[Dict[str, Any]] = [
    {"currency": "ZAR", "amount": Decimal("10000000000"), "toVaultId": "FNB_ZAR_NOMFC_PRIMARY"},
    {"currency": "USD", "amount": Decimal("1000000000"), "toVaultId": "CITIUS33_USD_CORRIDOR"},
    {"currency": "EUR", "amount": Decimal("1000000000"), "toVaultId": "CITIUS33_EUR_CORRIDOR"},
    {"currency": "GBP", "amount": Decimal("1000000000"), "toVaultId": "CITIUS33_GBP_CORRIDOR"},
]

REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
PAIRING_CONFIG = REPO_ROOT / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR",
    REPO_ROOT / "deployments" / "sovereign_evidence" / "payroll_vault_prefund_multi_001",
))

# Parameters that try to write outcome or bypass verification — refused outright,
# consistent with the NO_INTERNAL_MINT posture of the vault funding runbooks.
FORBIDDEN_PARAMETERS = (
    "skipVerification", "assumeSuccess", "forceComplete", "markSettled",
    "openingBalance", "internalMint", "bypassPreflight", "skipPnr",
)


def gate_confirmation(phrase: Optional[str] = None) -> None:
    provided = (phrase or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")).strip()
    if provided != CONFIRMATION_PHRASE:
        raise RuntimeError(f"Confirmation mismatch: expected '{CONFIRMATION_PHRASE}', got '{provided}'")


def build_readiness_summary(corr_id: str, *, dry_run: bool = True) -> Dict[str, Any]:
    return {"status": "READY", "correlationId": corr_id, "dryRun": dry_run, "runbookId": RUNBOOK_ID,
            "legCount": len(PREFUND_LEGS),
            "legs": [{"currency": l["currency"], "amount": str(l["amount"]), "toVaultId": l["toVaultId"]} for l in PREFUND_LEGS],
            "timestamp": datetime.now(timezone.utc).isoformat()}


# ---------------------------------------------------------------------------
# Governed implementation
# ---------------------------------------------------------------------------


def _emit(status: str, corr_id: str, reason: str, **extra: Any) -> None:
    print(json.dumps({
        "eventType": "payroll.vault.prefund.multi",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": corr_id,
        "causationId": corr_id,
        "status": status,
        "reason": reason,
        "movesMoney": True,
        **extra,
    }, indent=2, default=str))


def _fail(corr_id: str, reason: str, **extra: Any) -> None:
    _emit("FAILED", corr_id, reason, **extra)
    raise SystemExit(1)


def _load_adapter():
    scripts_dir = REPO_ROOT / "Scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    try:
        import vault_transfer_adapter as adapter
    except ImportError as exc:
        corr = os.environ.get("KORENET_CORRELATION_ID", "missing")
        _fail(corr, "vault transfer adapter unavailable", error=str(exc))
    return adapter


def _parse_parameters(corr_id: str) -> Dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        _fail(corr_id, "invalid runbook parameters", error=str(exc))
    if not isinstance(parameters, dict):
        _fail(corr_id, "runbook parameters must be an object")
    return parameters


def validate_gates(parameters: Dict[str, Any], corr_id: str) -> bool:
    """Environment + intent gates. Returns whether live execution is requested.
    Every refusal happens before any network or vault contact."""
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        _fail(corr_id, "runbook id mismatch")
    try:
        gate_confirmation()
    except RuntimeError as exc:
        _fail(corr_id, "confirmation phrase mismatch", error=str(exc))

    forbidden = [k for k in parameters if k.lower() in {f.lower() for f in FORBIDDEN_PARAMETERS}]
    if forbidden:
        _fail(corr_id, "forbidden parameters present (no outcome-writing, no gate bypass)",
              forbiddenParameters=forbidden)

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        _fail(corr_id, "executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID or intent.get("requestedAction") != REQUESTED_ACTION:
        _fail(corr_id, "execution intent mismatch")

    legs = parameters.get("legs")
    if not isinstance(legs, list) or not legs:
        _fail(corr_id, "parameters.legs must be a non-empty list of prefund legs")
    return parameters.get("execute") is True


def validate_pairing_declared(legs: List[Dict[str, Any]], corr_id: str) -> None:
    """Every leg's (fromVaultId -> toVaultId) pairing must be declared in the
    sovereign vault pairing registry. The pairing config is the platform's
    declaration of which vault-to-vault relationships exist at all (hub ->
    corridor, no loops); a prefund leg outside it is not a transfer the
    platform has agreed to represent, so it fails closed.

    NOTE: as of this draft, the YAML contract's declared vault ids
    (CITIUS33_USD_CORRIDOR etc.) do not appear in the pairing registry — one of
    the ratification gaps documented in the unblock amendment draft."""
    adapter = _load_adapter()
    if not PAIRING_CONFIG.exists():
        _fail(corr_id, "vault pairing registry missing", path=str(PAIRING_CONFIG))
    text = PAIRING_CONFIG.read_text(encoding="utf-8")
    try:
        import yaml
        document = yaml.safe_load(text)
    except Exception as exc:
        _fail(corr_id, "vault pairing registry unreadable — failing closed", error=str(exc))
    pairings = document.get("hubToCorridors") or []
    declared = set()
    for entry in pairings:
        if isinstance(entry, dict) and entry.get("from_vault_id") and entry.get("to_vault_id"):
            declared.add((str(entry["from_vault_id"]).strip(), str(entry["to_vault_id"]).strip()))
    if not declared:
        _fail(corr_id, "vault pairing registry declares no hub-to-corridor pairings")
    for i, leg in enumerate(legs):
        try:
            shape = adapter.validate_leg_shape(leg, i)
        except adapter.AdapterRefusal as refusal:
            _fail(corr_id, f"leg {i} invalid: {refusal.detail}", refusalCode=refusal.code)
        pair = (shape["fromVaultId"], shape["toVaultId"])
        if pair not in declared:
            _fail(
                corr_id,
                f"leg {i}: pairing {pair[0]} -> {pair[1]} is not declared in "
                f"{PAIRING_CONFIG.name} hubToCorridors — unregistered vault-to-vault "
                "relationships are not executable",
                refusalCode="PAIRING_NOT_DECLARED",
            )


def write_evidence_pack(corr_id: str, outcomes: List[Dict[str, Any]], *, execute: bool) -> str:
    """Append-only compensating evidence records: one per leg, attempted or not,
    plus a run-level manifest. This is the reconstruction surface a human uses
    to reconcile — which legs completed, which failed, which are ambiguous and
    must not be retried blindly."""
    evidence_dir = EVIDENCE_DIR / corr_id
    evidence_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    for outcome in outcomes:
        name = f"leg-{outcome['legIndex']:02d}-{outcome['status'].lower()}_{stamp}.json"
        (evidence_dir / name).write_text(
            json.dumps(outcome, indent=2, default=str), encoding="utf-8"
        )
    manifest = {
        "runbookId": RUNBOOK_ID,
        "correlationId": corr_id,
        "execute": execute,
        "legCount": len(outcomes),
        "completed": [o["legIndex"] for o in outcomes if o["status"] == "COMPLETED"],
        "failed": [o["legIndex"] for o in outcomes if o["status"] == "FAILED"],
        "ambiguous": [o["legIndex"] for o in outcomes if o["status"] == "AMBIGUOUS"],
        "notAttempted": [o["legIndex"] for o in outcomes if o["status"] == "NOT_ATTEMPTED"],
        "refused": [o["legIndex"] for o in outcomes if o["status"] == "REFUSED"],
        "compensationRequired": [
            o["legIndex"] for o in outcomes if o.get("compensationRequired")
        ],
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
    }
    (evidence_dir / f"run-manifest_{stamp}.json").write_text(
        json.dumps(manifest, indent=2, default=str), encoding="utf-8"
    )
    return str(evidence_dir)


def run() -> None:
    corr_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = _parse_parameters(corr_id)
    execute = validate_gates(parameters, corr_id)
    legs: List[Dict[str, Any]] = parameters["legs"]
    validate_pairing_declared(legs, corr_id)

    adapter = _load_adapter()
    signers = parameters.get("signers") or [os.environ.get("KORENET_RUNBOOK_ACTOR", "runbook-executor")]
    if not isinstance(signers, list) or not all(isinstance(s, str) for s in signers):
        _fail(corr_id, "signers must be a list of signer identity strings")

    dry_run = not execute
    pnr_disabled = dry_run  # PNR gate runs only when money could actually move
    outcomes: List[Dict[str, Any]] = []
    halt = False

    for i, leg in enumerate(legs):
        if halt:
            # Compensating evidence for legs never attempted: explicit, so the
            # absence of a record can never be mistaken for a completed leg.
            outcomes.append({
                "status": "NOT_ATTEMPTED",
                "legIndex": i,
                "currency": str(leg.get("currency", "")).upper(),
                "amount": str(leg.get("amount", "")),
                "fromVaultId": str(leg.get("fromVaultId", "")),
                "toVaultId": str(leg.get("toVaultId", "")),
                "reason": "halted: an earlier leg failed or is ambiguous — "
                "STOP_ON_FIRST_FAILURE prevents partial application of the batch",
                "transferId": None,
                "refusalCode": None,
                "verification": {},
                "compensationRequired": False,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
            })
            continue
        client = adapter.VaultTransferClient()
        outcome = adapter.execute_prefund_leg(
            leg, i, client=client, signers=signers,
            dry_run=dry_run, pnr_disabled=pnr_disabled,
        )
        outcomes.append(outcome.as_dict())
        if outcome.status in ("FAILED", "AMBIGUOUS", "REFUSED"):
            halt = True  # STOP_ON_FIRST_FAILURE — no partial application

    evidence_path = write_evidence_pack(corr_id, outcomes, execute=execute)
    completed = [o for o in outcomes if o["status"] == "COMPLETED"]
    ambiguous = [o for o in outcomes if o["status"] == "AMBIGUOUS"]
    failed = [o for o in outcomes if o["status"] in ("FAILED", "REFUSED")]

    if dry_run:
        _emit(
            "DRY_RUN", corr_id, "prefund plan validated; nothing transmitted",
            legs=outcomes, evidencePack=evidence_path,
        )
        return

    if ambiguous:
        _fail(
            corr_id,
            "one or more legs are AMBIGUOUS — the batch is NOT complete and the "
            "ambiguous legs must be reconciled against the vault ledger before any "
            "retry or reversal",
            legs=outcomes, evidencePack=evidence_path,
        )
    if failed or len(completed) != len(legs):
        _fail(
            corr_id,
            "batch incomplete under STOP_ON_FIRST_FAILURE — see per-leg evidence; "
            "completed legs are NOT auto-reversed (reversal is itself governed)",
            legs=outcomes, evidencePack=evidence_path,
        )
    _emit(
        "COMPLETED", corr_id,
        "all prefund legs acknowledged and verified by balance read-back",
        legs=outcomes, evidencePack=evidence_path,
    )


if __name__ == "__main__":
    run()
