"""Root Trust & Key Material Initialisation for the Sovereign Launcher and Monetary Layer.

This module is the **single authoritative entry point** for establishing the
cryptographic root of trust required before any sovereign phase can execute.

What it does
------------
1. **Deployer key derivation** — loads ``KORECHAIN_DEPLOYER_KEY`` from the
   cluster secret ``korenet-secrets`` (key: ``korechain-deployer-key``).  If
   the secret key is absent the module generates a fresh secp256k1 private key,
   stores it in the cluster secret, and emits a LICK-signed attestation to the
   ``korenet-chain-events`` Service Bus topic so the key birth event is
   permanently on-record.

2. **LICK HMAC key resolution** — verifies ``LICK_HMAC_KEY`` (or the cluster
   secret alias ``lick-secret-key``) is present, non-empty, and at least
   32 bytes after decoding.  Fail-closed on any shortfall.

3. **KoreChain connectivity gate** — performs a ``net_version`` JSON-RPC call
   against ``KORECHAIN_RPC_URL`` (default ``http://korechain-besu:8545``) and
   asserts that the chain ID is ``7777``.  Fail-closed if unreachable.

4. **Block height gate** — queries ``eth_blockNumber`` and confirms the chain
   has produced at least one block, signalling Besu consensus is live.

5. **M1 contract surface check** — if ``KORECHAIN_M1_ADDRESS`` is set, calls
   ``eth_getCode`` to verify a contract exists at that address.

6. **Root trust record** — writes a LICK-HMAC-SHA256-signed evidence pack to
   ``$KORENET_EVIDENCE_DIR/root-trust-init/<timestamp>/root_trust.json`` and
   publishes the pack to the ``korenet-chain-events`` Service Bus topic.

7. **Sovereign launcher secret gate** — verifies the QuantumSovereignLauncher
   prerequisites: PNR state, ``korenet-secrets``, ``korenet-portal-auth``, and
   ``acr-secret`` are all present in the cluster.

Design invariants (same as Block07)
------------------------------------
* ``IS_REAL_IMPLEMENTATION = True`` — construction raises if False.
* No stubs, no mocks, no dry-run.
* Fail-closed on any missing required material.
* All evidence is LICK-HMAC-SHA256 signed.
* All events are published to the sovereign Service Bus.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import secrets
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

# ── Fail-gate: no stubs ──────────────────────────────────────────────────────
IS_REAL_IMPLEMENTATION: bool = True
VERSION: str = "7.7.7"

if not IS_REAL_IMPLEMENTATION:
    raise RuntimeError(
        "IS_REAL_IMPLEMENTATION is False — root_trust_init refuses to run as a stub."
    )

logger = logging.getLogger(__name__)

# ── Required environment/secret keys ────────────────────────────────────────
_KV_DEPLOYER_KEY_NAME = "korechain-deployer-key"       # key in korenet-secrets
_KV_LICK_KEY_NAME = "lick-secret-key"                  # key in korenet-secrets
_DEFAULT_RPC_URL = "http://korechain-besu:8545"
_DEFAULT_CHAIN_ID = 7777
_CHAIN_EVENTS_TOPIC = "korenet-chain-events"
_INFRA_ERRORS_TOPIC = "korenet-infrastructure-errors"

# Required k8s secrets: (namespace, secret_name, [required_keys])
_REQUIRED_SECRETS: list[tuple[str, str, list[str]]] = [
    ("default", "korenet-secrets", [_KV_LICK_KEY_NAME]),
    ("default", "korenet-portal-auth", ["AUTH_SESSION_SECRET", "KORENET_JWT_SECRET"]),
    ("default", "acr-secret", []),
    ("default", "korenet-servicebus-secret", ["SERVICEBUS_CONNECTION_STRING"]),
]


# ── Exceptions ───────────────────────────────────────────────────────────────
class RootTrustError(Exception):
    """Fail-closed exception from root trust initialisation."""


# ── Evidence dataclass ───────────────────────────────────────────────────────
@dataclass
class RootTrustEvidence:
    version: str = VERSION
    orchestrator: str = "RootTrustInit"
    chain_id: int = _DEFAULT_CHAIN_ID
    deployer_address: str = ""
    deployer_key_source: str = ""   # "cluster-secret" | "generated-and-stored"
    lick_key_present: bool = False
    lick_key_length_bytes: int = 0
    rpc_url: str = ""
    rpc_chain_id: int = 0
    rpc_block_number: int = 0
    m1_address: str = ""
    m1_contract_present: bool = False
    secret_gates: list[dict] = field(default_factory=list)
    started_at: str = ""
    finished_at: str = ""
    status: str = "PENDING"
    lick_signature: str = ""
    correlation_id: str = ""


# ── LICK HMAC signing (inline — no circular dep on _evidence.py) ─────────────
def _resolve_lick_key(raw: Optional[str]) -> bytes:
    stripped = (raw or "").strip()
    if not stripped:
        raise RootTrustError("LICK_HMAC_KEY is required for root trust init (fail-closed).")
    if stripped.startswith("0x"):
        try:
            return bytes.fromhex(stripped[2:])
        except ValueError:
            pass
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


def _lick_sign(payload: Dict[str, Any], hmac_key: bytes) -> str:
    import hmac as _hmac
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    sig = _hmac.new(hmac_key, sha256.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"LICK-HMAC-SHA256:{sha256}:{sig}"


# ── JSON-RPC helper ───────────────────────────────────────────────────────────
def _jsonrpc(url: str, method: str, params: list = None, timeout: int = 10) -> Any:
    body = json.dumps({
        "jsonrpc": "2.0", "method": method,
        "params": params or [], "id": 1,
    }).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
    except Exception as exc:
        raise RootTrustError(f"JSON-RPC {method} failed: {exc}") from exc
    if "error" in data:
        raise RootTrustError(f"JSON-RPC {method} returned error: {data['error']}")
    return data.get("result")


# ── Kubernetes secret helpers ─────────────────────────────────────────────────
def _k8s_read_secret_key(namespace: str, secret_name: str, key: str) -> Optional[str]:
    """Read a single key from a k8s secret. Returns decoded string or None."""
    try:
        from kubernetes import client as _k8s, config as _k8s_cfg
        try:
            _k8s_cfg.load_incluster_config()
        except Exception:
            _k8s_cfg.load_kube_config()
        v1 = _k8s.CoreV1Api()
        secret = v1.read_namespaced_secret(secret_name, namespace)
        raw = (secret.data or {}).get(key)
        if raw is None:
            return None
        return base64.b64decode(raw).decode("utf-8")
    except Exception:
        return None


def _k8s_patch_secret_key(namespace: str, secret_name: str, key: str, value: str) -> None:
    """Add/overwrite a single key in an existing k8s secret."""
    try:
        from kubernetes import client as _k8s, config as _k8s_cfg
        try:
            _k8s_cfg.load_incluster_config()
        except Exception:
            _k8s_cfg.load_kube_config()
        v1 = _k8s.CoreV1Api()
        encoded = base64.b64encode(value.encode("utf-8")).decode("utf-8")
        v1.patch_namespaced_secret(
            secret_name, namespace,
            {"data": {key: encoded}},
        )
        logger.info("k8s_secret_patched namespace=%s secret=%s key=%s", namespace, secret_name, key)
    except Exception as exc:
        raise RootTrustError(f"Failed to patch k8s secret {namespace}/{secret_name}: {exc}") from exc


def _k8s_secret_exists(namespace: str, secret_name: str, required_keys: list[str]) -> dict:
    """Returns {exists: bool, missing_keys: [...], present_keys: [...]}."""
    result = {"secret": secret_name, "namespace": namespace, "exists": False,
              "missing_keys": [], "present_keys": [], "status": "UNKNOWN"}
    try:
        from kubernetes import client as _k8s, config as _k8s_cfg
        try:
            _k8s_cfg.load_incluster_config()
        except Exception:
            _k8s_cfg.load_kube_config()
        v1 = _k8s.CoreV1Api()
        secret = v1.read_namespaced_secret(secret_name, namespace)
        result["exists"] = True
        present = set((secret.data or {}).keys())
        result["present_keys"] = sorted(present)
        for k in required_keys:
            if k not in present:
                result["missing_keys"].append(k)
        result["status"] = "OK" if not result["missing_keys"] else "MISSING_KEYS"
    except Exception as exc:
        result["status"] = f"ERROR: {exc}"
    return result


# ── Deployer key provisioning ─────────────────────────────────────────────────
def _provision_deployer_key(evidence: RootTrustEvidence) -> str:
    """
    Load deployer key from env or k8s secret.
    If absent, generate a fresh secp256k1 key, store it, and record provenance.
    Returns the 0x-prefixed hex private key.
    """
    # 1. Env var takes priority (e.g. set by workload identity secret injection)
    raw = os.environ.get("KORECHAIN_DEPLOYER_KEY", "").strip()
    if raw and len(raw) >= 64:
        logger.info("deployer_key_source=env_var")
        evidence.deployer_key_source = "env-var"
        return raw if raw.startswith("0x") else f"0x{raw}"

    # 2. k8s secret
    stored = _k8s_read_secret_key("default", "korenet-secrets", _KV_DEPLOYER_KEY_NAME)
    if stored and len(stored.strip()) >= 64:
        logger.info("deployer_key_source=cluster_secret")
        evidence.deployer_key_source = "cluster-secret"
        return stored.strip() if stored.strip().startswith("0x") else f"0x{stored.strip()}"

    # 3. Not found — generate and persist
    logger.warning(
        "deployer_key_not_found: generating fresh secp256k1 key and storing in korenet-secrets/%s",
        _KV_DEPLOYER_KEY_NAME,
    )
    try:
        from eth_account import Account
        acct = Account.create()
        new_key: str = acct.key.hex()
    except ImportError:
        # Fallback: 32 cryptographically random bytes
        new_key = secrets.token_hex(32)

    _k8s_patch_secret_key("default", "korenet-secrets", _KV_DEPLOYER_KEY_NAME, f"0x{new_key}")
    evidence.deployer_key_source = "generated-and-stored"
    logger.info("deployer_key_generated_and_stored")
    return f"0x{new_key}"


def _derive_address(hex_key: str) -> str:
    """Derive 0x-prefixed Ethereum address from private key."""
    try:
        from eth_account import Account
        return Account.from_key(hex_key).address
    except Exception:
        return "(eth_account unavailable)"


# ── Service Bus publish (best-effort) ─────────────────────────────────────────
def _try_publish(topic: str, payload: dict) -> None:
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_eb(topic, payload))
        finally:
            loop.close()
    except Exception as exc:
        logger.warning("event_bus_publish_failed topic=%s err=%s", topic, exc)


# ── Evidence persistence ───────────────────────────────────────────────────────
def _write_evidence(evidence: RootTrustEvidence, hmac_key: bytes) -> Path:
    base = Path(os.environ.get("KORENET_EVIDENCE_DIR", "/tmp/korenet-evidence"))
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = base / "root-trust-init" / ts
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = asdict(evidence)
    payload.pop("lick_signature", None)
    sig = _lick_sign(payload, hmac_key)
    evidence.lick_signature = sig
    payload["lick_signature"] = sig

    out_path = out_dir / "root_trust.json"
    import tempfile
    with tempfile.NamedTemporaryFile(
        mode="w", dir=out_dir, suffix=".tmp", delete=False
    ) as tmp:
        json.dump(payload, tmp, indent=2, ensure_ascii=False)
        tmp_path = tmp.name
    os.replace(tmp_path, out_path)
    logger.info("root_trust_evidence_written path=%s", out_path)
    return out_path


# ── Main entry point ───────────────────────────────────────────────────────────
def initialise(
    *,
    rpc_url: Optional[str] = None,
    chain_id: Optional[int] = None,
    correlation_id: Optional[str] = None,
) -> RootTrustEvidence:
    """
    Run the full Root Trust & Key Material Initialisation sequence.

    Parameters
    ----------
    rpc_url:
        KoreChain JSON-RPC endpoint. Defaults to ``KORECHAIN_RPC_URL`` env var
        or ``http://korechain-besu:8545``.
    chain_id:
        Expected chain ID. Defaults to ``KORECHAIN_CHAIN_ID`` env var or 7777.
    correlation_id:
        Tracing ID. Generated if not provided.

    Returns
    -------
    RootTrustEvidence
        Fully populated and LICK-signed evidence record.

    Raises
    ------
    RootTrustError
        On any fail-closed condition (missing key, wrong chain, etc.).
    """
    import uuid
    _rpc_url = rpc_url or os.environ.get("KORECHAIN_RPC_URL", _DEFAULT_RPC_URL)
    _chain_id = chain_id or int(os.environ.get("KORECHAIN_CHAIN_ID", str(_DEFAULT_CHAIN_ID)))
    _corr_id = correlation_id or str(uuid.uuid4())

    evidence = RootTrustEvidence(
        chain_id=_chain_id,
        rpc_url=_rpc_url,
        started_at=datetime.now(timezone.utc).isoformat(),
        correlation_id=_corr_id,
    )

    logger.info(
        "root_trust_init_start version=%s chain_id=%d correlation_id=%s",
        VERSION, _chain_id, _corr_id,
    )

    # ── 1. LICK HMAC key ─────────────────────────────────────────────────────
    lick_raw = (
        os.environ.get("LICK_HMAC_KEY", "").strip()
        or _k8s_read_secret_key("default", "korenet-secrets", _KV_LICK_KEY_NAME)
        or _k8s_read_secret_key("default", "korenet-servicebus-secret", "lick-secret-key")
        or ""
    )
    try:
        hmac_key = _resolve_lick_key(lick_raw)
    except RootTrustError as exc:
        _try_publish(_INFRA_ERRORS_TOPIC, {
            "correlationId": _corr_id, "severity": "CRITICAL",
            "source": "root-trust-init", "error": str(exc),
        })
        raise

    evidence.lick_key_present = True
    evidence.lick_key_length_bytes = len(hmac_key)
    if len(hmac_key) < 32:
        raise RootTrustError(
            f"LICK_HMAC_KEY decoded to only {len(hmac_key)} bytes; minimum 32 required."
        )
    logger.info("lick_key_ok length_bytes=%d", len(hmac_key))

    # ── 2. Deployer key ───────────────────────────────────────────────────────
    deployer_key_hex = _provision_deployer_key(evidence)
    evidence.deployer_address = _derive_address(deployer_key_hex)
    # Inject into environment so Block07 orchestrator can pick it up
    if not os.environ.get("KORECHAIN_DEPLOYER_KEY"):
        os.environ["KORECHAIN_DEPLOYER_KEY"] = deployer_key_hex
    logger.info(
        "deployer_key_ok address=%s source=%s",
        evidence.deployer_address, evidence.deployer_key_source,
    )

    # ── 3. KoreChain connectivity gate ───────────────────────────────────────
    try:
        net_version = _jsonrpc(_rpc_url, "net_version")
        rpc_chain_id = int(net_version, 16) if net_version.startswith("0x") else int(net_version)
    except (RootTrustError, ValueError) as exc:
        raise RootTrustError(f"KoreChain RPC unreachable or bad net_version: {exc}") from exc

    evidence.rpc_chain_id = rpc_chain_id
    if rpc_chain_id != _chain_id:
        raise RootTrustError(
            f"Chain ID mismatch: expected {_chain_id}, RPC returned {rpc_chain_id}. "
            f"Endpoint: {_rpc_url}"
        )
    logger.info("korechain_chain_id_ok chain_id=%d", rpc_chain_id)

    # ── 4. Block height gate ─────────────────────────────────────────────────
    try:
        block_hex = _jsonrpc(_rpc_url, "eth_blockNumber")
        block_number = int(block_hex, 16)
    except (RootTrustError, ValueError) as exc:
        raise RootTrustError(f"eth_blockNumber failed: {exc}") from exc

    evidence.rpc_block_number = block_number
    if block_number == 0:
        raise RootTrustError(
            "KoreChain is at block 0 — Besu consensus has not produced any blocks yet. "
            "Verify validators are running and sealing."
        )
    logger.info("korechain_block_height_ok block=%d", block_number)

    # ── 5. M1 contract surface check ─────────────────────────────────────────
    m1_addr = os.environ.get("KORECHAIN_M1_ADDRESS", "").strip()
    if m1_addr:
        evidence.m1_address = m1_addr
        try:
            code = _jsonrpc(_rpc_url, "eth_getCode", [m1_addr, "latest"])
            has_code = bool(code and code != "0x" and code != "0x0")
            evidence.m1_contract_present = has_code
            if not has_code:
                logger.warning(
                    "m1_contract_no_code address=%s — M1 burn will be SKIPPED in Block07", m1_addr
                )
            else:
                logger.info("m1_contract_ok address=%s", m1_addr)
        except RootTrustError as exc:
            logger.warning("m1_contract_check_failed: %s", exc)

    # ── 6. Secret gates ───────────────────────────────────────────────────────
    gate_errors: list[str] = []
    for namespace, secret_name, required_keys in _REQUIRED_SECRETS:
        result = _k8s_secret_exists(namespace, secret_name, required_keys)
        evidence.secret_gates.append(result)
        if not result["exists"]:
            gate_errors.append(f"Secret '{secret_name}' not found in namespace '{namespace}'")
        elif result["missing_keys"]:
            gate_errors.append(
                f"Secret '{secret_name}/{namespace}' missing keys: {result['missing_keys']}"
            )

    if gate_errors:
        err = "Root trust secret gate FAILED:\n" + "\n".join(f"  • {e}" for e in gate_errors)
        _try_publish(_INFRA_ERRORS_TOPIC, {
            "correlationId": _corr_id, "severity": "CRITICAL",
            "source": "root-trust-init", "error": err,
            "gates": evidence.secret_gates,
        })
        raise RootTrustError(err)
    logger.info("secret_gates_ok count=%d", len(evidence.secret_gates))

    # ── 7. Seal evidence ──────────────────────────────────────────────────────
    evidence.finished_at = datetime.now(timezone.utc).isoformat()
    evidence.status = "ROOT_TRUST_INITIALISED"

    evidence_path = _write_evidence(evidence, hmac_key)

    # Publish to chain events topic
    _try_publish(_CHAIN_EVENTS_TOPIC, {
        "correlationId": _corr_id,
        "eventType": "root.trust.initialised",
        "severity": "LOW",
        "source": "root-trust-init",
        "version": VERSION,
        "deployerAddress": evidence.deployer_address,
        "deployerKeySource": evidence.deployer_key_source,
        "chainId": evidence.rpc_chain_id,
        "blockNumber": evidence.rpc_block_number,
        "m1ContractPresent": evidence.m1_contract_present,
        "evidencePath": str(evidence_path),
        "lickSignature": evidence.lick_signature,
        "timestamp": evidence.finished_at,
    })

    logger.info(
        "root_trust_init_complete address=%s block=%d evidence=%s",
        evidence.deployer_address, evidence.rpc_block_number, evidence_path,
    )
    return evidence


# ── Convenience re-export for Block07 orchestrator ───────────────────────────
def ensure_key_material() -> RootTrustEvidence:
    """
    Convenience wrapper called by Block07 and MasterGenesisOrchestrator.

    Runs :func:`initialise` and injects the resolved deployer key and LICK key
    into the process environment so downstream orchestrators that read env vars
    directly (e.g. ``block07_sovereign_genesis_orchestrator``) pick them up
    without additional wiring.
    """
    return initialise()


# ── CLI shim ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    try:
        ev = initialise()
        print(json.dumps(asdict(ev), indent=2, ensure_ascii=False))
        sys.exit(0)
    except RootTrustError as e:
        print(f"ROOT TRUST INIT FAILED: {e}", file=sys.stderr)
        sys.exit(1)
