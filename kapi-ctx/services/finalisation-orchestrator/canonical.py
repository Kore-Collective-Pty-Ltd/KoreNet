"""Canonical JSON and hashing — byte-compatible with the runbook-executor's
canonicalize() in Tools/runbook-executor/src/approvalEnvelope.ts so that
parametersSha256 and envelope signatures verify identically server-side."""
import hashlib
import json
import math


def canonicalize(value) -> str:
    if value is None or isinstance(value, (str, bool)):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Non-finite numbers are not valid canonical JSON")
        # json.dumps matches JSON.stringify for the JSON-safe subset we send
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonicalize(item) for item in value) + "]"
    if isinstance(value, dict):
        entries = [
            f"{json.dumps(key, ensure_ascii=False)}:{canonicalize(value[key])}"
            for key in sorted(value.keys())
        ]
        return "{" + ",".join(entries) + "}"
    raise ValueError(f"Unsupported canonical JSON value: {type(value).__name__}")


def hash_parameters(parameters: dict) -> str:
    return hashlib.sha256(canonicalize(parameters).encode("utf-8")).hexdigest()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
