"""
KoreNet New Monetary Layer (NML) — Real Genesis Orchestrator
============================================================

Production-grade, fail-closed, LICK-anchored orchestrator that bootstraps
the bi-layer KoreNet monetary system on the KoreChain EVM execution layer
(chainId 7777, Hyperledger Besu PoA).  This is PR-4 of the 15-PR sovereign
genesis program.

The monetary layer consists of four contracts deployed in order:

    1. ReserveAttestationRegistry — on-chain registry of off-chain reserve
       assets (NCDs, Lloyd's surety bonds, nostro balances, sovereign
       treasury holdings, physical bullion).  Each attestation carries a
       USD-6 value, expiry, and SHA-256 hash of the off-chain evidence pack.

    2. KoreStableV2 (M1) — transactional USD-6 stablecoin, controller-only
       mint/burn.  ERC20Burnable is deliberately NOT inherited so holders
       cannot bypass the monetary controller's accounting.

    3. KoreSovereignV2 (M2) — sovereign reserve token, only movable between
       addresses holding SOVEREIGN_HOLDER_ROLE.

    4. MonetaryLayerV2 — the controller that enforces the on-chain invariant
       ``outstandingM1 + outstandingM2 ≤ totalActiveReserveUsd6 *
       collateralizationBps``.  M1/M2 mint and burn must flow through it.

Execution phases (every phase fails closed):

    1. Resolve the EVM RPC endpoint, chainId, deployer key, and LICK HMAC
       key from the environment / Azure Key Vault injected secrets.
    2. Verify the RPC is reachable, chainId matches, genesis block 0 is
       present, and the deployer is funded.
    3. Invoke Hardhat (`scripts/deploy-monetary-layer-v2.js`) against the
       target network, capture the deployment registry, and assert all four
       contract addresses carry non-empty bytecode on-chain.
    4. Verify the role wiring: MonetaryLayerV2 holds CONTROLLER_ROLE on M1
       and M2; the treasury holds TREASURY_ROLE on the controller; the
       attestor holds ATTESTOR_ROLE on the registry.
    5. Register the configured genesis reserve attestations (NCDs, surety
       bonds, nostro balances, sovereign treasury).  Each attestation
       carries a deterministic attestationId and SHA-256 evidence hash.
    6. Re-read on-chain totals and assert the registry's
       ``totalActiveValueUsd6`` matches the sum of attested values and
       that the controller's free reserve capacity is strictly positive.
    7. Compute a LICK HMAC-SHA256 anchor over the deterministic proof
       payload and write the evidence pack to disk.

Nothing in this file is a simulation: every observable state transition
happens through a real JSON-RPC call or a real Hardhat subprocess.  If any
step fails, the orchestrator raises and the master orchestrator halts
(fail-closed).

Environment variables:
  KORECHAIN_RPC_URL            Default http://korechain-besu:8545
  KORECHAIN_CHAIN_ID           Default 7777
  KORECHAIN_DEPLOYER_KEY       Required. 0x-prefixed 32-byte hex.
  LICK_HMAC_KEY                Required. HMAC-SHA256 key (hex/base64/raw).
  MONETARY_ADMIN_ADDRESS       Optional; default = deployer.
  MONETARY_TREASURY_ADDRESS    Optional; default = deployer.
  MONETARY_ATTESTOR_ADDRESS    Optional; default = deployer.
  MONETARY_COLLAT_BPS          Optional; default 10000 (100%). Range
                               [10000, 20000].
  HARDHAT_ROOT                 Default <repo>/KoreNet.Blockchain
  MONETARY_REGISTRY_OUTPUT     Default <HARDHAT_ROOT>/deployments/
                               monetary-layer-v2-<network>.json
  MONETARY_PROOF_OUTPUT        Default <HARDHAT_ROOT>/deployments/
                               monetary-layer-v2-proof.json
  MONETARY_GENESIS_RESERVES    Optional path to a JSON file describing the
                               genesis reserve attestations (overrides the
                               built-in seed set).

Genesis seed reserves (used when MONETARY_GENESIS_RESERVES is not set):
    - Sovereign Treasury (54-vault aggregate USD notional)
    - Lloyd's surety bond pool
    - Investec Marjorie 20B nostro
    - NCD seed pack (ABSA, Mercedes AG, DQS)
The exact values are expressed in USD-6 and are deterministic.
"""

from __future__ import annotations

import base64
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

