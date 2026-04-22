"""Production harness for the FullChainMasterOrchestrator.

Wires every injected dependency of
:class:`korenet_infrastructure.arming.full_chain_master_orchestrator.FullChainMasterOrchestrator`
to a *real* implementation that talks to the live KoreNet cluster:

* ``sovereign_deploy_runner`` — wraps
  :class:`korenet_infrastructure.sovereign_deploy.sovereign_cloud_deploy_orchestrator.SovereignCloudDeployOrchestrator`
  loaded from ``SOVEREIGN_DEPLOY_REGISTRY_FILE``.  When the env flag
  ``SOVEREIGN_DEPLOY_SKIP=true`` is set the runner returns an
  ``OK / skipped`` envelope (used when the umbrella has already been
  deployed and we only want to (re)arm + verify autonomy).
* ``genesis_runner`` — :func:`master_genesis_runner` adapter from
  :mod:`korenet_infrastructure.arming.master_genesis_runner`.
* ``arming_orchestrator`` —
  :class:`SentinelGbccArmingOrchestrator` configured with the live
  arming-control-plane endpoints + bearer token + LICK key.
* ``autonomy_rereader`` — performs a signed ``GET /governance/state``
  against the in-cluster control plane and returns the parsed mapping.

All secrets are sourced from the environment (which is expected to be
populated from Azure Key Vault ``koreconfigsa`` by the wrapper script
or the pod's CSI mount).  Nothing is hard-coded; nothing is faked.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import hmac
import json
import logging
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from korenet_infrastructure.arming.full_chain_master_orchestrator import (
    CHAIN_STATUS_OK,
    ChainPhaseResult,
    ChainRunResult,
    FullChainMasterOrchestrator,
)
from korenet_infrastructure.arming.master_genesis_runner import master_genesis_runner
from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
    SentinelGbccArmingOrchestrator,
    _canonical_bytes,
    resolve_lick_hmac_key,
)
from korenet_infrastructure.genesis.master_genesis_orchestrator import GenesisMode

logger = logging.getLogger("korenet.production_full_chain_runner")

DEFAULT_EVIDENCE_DIR = Path(
    os.environ.get(
        "FULL_CHAIN_EVIDENCE_DIR",
        "deployments/sovereign_evidence/full_chain_runs",
    )
)


# ---------------------------------------------------------------------------
# Sovereign deploy runner
# ---------------------------------------------------------------------------


def _build_sovereign_deploy_runner():
    """Return a ``Callable[[], Mapping]`` that runs the real deploy phase.

    Behaviour matrix:

    1.  ``SOVEREIGN_DEPLOY_SKIP=true``  → returns
        ``{"overall_status": "OK", "skipped": true, ...}`` so the
        FullChainMasterOrchestrator records the phase as OK without
        re-running ``helm upgrade``.  This is the default for go-live
        runs against an already-deployed cluster.
    2.  Otherwise, instantiates :class:`SovereignCloudDeployOrchestrator`
        from ``SOVEREIGN_DEPLOY_REGISTRY_FILE`` and runs the full
        5-phase pipeline.  Result is summarised into a canonical
        envelope with ``overall_status ∈ {OK, FAILED}``.
    """

    def _runner() -> Mapping[str, Any]:
        if (os.environ.get("SOVEREIGN_DEPLOY_SKIP") or "").strip().lower() in (
            "true",
            "1",
            "yes",
        ):
            return {
                "overall_status": "OK",
                "skipped": True,
                "reason": "SOVEREIGN_DEPLOY_SKIP=true",
            }

        # Lazy import so a missing helm/kubectl in unit-test envs does not
        # break import-time validation of this module.
        from korenet_infrastructure.sovereign_deploy.sovereign_cloud_deploy_orchestrator import (  # noqa: E501
            SovereignCloudDeployOrchestrator,
        )

        orch = SovereignCloudDeployOrchestrator(
            evidence_dir=Path(
                os.environ.get(
                    "SOVEREIGN_DEPLOY_EVIDENCE_DIR",
                    "deployments/sovereign_evidence/sovereign_deploy",
                )
            ),
        )
        result = orch.run()
        overall = result.summary.get("overall_status", "FAILED")
        return {
            "overall_status": "OK" if overall == "OK" else "FAILED",
            "run_id": result.run_id,
            "evidence_sha256": result.evidence_sha256,
            "evidence_signature": result.evidence_signature,
            "evidence_path": result.evidence_path,
            "summary": result.summary,
        }

    return _runner


# ---------------------------------------------------------------------------
# Arming orchestrator
# ---------------------------------------------------------------------------


def _build_arming_orchestrator(
    *,
    evidence_dir: Optional[Path] = None,
) -> SentinelGbccArmingOrchestrator:
    return SentinelGbccArmingOrchestrator(evidence_dir=evidence_dir)


# ---------------------------------------------------------------------------
# Autonomy rereader
# ---------------------------------------------------------------------------


def _build_autonomy_rereader():
    """Signed GET /governance/state from inside the cluster."""

    import urllib.error
    import urllib.request

    governance_endpoint = os.environ["GOVERNANCE_STATE_ENDPOINT"]
    bearer = os.environ["ARMING_BEARER_TOKEN"]
    hmac_key = resolve_lick_hmac_key(os.environ["LICK_HMAC_KEY"])
    timeout_s = float(os.environ.get("ARMING_HTTP_TIMEOUT_SECONDS", "15"))

    def _rereader() -> Mapping[str, Any]:
        signature = hmac.new(hmac_key, b"", hashlib.sha256).hexdigest()
        request = urllib.request.Request(
            url=governance_endpoint,
            method="GET",
        )
        request.add_header("Authorization", f"Bearer {bearer}")
        request.add_header("Content-Type", "application/json")
        request.add_header("X-LICK-Signature", signature)
        request.add_header("X-LICK-Signature-Algo", "HMAC-SHA256")
        try:
            with urllib.request.urlopen(request, timeout=timeout_s) as resp:
                body = resp.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"governance/state non-2xx: {exc.code} {exc.reason}"
            ) from exc
        return json.loads(body.decode("utf-8"))

    return _rereader


# ---------------------------------------------------------------------------
# Top-level runner
# ---------------------------------------------------------------------------


def _serialise_chain_run_result(result: ChainRunResult) -> Dict[str, Any]:
    payload = {
        "run_id": result.run_id,
        "started_at": result.started_at,
        "finished_at": result.finished_at,
        "summary": result.summary,
        "evidence_sha256": result.evidence_sha256,
        "evidence_signature": result.evidence_signature,
        "evidence_path": result.evidence_path,
        "phase_results": [asdict(p) for p in result.phase_results],
        "autonomy": (
            {
                "sentinel_state": result.autonomy.sentinel_state,
                "gbcc_state": result.autonomy.gbcc_state,
                "kors_state": result.autonomy.kors_state,
                "global_autonomy_state": result.autonomy.global_autonomy_state,
                "is_fully_active": result.autonomy.is_fully_active,
            }
            if result.autonomy is not None
            else None
        ),
        "arming_result": (
            {
                "run_id": result.arming_result.run_id,
                "summary": result.arming_result.summary,
                "evidence_sha256": result.arming_result.evidence_sha256,
                "evidence_signature": result.arming_result.evidence_signature,
                "evidence_path": result.arming_result.evidence_path,
            }
            if result.arming_result is not None
            else None
        ),
    }
    return payload


def run_production_full_chain(
    *,
    evidence_dir: Optional[Path] = None,
    genesis_mode: GenesisMode = GenesisMode.EXECUTE_WITH_HUMAN_GATE,
) -> ChainRunResult:
    """Execute the full chain end-to-end with real wiring.

    Returns the populated :class:`ChainRunResult` and writes the LICK-
    signed envelope to ``evidence_dir/full_chain_<run_id>.json``.
    """

    evidence_dir = Path(evidence_dir) if evidence_dir else DEFAULT_EVIDENCE_DIR
    evidence_dir.mkdir(parents=True, exist_ok=True)

    arming_evidence_dir = evidence_dir / "arming"
    arming_evidence_dir.mkdir(parents=True, exist_ok=True)

    arming = _build_arming_orchestrator(evidence_dir=arming_evidence_dir)

    def _genesis_runner() -> Mapping[str, Any]:
        return master_genesis_runner(mode=genesis_mode)

    fcmo = FullChainMasterOrchestrator(
        sovereign_deploy_runner=_build_sovereign_deploy_runner(),
        genesis_runner=_genesis_runner,
        arming_orchestrator=arming,
        autonomy_rereader=_build_autonomy_rereader(),
        evidence_dir=evidence_dir,
    )
    return fcmo.run()


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------


def _parse_args(argv: Optional[list] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the FullChainMasterOrchestrator against the live cluster.",
    )
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=DEFAULT_EVIDENCE_DIR,
        help="Where to write the LICK-signed run envelope.",
    )
    parser.add_argument(
        "--genesis-mode",
        type=str,
        default=os.environ.get(
            "GENESIS_MODE", GenesisMode.EXECUTE_WITH_HUMAN_GATE.value
        ),
        choices=[m.value for m in GenesisMode],
        help="Genesis mode (default EXECUTE_WITH_HUMAN_GATE).",
    )
    parser.add_argument(
        "--print-result",
        action="store_true",
        help="Print the full ChainRunResult JSON to stdout on completion.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list] = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    try:
        result = run_production_full_chain(
            evidence_dir=args.evidence_dir,
            genesis_mode=GenesisMode(args.genesis_mode),
        )
    except Exception as exc:  # noqa: BLE001 — top-level CLI guard
        logger.exception("FullChainMasterOrchestrator harness crashed")
        print(
            json.dumps(
                {"error": f"{type(exc).__name__}: {exc}"},
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2

    payload = _serialise_chain_run_result(result)
    overall = result.summary.get("overall_status")
    is_active = bool(result.summary.get("global_autonomy_is_fully_active"))

    summary_line = {
        "overall_status": overall,
        "global_autonomy_is_fully_active": is_active,
        "run_id": result.run_id,
        "evidence_sha256": result.evidence_sha256,
        "evidence_signature": result.evidence_signature,
        "evidence_path": result.evidence_path,
    }
    print(json.dumps(summary_line, indent=2, sort_keys=True))
    if args.print_result:
        print(json.dumps(payload, indent=2, sort_keys=True))

    return 0 if (overall == CHAIN_STATUS_OK and is_active) else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
