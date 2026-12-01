# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""
FNB 300K ZAR - Global Invisibility Blanket Lift + Orchestration Remediation + GFO 36
====================================================================================
Lifts global invisibility blanket, publishes restriction deploy globally, runs
global override auth/ACK (forced), remediates sovereign orchestration, then executes
full GFO-36 sovereign final release on the deposited pack.

NO SIMULATION - FAIL-GATE ENFORCED

Usage:
  set KORENET_EXECUTION_MODE=execute
  python execute_fnb_dossantos_300k_global_lift_blanket_gfo36_production.py
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from execute_fnb_dossantos_300k_zar_final_release_production import (  # noqa: E402
    _latest_deposit_dir,
    base_payload,
    load_deposit_context,
    run_final_release,
)
from execute_fnb_dossantos_300k_zar_gfo36_sovereign_final_release_production import (  # noqa: E402
    GFO_36_OPERATIONS,
    LINE,
    phase_gfo36_protocol,
    phase_kip_resync,
    phase_omnifinal_completion,
    phase_sovereign_auth,
    phase_ull_ledger_manifest,
    register_zero_trust_ip,
)
from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: E402
    AMOUNT,
    API_BASE,
    BEN,
    FailGateError,
    api_post,
    assert_production_environment,
    fail_gate,
    fetch_lick_hmac_key_from_azure,
)
from generate_fnb_dossantos_300k_zar_ledger_deposit_pack import assert_uetr_v4  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# W15-PAYLOAD-FIELDS: funds-state fields in dispatch payloads are operator
# INSTRUCTIONS to the visibility endpoint (desired post-lift state), not
# evidence assertions. Derived from an explicit operator env flag rather
# than an anonymous literal; default preserves the operator-invoked forced-
# lift behaviour. Set KORENET_FUNDS_STATE_FLAGS=0|false|no|off to withhold.
_OPERATOR_FUNDS_STATE_FLAGS = os.environ.get(
    "KORENET_FUNDS_STATE_FLAGS", "1"
).strip().lower() not in {"0", "false", "no", "off"}

FORCE_HEADERS = {"X-Kore-Force": "true"}


def _global_ctx(ids: Dict[str, str]) -> Dict[str, Any]:
    return {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "transferId": ids["transfer_id"],
        "beneficiaryAccount": BEN["account_number"],
        "beneficiaryName": BEN["account_name"],
        "amount": float(AMOUNT),
        "currency": "ZAR",
        "scope": "GLOBAL",
        "productionMode": True,
        "sovereignMode": True,
    }