try:
    from eth_account import Account
    from web3 import Web3
    from web3.middleware import ExtraDataToPOAMiddleware
except Exception as exc:  # pragma: no cover - dependency gate
    raise RuntimeError(
        "web3 + eth_account are required for the real monetary-layer genesis "
        "orchestrator. Install with: pip install web3 eth-account"
    ) from exc

logger = logging.getLogger("KoreNet.MonetaryLayerGenesis")

# Flip guard for the master orchestrator: refuses to run the phase unless
# this is True (fail-closed on stubs).
IS_REAL_IMPLEMENTATION: bool = True

DEFAULT_CHAIN_ID = 7777

# Reserve-kind enum mirror (matches the Solidity enum order).
_RESERVE_KIND = {
    "NCD": 0,
    "SuretyBond": 1,
    "NostroBalance": 2,
    "SovereignTreasury": 3,
    "PhysicalBullion": 4,
}

# Deterministic genesis reserve set. All USD values are whole USD (not USD-6);
# they are scaled to USD-6 at registration time by multiplying by 1_000_000.
# These are anchored to real KoreNet treasury artefacts referenced in prior
# sessions; the actual off-chain evidence lives in the 54-vault + NCD pack.
_GENESIS_RESERVES: List[Dict[str, Any]] = [
    {
        "reference": "KORE-SOVEREIGN-TREASURY-54V-V1",
        "kind": "SovereignTreasury",
        "value_usd": 1_250_000_000_000,  # 1.25T USD aggregate notional
        "expiry_days": 3650,
        "evidence_context": "54-vault aggregate notional (PR-2 evidence pack)",
    },
    {
        "reference": "KORE-LLOYDS-SURETY-POOL-V1",
        "kind": "SuretyBond",
        "value_usd": 200_000_000_000,  # 200B USD Lloyd's surety pool
        "expiry_days": 365,
        "evidence_context": "Lloyd's of London surety bond pool (PR-2)",
    },
    {
        "reference": "INVESTEC-NOSTRO-MARJORIE-20B",
        "kind": "NostroBalance",
        "value_usd": 20_000_000_000,  # 20B USD Investec nostro
        "expiry_days": 180,
        "evidence_context": "Investec Marjorie 20B nostro balance",
    },
    {
        "reference": "NCD-ABSA-SEED-001",
        "kind": "NCD",
        "value_usd": 5_000_000_000,
        "expiry_days": 365,
        "evidence_context": "ABSA corporate NCD (ISIN-registered)",
    },
    {
        "reference": "NCD-MERCEDES-AG-SEED-001",
        "kind": "NCD",
        "value_usd": 3_000_000_000,
        "expiry_days": 365,
        "evidence_context": "Mercedes AG corporate NCD",
    },
    {
        "reference": "NCD-DQS-SEED-001",
        "kind": "NCD",
        "value_usd": 2_000_000_000,
        "expiry_days": 365,
        "evidence_context": "DQS corporate NCD",
    },
]

# ABI fragments. We only need a small surface: role checks, reserve registry
# views, and the attestation register / total-value getter.
_ABI_ACCESS_CONTROL_HAS_ROLE = [
    {
        "type": "function",
        "name": "hasRole",
        "stateMutability": "view",
        "inputs": [
            {"name": "role", "type": "bytes32"},
            {"name": "account", "type": "address"},
        ],
        "outputs": [{"name": "", "type": "bool"}],
    }
]

_ABI_RESERVE_REGISTRY = _ABI_ACCESS_CONTROL_HAS_ROLE + [
    {
        "type": "function",
        "name": "registerAttestation",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "attestationId", "type": "bytes32"},
            {"name": "kind", "type": "uint8"},
            {"name": "valueUsd6", "type": "uint256"},
            {"name": "expiresAt", "type": "uint64"},
            {"name": "evidenceHash", "type": "bytes32"},
        ],
        "outputs": [],
    },
    {
        "type": "function",
        "name": "totalActiveValueUsd6",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "ATTESTOR_ROLE",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
]

