"""Production Full-Chain Master Orchestrator runner.

Wires FullChainMasterOrchestrator for sovereign go-live:
  - Phase 1 SOVEREIGN_DEPLOY: skip (cluster already deployed; SOVEREIGN_DEPLOY_SKIP=true)
  - Phase 2 GENESIS: master_genesis_runner with GENESIS_MODE=FULL
  - Phase 3 ARMING: SentinelGbccArmingOrchestrator (Sentinel + GBCC via HTTP)
  - Phase 4 AUTONOMY_VERIFY: re-reads GET /governance/state

Usage (from workspace root, after loading env):
    . .\\scripts\\load_fcmo_env.ps1
    .venv\\Scripts\\python.exe scripts\\run_fcmo_full.py

Expected success output:
    {
      "overall_status": "OK",
      "global_autonomy_state": "ACTIVE",
      "global_autonomy_is_fully_active": true
    }

All secrets loaded from Azure Key Vault koreconfigsa via load_fcmo_env.py / load_fcmo_env.ps1.
Never hardcode credentials here.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

# Ensure workspace root is on sys.path when run directly
_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from load_fcmo_env import load_fcmo_env

from korenet_infrastructure.arming.full_chain_master_orchestrator import (
    FullChainMasterOrchestrator,
)
from korenet_infrastructure.arming.master_genesis_runner import master_genesis_runner
from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    SentinelGbccArmingOrchestrator,
    _lick_sign,
    resolve_lick_hmac_key,
)
from korenet_infrastructure.genesis.master_genesis_orchestrator import GenesisMode


# ---------------------------------------------------------------------------
# Phase 1: sovereign deploy skip
# ---------------------------------------------------------------------------


def _sovereign_deploy_skip() -> dict:
    """Return OK immediately — cluster is already deployed (SOVEREIGN_DEPLOY_SKIP=true)."""
    return {
        "overall_status": "OK",
        "skipped": True,
        "reason": "SOVEREIGN_DEPLOY_SKIP=true — AKS cluster already running",
    }


# ---------------------------------------------------------------------------
# Phase 2: genesis runner factory
# ---------------------------------------------------------------------------


def _make_genesis_runner():
    """Return a zero-arg callable that runs master genesis in FULL mode."""
    mode_str = os.environ.get("GENESIS_MODE", "FULL").strip().upper()
    try:
        mode = GenesisMode(mode_str)
    except ValueError:
        mode = GenesisMode.FULL

    evidence_dir = Path(
        os.environ.get("SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence")
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)

    def _run() -> dict:
        result = master_genesis_runner(mode=mode, output_dir=evidence_dir)
        return dict(result)

    return _run


# ---------------------------------------------------------------------------
# Phase 4: autonomy re-reader
# ---------------------------------------------------------------------------


def _make_autonomy_rereader():
    """Return a zero-arg callable that re-reads /governance/state post-arming."""

    def _reread() -> dict:
        url = os.environ["GOVERNANCE_STATE_ENDPOINT"]
        bearer = os.environ["ARMING_BEARER_TOKEN"]
        hmac_key = resolve_lick_hmac_key(os.environ["LICK_HMAC_KEY"])
        sig = _lick_sign(hmac_key, b"")

        req = urllib.request.Request(url, method="GET")
        req.add_header("Authorization", f"Bearer {bearer}")
        req.add_header("X-LICK-Signature", sig)
        req.add_header("X-LICK-Signature-Algo", "HMAC-SHA256")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"governance/state returned HTTP {exc.code}: {body}"
            ) from exc

    return _reread


# ---------------------------------------------------------------------------
# Orchestrator entry (importable from go-live runbook)
# ---------------------------------------------------------------------------


def run_fcmo_orchestrator() -> dict[str, Any]:
    """Run Full-Chain Master Orchestrator; return summary dict."""
    skip_flag = os.environ.get("SOVEREIGN_DEPLOY_SKIP", "").lower()
    if skip_flag != "true":
        raise RuntimeError(
            "SOVEREIGN_DEPLOY_SKIP must be 'true'. "
            "Load env via Scripts/load_fcmo_env.py or Scripts/load_fcmo_env.ps1"
        )

    runs_dir = Path(
        os.environ.get(
            "SOVEREIGN_EVIDENCE_RUNS_DIR",
            "deployments/sovereign_evidence/full_chain_runs",
        )
    )
    runs_dir.mkdir(parents=True, exist_ok=True)

    arming_evidence_dir = runs_dir / "arming"
    arming_evidence_dir.mkdir(parents=True, exist_ok=True)

    arming = SentinelGbccArmingOrchestrator(evidence_dir=arming_evidence_dir)
    fcmo = FullChainMasterOrchestrator(
        sovereign_deploy_runner=_sovereign_deploy_skip,
        genesis_runner=_make_genesis_runner(),
        arming_orchestrator=arming,
        autonomy_rereader=_make_autonomy_rereader(),
        evidence_dir=runs_dir,
    )
    result = fcmo.run()
    payload: dict[str, Any] = {
        "summary": result.summary,
        "evidencePath": str(result.evidence_path) if result.evidence_path else None,
        "phaseResults": [
            {"phase": pr.phase, "status": pr.status, "error": pr.error}
            for pr in result.phase_results
        ],
    }
    if (
        result.summary.get("overall_status") != "OK"
        or result.summary.get("global_autonomy_is_fully_active") is not True
    ):
        raise RuntimeError(
            f"FCMO failed: overall_status={result.summary.get('overall_status')} "
            f"global_autonomy_state={result.summary.get('global_autonomy_state')}"
        )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Full-Chain Master Orchestrator")
    parser.add_argument(
        "--load-env",
        action="store_true",
        help="Load FCMO env from Key Vault before running",
    )
    parser.add_argument(
        "--skip-env-load",
        action="store_true",
        help="Assume env is already loaded (default when SOVEREIGN_DEPLOY_SKIP set)",
    )
    args = parser.parse_args()

    if args.load_env or (
        not args.skip_env_load
        and os.environ.get("SOVEREIGN_DEPLOY_SKIP", "").lower() != "true"
    ):
        load_fcmo_env()

    print("=" * 60)
    print("  KoreNet Full-Chain Master Orchestrator — GO-LIVE")
    print("=" * 60)

    try:
        payload = run_fcmo_orchestrator()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    print("\n--- Phase Results ---")
    for pr in payload["phaseResults"]:
        icon = "OK" if pr["status"] == "OK" else pr["status"]
        print(f"  {icon} {pr['phase']}: {pr['status']}")
        if pr.get("error"):
            print(f"      ERROR: {pr['error']}")

    print("\n--- Summary ---")
    print(json.dumps(payload["summary"], indent=2))
    if payload.get("evidencePath"):
        print(f"\nEvidence: {payload['evidencePath']}")
    print("\nSUCCESS: GlobalAutonomyState=ACTIVE — KoreNet is LIVE")


if __name__ == "__main__":
    main()
