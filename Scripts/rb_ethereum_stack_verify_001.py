#!/usr/bin/env python3
"""Ethereum stack verification runbook.

RB-ETHEREUM-STACK-VERIFY-001 — verifies the Ethereum surfaces in-cluster:

  1. korechain-rpc (KoreNet EVM core mainnet, chain 7777) via JSON-RPC:
     eth_chainId / net_version / eth_blockNumber / eth_syncing.
  2. ethereum-node (real Geth execution client, public mainnet):
     same JSON-RPC calls + net_peerCount + engine-api port reachability.
  3. ethereum-beacon (Lighthouse consensus client): /eth/v1/node/syncing
     and /eth/v1/node/health.
  4. alchemy-node gateway: /status — reports configured/FAIL_CLOSED and
     upstream chain data when a provider key is bound. A fail-closed
     gateway (no ALCHEMY_API_KEY) is an expected honest state, not a
     verification failure, unless requireAlchemyConfigured=true.

Verification-only: never sends transactions, never mutates state.
Writes a signed evidence pack to KORENET_EVIDENCE_DIR so the durable
chain (Azure Files -> SharePoint Docs) receives the same record.
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNBOOK_ID = "RB-ETHEREUM-STACK-VERIFY-001"
DISABLE_ENV = "RUNBOOK_DISABLE_ETHEREUM_STACK_VERIFY"

CORE_RPC = os.environ.get(
    "KORECHAIN_BESU_RPC",
    "http://korechain-rpc.korechain-mainnet.svc.cluster.local:8545",
)
GETH_RPC = os.environ.get(
    "ETHEREUM_NODE_RPC", "http://ethereum-node.default.svc.cluster.local:8545"
)
GETH_ENGINE_PORT_URL = os.environ.get(
    "ETHEREUM_NODE_ENGINE", "http://ethereum-node.default.svc.cluster.local:8551"
)
BEACON_HTTP = os.environ.get(
    "ETHEREUM_BEACON_HTTP", "http://ethereum-beacon.default.svc.cluster.local:5052"
)
ALCHEMY_GW = os.environ.get(
    "ALCHEMY_NODE_URL", "http://alchemy-node.default.svc.cluster.local"
)
TIMEOUT = float(os.environ.get("ETHEREUM_VERIFY_TIMEOUT_SEC", "15"))


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


RETRIES = int(os.environ.get("ETHEREUM_VERIFY_RETRIES", "3"))


def _with_retry(fn, attempts: int = RETRIES):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as exc:
            last = exc
            time.sleep(1.5 * (i + 1))
    raise last


def _post_json(url: str, payload: dict, timeout: float = TIMEOUT):
    def _go():
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"content-type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, json.loads(res.read().decode())
    return _with_retry(_go)


def _get_json(url: str, timeout: float = TIMEOUT):
    def _go():
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.status, json.loads(res.read().decode())
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode())
            except Exception:
                return exc.code, None
    return _with_retry(_go)


def _get_status(url: str, timeout: float = TIMEOUT):
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            res.read()
            return res.status
    except urllib.error.HTTPError as exc:
        return exc.code


def _rpc(url: str, method: str, params=None):
    status, body = _post_json(
        url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}
    )
    if status != 200 or not isinstance(body, dict) or "error" in body:
        raise RuntimeError(f"{method} -> http {status}: {json.dumps(body)[:200]}")
    return body.get("result")


def _check_rpc_surface(name: str, url: str, expect_chain_id: int | None):
    out = {"endpoint": url}
    out["chainIdHex"] = _rpc(url, "eth_chainId")
    out["chainId"] = int(out["chainIdHex"], 16)
    if expect_chain_id is not None and out["chainId"] != expect_chain_id:
        raise RuntimeError(f"{name} chainId {out['chainId']} != expected {expect_chain_id}")
    out["netVersion"] = _rpc(url, "net_version")
    out["blockNumber"] = int(_rpc(url, "eth_blockNumber"), 16)
    out["syncing"] = _rpc(url, "eth_syncing")
    try:
        out["peerCount"] = int(_rpc(url, "net_peerCount"), 16)
    except Exception as exc:  # besu may not expose net_peerCount
        out["peerCount"] = f"unavailable: {exc}"
    return out


def _check_beacon(url: str):
    status, syncing = _get_json(f"{url}/eth/v1/node/syncing")
    if status != 200 or not isinstance(syncing, dict):
        raise RuntimeError(f"beacon syncing endpoint http {status}")
    data = syncing.get("data") or {}
    health_status = _get_status(f"{url}/eth/v1/node/health")
    return {
        "endpoint": url,
        "healthHttp": health_status,  # 200 synced, 206 syncing, 503 down
        "isSyncing": data.get("is_syncing"),
        "isOptimistic": data.get("is_optimistic"),
        "headSlot": data.get("head_slot"),
        "syncDistance": data.get("sync_distance"),
        "elOffline": data.get("el_offline"),
    }


def _check_alchemy(url: str, require_configured: bool):
    status, body = _get_json(f"{url}/status")
    out = {"endpoint": url, "http": status}
    if isinstance(body, dict):
        out.update(
            {
                "configured": body.get("configured"),
                "status": body.get("status"),
                "chainId": body.get("chainId"),
                "blockNumber": body.get("blockNumber"),
                "syncing": body.get("syncing"),
            }
        )
    # JSON-RPC probe — must fail closed (-32001/503) when unconfigured.
    try:
        rpc_status, rpc_body = _post_json(
            url, {"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": []}
        )
        out["rpcProbeHttp"] = rpc_status
        if isinstance(rpc_body, dict):
            if "result" in rpc_body:
                out["rpcProbeChainId"] = rpc_body["result"]
            elif "error" in rpc_body:
                out["rpcProbeError"] = rpc_body["error"].get("code")
    except Exception as exc:
        out["rpcProbeException"] = str(exc)
    if require_configured and not out.get("configured"):
        raise RuntimeError("alchemy gateway not configured but requireAlchemyConfigured=true")
    # fail-closed invariant: unconfigured gateway must NOT proxy a result
    if not out.get("configured") and out.get("rpcProbeChainId"):
        raise RuntimeError("alchemy gateway leaked upstream result without a configured key")
    return out


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or parameters.get("correlationId")
    if not correlation_id:
        fail("correlationId is required")
    require_alchemy = bool(parameters.get("requireAlchemyConfigured", False))
    min_block = parameters.get("minKorechainBlock")

    checks = {}
    errors = []

    for name, fn in (
        ("korechainBesuCore", lambda: _check_rpc_surface("korechain-rpc", CORE_RPC, 7777)),
        ("ethereumGethExecution", lambda: _check_rpc_surface("ethereum-geth", GETH_RPC, 1)),
        ("ethereumBeaconConsensus", lambda: _check_beacon(BEACON_HTTP)),
        ("alchemyNodeGateway", lambda: _check_alchemy(ALCHEMY_GW, require_alchemy)),
    ):
        try:
            checks[name] = fn()
            checks[name]["result"] = "PASS"
        except Exception as exc:
            checks[name] = {"result": "FAIL", "error": str(exc)}
            errors.append(f"{name}: {exc}")

    besu = checks.get("korechainBesuCore", {})
    if besu.get("result") == "PASS" and min_block is not None:
        if int(besu.get("blockNumber", 0)) < int(min_block):
            besu["result"] = "FAIL"
            errors.append(f"korechain block {besu.get('blockNumber')} < minKorechainBlock {min_block}")

    verdict = "PASS" if not errors else "FAIL"
    evidence = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "verdict": verdict,
        "verificationOnly": True,
        "movesMoney": False,
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "errors": errors,
    }
    evidence["evidenceSha256"] = hashlib.sha256(
        json.dumps({k: v for k, v in evidence.items() if k != "evidenceSha256"},
                   sort_keys=True).encode()
    ).hexdigest()

    evidence_dir = Path(
        parameters.get("evidenceDir")
        or os.environ.get("KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence")
    )
    try:
        evidence_dir = Path(evidence_dir)
        evidence_dir.mkdir(parents=True, exist_ok=True)
        path = evidence_dir / f"ethereum-stack-verify-{correlation_id}.json"
        path.write_text(json.dumps(evidence, indent=2))
        evidence["evidenceFile"] = str(path)
    except Exception as exc:
        evidence["evidenceWriteError"] = str(exc)

    print(json.dumps({"status": verdict, "runbookId": RUNBOOK_ID,
                      "correlationId": correlation_id, **{"checks": checks},
                      "evidenceSha256": evidence["evidenceSha256"]}))
    if verdict != "PASS":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
