"""Ecosystem mainnet deployer (PR-6).

Drives real, fail-closed deploys of the full KoreNet ecosystem contract set
(AFRI / FUX / HELP / KoreCoin / KoreSilver / KoreSovereign / KoreStable /
PMIR / KorePaymentMirror / KoreBond / KoreUBI / KoreCard / KoreTimelock /
KoreDAO) to every public mainnet declared in deployments/mainnet-networks.json.

Design:

  * one hardhat child-process per chain (hardhat binds to exactly one
    --network per run) to guarantee no cross-chain state leakage,
  * per-chain preflight in the deploy script itself: eth_chainId match,
    deployer balance ≥ expected_min_balance_wei (see JSON manifest),
    post-deploy eth_getCode non-empty for every address,
  * per-chain manifest written to deployments/mainnet/<slug>.json by the
    hardhat script; this orchestrator re-reads every manifest, canonical-JSON
    encodes the full set, hash-chains per-chain entries, LICK-HMAC-SHA256
    signs the envelope, and writes the composite proof pack to
    deployments/ecosystem-mainnet-deploy-proof.json.
  * fail-closed: IS_REAL_IMPLEMENTATION=True; any chain with enabled=true
    and a missing deployer key aborts the whole orchestrator. No skipping.

Tron is non-EVM. The manifest flags it with toolchain=tronbox and the
orchestrator invokes the tronbox deploy step instead of hardhat when the
toolchain flag is present.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.EcosystemMainnetDeployer")

IS_REAL_IMPLEMENTATION: bool = True

# Repository root (relative to this file).
REPO_ROOT = Path(__file__).resolve().parents[2]
BLOCKCHAIN_DIR = REPO_ROOT / "KoreNet.Blockchain"
DEFAULT_MANIFEST = REPO_ROOT / "deployments" / "mainnet-networks.json"
DEFAULT_OUT_DIR = REPO_ROOT / "deployments"
DEPLOY_SCRIPT = BLOCKCHAIN_DIR / "scripts" / "deploy-ecosystem-multichain.js"


# ── crypto helpers (shared with modules/_base.py) ──────────────────────────
def _canonical_json(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _resolve_lick_hmac_key() -> bytes:
    raw = os.environ.get("LICK_HMAC_KEY")
    if not raw:
        raise RuntimeError(
            "LICK_HMAC_KEY env var is required for ecosystem mainnet deploy "
            "(fail-closed)."
        )
    stripped = raw.strip()
    if stripped.startswith("0x"):
        return bytes.fromhex(stripped[2:])
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


def _lick_sign(payload_bytes: bytes, key: bytes) -> str:
    return hmac.new(key, payload_bytes, hashlib.sha256).hexdigest()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── dataclasses ────────────────────────────────────────────────────────────
@dataclass
class ChainSpec:
    slug: str
    hardhat_network: str
    chain_id: int
    display_name: str
    kind: str
    native_symbol: str
    deployer_key_env: str
    rpc_url_env: str
    default_rpc_url: str
    explorer_url: str
    etherscan_api_key_env: Optional[str] = None
    expected_min_balance_wei: str = "0"
    enabled: bool = True
    toolchain: str = "hardhat"
    tronbox_config: Optional[str] = None
    deploy_script: Optional[str] = None


@dataclass
class ChainDeployResult:
    slug: str
    status: str  # "deployed" | "skipped_disabled"
    chain_id: int
    hardhat_network: str
    started_at: str
    finished_at: str
    manifest_path: str
    manifest_sha256: str
    manifest: Dict[str, Any] = field(default_factory=dict)


# ── orchestrator ───────────────────────────────────────────────────────────
class EcosystemMainnetDeployer:
    """Deploy the full ecosystem contract set to every enabled mainnet."""

    SPEC_VERSION: str = "1"

    def __init__(
        self,
        manifest_path: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise RuntimeError(
                "EcosystemMainnetDeployer: IS_REAL_IMPLEMENTATION=False "
                "(fail-closed)."
            )
        self.manifest_path = Path(manifest_path or DEFAULT_MANIFEST)
        if not self.manifest_path.exists():
            raise RuntimeError(
                f"Mainnet manifest not found at {self.manifest_path} " "(fail-closed)."
            )
        self.output_dir = Path(output_dir or DEFAULT_OUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "mainnet").mkdir(parents=True, exist_ok=True)

    # ── loaders ────────────────────────────────────────────────────────────
    def _load_chains(self) -> List[ChainSpec]:
        raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        chains: List[ChainSpec] = []
        for entry in raw.get("networks", []):
            chains.append(ChainSpec(**entry))
        if not chains:
            raise RuntimeError(
                f"{self.manifest_path}: no networks defined (fail-closed)."
            )
        return chains

    # ── deploy actions ────────────────────────────────────────────────────
    def _validate_key_present(self, chain: ChainSpec) -> None:
        if not chain.enabled:
            return
        key = os.environ.get(chain.deployer_key_env)
        if not key:
            raise RuntimeError(
                f"{chain.slug}: {chain.deployer_key_env} is not set and "
                "enabled=true. Refusing to run ecosystem mainnet deploy "
                "(fail-closed). Either provide the key or flip enabled=false "
                "in the manifest."
            )

    def _deploy_hardhat(self, chain: ChainSpec) -> Dict[str, Any]:
        env = os.environ.copy()
        env["KORENET_CHAIN_SLUG"] = chain.slug
        env["KORENET_EXPECTED_CHAIN_ID"] = str(chain.chain_id)
        env["KORENET_EXPECTED_MIN_BALANCE_WEI"] = chain.expected_min_balance_wei
        # Chain-specific deployer key must already be set by caller env.
        cmd = [
            "npx",
            "hardhat",
            "--network",
            chain.hardhat_network,
            "run",
            "scripts/deploy-ecosystem-multichain.js",
        ]
        logger.info(
            "▶ deploy %s (chainId=%d) via hardhat",
            chain.slug,
            chain.chain_id,
        )
        result = subprocess.run(
            cmd,
            cwd=str(BLOCKCHAIN_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=int(os.environ.get("KORENET_DEPLOY_TIMEOUT_SEC", "1800")),
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"{chain.slug}: hardhat deploy failed "
                f"(rc={result.returncode}).\nstdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}"
            )
        manifest_path = self.output_dir / "mainnet" / f"{chain.slug}.json"
        if not manifest_path.exists():
            raise RuntimeError(
                f"{chain.slug}: deploy reported success but no manifest at "
                f"{manifest_path} (fail-closed)."
            )
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    def _deploy_tronbox(self, chain: ChainSpec) -> Dict[str, Any]:
        cfg = chain.tronbox_config or "KoreNet.Blockchain/tronbox.js"
        cfg_path = REPO_ROOT / cfg
        if not cfg_path.exists():
            raise RuntimeError(
                f"{chain.slug}: tronbox config missing at {cfg_path} "
                "(fail-closed). See the PR-6 PR description for the "
                "tronbox.js template."
            )
        cmd = [
            "npx",
            "tronbox",
            "migrate",
            "--network",
            chain.hardhat_network,
            "--reset",
            "-f",
            str(cfg_path),
        ]
        logger.info("▶ deploy %s via tronbox", chain.slug)
        result = subprocess.run(
            cmd,
            cwd=str(BLOCKCHAIN_DIR),
            env=os.environ.copy(),
            capture_output=True,
            text=True,
            timeout=int(os.environ.get("KORENET_DEPLOY_TIMEOUT_SEC", "1800")),
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"{chain.slug}: tronbox deploy failed (rc={result.returncode})."
                f"\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )
        manifest_path = self.output_dir / "mainnet" / f"{chain.slug}.json"
        if not manifest_path.exists():
            raise RuntimeError(
                f"{chain.slug}: tronbox reported success but no manifest at "
                f"{manifest_path} (fail-closed)."
            )
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    def _run_single_chain(self, chain: ChainSpec) -> ChainDeployResult:
        started = _utcnow()
        if not chain.enabled:
            skip_manifest = {
                "chain_slug": chain.slug,
                "chain_id": chain.chain_id,
                "enabled": False,
                "reason": "skipped_disabled_in_manifest",
            }
            manifest_path = self.output_dir / "mainnet" / f"{chain.slug}.json"
            manifest_path.write_text(
                json.dumps(skip_manifest, sort_keys=True, indent=2),
                encoding="utf-8",
            )
            return ChainDeployResult(
                slug=chain.slug,
                status="skipped_disabled",
                chain_id=chain.chain_id,
                hardhat_network=chain.hardhat_network,
                started_at=started,
                finished_at=_utcnow(),
                manifest_path=str(manifest_path),
                manifest_sha256=_sha256_hex(_canonical_json(skip_manifest)),
                manifest=skip_manifest,
            )
        self._validate_key_present(chain)
        if chain.toolchain == "tronbox":
            manifest = self._deploy_tronbox(chain)
        else:
            manifest = self._deploy_hardhat(chain)
        manifest_path = self.output_dir / "mainnet" / f"{chain.slug}.json"
        return ChainDeployResult(
            slug=chain.slug,
            status="deployed",
            chain_id=chain.chain_id,
            hardhat_network=chain.hardhat_network,
            started_at=started,
            finished_at=_utcnow(),
            manifest_path=str(manifest_path),
            manifest_sha256=_sha256_hex(_canonical_json(manifest)),
            manifest=manifest,
        )

    # ── public API ─────────────────────────────────────────────────────────
    def execute(self) -> Dict[str, Any]:
        key = _resolve_lick_hmac_key()
        chains = self._load_chains()
        started = _utcnow()

        # Preflight validation for every enabled chain BEFORE any deploy so we
        # fail fast on missing keys rather than half-way through.
        for chain in chains:
            self._validate_key_present(chain)

        results: List[ChainDeployResult] = []
        for chain in chains:
            results.append(self._run_single_chain(chain))

        # Hash-chain per-chain manifest sha256s.
        prev = "0" * 64
        chained: List[Dict[str, Any]] = []
        for r in results:
            body = {
                "slug": r.slug,
                "chain_id": r.chain_id,
                "status": r.status,
                "started_at": r.started_at,
                "finished_at": r.finished_at,
                "manifest_sha256": r.manifest_sha256,
                "prev_hash": prev,
                "seq": len(chained),
            }
            posting_hash = _sha256_hex(_canonical_json(body))
            chained.append({**body, "posting_hash": posting_hash})
            prev = posting_hash

        composite_root = _sha256_hex(
            _canonical_json(sorted(r.manifest_sha256 for r in results))
        )
        envelope = {
            "spec_version": self.SPEC_VERSION,
            "started_at": started,
            "finished_at": _utcnow(),
            "manifest_path": str(self.manifest_path),
            "output_dir": str(self.output_dir),
            "chain_count": len(results),
            "chain_count_deployed": sum(1 for r in results if r.status == "deployed"),
            "chain_count_skipped": sum(
                1 for r in results if r.status == "skipped_disabled"
            ),
            "composite_state_root_sha256": composite_root,
            "chain_chain": chained,
            "chains": [asdict(r) for r in results],
        }
        envelope_bytes = _canonical_json(envelope)
        sig = _lick_sign(envelope_bytes, key)

        proof_path = self.output_dir / "ecosystem-mainnet-deploy-proof.json"
        proof_path.write_text(
            json.dumps(
                {
                    "envelope": envelope,
                    "lick_signature_hmac_sha256": sig,
                    "lick_signature_of": "envelope",
                },
                sort_keys=True,
                indent=2,
            ),
            encoding="utf-8",
        )
        logger.info(
            "✔ ecosystem mainnet deploy proof pack written to %s "
            "(composite_root=%s)",
            proof_path,
            composite_root,
        )
        return {
            "composite_state_root_sha256": composite_root,
            "lick_signature_sha256": sig,
            "evidence_path": str(proof_path),
            "envelope": envelope,
        }


if __name__ == "__main__":  # pragma: no cover
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    EcosystemMainnetDeployer().execute()