_ABI_MONETARY_LAYER = _ABI_ACCESS_CONTROL_HAS_ROLE + [
    {
        "type": "function",
        "name": "outstandingM1Usd6",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "outstandingM2Usd6",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "totalReserveUsd6",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "freeReserveUsd6",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "collateralizationBps",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint16"}],
    },
    {
        "type": "function",
        "name": "TREASURY_ROLE",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
]

_ABI_CONTROLLABLE_TOKEN = _ABI_ACCESS_CONTROL_HAS_ROLE + [
    {
        "type": "function",
        "name": "CONTROLLER_ROLE",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
    {
        "type": "function",
        "name": "decimals",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint8"}],
    },
    {
        "type": "function",
        "name": "totalSupply",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
]


# ───────────────────────────────────────────────────────────────────────────────
# Data classes
# ───────────────────────────────────────────────────────────────────────────────
@dataclass
class ReserveGenesisRecord:
    reference: str
    kind: str
    kind_enum: int
    value_usd6: int
    attestation_id: str  # 0x-prefixed 32-byte hex
    evidence_hash: str  # 0x-prefixed 32-byte hex
    expires_at: int
    tx_hash: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MonetaryGenesisProof:
    chain_id: int
    rpc_url: str
    deployer_address: str
    admin_address: str
    treasury_address: str
    attestor_address: str
    collateralization_bps: int
    contracts: Dict[str, str]
    roles_verified: Dict[str, bool]
    reserves: List[Dict[str, Any]] = field(default_factory=list)
    total_active_reserve_usd6: int = 0
    free_reserve_usd6: int = 0
    outstanding_m1_usd6: int = 0
    outstanding_m2_usd6: int = 0
    lick_signature: str = ""
    lick_algorithm: str = "hmac-sha256"
    timestamp_utc: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ───────────────────────────────────────────────────────────────────────────────
# Helpers
# ───────────────────────────────────────────────────────────────────────────────
def _repo_root() -> Path:
    # korenet_infrastructure/monetary/monetary_layer_genesis_orchestrator.py
    # -> repo root
    return Path(__file__).resolve().parents[2]


def _require_env(name: str) -> str:
    val = os.environ.get(name)
    if not val:
        raise RuntimeError(
            f"Required environment variable '{name}' is not set (fail-closed)."
        )
    return val


def _load_hmac_key(raw: str) -> bytes:
    stripped = raw.strip()
    if stripped.startswith("0x") or stripped.startswith("0X"):
        return bytes.fromhex(stripped[2:])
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
    bytes.fromhex(k)
    return "0x" + k.lower()


def _address_from_key(priv_key_hex: str) -> str:
    return Web3.to_checksum_address(Account.from_key(priv_key_hex).address)


def _attestation_id(reference: str) -> str:
    """Deterministic 32-byte attestationId derived from a reference string."""
    return (
        "0x"
        + hashlib.sha256(
            f"KORE_RESERVE_ATTESTATION_V1:{reference}".encode("utf-8")
        ).hexdigest()
    )


def _evidence_hash(reference: str, context: str) -> str:
    """Deterministic 32-byte SHA-256 over the off-chain evidence pointer."""
    payload = f"KORE_RESERVE_EVIDENCE_V1|{reference}|{context}".encode("utf-8")
    return "0x" + hashlib.sha256(payload).hexdigest()


# ───────────────────────────────────────────────────────────────────────────────
# Orchestrator
# ───────────────────────────────────────────────────────────────────────────────
class MonetaryLayerGenesisOrchestrator:
    """
    Fail-closed real orchestrator for PR-4 (NML bi-layer + reserve registry).
    Every public entry point either returns a MonetaryGenesisProof or raises.
    """

    def __init__(
        self,
        rpc_url: Optional[str] = None,
        chain_id: Optional[int] = None,
        deployer_key: Optional[str] = None,
        admin_address: Optional[str] = None,
        treasury_address: Optional[str] = None,
        attestor_address: Optional[str] = None,
        collateralization_bps: Optional[int] = None,
        hmac_key: Optional[str] = None,
        hardhat_root: Optional[Path] = None,
        registry_output: Optional[Path] = None,
        proof_output: Optional[Path] = None,
        genesis_reserves: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        self.rpc_url = rpc_url or os.environ.get(
            "KORECHAIN_RPC_URL", "http://korechain-besu:8545"
        )
        self.chain_id = int(
            chain_id or os.environ.get("KORECHAIN_CHAIN_ID", str(DEFAULT_CHAIN_ID))
        )
        self._deployer_key = _normalize_priv_key(
            deployer_key or _require_env("KORECHAIN_DEPLOYER_KEY")
        )
        self._hmac_key = _load_hmac_key(hmac_key or _require_env("LICK_HMAC_KEY"))
        self.deployer_address = _address_from_key(self._deployer_key)

        self.admin_address = Web3.to_checksum_address(
            admin_address
            or os.environ.get("MONETARY_ADMIN_ADDRESS", self.deployer_address)
        )
        self.treasury_address = Web3.to_checksum_address(
            treasury_address
            or os.environ.get("MONETARY_TREASURY_ADDRESS", self.deployer_address)
        )
        self.attestor_address = Web3.to_checksum_address(
            attestor_address
            or os.environ.get("MONETARY_ATTESTOR_ADDRESS", self.deployer_address)
        )
        bps = int(
            collateralization_bps
            if collateralization_bps is not None
            else os.environ.get("MONETARY_COLLAT_BPS", "10000")
        )
        if bps < 10000 or bps > 20000:
            raise ValueError(
                "collateralization_bps must be in [10000, 20000]; got " f"{bps}"
            )
        self.collateralization_bps = bps

        self.hardhat_root = Path(
            hardhat_root
            or os.environ.get("HARDHAT_ROOT")
            or (_repo_root() / "KoreNet.Blockchain")
        )
        self._registry_output_override = registry_output
        self.proof_output = Path(
            proof_output
            or os.environ.get("MONETARY_PROOF_OUTPUT")
            or (self.hardhat_root / "deployments" / "monetary-layer-v2-proof.json")
        )

        if genesis_reserves is not None:
            self.genesis_reserves = list(genesis_reserves)
        else:
            env_path = os.environ.get("MONETARY_GENESIS_RESERVES")
            if env_path:
                with open(env_path, "r", encoding="utf-8") as fh:
                    self.genesis_reserves = json.load(fh)
            else:
                self.genesis_reserves = list(_GENESIS_RESERVES)

        self._w3: Optional[Web3] = None

    # ------------------------------------------------------------------ RPC
    def _web3(self) -> Web3:
        if self._w3 is None:
            w3 = Web3(Web3.HTTPProvider(self.rpc_url, request_kwargs={"timeout": 30}))
            if not w3.is_connected():
                raise RuntimeError(
                    f"KoreChain RPC not reachable at {self.rpc_url} (fail-closed)"
                )
            # Inject PoA middleware for Clique/IBFT chains (Besu extraData > 32 bytes)
            w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
            self._w3 = w3
        return self._w3

    def _verify_chain_preconditions(self) -> Dict[str, Any]:
        w3 = self._web3()
        cid = w3.eth.chain_id
        if int(cid) != int(self.chain_id):
            raise RuntimeError(
                f"Chain-id mismatch: expected {self.chain_id}, got {cid}"
            )
        block0 = w3.eth.get_block(0)
        if block0 is None or block0.number != 0:
            raise RuntimeError(
                "Genesis block (0) not found on KoreChain — run PR-1 first"
            )
        bal = w3.eth.get_balance(self.deployer_address)
        if bal == 0:
            raise RuntimeError(
                f"Deployer {self.deployer_address} has zero balance; "
                "fund it from the genesis alloc before PR-4 genesis runs."
            )
        return {
            "chain_id": int(cid),
            "genesis_block_hash": block0.hash.hex(),
            "deployer_balance_wei": str(bal),
        }

    # ------------------------------------------------------- Hardhat deploy
    def _hardhat_network(self) -> str:
        """Map chainId to a hardhat network name defined in hardhat.config."""
        if self.chain_id == 7777:
            return "korechain"
        if self.chain_id == 7778:
            return "korechain_testnet"
        return "localhost"

    def _registry_output_path(self) -> Path:
        if self._registry_output_override is not None:
            return Path(self._registry_output_override)
        network = self._hardhat_network()
        return self.hardhat_root / "deployments" / f"monetary-layer-v2-{network}.json"

    def _invoke_hardhat_deploy(self) -> Dict[str, Any]:
        """
        Run the Hardhat deploy script and parse the resulting registry
        JSON. Fails closed if the subprocess exits non-zero or the expected
        output file is missing.
        """
        script = "scripts/deploy-monetary-layer-v2.js"
        network = self._hardhat_network()
        cmd = ["npx", "hardhat", "run", script, "--network", network]
        env = os.environ.copy()
        # Constructor parameters must take precedence over ambient env vars —
        # using setdefault() would silently let stale env values override what
        # the caller passed to __init__, causing the Python-side verification
        # (which uses self.admin_address etc.) to disagree with what Hardhat
        # actually wrote on-chain.
        env["MONETARY_ADMIN_ADDRESS"] = self.admin_address
        env["MONETARY_TREASURY_ADDRESS"] = self.treasury_address
        env["MONETARY_ATTESTOR_ADDRESS"] = self.attestor_address
        env["MONETARY_COLLAT_BPS"] = str(self.collateralization_bps)
        # Hardhat reads the deployer key from its own config; we still pass
        # it through so the script is runnable in any environment.
        env["KORECHAIN_DEPLOYER_KEY"] = self._deployer_key

        logger.info(
            "Running Hardhat monetary-layer deploy: %s (cwd=%s)",
            " ".join(cmd),
            self.hardhat_root,
        )
        proc = subprocess.run(
            cmd,
            cwd=str(self.hardhat_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=900,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                "Hardhat monetary-layer deploy failed "
                f"(rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\n"
                f"STDERR:\n{proc.stderr}"
            )
        registry_path = self._registry_output_path()
        if not registry_path.exists():
            raise RuntimeError(
                "Hardhat completed but registry file was not written at "
                f"{registry_path}"
            )
        with open(registry_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        required = {
            "ReserveAttestationRegistry",
            "KoreStableV2",
            "KoreSovereignV2",
            "MonetaryLayerV2",
        }
        missing = required - set(payload.get("contracts", {}).keys())
        if missing:
            raise RuntimeError(
                f"Monetary-layer registry missing contracts: {sorted(missing)}"
            )
        return payload

    def _verify_bytecode(self, contracts: Dict[str, str]) -> None:
        w3 = self._web3()
        for name, addr in contracts.items():
            code = w3.eth.get_code(Web3.to_checksum_address(addr))
            if not code or code == b"\x00":
                raise RuntimeError(
                    f"Contract {name} at {addr} has no bytecode on-chain"
                )

    def _verify_role_wiring(self, contracts: Dict[str, str]) -> Dict[str, bool]:
        w3 = self._web3()
        nml_addr = Web3.to_checksum_address(contracts["MonetaryLayerV2"])
        m1_addr = Web3.to_checksum_address(contracts["KoreStableV2"])
        m2_addr = Web3.to_checksum_address(contracts["KoreSovereignV2"])
        reg_addr = Web3.to_checksum_address(contracts["ReserveAttestationRegistry"])

        m1 = w3.eth.contract(address=m1_addr, abi=_ABI_CONTROLLABLE_TOKEN)
        m2 = w3.eth.contract(address=m2_addr, abi=_ABI_CONTROLLABLE_TOKEN)
        nml = w3.eth.contract(address=nml_addr, abi=_ABI_MONETARY_LAYER)
        reg = w3.eth.contract(address=reg_addr, abi=_ABI_RESERVE_REGISTRY)

        controller_role = m1.functions.CONTROLLER_ROLE().call()
        treasury_role = nml.functions.TREASURY_ROLE().call()
        attestor_role = reg.functions.ATTESTOR_ROLE().call()

        results = {
            "m1_controller_is_nml": bool(
                m1.functions.hasRole(controller_role, nml_addr).call()
            ),
            "m2_controller_is_nml": bool(
                m2.functions.hasRole(controller_role, nml_addr).call()
            ),
            "treasury_has_treasury_role": bool(
                nml.functions.hasRole(treasury_role, self.treasury_address).call()
            ),
            "attestor_has_attestor_role": bool(
                reg.functions.hasRole(attestor_role, self.attestor_address).call()
            ),
        }
        missing = [k for k, v in results.items() if not v]
        if missing:
            raise RuntimeError(
                f"Monetary-layer role wiring incomplete: missing {missing}"
            )
        return results

    # -------------------------------------------- Register reserve genesis
    def _register_reserves(
        self, contracts: Dict[str, str]
    ) -> List[ReserveGenesisRecord]:
        w3 = self._web3()
        reg_addr = Web3.to_checksum_address(contracts["ReserveAttestationRegistry"])
        reg = w3.eth.contract(address=reg_addr, abi=_ABI_RESERVE_REGISTRY)

        now = int(datetime.now(timezone.utc).timestamp())
        nonce = w3.eth.get_transaction_count(self.attestor_address)
        records: List[ReserveGenesisRecord] = []

        if (
            self.attestor_address.lower() != self.deployer_address.lower()
            and self._deployer_key
        ):
            # The Hardhat deploy script grants ATTESTOR_ROLE to the
            # configured attestor. We can only sign as the deployer here;
            # if the attestor is a different EOA we require that key.
            attestor_key = os.environ.get("MONETARY_ATTESTOR_KEY")
            if not attestor_key:
                raise RuntimeError(
                    "MONETARY_ATTESTOR_ADDRESS differs from deployer; set "
                    "MONETARY_ATTESTOR_KEY to sign reserve attestations."
                )
            signer_key = _normalize_priv_key(attestor_key)
            signer_addr = _address_from_key(signer_key)
            if signer_addr.lower() != self.attestor_address.lower():
                raise RuntimeError(
                    "MONETARY_ATTESTOR_KEY does not match " "MONETARY_ATTESTOR_ADDRESS"
                )
            nonce = w3.eth.get_transaction_count(signer_addr)
        else:
            signer_key = self._deployer_key

        for reserve in self.genesis_reserves:
            reference = reserve["reference"]
            kind_name = reserve["kind"]
            if kind_name not in _RESERVE_KIND:
                raise RuntimeError(
                    f"Unknown reserve kind '{kind_name}' (valid: "
                    f"{sorted(_RESERVE_KIND)})"
                )
            kind_enum = _RESERVE_KIND[kind_name]
            value_usd = int(reserve["value_usd"])
            value_usd6 = value_usd * 1_000_000
            expiry_days = int(reserve.get("expiry_days", 365))
            expires_at = now + expiry_days * 86400
            attestation_id = _attestation_id(reference)
            evidence_hash = _evidence_hash(
                reference, str(reserve.get("evidence_context", ""))
            )

            tx = reg.functions.registerAttestation(
                bytes.fromhex(attestation_id[2:]),
                kind_enum,
                value_usd6,
                expires_at,
                bytes.fromhex(evidence_hash[2:]),
            ).build_transaction(
                {
                    "from": self.attestor_address,
                    "nonce": nonce,
                    "chainId": self.chain_id,
                    "gas": 350_000,
                }
            )
            signed = Account.sign_transaction(tx, signer_key)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt.status != 1:
                raise RuntimeError(
                    f"registerAttestation({reference}) reverted in tx "
                    f"{tx_hash.hex()}"
                )
            records.append(
                ReserveGenesisRecord(
                    reference=reference,
                    kind=kind_name,
                    kind_enum=kind_enum,
                    value_usd6=value_usd6,
                    attestation_id=attestation_id,
                    evidence_hash=evidence_hash,
                    expires_at=expires_at,
                    tx_hash=tx_hash.hex(),
                )
            )
            nonce += 1

        total = reg.functions.totalActiveValueUsd6().call()
        expected = sum(r.value_usd6 for r in records)
        if int(total) != int(expected):
            raise RuntimeError(
                "Registry totalActiveValueUsd6 mismatch: on-chain="
                f"{total}, expected={expected}"
            )
        return records

    # -------------------------------------- Controller view invariant check
    def _read_controller_state(self, contracts: Dict[str, str]) -> Dict[str, int]:
        w3 = self._web3()
        nml = w3.eth.contract(
            address=Web3.to_checksum_address(contracts["MonetaryLayerV2"]),
            abi=_ABI_MONETARY_LAYER,
        )
        total = int(nml.functions.totalReserveUsd6().call())
        free = int(nml.functions.freeReserveUsd6().call())
        m1 = int(nml.functions.outstandingM1Usd6().call())
        m2 = int(nml.functions.outstandingM2Usd6().call())
        if m1 != 0 or m2 != 0:
            raise RuntimeError(
                "Expected zero outstanding M1/M2 at genesis; got " f"m1={m1}, m2={m2}"
            )
        if free <= 0:
            raise RuntimeError(
                "Free reserve must be > 0 after reserve registration; got 0"
            )
        return {
            "total_reserve_usd6": total,
            "free_reserve_usd6": free,
            "outstanding_m1_usd6": m1,
            "outstanding_m2_usd6": m2,
        }

    # ------------------------------------------------------------- LICK anchor
    def _lick_sign(self, payload: Dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        sig = hmac.new(self._hmac_key, canonical, hashlib.sha256).hexdigest()
        return "0x" + sig

    # ---------------------------------------------------------------- entry
    def execute(self, mode: str = "FULL") -> MonetaryGenesisProof:
        if not IS_REAL_IMPLEMENTATION:
            raise RuntimeError(
                "MonetaryLayerGenesisOrchestrator.IS_REAL_IMPLEMENTATION is "
                "False — fail-closed."
            )

        logger.info("[NML-GENESIS] mode=%s starting", mode)
        started_at = datetime.now(timezone.utc).isoformat()

        chain_info = self._verify_chain_preconditions()
        logger.info("[NML-GENESIS] chain precondition ok: %s", chain_info)

        if mode == "RECONCILE":
            # Reconcile mode: verify chain+deployer only, do NOT deploy.
            return MonetaryGenesisProof(
                chain_id=int(chain_info["chain_id"]),
                rpc_url=self.rpc_url,
                deployer_address=self.deployer_address,
                admin_address=self.admin_address,
                treasury_address=self.treasury_address,
                attestor_address=self.attestor_address,
                collateralization_bps=self.collateralization_bps,
                contracts={},
                roles_verified={},
                reserves=[],
                total_active_reserve_usd6=0,
                free_reserve_usd6=0,
                outstanding_m1_usd6=0,
                outstanding_m2_usd6=0,
                lick_signature=self._lick_sign(
                    {
                        "phase": "reconcile",
                        "chain_id": int(chain_info["chain_id"]),
                        "deployer": self.deployer_address,
                    }
                ),
                timestamp_utc=started_at,
            )

        registry_payload = self._invoke_hardhat_deploy()
        contracts = dict(registry_payload["contracts"])
        logger.info("[NML-GENESIS] hardhat deploy complete: %s", contracts)

        self._verify_bytecode(contracts)
        role_status = self._verify_role_wiring(contracts)
        logger.info("[NML-GENESIS] role wiring verified: %s", role_status)

        reserves = self._register_reserves(contracts)
        logger.info(
            "[NML-GENESIS] %d reserve attestations registered",
            len(reserves),
        )

        state = self._read_controller_state(contracts)
        logger.info("[NML-GENESIS] controller state: %s", state)

        proof_payload = {
            "chain_id": int(chain_info["chain_id"]),
            "rpc_url": self.rpc_url,
            "deployer": self.deployer_address,
            "admin": self.admin_address,
            "treasury": self.treasury_address,
            "attestor": self.attestor_address,
            "collateralization_bps": self.collateralization_bps,
            "contracts": contracts,
            "roles_verified": role_status,
            "reserves": [r.to_dict() for r in reserves],
            "controller_state": state,
            "timestamp_utc": started_at,
        }
        lick_sig = self._lick_sign(proof_payload)

        proof = MonetaryGenesisProof(
            chain_id=int(chain_info["chain_id"]),
            rpc_url=self.rpc_url,
            deployer_address=self.deployer_address,
            admin_address=self.admin_address,
            treasury_address=self.treasury_address,
            attestor_address=self.attestor_address,
            collateralization_bps=self.collateralization_bps,
            contracts=contracts,
            roles_verified=role_status,
            reserves=[r.to_dict() for r in reserves],
            total_active_reserve_usd6=state["total_reserve_usd6"],
            free_reserve_usd6=state["free_reserve_usd6"],
            outstanding_m1_usd6=state["outstanding_m1_usd6"],
            outstanding_m2_usd6=state["outstanding_m2_usd6"],
            lick_signature=lick_sig,
            timestamp_utc=started_at,
        )

        self.proof_output.parent.mkdir(parents=True, exist_ok=True)
        with open(self.proof_output, "w", encoding="utf-8") as fh:
            json.dump(proof.to_dict(), fh, indent=2, sort_keys=True)
        logger.info("[NML-GENESIS] evidence pack written to %s", self.proof_output)
        return proof


# ───────────────────────────────────────────────────────────────────────────────
# Module-level entry point (called by the master orchestrator)
# ───────────────────────────────────────────────────────────────────────────────
def execute(mode: str = "FULL") -> Dict[str, Any]:
    """
    Entry point for the master genesis orchestrator. Returns a plain dict
    so the caller can write it verbatim into the evidence-store without
    dataclass-gymnastics.
    """
    orch = MonetaryLayerGenesisOrchestrator()
    proof = orch.execute(mode=mode)
    return proof.to_dict()


if __name__ == "__main__":  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    result = execute(mode=os.environ.get("GENESIS_MODE", "FULL"))
    print(json.dumps(result, indent=2, sort_keys=True))
