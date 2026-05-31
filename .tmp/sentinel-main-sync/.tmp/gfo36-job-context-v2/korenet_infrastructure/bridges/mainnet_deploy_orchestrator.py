"""Bridge mainnet deploy orchestrator — sovereign-authority gated.

Responsibilities:

1. Call :func:`assert_sovereign_authority` (5-leg mTLS/godmode/JWT/quantum
   gate).  Missing any leg ⇒ fail-closed, no wallets provisioned, no
   RPC calls, no deploy attempted.
2. Provision a KoreSafe deployer wallet per target chain (via
   :class:`KoreSafeWalletProvisioner`) if none was provided.
3. Probe balance per chain via standard JSON-RPC ``eth_getBalance``.
4. For every chain whose deployer balance ≥ the configured minimum:

   * If ``KORENET_BRIDGE_DEPLOY_EXECUTE == "TRUE"`` the orchestrator
     invokes the Hardhat LockMintBridge deploy script as a subprocess
     (one child per chain; no cross-chain state leakage) using the
     decrypted deployer PK (exposed only as a subprocess env var).
   * Otherwise the chain result is ``AWAITING_HUMAN_GATE``.

5. For every chain whose deployer balance < the configured minimum
   the orchestrator emits ``AWAITING_FUNDING`` with the funding
   address + shortfall in gwei.

6. The composite result is canonical-JSON hashed + LICK-HMAC signed and
   written to ``deployments/sovereign_evidence/bridge_deploy/`` via
   :func:`seal_phase`.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from korenet_infrastructure.godmode.godmode_supervisor import (
    GodmodeAuthority,
    GodmodeConfigError,
    assert_sovereign_authority,
)
from korenet_infrastructure.koresafe.wallet_provisioner import (
    KoreSafeProvisioningError,
    KoreSafeWallet,
    KoreSafeWalletProvisioner,
    ProvisionedWalletSet,
)
from korenet_infrastructure.sovereign._evidence import (
    canonical_json,
    canonical_sha256,
    evidence_dir,
    lick_sign,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)

logger = logging.getLogger(__name__)

__all__ = [
    "BridgeDeployError",
    "BridgeDeployOrchestrator",
    "BridgeDeployResult",
    "ChainDeploymentOutcome",
    "DEFAULT_BRIDGE_CHAINS",
]

REPO_ROOT = Path(__file__).resolve().parents[2]
BLOCKCHAIN_DIR = REPO_ROOT / "KoreNet.Blockchain"


# --------------------------------------------------------------------------- #
# Chain spec                                                                  #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class BridgeChainSpec:
    slug: str  # KoreSafe wallet chain slug (ETH/POLYGON/BSC/…)
    chain_id: int
    hardhat_network: str  # hardhat.config.js network name (ethereum/polygon/…)
    rpc_env: str  # env var to resolve the JSON-RPC URL from
    default_rpc: str
    min_balance_wei_env: str
    default_min_balance_wei: int
    deployer_key_env: str  # env var Hardhat expects to read for `accounts`


# ZAR-institutional bridge corridor: mainnet EVMs carrying the KoreBridge
# lock/mint contracts, plus TRON via tronbox for USDT-TRC20 inflow.
# TRON deploys via tronbox (non-EVM), so it's excluded from the default
# EVM set — the orchestrator can be extended later if a non-EVM deploy
# script is wired in.
DEFAULT_BRIDGE_CHAINS: Tuple[BridgeChainSpec, ...] = (
    BridgeChainSpec(
        slug="ETH",
        chain_id=1,
        hardhat_network="ethereum",
        rpc_env="ETHEREUM_RPC_URL",
        default_rpc="https://eth.llamarpc.com",
        min_balance_wei_env="ETHEREUM_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=150_000_000_000_000_000,  # 0.15 ETH
        deployer_key_env="ETHEREUM_DEPLOYER_KEY",
    ),
    BridgeChainSpec(
        slug="POLYGON",
        chain_id=137,
        hardhat_network="polygon",
        rpc_env="POLYGON_RPC_URL",
        default_rpc="https://polygon-rpc.com",
        min_balance_wei_env="POLYGON_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=20_000_000_000_000_000_000,  # 20 MATIC
        deployer_key_env="POLYGON_DEPLOYER_KEY",
    ),
    BridgeChainSpec(
        slug="BSC",
        chain_id=56,
        hardhat_network="bsc",
        rpc_env="BSC_RPC_URL",
        default_rpc="https://bsc-dataseed1.binance.org",
        min_balance_wei_env="BSC_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=100_000_000_000_000_000,  # 0.1 BNB
        deployer_key_env="BSC_DEPLOYER_KEY",
    ),
    BridgeChainSpec(
        slug="ARBITRUM",
        chain_id=42161,
        hardhat_network="arbitrum",
        rpc_env="ARBITRUM_RPC_URL",
        default_rpc="https://arb1.arbitrum.io/rpc",
        min_balance_wei_env="ARBITRUM_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=20_000_000_000_000_000,  # 0.02 ETH
        deployer_key_env="ARBITRUM_DEPLOYER_KEY",
    ),
    BridgeChainSpec(
        slug="OPTIMISM",
        chain_id=10,
        hardhat_network="optimism",
        rpc_env="OPTIMISM_RPC_URL",
        default_rpc="https://mainnet.optimism.io",
        min_balance_wei_env="OPTIMISM_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=20_000_000_000_000_000,  # 0.02 ETH
        deployer_key_env="OPTIMISM_DEPLOYER_KEY",
    ),
    BridgeChainSpec(
        slug="BASE",
        chain_id=8453,
        hardhat_network="base",
        rpc_env="BASE_RPC_URL",
        default_rpc="https://mainnet.base.org",
        min_balance_wei_env="BASE_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=20_000_000_000_000_000,  # 0.02 ETH
        deployer_key_env="BASE_DEPLOYER_KEY",
    ),
    BridgeChainSpec(
        slug="AVALANCHE",
        chain_id=43114,
        hardhat_network="avalanche",
        rpc_env="AVALANCHE_RPC_URL",
        default_rpc="https://api.avax.network/ext/bc/C/rpc",
        min_balance_wei_env="AVALANCHE_BRIDGE_MIN_BALANCE_WEI",
        default_min_balance_wei=500_000_000_000_000_000,  # 0.5 AVAX
        deployer_key_env="AVALANCHE_DEPLOYER_KEY",
    ),
)


# --------------------------------------------------------------------------- #
# Exceptions + result types                                                   #
# --------------------------------------------------------------------------- #
class BridgeDeployError(RuntimeError):
    """Fail-closed error surfaced from bridge deploy paths."""


@dataclass(frozen=True)
class ChainDeploymentOutcome:
    chain: str
    chain_id: int
    deployer_address: str
    rpc_url: str
    balance_wei: int
    min_balance_wei: int
    funded: bool
    status: str  # "AWAITING_FUNDING" | "AWAITING_HUMAN_GATE" | "DEPLOYED" | "FAILED" | "RPC_UNREACHABLE"
    detail: str
    hardhat_network: str
    deploy_script: Optional[str]
    deployment_manifest_path: Optional[str]
    deploy_stdout_tail: Optional[str]
    deploy_stderr_tail: Optional[str]
    attempted_at: str

    def to_canonical_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BridgeDeployResult:
    authority: GodmodeAuthority
    wallet_manifest_path: str
    wallet_keystore_path: str
    composite_wallet_sha256: str
    outcomes: Tuple[ChainDeploymentOutcome, ...]
    composite_sha256: str
    composite_signature_hex: str
    evidence_path: str
    started_at: str
    finished_at: str

    def to_canonical_dict(self) -> Dict[str, Any]:
        return {
            "authority": self.authority.to_canonical_dict(),
            "composite_sha256": self.composite_sha256,
            "composite_signature_hex": self.composite_signature_hex,
            "composite_wallet_sha256": self.composite_wallet_sha256,
            "evidence_path": self.evidence_path,
            "finished_at": self.finished_at,
            "outcomes": [o.to_canonical_dict() for o in self.outcomes],
            "started_at": self.started_at,
            "wallet_keystore_path": self.wallet_keystore_path,
            "wallet_manifest_path": self.wallet_manifest_path,
        }


# --------------------------------------------------------------------------- #
# Orchestrator                                                                #
# --------------------------------------------------------------------------- #
class BridgeDeployOrchestrator:
    def __init__(
        self,
        *,
        chains: Optional[Iterable[BridgeChainSpec]] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
        provisioner: Optional[KoreSafeWalletProvisioner] = None,
        deploy_script: Optional[Path] = None,
        rpc_call: Optional[Any] = None,
        subprocess_runner: Optional[Any] = None,
    ) -> None:
        self._chains = tuple(chains) if chains is not None else DEFAULT_BRIDGE_CHAINS
        self._env = dict(env) if env is not None else dict(os.environ)
        self._hmac_key = load_hmac_key_from_env(self._env)
        if not self._hmac_key:
            raise BridgeDeployError(
                "LICK HMAC key resolved to empty bytes (fail-closed)."
            )
        self._evidence_root = evidence_root or evidence_dir(self._env) / "bridge_deploy"
        self._evidence_root.mkdir(parents=True, exist_ok=True)
        self._provisioner = provisioner
        self._deploy_script = deploy_script
        self._rpc_call = rpc_call or _json_rpc_call
        self._subprocess_runner = subprocess_runner or _run_hardhat_deploy

    # ------------------------------------------------------------------ #
    def run(self) -> BridgeDeployResult:
        authority = assert_sovereign_authority(env=self._env)
        logger.info(
            "bridge_deploy: authority asserted subject=%s nonce=%s…",
            authority.jwt_superadmin_subject,
            authority.quantum_handshake_nonce_sha256[:12],
        )
        started_at = utcnow()

        provisioner = self._provisioner or KoreSafeWalletProvisioner(
            evm_chains={c.slug: c.chain_id for c in self._chains},
            include_tron=False,
            env=self._env,
        )
        wallet_set: ProvisionedWalletSet = provisioner.provision_all()
        wallet_by_chain: Dict[str, KoreSafeWallet] = {
            w.chain: w for w in wallet_set.wallets
        }

        execute = (
            self._env.get("KORENET_BRIDGE_DEPLOY_EXECUTE", "").strip().upper() == "TRUE"
        )

        outcomes: List[ChainDeploymentOutcome] = []
        for spec in self._chains:
            wallet = wallet_by_chain.get(spec.slug)
            if wallet is None:
                outcomes.append(
                    self._not_provisioned_outcome(spec, detail="wallet missing")
                )
                continue
            try:
                outcome = self._deploy_one(
                    spec=spec,
                    wallet=wallet,
                    provisioner=provisioner,
                    execute=execute,
                )
            except Exception as exc:  # pragma: no cover
                logger.exception("bridge_deploy: %s failed: %s", spec.slug, exc)
                outcome = ChainDeploymentOutcome(
                    chain=spec.slug,
                    chain_id=spec.chain_id,
                    deployer_address=wallet.address,
                    rpc_url=self._resolve_rpc_url(spec),
                    balance_wei=0,
                    min_balance_wei=self._resolve_min_balance(spec),
                    funded=False,
                    status="FAILED",
                    detail=f"orchestrator exception: {exc!r}",
                    hardhat_network=spec.hardhat_network,
                    deploy_script=(
                        str(self._resolve_deploy_script())
                        if self._resolve_deploy_script()
                        else None
                    ),
                    deployment_manifest_path=None,
                    deploy_stdout_tail=None,
                    deploy_stderr_tail=None,
                    attempted_at=utcnow(),
                )
            outcomes.append(outcome)

        finished_at = utcnow()
        composite_payload = {
            "authority": authority.to_canonical_dict(),
            "finished_at": finished_at,
            "outcomes": [o.to_canonical_dict() for o in outcomes],
            "started_at": started_at,
            "wallet_composite_sha256": wallet_set.composite_sha256,
            "wallet_keystore_path": wallet_set.keystore_path,
            "wallet_manifest_path": wallet_set.manifest_path,
        }
        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            slug="bridge_deploy_composite",
            payload=composite_payload,
        )

        return BridgeDeployResult(
            authority=authority,
            wallet_manifest_path=wallet_set.manifest_path,
            wallet_keystore_path=wallet_set.keystore_path,
            composite_wallet_sha256=wallet_set.composite_sha256,
            outcomes=tuple(outcomes),
            composite_sha256=sealed["canonical_sha256"],
            composite_signature_hex=sealed["lick_signature_hex"],
            evidence_path=sealed["evidence_path"],
            started_at=started_at,
            finished_at=finished_at,
        )

    # ------------------------------------------------------------------ #
    def _deploy_one(
        self,
        *,
        spec: BridgeChainSpec,
        wallet: KoreSafeWallet,
        provisioner: KoreSafeWalletProvisioner,
        execute: bool,
    ) -> ChainDeploymentOutcome:
        rpc_url = self._resolve_rpc_url(spec)
        min_balance = self._resolve_min_balance(spec)
        attempted_at = utcnow()
        deploy_script = self._resolve_deploy_script()
        deploy_script_str = str(deploy_script) if deploy_script else None

        # JSON-RPC balance probe.
        try:
            balance_wei = self._probe_balance(rpc_url, wallet.address)
        except _RpcProbeError as exc:
            return ChainDeploymentOutcome(
                chain=spec.slug,
                chain_id=spec.chain_id,
                deployer_address=wallet.address,
                rpc_url=rpc_url,
                balance_wei=0,
                min_balance_wei=min_balance,
                funded=False,
                status="RPC_UNREACHABLE",
                detail=f"balance probe failed: {exc}",
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script_str,
                deployment_manifest_path=None,
                deploy_stdout_tail=None,
                deploy_stderr_tail=None,
                attempted_at=attempted_at,
            )

        funded = balance_wei >= min_balance
        if not funded:
            shortfall = min_balance - balance_wei
            return ChainDeploymentOutcome(
                chain=spec.slug,
                chain_id=spec.chain_id,
                deployer_address=wallet.address,
                rpc_url=rpc_url,
                balance_wei=balance_wei,
                min_balance_wei=min_balance,
                funded=False,
                status="AWAITING_FUNDING",
                detail=(
                    f"deployer {wallet.address} has {balance_wei} wei on "
                    f"{spec.slug}; needs {min_balance} wei "
                    f"(shortfall {shortfall} wei)."
                ),
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script_str,
                deployment_manifest_path=None,
                deploy_stdout_tail=None,
                deploy_stderr_tail=None,
                attempted_at=attempted_at,
            )

        if not execute:
            return ChainDeploymentOutcome(
                chain=spec.slug,
                chain_id=spec.chain_id,
                deployer_address=wallet.address,
                rpc_url=rpc_url,
                balance_wei=balance_wei,
                min_balance_wei=min_balance,
                funded=True,
                status="AWAITING_HUMAN_GATE",
                detail=(
                    "deployer is funded; set KORENET_BRIDGE_DEPLOY_EXECUTE=TRUE "
                    "to invoke the LockMintBridge hardhat deploy."
                ),
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script_str,
                deployment_manifest_path=None,
                deploy_stdout_tail=None,
                deploy_stderr_tail=None,
                attempted_at=attempted_at,
            )

        if deploy_script is None or not deploy_script.exists():
            return ChainDeploymentOutcome(
                chain=spec.slug,
                chain_id=spec.chain_id,
                deployer_address=wallet.address,
                rpc_url=rpc_url,
                balance_wei=balance_wei,
                min_balance_wei=min_balance,
                funded=True,
                status="FAILED",
                detail=(
                    f"LockMintBridge deploy script not found at "
                    f"{deploy_script!s}; cannot invoke hardhat."
                ),
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script_str,
                deployment_manifest_path=None,
                deploy_stdout_tail=None,
                deploy_stderr_tail=None,
                attempted_at=attempted_at,
            )

        # Decrypt deployer PK only at deploy time, pass via subprocess env.
        try:
            deployer_pk = provisioner.decrypt_private_key(spec.slug)
        except KoreSafeProvisioningError as exc:
            return ChainDeploymentOutcome(
                chain=spec.slug,
                chain_id=spec.chain_id,
                deployer_address=wallet.address,
                rpc_url=rpc_url,
                balance_wei=balance_wei,
                min_balance_wei=min_balance,
                funded=True,
                status="FAILED",
                detail=f"deployer PK decryption failed: {exc}",
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script_str,
                deployment_manifest_path=None,
                deploy_stdout_tail=None,
                deploy_stderr_tail=None,
                attempted_at=attempted_at,
            )

        pk_hex = "0x" + deployer_pk.hex()
        manifest_path = (
            REPO_ROOT
            / "deployments"
            / "bridge_mainnet"
            / f"{spec.hardhat_network}.json"
        )
        manifest_path.parent.mkdir(parents=True, exist_ok=True)

        subproc_env = dict(self._env)
        subproc_env[spec.deployer_key_env] = pk_hex
        subproc_env[spec.rpc_env] = rpc_url
        subproc_env["BRIDGE_DEPLOYMENT_MANIFEST"] = str(manifest_path)
        subproc_env["BRIDGE_DEPLOYER_ADDRESS"] = wallet.address
        subproc_env["BRIDGE_CHAIN_ID"] = str(spec.chain_id)

        try:
            stdout_tail, stderr_tail, rc = self._subprocess_runner(
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script,
                env=subproc_env,
                cwd=BLOCKCHAIN_DIR,
            )
        finally:
            # Scrub the PK from the env map we built; shell has already
            # exited so the key is no longer live but we still don't want
            # to leak it into evidence packs.
            subproc_env[spec.deployer_key_env] = "REDACTED"
            deployer_pk = b""  # release reference
            pk_hex = ""

        if rc != 0:
            return ChainDeploymentOutcome(
                chain=spec.slug,
                chain_id=spec.chain_id,
                deployer_address=wallet.address,
                rpc_url=rpc_url,
                balance_wei=balance_wei,
                min_balance_wei=min_balance,
                funded=True,
                status="FAILED",
                detail=f"hardhat deploy exited non-zero (rc={rc}).",
                hardhat_network=spec.hardhat_network,
                deploy_script=deploy_script_str,
                deployment_manifest_path=(
                    str(manifest_path) if manifest_path.exists() else None
                ),
                deploy_stdout_tail=stdout_tail,
                deploy_stderr_tail=stderr_tail,
                attempted_at=attempted_at,
            )

        return ChainDeploymentOutcome(
            chain=spec.slug,
            chain_id=spec.chain_id,
            deployer_address=wallet.address,
            rpc_url=rpc_url,
            balance_wei=balance_wei,
            min_balance_wei=min_balance,
            funded=True,
            status="DEPLOYED",
            detail="LockMintBridge + registered WrappedAssets deployed.",
            hardhat_network=spec.hardhat_network,
            deploy_script=deploy_script_str,
            deployment_manifest_path=(
                str(manifest_path) if manifest_path.exists() else None
            ),
            deploy_stdout_tail=stdout_tail,
            deploy_stderr_tail=stderr_tail,
            attempted_at=attempted_at,
        )

    # ------------------------------------------------------------------ #
    def _probe_balance(self, rpc_url: str, address: str) -> int:
        resp = self._rpc_call(
            rpc_url,
            method="eth_getBalance",
            params=[address, "latest"],
        )
        if "error" in resp and resp["error"]:
            raise _RpcProbeError(f"eth_getBalance error: {resp['error']}")
        result = resp.get("result")
        if not isinstance(result, str) or not result.startswith("0x"):
            raise _RpcProbeError(f"eth_getBalance result malformed: {result!r}")
        try:
            return int(result, 16)
        except ValueError as exc:
            raise _RpcProbeError(f"eth_getBalance hex parse: {exc}") from exc

    # ------------------------------------------------------------------ #
    def _resolve_rpc_url(self, spec: BridgeChainSpec) -> str:
        return self._env.get(spec.rpc_env, "").strip() or spec.default_rpc

    def _resolve_min_balance(self, spec: BridgeChainSpec) -> int:
        raw = self._env.get(spec.min_balance_wei_env, "").strip()
        if not raw:
            return spec.default_min_balance_wei
        try:
            return int(raw)
        except ValueError:
            logger.warning(
                "bridge_deploy: %s has non-integer value %r; using default %d",
                spec.min_balance_wei_env,
                raw,
                spec.default_min_balance_wei,
            )
            return spec.default_min_balance_wei

    def _resolve_deploy_script(self) -> Optional[Path]:
        if self._deploy_script is not None:
            return self._deploy_script
        candidate = BLOCKCHAIN_DIR / "scripts" / "deploy-lockmint-bridge.js"
        return candidate if candidate.exists() else None

    def _not_provisioned_outcome(
        self, spec: BridgeChainSpec, *, detail: str
    ) -> ChainDeploymentOutcome:
        return ChainDeploymentOutcome(
            chain=spec.slug,
            chain_id=spec.chain_id,
            deployer_address="",
            rpc_url=self._resolve_rpc_url(spec),
            balance_wei=0,
            min_balance_wei=self._resolve_min_balance(spec),
            funded=False,
            status="FAILED",
            detail=detail,
            hardhat_network=spec.hardhat_network,
            deploy_script=(
                str(self._resolve_deploy_script())
                if self._resolve_deploy_script()
                else None
            ),
            deployment_manifest_path=None,
            deploy_stdout_tail=None,
            deploy_stderr_tail=None,
            attempted_at=utcnow(),
        )


# --------------------------------------------------------------------------- #
# RPC + subprocess helpers (seam-friendly for tests)                          #
# --------------------------------------------------------------------------- #
class _RpcProbeError(RuntimeError):
    pass


def _json_rpc_call(
    rpc_url: str, *, method: str, params: List[Any], timeout: float = 12.0
) -> Dict[str, Any]:
    """Minimal stdlib-only JSON-RPC client.

    Keeps the orchestrator free of external HTTP libraries.  The test
    suite injects an in-memory ``rpc_call`` instead of patching urllib.
    """
    payload = {
        "id": uuid.uuid4().hex,
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        rpc_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise _RpcProbeError(f"RPC {method} transport error: {exc!r}") from exc
    try:
        return json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise _RpcProbeError(f"RPC {method} invalid JSON body") from exc


def _run_hardhat_deploy(
    *,
    hardhat_network: str,
    deploy_script: Path,
    env: Dict[str, str],
    cwd: Path,
) -> Tuple[str, str, int]:
    """Default subprocess runner — real `npx hardhat run` invocation.

    Tests swap this out for an in-memory fake so no node/npx binary or
    live mainnet RPC is touched.
    """
    cmd = [
        "npx",
        "hardhat",
        "run",
        str(deploy_script),
        "--network",
        hardhat_network,
    ]
    proc = subprocess.run(
        cmd,
        env=env,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=int(env.get("KORENET_BRIDGE_DEPLOY_TIMEOUT_SECS", "900")),
    )
    return (proc.stdout[-4096:], proc.stderr[-4096:], proc.returncode)