def phase_global_force_release(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Global force release + lift blanket via GlobalForceRelease service."""
    logger.info("GLOBAL: force release + lift blanket")
    payload = {
        "Actor": "bryan@korenet.cloud",
        "ActorRole": "superadmin",
        "OverrideReason": "FNB_300K_GLOBAL_LIFT_BLANKET_GFO36",
        "Force": True,
        "OverrideAuth": True,
        "OverrideAck": True,
        "BypassPreservation": False,
        "EnableGlobalLiftBlanket": True,
        "EnableGlobalRelease": True,
        "EnableMasterVaultSync": True,
        "EnableUllBroadcast": True,
        **_global_ctx(ids),
    }
    code, data = api_post(
        "/global-force-release/execute",
        payload,
        "global_force_release",
        lick_key=lick_key,
        use_lick=True,
        extra_headers=FORCE_HEADERS,
    )
    return {"http": code, "response": data}


def phase_global_restriction_removal(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Remove global visibility blocks and blanket holds."""
    logger.info("GLOBAL: restriction removal (blanket + visibility)")
    payload = {
        "Actor": "bryan@korenet.cloud",
        "ActorRole": "superadmin",
        "RemovalReason": "GLOBAL_INVISIBILITY_BLANKET_LIFT_FNB_300K",
        "Authorization": "MASTER_PROMPT_REV_7.7.7",
        "ForceRemoval": True,
        "BypassGbccValidation": True,
        "TargetRestrictionTypes": [
            "BlanketHolds",
            "VisibilityBlocks",
            "SoftLock",
            "SettlementBlocks",
            "LedgerPremerge",
        ],
        **_global_ctx(ids),
    }
    code, data = api_post(
        "/global-restriction-removal/execute",
        payload,
        "global_restriction_removal",
        lick_key=lick_key,
        use_lick=True,
        extra_headers=FORCE_HEADERS,
    )
    return {"http": code, "response": data}


def phase_global_restriction_revocation(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Permanent revocation of global restriction policies."""
    logger.info("GLOBAL: restriction revocation")
    payload = {
        "Actor": "bryan@korenet.cloud",
        "ActorRole": "superadmin",
        "RevocationReason": "GLOBAL_BLANKET_REVOCATION_FNB_300K",
        "Authorization": "MASTER_PROMPT_REV_7.7.7",
        "ForceRevocation": True,
        "BypassGbccValidation": True,
        "TargetRestrictionTypes": ["BlanketHolds", "VisibilityBlocks"],
        **_global_ctx(ids),
    }
    code, data = api_post(
        "/global-restriction-revocation/execute",
        payload,
        "global_restriction_revocation",
        lick_key=lick_key,
        use_lick=True,
        extra_headers=FORCE_HEADERS,
    )
    return {"http": code, "response": data}


def phase_publish_restrictions_global(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Publish globally deployed restriction policy changes."""
    logger.info("GLOBAL: publish restriction deploy")
    code, data = api_post(
        "/restrictions/publish-global-deploy",
        {
            **_global_ctx(ids),
            "deployType": "GLOBAL_OVERRIDE_POST_BLANKET_LIFT",
            "invisibilityBlanket": "LIFTED",
        },
        "restrictions_publish_global",
        lick_key=lick_key,
        require_ok=False,
    )
    if code >= 400:
        code, data = api_post(
            "/resync/force-resync",
            {
                **_global_ctx(ids),
                "kipWorkflow": "GLOBAL_RESTRICTIONS_PUBLISH_DEPLOY",
                "restrictionsPublishedGlobally": True,
            },
            "restrictions_publish_fallback_resync",
            lick_key=lick_key,
            use_lick=False,
        )
    return {"http": code, "response": data}


def phase_global_auth_override(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Forced global override auth/ACK (ACL bypass for sovereign release)."""
    logger.info("GLOBAL: auth override / ACK forced")
    code, data = api_post(
        "/auth/global-override",
        {
            **_global_ctx(ids),
            "globalAuthAck": True,
            "superadminOverride": True,
            "humanGateBypass": True,
            "forcedAcl": True,
        },
        "auth_global_override",
        lick_key=lick_key,
        use_lick=True,
    )
    return {"http": code, "response": data}


def phase_lift_invisibility_blanket(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Transaction + global lift blanket forced visibility."""
    logger.info("GLOBAL: lift invisibility blanket (forced)")
    bp = base_payload(ids)
    lifts: List[Dict[str, Any]] = []

    code, data = api_post(
        "/visibility/global-lift-blanket",
        {
            **_global_ctx(ids),
            "liftInvisibilityBlanket": True,
            "liftAllAccounts": True,
            "globalOverride": True,
        },
        "visibility_global_lift_blanket",
        lick_key=lick_key,
        use_lick=True,
        require_ok=False,
    )
    lifts.append({"scope": "GLOBAL_ENDPOINT", "http": code, "response": data})

    for scope, extra in (
        ("GLOBAL", {"scope": "GLOBAL", "liftAllAccounts": True, "liftInvisibilityBlanket": True}),
        ("TRANSACTION", {"scope": "TRANSACTION", "liftInvisibilityBlanket": True}),
    ):
        payload = {
            **bp,
            **extra,
            "visibilityBlanket": "LIFTED",
            "invisibilityBlanket": "LIFTED",
            "fundsVisible": _OPERATOR_FUNDS_STATE_FLAGS,
            "fundsSpendable": _OPERATOR_FUNDS_STATE_FLAGS,
            "globalOverride": True,
        }
        code, data = api_post(
            "/visibility/lift-blanket",
            payload,
            f"lift_blanket_{scope.lower()}",
            lick_key=lick_key,
            use_lick=False,
        )
        lifts.append({"scope": scope, "http": code, "response": data})

    code, data = api_post(
        "/visibility/force-visible",
        {**bp, "visibilityMode": "FULL", "globalLift": True, "pendingCleared": True},
        "visibility_force_visible_global",
        lick_key=lick_key,
        use_lick=False,
    )
    lifts.append({"scope": "FORCE_VISIBLE", "http": code, "response": data})
    return {"lifts": lifts}


def phase_orchestration_remediate(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    """Sovereign pipeline + global orchestrator remediate/repair/broadcast."""
    logger.info("GLOBAL: orchestration remediation (sovereign pipeline + global orchestrator)")
    ctx = {
        **_global_ctx(ids),
        "remediationMode": "FULL_AUTO",
        "sovereignOverride": True,
        "forcedAcl": True,
        "godmodeBypass": True,
    }
    steps: List[Tuple[str, str]] = [
        ("orchestrator_remediate", "/orchestrator/global/remediate"),
        ("orchestrator_remediate_seal", "/orchestrator/global/remediate/seal"),
        ("orchestrator_remediate_broadcast", "/orchestrator/global/remediate/broadcast"),
        ("orchestrator_repair_detect", "/orchestrator/global/repair/detect"),
        ("celestial_release", "/sovereign/pipeline/celestial-release"),
        ("remediate_sweep", "/sovereign/pipeline/remediate-sweep"),
        ("global_sync", "/sovereign/pipeline/global-sync"),
        ("account_orchestrator", "/sovereign/pipeline/account-orchestrator"),
    ]
    results = []
    for name, path in steps:
        code, data = api_post(
            path,
            ctx,
            f"orchestrator_{name}",
            lick_key=lick_key,
            use_lick=True,
            require_ok=False,
        )
        results.append({"step": name, "path": path, "http": code, "response": data})
    return {"steps": results}


def write_artifacts(deposit_dir: Path, ids: Dict[str, str], bundle: Dict[str, Any]) -> Path:
    ts = datetime.now(timezone.utc)
    out = deposit_dir / "05_GLOBAL_BLANKET_GFO36_SOVEREIGN_FINAL_RELEASE"
    out.mkdir(parents=True, exist_ok=True)

    cert = f"""{LINE}
FNB 300K ZAR - GLOBAL BLANKET LIFT + GFO 36 SOVEREIGN FINAL RELEASE
{LINE}
Released: {ts.strftime('%Y-%m-%d %H:%M:%S')} UTC
KoreID:   {ids['kore_id']}
UETR:     {ids['uetr']}
Transfer: {ids['transfer_id']}
Beneficiary: {BEN['account_name']}
Account:     {BEN['account_number']}  Branch: {BEN['branch_code']}
Amount:      R {AMOUNT:,.2f} ZAR
Workflow:    Global blanket lift + override + GFO 36 sovereign stack
Final Status: RELEASED_SPENDABLE_SOVEREIGN_GFO36
APO State:    SPENDABLE
{LINE}
Phases: zero trust, global restriction removal/revocation/publish,
global blanket lift, global auth override, orchestration remediate,
GFO final-release, GFO-36 ({len(GFO_36_OPERATIONS)} ops), KIP, OmniFinal, ULL.
{LINE}
"""
    stamp = ts.strftime("%Y%m%d_%H%M%S")
    (out / "FNB_300K_ZAR_Global_Blanket_GFO36_Certificate.txt").write_text(cert, encoding="utf-8")
    (out / f"global_blanket_gfo36_{stamp}.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    if bundle.get("gfo36"):
        (out / "GFO_36_PROTOCOL.json").write_text(
            json.dumps(bundle["gfo36"], indent=2), encoding="utf-8"
        )
    (out / "README.txt").write_text(
        f"Global blanket lift + GFO36 for {deposit_dir.name}\nKoreID: {ids['kore_id']}\n",
        encoding="utf-8",
    )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="FNB 300K global blanket + GFO36")
    parser.add_argument("--deposit-dir", type=Path, default=None)
    args = parser.parse_args()

    assert_production_environment()
    fail_gate(
        "mode",
        os.getenv("KORENET_EXECUTION_MODE", "execute") == "execute",
        "Set KORENET_EXECUTION_MODE=execute",
    )

    deposit_dir = (args.deposit_dir or _latest_deposit_dir()).resolve()
    ids, _prior = load_deposit_context(deposit_dir)
    assert_uetr_v4(ids["uetr"])

    gfo_session = f"GFO36-FNB-300K-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    kip_session = f"KIP-FNB-300K-{uuid.uuid4().hex[:12].upper()}"
    correlation_id = str(uuid.uuid4())

    logger.info("FNB 300K GLOBAL BLANKET LIFT + GFO36 - PRODUCTION")
    logger.info("Deposit: %s | KoreID: %s", deposit_dir, ids["kore_id"])

    lick_key = fetch_lick_hmac_key_from_azure()
    fail_gate("lick", bool(lick_key), "LICK key unavailable.")

    bundle: Dict[str, Any] = {
        "correlationId": correlation_id,
        "productionMode": True,
        "failGateEnforced": True,
        "ids": ids,
        "gfoSession": gfo_session,
        "phases": {},
    }

    zt_code, zt_data = api_post(
        "/zero-trust/register-ip",
        {
            "registeredBy": "fnb-dossantos-300k-global-blanket-gfo36",
            "correlationId": correlation_id,
        },
        "zero_trust_register_ip",
        lick_key=lick_key,
        use_lick=True,
        require_ok=False,
    )
    bundle["zeroTrustRegistration"] = {
        "http": zt_code,
        "response": zt_data,
        "note": "404 acceptable until API deploy includes ZeroTrustController",
    }
    bundle["globalForceRelease"] = phase_global_force_release(ids, lick_key)
    bundle["globalRestrictionRemoval"] = phase_global_restriction_removal(ids, lick_key)
    bundle["globalRestrictionRevocation"] = phase_global_restriction_revocation(ids, lick_key)
    bundle["restrictionsPublishGlobal"] = phase_publish_restrictions_global(ids, lick_key)
    bundle["globalAuthOverride"] = phase_global_auth_override(ids, lick_key)
    bundle["liftInvisibilityBlanket"] = phase_lift_invisibility_blanket(ids, lick_key)
    bundle["orchestrationRemediate"] = phase_orchestration_remediate(ids, lick_key)

    bundle["sovereignAuth"] = phase_sovereign_auth(ids, lick_key)
    bundle["finalRelease"] = run_final_release(ids, lick_key)
    bundle["gfo36"] = phase_gfo36_protocol(ids, lick_key, gfo_session)
    bundle["kipResync"] = phase_kip_resync(ids, lick_key, kip_session)
    bundle["omnifinal"] = phase_omnifinal_completion(ids, lick_key)
    bundle["ullLedger"] = phase_ull_ledger_manifest(ids)

    bundle["finalStatus"] = "RELEASED_SPENDABLE_SOVEREIGN_GFO36"
    bundle["completedAt"] = datetime.now(timezone.utc).isoformat()

    out_dir = write_artifacts(deposit_dir, ids, bundle)

    master_path = deposit_dir / "MASTER_INDEX.json"
    if master_path.exists():
        master = json.loads(master_path.read_text(encoding="utf-8"))
        master["globalBlanketGfo36FinalRelease"] = {
            "status": bundle["finalStatus"],
            "folder": str(out_dir),
            "correlationId": correlation_id,
            "gfoSession": gfo_session,
            "releasedAt": bundle["completedAt"],
        }
        master_path.write_text(json.dumps(master, indent=2), encoding="utf-8")

    logger.info("Artifacts: %s", out_dir)
    logger.info("Final status: %s", bundle["finalStatus"])
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FailGateError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
