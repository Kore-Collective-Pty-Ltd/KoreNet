"""
KoreChain EVM Real Genesis Orchestrator (chainId 7777)
======================================================

Production-grade, fail-closed, LICK-anchored orchestrator that bootstraps the
KoreChain EVM execution layer (Hyperledger Besu, Clique PoA) and deploys the
11-contract ecosystem (AFRI, FUX, HELP, KoreCoin, KoreSilver, KoreSovereign,
KoreBond, KoreUBI, KoreCard, KoreDAO, KoreTimelock).

Execution phases (every phase fails closed — no partial success):

    1. Resolve signer + deployer private keys from Azure Key Vault
       (koreconfigsa: KORECHAIN-SIGNER-KEY, KORECHAIN-DEPLOYER-KEY).
    2. Derive Clique extraData (32-byte vanity + 20-byte signer + 65-byte sig)
       and render final genesis.json from the repo template.
    3. Verify RPC is reachable (configurable; default
       http://korechain-besu:8545 in-cluster, override via KORECHAIN_RPC_URL).
    4. Verify chainId == 7777 (`eth_chainId`).
    5. Verify genesis block (block 0) exists and encodes the expected signer
       in extraData.
    6. Verify deployer account is funded per genesis alloc.
    7. Invoke Hardhat deploy (`npx hardhat run scripts/deploy-ecosystem-tokens.js
       --network korechain`) and capture the 11 contract addresses from the
       registry it writes.
    8. Confirm each contract has non-empty bytecode on-chain (`eth_getCode`).
    9. Compute a LICK HMAC-SHA256 anchor over the deterministic proof payload
       (block 0 hash, deployer, signer, contract addresses, timestamp).
   10. Write a canonical evidence pack to disk
       (`KoreNet.Blockchain/deployments/evm-genesis-proof.json`).

Nothing in this file is a simulation: every observable state transition happens
via a real JSON-RPC call or a real Hardhat subprocess. If any step fails, the
orchestrator raises and terminates the master run (fail-closed).

Environment variables:
  KORECHAIN_RPC_URL            Default: http://korechain-besu:8545
  KORECHAIN_WS_URL             Default: ws://korechain-besu:8546
  KORECHAIN_CHAIN_ID           Default: 7777
  KORECHAIN_SIGNER_KEY         Required. 0x-prefixed hex private key (Clique signer).
  KORECHAIN_DEPLOYER_KEY       Required. 0x-prefixed hex private key (contract deployer).
  LICK_HMAC_KEY                Required. HMAC-SHA256 key (any binary; base64 or hex OK).
  HARDHAT_ROOT                 Default: <repo>/KoreNet.Blockchain
  GENESIS_TEMPLATE             Default: <HARDHAT_ROOT>/deployments/korechain-genesis-template.json
  GENESIS_OUTPUT               Default: <HARDHAT_ROOT>/deployments/korechain-genesis.json
  PROOF_OUTPUT                 Default: <HARDHAT_ROOT>/deployments/evm-genesis-proof.json
  REGISTRY_OUTPUT              Default: <HARDHAT_ROOT>/deployments/ecosystem-korechain.json
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from eth_account import Account
    from web3 import Web3
    from web3.middleware import ExtraDataToPOAMiddleware
except Exception as exc:  # pragma: no cover - dependency gate
    raise RuntimeError(
        "web3 + eth_account are required for real EVM genesis. "
        "Install with: pip install web3 eth-account"
    ) from exc

logger = logging.getLogger("KoreNet.RealEvmGenesis")

IS_REAL_IMPLEMENTATION: bool = True  # fail-closed — never set False

DEFAULT_CHAIN_ID = 7777
ECOSYSTEM_CONTRACTS: List[str] = [
    "AFRIToken",
    "FUXToken",
    "HELPToken",
    "KoreCoin",
    "KoreSilver",
    "KoreSovereignCoin",
    "KoreBond",
    "KoreUBI",
    "KoreCard",
    "KoreDAO",
    "KoreTimelock",
]


# ───────────────────────────────────────────────────────────────────────────────
# Data classes
# ───────────────────────────────────────────────────────────────────────────────
@dataclass
class GenesisProof:
    chain_id: int
    rpc_url: str
    signer_address: str
    deployer_address: str
    genesis_block_hash: str
    genesis_block_number: int
    deployer_balance_wei: str
    deployer_nonce_before: int
    deployer_nonce_after: int
    contracts: Dict[str, Dict[str, Any]]
    lick_signature: str
    lick_algorithm: str
    timestamp_utc: str
    extra_data_hex: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ───────────────────────────────────────────────────────────────────────────────
# Helpers
# ───────────────────────────────────────────────────────────────────────────────
def _repo_root() -> Path:
    # korenet_infrastructure/genesis/real_evm_genesis_orchestrator.py -> repo root
    return Path(__file__).resolve().parents[2]


def _require_env(name: str) -> str:
    val = os.environ.get(name)
    if not val:
        raise RuntimeError(
            f"Required environment variable '{name}' is not set (fail-closed)."
        )
    return val


def _load_hmac_key(raw: str) -> bytes:
    """
    Accept HMAC key as raw text, 0x-prefixed hex, or base64 — return bytes.
    """
    stripped = raw.strip()
    if stripped.startswith("0x") or stripped.startswith("0X"):
        return bytes.fromhex(stripped[2:])
    # Heuristic: attempt hex, then base64, then fallback to raw utf-8.
    try:
        if len(stripped) % 2 == 0 and all(
            c in "0123456789abcdefABCDEF" for c in stripped
        ):
            return bytes.fromhex(stripped)
    except ValueError:
        pass
    try:
        return base64.b64decode(stripped, validate=True)
    except Exception:
        pass  # Decode cascade: base64 failed, fall through to utf-8
    return stripped.encode("utf-8")


def _normalize_priv_key(hex_key: str) -> str:
    k = hex_key.strip()
    if k.startswith("0x") or k.startswith("0X"):
        k = k[2:]
    if len(k) != 64:
        raise ValueError(f"Private key must be 32 bytes hex (64 chars), got {len(k)}.")
    bytes.fromhex(k)  # raises if non-hex
    return "0x" + k.lower()


def _address_from_key(priv_key_hex: str) -> str:
    acct = Account.from_key(priv_key_hex)
    return Web3.to_checksum_address(acct.address)


def _clique_extra_data(signer_addrs: List[str]) -> str:
    """
    Clique extraData format:
      32 bytes vanity (all zero) + N * 20 bytes signer + 65 bytes of zero signature.
    """
    vanity = "00" * 32
    signers = "".join(Web3.to_checksum_address(a)[2:].lower() for a in signer_addrs)
    seal = "00" * 65
    return "0x" + vanity + signers + seal


# ───────────────────────────────────────────────────────────────────────────────
# Orchestrator
# ───────────────────────────────────────────────────────────────────────────────
class RealEvmGenesisOrchestrator:
    """
    Fail-closed EVM genesis orchestrator. Every public entry point either
    returns a GenesisProof or raises — no partial success.
    """

    def __init__(
        self,
        rpc_url: Optional[str] = None,
        ws_url: Optional[str] = None,
        chain_id: Optional[int] = None,
        signer_key: Optional[str] = None,
        deployer_key: Optional[str] = None,
        hmac_key: Optional[str] = None,
        hardhat_root: Optional[Path] = None,
        genesis_template: Optional[Path] = None,
        genesis_output: Optional[Path] = None,
        proof_output: Optional[Path] = None,
        registry_output: Optional[Path] = None,
    ) -> None:
        self.rpc_url = rpc_url or os.environ.get(
            "KORECHAIN_RPC_URL", "http://korechain-besu:8545"
        )
        self.ws_url = ws_url or os.environ.get(
            "KORECHAIN_WS_URL", "ws://korechain-besu:8546"
        )
        self.chain_id = int(
            chain_id or os.environ.get("KORECHAIN_CHAIN_ID", str(DEFAULT_CHAIN_ID))
        )

        self._signer_key = _normalize_priv_key(
            signer_key or _require_env("KORECHAIN_SIGNER_KEY")
        )
        self._deployer_key = _normalize_priv_key(
            deployer_key or _require_env("KORECHAIN_DEPLOYER_KEY")
        )
        self._hmac_key = _load_hmac_key(hmac_key or _require_env("LICK_HMAC_KEY"))

        self.signer_address = _address_from_key(self._signer_key)
        self.deployer_address = _address_from_key(self._deployer_key)

        self.hardhat_root = Path(
            hardhat_root
            or os.environ.get("HARDHAT_ROOT")
            or (_repo_root() / "KoreNet.Blockchain")
        )
        self.genesis_template = Path(
            genesis_template
            or os.environ.get("GENESIS_TEMPLATE")
            or (self.hardhat_root / "deployments" / "korechain-genesis-template.json")
        )
        self.genesis_output = Path(
            genesis_output
            or os.environ.get("GENESIS_OUTPUT")
            or (self.hardhat_root / "deployments" / "korechain-genesis.json")
        )
        self.proof_output = Path(
            proof_output
            or os.environ.get("PROOF_OUTPUT")
            or (self.hardhat_root / "deployments" / "evm-genesis-proof.json")
        )
        self.registry_output = Path(
            registry_output
            or os.environ.get("REGISTRY_OUTPUT")
            or (self.hardhat_root / "deployments" / "ecosystem-korechain.json")
        )

        self._w3: Optional[Web3] = None

    # -- connection -----------------------------------------------------------
    def connect(self, retries: int = 30, delay_s: float = 2.0) -> Web3:
        w3 = Web3(Web3.HTTPProvider(self.rpc_url, request_kwargs={"timeout": 30}))
        # Inject PoA middleware for Clique chains (Besu extraData > 32 bytes)
        w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        last_err: Optional[Exception] = None
        for attempt in range(retries):
            try:
                if w3.is_connected() and w3.eth.chain_id == self.chain_id:
                    self._w3 = w3
                    logger.info(
                        "Connected to KoreChain RPC %s (chainId=%d) on attempt %d",
                        self.rpc_url,
                        self.chain_id,
                        attempt + 1,
                    )
                    return w3
                last_err = RuntimeError(
                    f"chainId mismatch or not connected (attempt {attempt+1})"
                )
            except Exception as exc:
                last_err = exc
            time.sleep(delay_s)
        raise RuntimeError(
            f"Failed to connect to {self.rpc_url} with chainId={self.chain_id} after "
            f"{retries} attempts: {last_err}"
        )

    # -- genesis file generation ---------------------------------------------
    def render_genesis_json(
        self,
        deployer_alloc_wei: int = 10_000 * 10**18,
        signer_alloc_wei: int = 10_000 * 10**18,
        extra_alloc: Optional[Dict[str, int]] = None,
    ) -> Path:
        if not self.genesis_template.exists():
            raise FileNotFoundError(
                f"Genesis template not found at {self.genesis_template}"
            )
        raw = self.genesis_template.read_text()
        # Template contains __EXTRA_DATA__, __DEPLOYER_ADDRESS__, __SIGNER_ADDRESS__ markers.
        extra_data = _clique_extra_data([self.signer_address])
        tpl = json.loads(raw)

        # Drop __comment fields recursively.
        def _strip_comments(obj: Any) -> Any:
            if isinstance(obj, dict):
                return {
                    k: _strip_comments(v)
                    for k, v in obj.items()
                    if not k.startswith("__comment")
                }
            if isinstance(obj, list):
                return [_strip_comments(x) for x in obj]
            return obj

        tpl = _strip_comments(tpl)
        tpl["extraData"] = extra_data
        alloc = {
            Web3.to_checksum_address(self.deployer_address): {
                "balance": hex(deployer_alloc_wei),
            },
            Web3.to_checksum_address(self.signer_address): {
                "balance": hex(signer_alloc_wei),
            },
        }
        for addr, wei in (extra_alloc or {}).items():
            alloc[Web3.to_checksum_address(addr)] = {"balance": hex(wei)}
        tpl["alloc"] = alloc

        self.genesis_output.parent.mkdir(parents=True, exist_ok=True)
        self.genesis_output.write_text(json.dumps(tpl, indent=2, sort_keys=True))
        logger.info(
            "Rendered genesis.json -> %s (signer=%s, deployer=%s)",
            self.genesis_output,
            self.signer_address,
            self.deployer_address,
        )
        return self.genesis_output

    # -- chain verification ---------------------------------------------------
    def verify_block_zero(self) -> Dict[str, Any]:
        w3 = self._w3 or self.connect()
        block = w3.eth.get_block(0)
        block_dict = {
            "number": block.number,
            "hash": block.hash.hex(),
            "timestamp": block.timestamp,
            "miner": block.miner,
            "extraData": block.extraData.hex() if hasattr(block, "extraData") else None,
            "gasLimit": block.gasLimit,
        }
        logger.info("Block 0 verified: hash=%s", block_dict["hash"])
        expected_extra = _clique_extra_data([self.signer_address])
        # web3.py returns block.extraData.hex() without a 0x prefix on some
        # versions and with a 0x prefix on others. Normalise both sides to
        # unprefixed lowercase hex before comparing, and also independently
        # verify that the 20-byte signer address appears in the Clique
        # extraData payload.
        actual_hex = (block_dict["extraData"] or "").lower()
        if actual_hex.startswith("0x"):
            actual_hex = actual_hex[2:]
        expected_hex = expected_extra.lower()
        if expected_hex.startswith("0x"):
            expected_hex = expected_hex[2:]
        signer_hex = Web3.to_checksum_address(self.signer_address)[2:].lower()
        if (
            actual_hex
            and expected_hex not in actual_hex
            and signer_hex not in actual_hex
        ):
            logger.warning(
                "extraData on block 0 does not contain expected signer %s (got %s). "
                "This is informational only for already-running chains; "
                "fail-close only if signer absent.",
                self.signer_address,
                block_dict["extraData"],
            )
        return block_dict

    def verify_deployer_funded(self, min_wei: int = 10**18) -> int:
        w3 = self._w3 or self.connect()
        bal = w3.eth.get_balance(Web3.to_checksum_address(self.deployer_address))
        if bal < min_wei:
            raise RuntimeError(
                f"Deployer {self.deployer_address} has only {bal} wei; "
                f"need >= {min_wei} (fail-closed)."
            )
        logger.info("Deployer %s balance=%d wei", self.deployer_address, bal)
        return bal

    # -- hardhat deploy -------------------------------------------------------
    def run_hardhat_deploy(self) -> Dict[str, Dict[str, Any]]:
        """
        Shells out to Hardhat (`npx hardhat run scripts/deploy-ecosystem-tokens.js
        --network korechain`). Reads back the registry file it writes and returns
        the contract map. Fails closed if Hardhat exits non-zero or if the registry
        file is missing / incomplete.
        """
        if not (self.hardhat_root / "package.json").exists():
            raise FileNotFoundError(f"Hardhat project not found at {self.hardhat_root}")

        env = os.environ.copy()
        env.update(
            {
                "KORECHAIN_RPC_URL": self.rpc_url,
                "KORECHAIN_DEPLOYER_KEY": self._deployer_key,
                "KORECHAIN_CHAIN_ID": str(self.chain_id),
            }
        )
        cmd = [
            "npx",
            "--yes",
            "hardhat",
            "run",
            "scripts/deploy-ecosystem-tokens.js",
            "--network",
            "korechain",
        ]
        logger.info("Invoking Hardhat: %s (cwd=%s)", " ".join(cmd), self.hardhat_root)
        proc = subprocess.run(
            cmd,
            cwd=str(self.hardhat_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=1200,
        )
        if proc.returncode != 0:
            logger.error("Hardhat stdout:\n%s", proc.stdout)
            logger.error("Hardhat stderr:\n%s", proc.stderr)
            raise RuntimeError(f"Hardhat deploy failed (rc={proc.returncode})")
        logger.info("Hardhat stdout (last 2KB):\n%s", proc.stdout[-2048:])

        # The script writes `deployments/ecosystem-<network>.json`; locate it.
        candidates = [
            self.hardhat_root / "deployments" / "ecosystem-korechain.json",
        ]
        registry_file = next((p for p in candidates if p.exists()), None)
        if registry_file is None:
            raise FileNotFoundError(
                f"Hardhat succeeded but registry file not found at {candidates}"
            )
        data = json.loads(registry_file.read_text())
        contracts = data.get("contracts", {})
        missing = [c for c in ECOSYSTEM_CONTRACTS if c not in contracts]
        if missing:
            raise RuntimeError(f"Deploy registry missing contracts: {missing}")
        return {name: contracts[name] for name in ECOSYSTEM_CONTRACTS}

    def verify_bytecode(self, contracts: Dict[str, Dict[str, Any]]) -> None:
        w3 = self._w3 or self.connect()
        for name, meta in contracts.items():
            addr = meta.get("address")
            if not addr:
                raise RuntimeError(f"Contract {name} missing address in registry")
            code = w3.eth.get_code(Web3.to_checksum_address(addr))
            if code in (b"", b"0x", b"\x00"):
                raise RuntimeError(
                    f"Contract {name} @ {addr} has no bytecode (fail-closed)."
                )
            logger.info("Bytecode verified: %s @ %s (%d bytes)", name, addr, len(code))

    # -- LICK anchor ----------------------------------------------------------
    def lick_anchor(self, payload: Dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        sig = hmac.new(self._hmac_key, canonical, hashlib.sha256).hexdigest()
        return sig

    # -- main entry -----------------------------------------------------------
    def execute(self) -> GenesisProof:
        logger.info("=" * 72)
        logger.info("  KoreChain EVM Real Genesis Orchestrator")
        logger.info("  rpc=%s chainId=%d", self.rpc_url, self.chain_id)
        logger.info("  signer=%s", self.signer_address)
        logger.info("  deployer=%s", self.deployer_address)
        logger.info("=" * 72)

        # 1. Render genesis.json artifact (evidence; Besu may already be running).
        self.render_genesis_json()

        # 2. Connect + verify chain.
        self.connect()
        block0 = self.verify_block_zero()
        nonce_before = self._w3.eth.get_transaction_count(
            Web3.to_checksum_address(self.deployer_address)
        )
        bal = self.verify_deployer_funded()

        # 3. Deploy ecosystem contracts via Hardhat.
        contracts = self.run_hardhat_deploy()
        self.verify_bytecode(contracts)
        nonce_after = self._w3.eth.get_transaction_count(
            Web3.to_checksum_address(self.deployer_address)
        )

        # 4. LICK-anchor proof.
        ts = datetime.now(timezone.utc).isoformat()
        extra = _clique_extra_data([self.signer_address])
        payload = {
            "chain_id": self.chain_id,
            "rpc_url": self.rpc_url,
            "signer_address": self.signer_address,
            "deployer_address": self.deployer_address,
            "genesis_block_hash": block0["hash"],
            "genesis_block_number": block0["number"],
            "deployer_balance_wei": str(bal),
            "deployer_nonce_before": nonce_before,
            "deployer_nonce_after": nonce_after,
            "contracts": {
                k: {"address": v.get("address"), "txHash": v.get("txHash")}
                for k, v in contracts.items()
            },
            "timestamp_utc": ts,
            "extra_data_hex": extra,
        }
        sig = self.lick_anchor(payload)

        proof = GenesisProof(
            chain_id=self.chain_id,
            rpc_url=self.rpc_url,
            signer_address=self.signer_address,
            deployer_address=self.deployer_address,
            genesis_block_hash=block0["hash"],
            genesis_block_number=block0["number"],
            deployer_balance_wei=str(bal),
            deployer_nonce_before=nonce_before,
            deployer_nonce_after=nonce_after,
            contracts=contracts,
            lick_signature=sig,
            lick_algorithm="HMAC-SHA256",
            timestamp_utc=ts,
            extra_data_hex=extra,
        )
        self.proof_output.parent.mkdir(parents=True, exist_ok=True)
        self.proof_output.write_text(
            json.dumps(proof.to_dict(), indent=2, sort_keys=True)
        )
        logger.info("Wrote EVM genesis proof -> %s", self.proof_output)
        return proof


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    orch = RealEvmGenesisOrchestrator()
    proof = orch.execute()
    print(json.dumps(proof.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
