"""KoreChain JSON-RPC probe — real network evidence for Genesis Block 07.

No web3 dependency; a direct eth_getBlockByNumber call over the configured
endpoint. When KORECHAIN_RPC_URL is unset the probe reports UNCONFIGURED —
it never fabricates a block result.
"""

from __future__ import annotations

import json
import urllib.request


def probe_anchor_block(rpc_url: str, block_number: int, timeout: float = 10.0) -> dict:
    """Query eth_getBlockByNumber(block_number) and verify chain evidence.

    Returns a dict with ``reachable``, ``blockFound`` and block evidence, or
    ``error`` on transport failure. Raises nothing — callers classify.
    """
    if not rpc_url.strip():
        return {"reachable": False, "blockFound": False, "error": "UNCONFIGURED"}
    request = {
        "jsonrpc": "2.0",
        "method": "eth_getBlockByNumber",
        "params": [hex(block_number), True],
        "id": 1,
    }
    try:
        req = urllib.request.Request(
            rpc_url,
            data=json.dumps(request).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        return {"reachable": False, "blockFound": False, "error": type(exc).__name__}
    if "error" in body:
        return {
            "reachable": True,
            "blockFound": False,
            "error": str(body["error"])[:200],
        }
    block = body.get("result")
    if not block:
        return {"reachable": True, "blockFound": False}
    number = int(block.get("number", "0x0"), 16)
    return {
        "reachable": True,
        "blockFound": number == block_number,
        "blockNumber": number,
        "blockHash": block.get("hash"),
        "transactionCount": len(block.get("transactions") or []),
        "timestamp": int(block.get("timestamp", "0x0"), 16),
    }
