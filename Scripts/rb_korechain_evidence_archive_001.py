#!/usr/bin/env python3
"""Archive KoreChain state before a genesis reset.

RB-KORECHAIN-EVIDENCE-ARCHIVE-001 — read-only JSON-RPC capture of everything a
chain replacement makes unverifiable: genesis block hash, chain tip, Clique
signer set, receipts and full transactions for declared evidence txs, and
runtime bytecode for declared contracts. Emits a hash-addressed evidence
document under KORENET_EVIDENCE_DIR. Never sends a transaction.
"""
import hashlib
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-KORECHAIN-EVIDENCE-ARCHIVE-001"
REQUESTED_ACTION = "ARCHIVE_KORECHAIN_STATE"
DISABLE_ENV = "RUNBOOK_DISABLE_KORECHAIN_EVIDENCE_ARCHIVE"
_HEX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")
_HEX_ADDR = re.compile(r"^0x[0-9a-fA-F]{40}$")


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def rpc(url: str, method: str, params: list):
    body = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    ).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if "error" in payload:
        raise RuntimeError(f"{method}: {payload['error']}")
    return payload.get("result")


def try_rpc(url: str, method: str, params: list):
    try:
        return {"status": "OK", "result": rpc(url, method, params)}
    except Exception as exc:  # noqa: BLE001 — recorded, never silently dropped
        return {"status": "UNAVAILABLE", "error": str(exc)}


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    rpc_url = os.environ.get("KORECHAIN_RPC_URL", "").strip()
    if not rpc_url:
        fail("KORECHAIN_RPC_URL is not configured")

    tx_hashes = parameters.get("transactionHashes") or []
    if not isinstance(tx_hashes, list) or any(
        not isinstance(tx, str) or not _HEX_HASH.fullmatch(tx) for tx in tx_hashes
    ):
        fail("transactionHashes must be 0x-prefixed 32-byte hashes")
    contracts = parameters.get("contractAddresses") or []
    if not isinstance(contracts, list) or any(
        not isinstance(addr, str) or not _HEX_ADDR.fullmatch(addr)
        for addr in contracts
    ):
        fail("contractAddresses must be 0x-prefixed 20-byte addresses")

    execute = parameters.get("execute") is True
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )

    genesis = rpc(rpc_url, "eth_getBlockByNumber", ["0x0", True])
    latest_number = rpc(rpc_url, "eth_blockNumber", [])
    latest = rpc(rpc_url, "eth_getBlockByNumber", [latest_number, True])
    signers = try_rpc(rpc_url, "clique_getSigners", ["latest"])

    document = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
        "capturedAt": datetime.now(timezone.utc).isoformat(),
        "rpcUrl": rpc_url,
        "chainId": int(rpc(rpc_url, "eth_chainId", []), 16),
        "netVersion": try_rpc(rpc_url, "net_version", []),
        "genesisBlock": genesis,
        "genesisHash": (genesis or {}).get("hash"),
        "headBlockNumber": int(latest_number, 16),
        "headBlock": latest,
        "cliqueSigners": signers,
        "transactions": {},
        "contracts": {},
    }

    for tx_hash in tx_hashes:
        receipt = try_rpc(rpc_url, "eth_getTransactionReceipt", [tx_hash])
        transaction = try_rpc(rpc_url, "eth_getTransactionByHash", [tx_hash])
        block = None
        result = receipt.get("result") if isinstance(receipt, dict) else None
        if isinstance(result, dict) and result.get("blockNumber"):
            block = try_rpc(
                rpc_url, "eth_getBlockByNumber", [result["blockNumber"], True]
            )
        document["transactions"][tx_hash.lower()] = {
            "receipt": receipt,
            "transaction": transaction,
            "block": block,
        }

    for address in contracts:
        code = rpc(rpc_url, "eth_getCode", [address, "latest"])
        document["contracts"][address.lower()] = {
            "codePresent": isinstance(code, str) and code not in ("0x", "0x0"),
            "runtimeCodeSha256": (
                hashlib.sha256(bytes.fromhex(code[2:])).hexdigest()
                if isinstance(code, str) and code.startswith("0x")
                else None
            ),
            "nonce": try_rpc(rpc_url, "eth_getTransactionCount", [address, "latest"]),
            "balanceWei": try_rpc(rpc_url, "eth_getBalance", [address, "latest"]),
        }

    digest = hashlib.sha256(
        json.dumps(document, sort_keys=True, default=str, allow_nan=False).encode(
            "utf-8"
        )
    ).hexdigest()
    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": document["correlationId"],
        "documentSha256": digest,
        "genesisHash": document["genesisHash"],
        "chainId": document["chainId"],
        "headBlockNumber": document["headBlockNumber"],
        "transactionsArchived": len(document["transactions"]),
        "contractsArchived": len(document["contracts"]),
        "mode": "EXECUTED" if execute else "DRY_RUN",
    }
    if not execute:
        summary["note"] = "execute=true writes the evidence document"
        print(json.dumps(summary, sort_keys=True))
        return

    target_dir = Path(evidence_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"korechain-evidence-archive-{digest[:16]}.json"
    target.write_text(
        json.dumps(document, sort_keys=True, default=str, allow_nan=False, indent=2),
        encoding="utf-8",
    )
    summary["evidenceFile"] = str(target)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
