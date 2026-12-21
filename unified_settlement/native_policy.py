"""Resolve a member-desk handoff. A policy definition never grants execution."""

import hashlib
import json
import os
import re

# Only installed adapters can be bound. A ConfigMap cannot relabel a bank rail.
_ADAPTERS = {
    "USETTL": ("network", "USETTL", {"USETTLE"}),
    "UNIVERSAL_SETTLEMENT": ("pipeline", "universal-settlement", set()),
    "UNIFIED_SETTLEMENT": ("engine", "unified", {"UNIFIED"}),
}


class NativePolicyError(ValueError):
    pass


def policy():
    raw = os.environ.get("KORENET_NATIVE_POLICY", "")
    try:
        doc = json.loads(raw)
        if (
            set(doc) != {"version", "definitions", "allowedCombinations"}
            or type(doc["version"]) is not int
            or doc["version"] != 1
            or not isinstance(doc["definitions"], list)
        ):
            raise ValueError
        seen = set()
        for d in doc["definitions"]:
            kind, binding, aliases = _ADAPTERS[d["id"]]
            if (
                set(d) != {"id", "kind", "binding", "aliases", "scope", "enabled"}
                or d["id"] in seen
                or d["kind"] != kind
                or d["binding"] != binding
                or d["scope"] != "MEMBER_LEDGER_ONLY"
                or type(d["enabled"]) is not bool
                or not isinstance(d["aliases"], list)
                or len(d["aliases"]) != len(set(d["aliases"]))
                or not set(d["aliases"]) <= aliases
            ):
                raise ValueError
            seen.add(d["id"])
        if seen != set(_ADAPTERS):
            raise ValueError
        combinations = doc["allowedCombinations"]
        if not isinstance(combinations, list):
            raise ValueError
        modes = set()
        for row in combinations:
            if (
                not isinstance(row, dict)
                or set(row) != {"network", "pipeline", "engine", "mode"}
                or row["network"] != "USETTL"
                or row["pipeline"] != "UNIVERSAL_SETTLEMENT"
                or row["engine"] != "UNIFIED_SETTLEMENT"
                or row["mode"] in modes
                or row["mode"] not in {"unified", "slt", "dlt-broadcast"}
            ):
                raise ValueError
            modes.add(row["mode"])
    except (KeyError, ValueError, TypeError, RecursionError) as exc:
        raise NativePolicyError("NATIVE_POLICY_INVALID") from exc
    return {**doc, "revision": hashlib.sha256(raw.encode()).hexdigest()[:12]}


def resolve_native_route(
    name: str,
    *,
    network="USETTL",
    pipeline="UNIVERSAL_SETTLEMENT",
    engine="UNIFIED_SETTLEMENT",
    settlementMode=None,
    policyRevision=None,
):
    doc = policy()
    if policyRevision is not None and doc["revision"] != policyRevision:
        raise NativePolicyError("NATIVE_POLICY_REVISION_MISMATCH")
    definitions = doc["definitions"]

    def component(value, kind=None):
        if not isinstance(value, str):
            raise NativePolicyError("UNKNOWN_NATIVE_ROUTE")
        key = re.sub(r"[ _-]+", "_", value.strip().upper())
        for item in definitions:
            if key in [item["id"], *item["aliases"]] and (
                not kind or item["kind"] == kind
            ):
                return item
        raise NativePolicyError("UNKNOWN_NATIVE_ROUTE")

    match = component(name)
    if not all(d["enabled"] for d in definitions):
        raise NativePolicyError("NATIVE_PATH_DISABLED")
    selected = {
        kind: component(value, kind)
        for kind, value in (
            ("network", network),
            ("pipeline", pipeline),
            ("engine", engine),
        )
    }
    mode = selected["engine"]["binding"] if settlementMode is None else settlementMode
    if not isinstance(mode, str):
        raise NativePolicyError("UNKNOWN_NATIVE_ROUTE")
    mode = mode.strip().lower()
    if mode not in ("slt", "dlt-broadcast", "unified"):
        mode = component(mode, "engine")["binding"]
    row = {kind: d["id"] for kind, d in selected.items()}
    row["mode"] = mode
    if row not in doc["allowedCombinations"]:
        raise NativePolicyError("NATIVE_COMBINATION_DENIED")
    return {
        "revision": doc["revision"],
        "requestedComponent": match["id"],
        "kind": match["kind"],
        "combination": row,
        "scope": match["scope"],
        "state": "NODE_DESK_HANDOFF_REQUIRED",
        "nextTool": "nodedesk.crossing_create",
        "submitted": False,
        "settled": False,
    }
