"""Prepare unsigned checkpoint evidence offline; never verify consensus or submit it."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID


def _hash(value: Any, field: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-f]{64}", value):
        raise ValueError(f"{field} must be a lowercase 32-byte hex hash")
    return value


def _integer(value: Any, field: str, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return value


def _quantity(value: Any, field: str) -> int:
    if not isinstance(value, str) or not re.fullmatch(
        r"0x(?:0|[1-9a-f][0-9a-f]*)", value
    ):
        raise ValueError(f"{field} must be a canonical JSON-RPC hex quantity")
    return int(value, 16)


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def prepare_checkpoint(evidence: dict[str, Any]) -> dict[str, Any]:
    """Compare supplied observations against explicit operator-selected identity pins."""
    correlation_id = str(UUID(evidence["correlationId"]))
    causation_id = str(UUID(evidence["causationId"]))
    timestamp = evidence["timestampUtc"]
    parsed_timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if parsed_timestamp.utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("timestampUtc must explicitly use UTC")
    chain_id = _integer(evidence["expectedChainId"], "expectedChainId", 1)
    genesis_hash = _hash(evidence["expectedGenesisHash"], "expectedGenesisHash")
    block_number = _integer(evidence["blockNumber"], "blockNumber", 1)
    minimum_depth = _integer(evidence["minimumDescendants"], "minimumDescendants", 1)
    observations = evidence["observations"]
    if not isinstance(observations, list) or len(observations) < 2:
        raise ValueError("At least two source observations are required")

    source_ids: set[str] = set()
    sources = []
    checkpoint = None
    for observation in observations:
        source_id = observation["sourceId"]
        if not isinstance(source_id, str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,64}", source_id
        ):
            raise ValueError("sourceId must be a non-sensitive source label")
        if source_id in source_ids:
            raise ValueError("Duplicate sourceId")
        source_ids.add(source_id)
        if _quantity(observation["chainId"], "chainId") != chain_id:
            raise ValueError("Source chainId does not match the pin")
        if _hash(observation["genesisHash"], "genesisHash") != genesis_hash:
            raise ValueError("Source genesisHash does not match the pin")
        if observation["syncing"] is not False:
            raise ValueError("Source must explicitly report syncing=false")
        head = _quantity(observation["headNumber"], "headNumber")
        block = observation["block"]
        if _quantity(block["number"], "block.number") != block_number:
            raise ValueError("Source returned the wrong block height")
        if head - block_number < minimum_depth:
            raise ValueError("Insufficient reported descendants")
        candidate = {
            "chainId": chain_id,
            "genesisHash": genesis_hash,
            "blockNumber": block_number,
            "blockHash": _hash(block["hash"], "block.hash"),
            "parentHash": _hash(block["parentHash"], "block.parentHash"),
            "stateRoot": _hash(block["stateRoot"], "block.stateRoot"),
        }
        if checkpoint is not None and candidate != checkpoint:
            raise ValueError("Conflicting source checkpoints")
        checkpoint = candidate
        sources.append({"sourceId": source_id, "reportedHeadNumber": head})

    return {
        "schemaVersion": 1,
        "eventType": "korechain.checkpoint.prepared",
        "correlationId": correlation_id,
        "causationId": causation_id,
        "timestampUtc": timestamp,
        "status": "UNSIGNED_UNPUBLISHED",
        "checkpoint": checkpoint,
        "checkpointId": hashlib.sha256(_canonical(checkpoint)).hexdigest(),
        "evidenceSha256": hashlib.sha256(_canonical(evidence)).hexdigest(),
        "minimumDescendants": minimum_depth,
        "sources": sorted(sources, key=lambda source: source["sourceId"]),
        "verification": {
            "suppliedObservationsAgree": True,
            "sourceIndependenceVerified": False,
            "headerHashVerified": False,
            "ancestryVerified": False,
            "consensusVerified": False,
            "freshnessVerified": False,
        },
    }


def prepare_rpc_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Validate captured read-only RPC exchanges without trusting transport provenance."""
    block_number = _integer(bundle["blockNumber"], "blockNumber", 1)
    required = {
        "chainId": ("eth_chainId", []),
        "genesis": ("eth_getBlockByNumber", ["0x0", False]),
        "syncing": ("eth_syncing", []),
        "head": ("eth_blockNumber", []),
        "block": ("eth_getBlockByNumber", [hex(block_number), False]),
    }
    observations = []
    captures = bundle["captures"]
    if not isinstance(captures, list) or len(captures) < 2:
        raise ValueError("At least two source captures are required")
    for capture in captures:
        exchanges = capture["exchanges"]
        if not isinstance(exchanges, dict) or exchanges.keys() != required.keys():
            raise ValueError("Capture must contain exactly the required RPC exchanges")
        results = {}
        request_ids: set[tuple[type, Any]] = set()
        for label, (method, parameters) in required.items():
            exchange = exchanges[label]
            request, response = exchange["request"], exchange["response"]
            if not isinstance(request, dict) or not isinstance(response, dict):
                raise ValueError("RPC request and response must be objects")
            if request.get("jsonrpc") != "2.0" or response.get("jsonrpc") != "2.0":
                raise ValueError("RPC version must be 2.0")
            request_id = request.get("id")
            if type(request_id) not in (int, str) or request_id == "":
                raise ValueError("RPC request id must be an integer or nonempty string")
            identity = (type(request_id), request_id)
            if identity in request_ids:
                raise ValueError("Duplicate RPC request id within source capture")
            request_ids.add(identity)
            response_id = response.get("id")
            if type(response_id) is not type(request_id) or response_id != request_id:
                raise ValueError("RPC response id does not match request")
            if request.get("method") != method or _canonical(
                request.get("params")
            ) != _canonical(parameters):
                raise ValueError("Unexpected RPC method or parameters")
            if (
                "error" in response
                or "result" not in response
                or response["result"] is None
            ):
                raise ValueError("RPC response failed or lacks a non-null result")
            results[label] = response["result"]
        genesis = results["genesis"]
        if (
            not isinstance(genesis, dict)
            or _quantity(genesis.get("number"), "genesis.number") != 0
        ):
            raise ValueError("Genesis response must be block zero")
        if not isinstance(results["block"], dict):
            raise ValueError("Block response must be an object")
        observations.append(
            {
                "sourceId": capture["sourceId"],
                "chainId": results["chainId"],
                "genesisHash": genesis["hash"],
                "syncing": results["syncing"],
                "headNumber": results["head"],
                "block": results["block"],
            }
        )
    evidence = {
        field: bundle[field]
        for field in (
            "correlationId",
            "causationId",
            "timestampUtc",
            "expectedChainId",
            "expectedGenesisHash",
            "blockNumber",
            "minimumDescendants",
        )
    }
    evidence["observations"] = observations
    result = prepare_checkpoint(evidence)
    result["rpcBundleSha256"] = hashlib.sha256(_canonical(bundle)).hexdigest()
    result["verification"]["rpcExchangeStructureValidated"] = True
    result["verification"]["transportProvenanceVerified"] = False
    return result


