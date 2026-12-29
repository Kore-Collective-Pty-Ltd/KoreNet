"""ChatGPT tool policy for the MCP Entra edge (fail-closed).

Loads ``chatgpt-tool-policy.v1.yaml`` and decides, per JSON-RPC message, whether
a ChatGPT request may reach the sovereign MCP gateway, and which upstream tools
ChatGPT may see. Anything not explicitly allowed is denied.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SCHEMA = "korenet.chatgpt-tool-policy/v1"
REQUIRED_PROHIBITED_TIERS = frozenset({"UNBOUNDED_PROXY", "FINANCIAL_EXECUTION"})
PROHIBITED_TIERS = REQUIRED_PROHIBITED_TIERS | {"REVIEW_REQUIRED"}
REQUIRED_METHODS = frozenset({"initialize", "tools/list", "tools/call"})
UNCLASSIFIED = "UNCLASSIFIED"


class PolicyError(ValueError):
    """The policy file is missing or invalid; the edge must not serve /mcp."""


@dataclass(frozen=True)
class Decision:
    allowed: bool
    method: str | None
    tool: str | None
    tier: str | None
    reason: str


@dataclass(frozen=True)
class Policy:
    version: str
    allowed_methods: frozenset[str]
    exposed_tiers: frozenset[str]
    tools: dict[str, str]

    def tier_of(self, tool: str) -> str:
        return self.tools.get(tool, UNCLASSIFIED)

    def is_exposed(self, tool: str) -> bool:
        return self.tier_of(tool) in self.exposed_tiers

    def decide(self, message: Any) -> Decision:
        if not isinstance(message, dict):
            return Decision(False, None, None, None, "message is not a JSON object")
        method = message.get("method")
        if method is None:
            # Client-side response to a server request (no method): pass.
            if "result" in message or "error" in message:
                return Decision(True, None, None, None, "client response")
            return Decision(False, None, None, None, "message has no method")
        if not isinstance(method, str) or method not in self.allowed_methods:
            return Decision(False, str(method), None, None, "method not allowed")
        if method != "tools/call":
            return Decision(True, method, None, None, "method allowed")
        params = message.get("params")
        name = params.get("name") if isinstance(params, dict) else None
        if not isinstance(name, str) or not name:
            return Decision(False, method, None, None, "tools/call without a name")
        if not isinstance(params.get("arguments", {}), dict):
            return Decision(False, method, name, None, "arguments must be an object")
        tier = self.tier_of(name)
        if tier in self.exposed_tiers:
            return Decision(True, method, name, tier, "tier exposed to ChatGPT")
        if tier == UNCLASSIFIED:
            reason = "tool is not classified in the ChatGPT policy"
        elif tier in PROHIBITED_TIERS:
            reason = f"tier {tier} is prohibited for ChatGPT"
        else:
            reason = f"tier {tier} is not exposed to ChatGPT (owner decision)"
        return Decision(False, method, name, tier, reason)

    def filter_tools_list(self, payload: Any) -> tuple[Any, list[str]]:
        """Drop non-exposed tools from tools/list results; mark READ tools."""
        removed: list[str] = []

        def _one(msg: Any) -> Any:
            result = msg.get("result") if isinstance(msg, dict) else None
            tools = result.get("tools") if isinstance(result, dict) else None
            if not isinstance(tools, list):
                return msg
            kept = []
            for tool in tools:
                name = tool.get("name") if isinstance(tool, dict) else None
                if isinstance(name, str) and self.is_exposed(name):
                    if self.tier_of(name) == "READ":
                        annotations = dict(tool.get("annotations") or {})
                        annotations["readOnlyHint"] = True
                        tool = {**tool, "annotations": annotations}
                    kept.append(tool)
                else:
                    removed.append(str(name))
            return {**msg, "result": {**result, "tools": kept}}

        if isinstance(payload, list):
            return [_one(m) for m in payload], removed
        return _one(payload), removed


def load_policy(path: Path) -> Policy:
    try:
        with Path(path).open(encoding="utf-8") as fh:
            raw = yaml.safe_load(fh)
    except (OSError, yaml.YAMLError) as exc:
        raise PolicyError(f"cannot read policy {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise PolicyError("policy must be a mapping")
    if raw.get("schema") != SCHEMA:
        raise PolicyError(f"policy schema must be {SCHEMA}")
    if raw.get("mode") != "FAIL_CLOSED":
        raise PolicyError("policy mode must be FAIL_CLOSED")

    methods = raw.get("allowedMethods")
    if not isinstance(methods, list) or not all(isinstance(m, str) for m in methods):
        raise PolicyError("allowedMethods must be a list of method names")
    if any("*" in m for m in methods):
        raise PolicyError("allowedMethods may not contain wildcards")
    if not REQUIRED_METHODS <= set(methods):
        raise PolicyError(f"allowedMethods must include {sorted(REQUIRED_METHODS)}")

    tiers = raw.get("tiers")
    if not isinstance(tiers, dict) or not tiers:
        raise PolicyError("tiers must be a non-empty mapping")
    # Older valid policies remain compatible; an explicit REVIEW_REQUIRED tier
    # is optional, but can never be exposed while declared.
    missing = REQUIRED_PROHIBITED_TIERS - set(tiers)
    if missing:
        raise PolicyError(f"prohibited tiers must be declared: {sorted(missing)}")
    exposed = set()
    for name, spec in tiers.items():
        if not isinstance(spec, dict) or not isinstance(spec.get("exposed"), bool):
            raise PolicyError(f"tier {name} needs a boolean 'exposed'")
        prohibited = spec.get("prohibited") is True
        if name in PROHIBITED_TIERS and not prohibited:
            raise PolicyError(f"tier {name} must stay prohibited")
        if prohibited and spec["exposed"]:
            raise PolicyError(f"prohibited tier {name} cannot be exposed")
        if spec["exposed"]:
            exposed.add(name)

    tools = raw.get("tools")
    if not isinstance(tools, dict) or not tools:
        raise PolicyError("tools must be a non-empty mapping")
    for tool, tier in tools.items():
        if not isinstance(tool, str) or not isinstance(tier, str) or tier not in tiers:
            raise PolicyError(f"tool {tool} has unknown tier {tier!r}")

    # Operational execution is a dedicated exact tool contract, never a generic tier.
    if "executor.execute" in tools and tools["executor.execute"] != "OPERATIONAL_EXECUTION":
        raise PolicyError("executor.execute requires its dedicated operational tier")
    if any(tier == "OPERATIONAL_EXECUTION" and tool != "executor.execute" for tool, tier in tools.items()):
        raise PolicyError("operational execution tier accepts only executor.execute")

    aliases = raw.get("diagnosticAliases", [])
    if not isinstance(aliases, list):
        raise PolicyError("diagnosticAliases must be a list")
    for canonical in aliases:
        if not isinstance(canonical, str) or canonical.count(".") != 1:
            raise PolicyError("invalid diagnostic tool name")
        tier = tools.get(canonical)
        if tier not in {"READ", "READ_SENSITIVE", "MEMORY_READ"}:
            raise PolicyError("diagnostic alias requires a classified read tool")
        alias = canonical.replace(".", "_")
        if alias in tools:
            raise PolicyError("duplicate diagnostic alias")
        tools[alias] = tier

    return Policy(
        version=str(raw.get("version", "")),
        allowed_methods=frozenset(methods),
        exposed_tiers=frozenset(exposed),
        tools={str(k): str(v) for k, v in tools.items()},
    )


def correlation_id(message: Any, header_value: str | None) -> str:
    """Caller-supplied correlationId (UUID) if valid, else header, else new."""
    for candidate in (_argument_correlation(message), header_value):
        if candidate:
            try:
                return str(uuid.UUID(str(candidate)))
            except ValueError:
                continue
    return str(uuid.uuid4())


def _argument_correlation(message: Any) -> str | None:
    if not isinstance(message, dict):
        return None
    params = message.get("params")
    args = params.get("arguments") if isinstance(params, dict) else None
    value = args.get("correlationId") if isinstance(args, dict) else None
    return value if isinstance(value, str) else None


def with_correlation(message: dict, corr_id: str) -> dict:
    """Return a tools/call message whose arguments carry ``corr_id``."""
    params = dict(message.get("params") or {})
    args = dict(params.get("arguments") or {})
    args["correlationId"] = corr_id
    params["arguments"] = args
    return {**message, "params": params}


def denial(message: Any, decision: Decision, corr_id: str) -> dict:
    msg_id = message.get("id") if isinstance(message, dict) else None
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {
            "code": -32003,
            "message": "Denied by KoreNet ChatGPT policy",
            "data": {
                "status": "DENIED_BY_POLICY",
                "tool": decision.tool,
                "method": decision.method,
                "tier": decision.tier,
                "reason": decision.reason,
                "correlationId": corr_id,
            },
        },
    }


def rewrite_sse(body: str, policy: Policy) -> tuple[str, list[str]]:
    """Apply tools/list filtering to each ``data:`` line of an SSE body."""
    removed: list[str] = []
    out = []
    for line in body.split("\n"):
        if line.startswith("data:"):
            raw = line[5:].strip()
            try:
                payload = json.loads(raw)
            except ValueError:
                out.append(line)
                continue
            filtered, gone = policy.filter_tools_list(payload)
            removed.extend(gone)
            out.append("data: " + json.dumps(filtered, separators=(",", ":")))
        else:
            out.append(line)
    return "\n".join(out), removed
