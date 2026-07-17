"""Tests for :mod:`korenet_infrastructure.bridges.mainnet_deploy_orchestrator`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from korenet_infrastructure.bridges.mainnet_deploy_orchestrator import (
    DEFAULT_BRIDGE_CHAINS,
    BridgeChainSpec,
    BridgeDeployError,
    BridgeDeployOrchestrator,
)


def _valid_env(tmp: Path) -> Dict[str, str]:
    return {
        "LICK_HMAC_KEY": "0x" + "ef" * 32,
        "KORENET_SOVEREIGN_AUTHORITY": "ASSERTED",
        "KORENET_GODMODE_TOGGLE": "ON",
        "KORENET_MTLS_CLIENT_FINGERPRINT": "c" * 64,
        "KORENET_MTLS_ALLOWED_FINGERPRINTS": "c" * 64,
        "KORENET_JWT_SUPERADMIN_SUBJECT": "bryan@korenet.cloud",
        "KORENET_JWT_SUPERADMIN_ALLOWLIST": "bryan@korenet.cloud",
        "KORENET_QUANTUM_HANDSHAKE_NONCE": "n" * 32,
        "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp),
    }


class _RpcRecorder:
    def __init__(self, balances_wei: Dict[str, int]) -> None:
        self.calls: List[Tuple[str, str, Any]] = []
        # balances keyed by address; fall back to 0 on unknown
        self._balances = balances_wei

    def __call__(self, url: str, *, method: str, params: Any) -> Dict[str, Any]:
        self.calls.append((url, method, params))
        assert method == "eth_getBalance"
        address = params[0]
        bal = self._balances.get(address, self._balances.get("*", 0))
        return {"jsonrpc": "2.0", "id": "x", "result": hex(bal)}


def test_all_chains_awaiting_funding_when_zero_balance(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    rpc = _RpcRecorder({"*": 0})
    o = BridgeDeployOrchestrator(env=env, rpc_call=rpc)
    r = o.run()
    assert len(r.outcomes) == len(DEFAULT_BRIDGE_CHAINS)
    assert {out.status for out in r.outcomes} == {"AWAITING_FUNDING"}
    assert len(rpc.calls) == len(DEFAULT_BRIDGE_CHAINS)


def test_funded_no_execute_flag_lands_awaiting_human_gate(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    rpc = _RpcRecorder({"*": 10**21})  # way above every threshold
    o = BridgeDeployOrchestrator(env=env, rpc_call=rpc)
    r = o.run()
    assert {out.status for out in r.outcomes} == {"AWAITING_HUMAN_GATE"}
    assert all(out.funded for out in r.outcomes)


def test_rpc_unreachable_isolates_that_chain(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)

    def rpc(url: str, *, method: str, params: Any) -> Dict[str, Any]:
        if "polygon" in url:
            from korenet_infrastructure.bridges.mainnet_deploy_orchestrator import (
                _RpcProbeError,
            )

            raise _RpcProbeError("polygon RPC down")
        return {"jsonrpc": "2.0", "id": "x", "result": "0x0"}

    o = BridgeDeployOrchestrator(env=env, rpc_call=rpc)
    r = o.run()
    statuses = {out.chain: out.status for out in r.outcomes}
    assert statuses["POLYGON"] == "RPC_UNREACHABLE"
    assert statuses["ETH"] == "AWAITING_FUNDING"


def test_execute_true_invokes_deploy_script_when_funded(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_BRIDGE_DEPLOY_EXECUTE"] = "TRUE"
    rpc = _RpcRecorder({"*": 10**21})

    script = tmp_path / "deploy-lockmint-bridge.js"
    script.write_text("// placeholder for test")

    calls: List[Dict[str, str]] = []

    def fake_runner(
        *, hardhat_network: str, deploy_script, env: Dict[str, str], cwd
    ) -> Tuple[str, str, int]:
        # Assert the subprocess env has the deployer key materialised.
        spec = next(
            s for s in DEFAULT_BRIDGE_CHAINS if s.hardhat_network == hardhat_network
        )
        assert spec.deployer_key_env in env
        assert env[spec.deployer_key_env].startswith("0x")
        calls.append(
            {
                "network": hardhat_network,
                "key_env": spec.deployer_key_env,
                "deployer": env["BRIDGE_DEPLOYER_ADDRESS"],
            }
        )
        return ("bridge deployed ok", "", 0)

    o = BridgeDeployOrchestrator(
        env=env,
        rpc_call=rpc,
        deploy_script=script,
        subprocess_runner=fake_runner,
    )
    r = o.run()
    assert {out.status for out in r.outcomes} == {"DEPLOYED"}
    assert len(calls) == len(DEFAULT_BRIDGE_CHAINS)


def test_execute_true_handles_hardhat_nonzero_exit(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_BRIDGE_DEPLOY_EXECUTE"] = "TRUE"
    rpc = _RpcRecorder({"*": 10**21})

    script = tmp_path / "deploy-lockmint-bridge.js"
    script.write_text("// placeholder")

    def fake_runner(**kwargs) -> Tuple[str, str, int]:
        return ("", "error: revert", 1)

    o = BridgeDeployOrchestrator(
        env=env,
        rpc_call=rpc,
        deploy_script=script,
        subprocess_runner=fake_runner,
    )
    r = o.run()
    assert {out.status for out in r.outcomes} == {"FAILED"}
    for out in r.outcomes:
        assert "rc=1" in out.detail
        assert out.deploy_stderr_tail == "error: revert"


def test_execute_true_without_deploy_script_fails(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env["KORENET_BRIDGE_DEPLOY_EXECUTE"] = "TRUE"
    rpc = _RpcRecorder({"*": 10**21})
    # No deploy script provided or found on disk.
    o = BridgeDeployOrchestrator(env=env, rpc_call=rpc)
    r = o.run()
    assert {out.status for out in r.outcomes} == {"FAILED"}


def test_evidence_composite_is_lick_signed(tmp_path: Path) -> None:
    import hashlib
    import hmac

    env = _valid_env(tmp_path)
    rpc = _RpcRecorder({"*": 0})
    o = BridgeDeployOrchestrator(env=env, rpc_call=rpc)
    r = o.run()

    envelope = json.loads(Path(r.evidence_path).read_text())
    assert envelope["canonical_sha256"] == r.composite_sha256
    assert envelope["lick_signature_hex"] == r.composite_signature_hex
    key = bytes.fromhex("ef" * 32)
    canonical = json.dumps(
        {
            "canonical_sha256": envelope["canonical_sha256"],
            "payload": envelope["evidence"],
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    expected = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    assert expected == r.composite_signature_hex


def test_missing_lick_key_fails_closed(tmp_path: Path) -> None:
    from korenet_infrastructure.sovereign._evidence import SovereignEvidenceError

    env = _valid_env(tmp_path)
    env.pop("LICK_HMAC_KEY")
    with pytest.raises((BridgeDeployError, SovereignEvidenceError)):
        BridgeDeployOrchestrator(env=env)


def test_missing_authority_leg_fails_closed_at_run(tmp_path: Path) -> None:
    env = _valid_env(tmp_path)
    env.pop("KORENET_JWT_SUPERADMIN_ALLOWLIST")
    o = BridgeDeployOrchestrator(env=env)
    with pytest.raises(Exception):
        o.run()