def prepare_amadeus_call(
    evidence: dict[str, Any], *, rpc_bundle: bool = False
) -> dict[str, Any]:
    """Encode attestation arguments only, with no destination, signature or transaction."""
    result = (
        prepare_rpc_bundle(evidence) if rpc_bundle else prepare_checkpoint(evidence)
    )
    checkpoint = result["checkpoint"]
    if checkpoint["chainId"] > 2**64 - 1 or checkpoint["blockNumber"] > 2**64 - 1:
        raise ValueError("Amadeus registry requires uint64 chain ID and height")
    record = "|".join(
        [
            str(checkpoint["chainId"]),
            checkpoint["genesisHash"],
            str(checkpoint["blockNumber"]),
            checkpoint["blockHash"],
            checkpoint["parentHash"],
            checkpoint["stateRoot"],
            result["correlationId"],
            result["causationId"],
        ]
    )
    result["amadeusCallTemplate"] = {
        "format": "korechain-attestation-v1",
        "function": "submit",
        "args": [record],
        "transactionBuilt": False,
    }
    return result


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "evidence", type=Path, help="Local JSON observations and identity pins"
    )
    parser.add_argument(
        "--rpc-bundle", action="store_true", help="Validate captured RPC exchanges"
    )
    parser.add_argument(
        "--amadeus-call",
        action="store_true",
        help="Include unsigned registry arguments",
    )
    args = parser.parse_args()
    evidence = json.loads(
        args.evidence.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
    )
    prepare = prepare_rpc_bundle if args.rpc_bundle else prepare_checkpoint
    result = (
        prepare_amadeus_call(evidence, rpc_bundle=args.rpc_bundle)
        if args.amadeus_call
        else prepare(evidence)
    )
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
