"""Tools management.

  * **Hub catalog** — the MCP hub servers/tools the fleet can load, merged from
    ``config/fleet/mcp-hub.json`` and ``.vscode/mcp.json``.
  * **Agent tool scan** — which agents grant a given tool (parsed from each
    ``.agent.md`` frontmatter ``tools:`` list).
  * **Agent tool update** — add/remove tool grants across the relevant agents by
    editing the frontmatter ``tools:`` list in place (source-config edit; the
    state-change gate for live/financial ops is unaffected).
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from .config import Settings
from .logging_utils import get_logger, log

_LOG = get_logger("tools")

# MCP hub contract version. v2 adds required-surface tracking, fail-closed
# status/alerts (a required surface that is missing/undeployed => status
# "degraded" so the gateway raises a CRITICAL alert instead of silently
# dropping it) and per-server probe metadata used by the reconnect endpoint.
HUB_VERSION = "2.0.0"

# Code-floor required surfaces: these MUST be present + deployed in every
# application surface (copilot / teams / windows / web). Enforced even if the
# hub file itself vanishes (that is exactly the silent-drop this guards
# against). Union'd with any hub entry flagged "required": true.
REQUIRED_SURFACE_KEYS: frozenset[str] = frozenset({"korenet-tools"})

_TOOLS_LINE_RE = re.compile(r"^(tools:\s*\[)(.*)(\]\s*)$", re.MULTILINE)
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _read_json(path: Path, *, warn_if_missing: bool = True) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        if warn_if_missing:
            log(_LOG, logging.WARNING, "hub file unreadable", path=str(path), error=str(exc))
        return {}
    except (OSError, json.JSONDecodeError) as exc:
        log(_LOG, logging.WARNING, "hub file unreadable", path=str(path), error=str(exc))
        return {}


def _effective_base_url(entry: dict) -> str | None:
    """Resolve a hub entry's base URL: env override (baseUrlEnvVar) else default."""
    env_var = entry.get("baseUrlEnvVar")
    if env_var:
        val = os.environ.get(env_var, "").strip()
        if val:
            return val
    default = entry.get("defaultBaseUrl")
    return default or None


def _probe_url(base_url: str | None, status_path: str | None) -> str | None:
    """Reconnect/health probe target. ``statusPath`` is host-absolute (starts
    with '/'), so it resolves against the base URL's origin (scheme://host) —
    an MCP server's base ends in ``/mcp`` but its health lives at the root
    ``/health``. With no statusPath, the base URL itself is the probe target."""
    if not base_url:
        return None
    if not status_path:
        return base_url
    parsed = urlparse(base_url)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}{status_path}"
    return base_url.rstrip("/") + status_path


def load_hub_catalog(settings: Settings) -> dict:
    """Merge the hub registries into one normalized v2 catalog.

    v2 additions:
      * ``required`` / ``surfaces`` per server + a code-floor of required
        surfaces, so a missing/undeployed required surface yields
        ``status: "degraded"`` (fail-closed) and structured ``alerts`` rather
        than a silent drop.
      * ``baseUrl`` / ``statusPath`` / ``probeUrl`` per server so an application
        can reconnect (re-probe) any hub server/tool via ``/api/tools/reconnect``.
    """
    root = settings.repo_root
    servers: dict[str, dict] = {}
    file_required: set[str] = set()

    hub = _read_json(root / "config" / "fleet" / "mcp-hub.json")
    for entry in hub.get("servers", []) if isinstance(hub, dict) else []:
        key = entry.get("key")
        if not key:
            continue
        base_url = _effective_base_url(entry)
        status_path = entry.get("statusPath")
        probe_url = _probe_url(base_url, status_path)
        required = bool(entry.get("required", False))
        if required:
            file_required.add(key)
        servers[key] = {
            "key": key,
            "kind": entry.get("kind"),
            "tier": entry.get("tier"),
            "deployed": entry.get("deployed", False),
            "required": required,
            "surfaces": entry.get("surfaces", []),
            "description": entry.get("description", ""),
            "baseUrl": base_url,
            "statusPath": status_path,
            "probeUrl": probe_url,
            "transport": "http" if base_url else None,
            "source": "mcp-hub.json",
            "writeGated": entry.get("tier") == "WriteGated",
        }

    # The VS Code overlay is not mounted in the runtime image. The canonical
    # fleet hub above remains required and fail-closed.
    vscode = _read_json(root / ".vscode" / "mcp.json", warn_if_missing=False)
    vservers = vscode.get("servers", {}) if isinstance(vscode, dict) else {}
    for key, spec in vservers.items():
        existing = servers.get(key, {})
        url = spec.get("url")
        existing.update(
            {
                "key": key,
                "transport": "http" if url else "stdio",
                "url": url,
                "command": spec.get("command"),
                "probeUrl": existing.get("probeUrl") or url,
                "source": (existing.get("source", "") + "+.vscode/mcp.json").lstrip("+"),
            }
        )
        servers[key] = existing

    required_all = set(REQUIRED_SURFACE_KEYS) | file_required
    required_missing = sorted(
        k for k in required_all
        if k not in servers or servers[k].get("deployed") is False
    )
    alerts = [
        {
            "severity": "CRITICAL",
            "code": "REQUIRED_HUB_SURFACE_MISSING",
            "key": k,
            "message": (
                f"Required MCP hub surface '{k}' is missing or undeployed \u2014 it must "
                f"be available in copilot/teams/windows/web. Fail-closed alert raised."
            ),
        }
        for k in required_missing
    ]

    catalog = sorted(servers.values(), key=lambda s: s.get("key", ""))
    return {
        "hubVersion": HUB_VERSION,
        "status": "degraded" if required_missing else "ok",
        "serverCount": len(catalog),
        "requiredSurfaces": sorted(required_all),
        "requiredMissing": required_missing,
        "alerts": alerts,
        "servers": catalog,
    }


def _split_tools(inner: str) -> list[str]:
    """Split a frontmatter tools list body respecting single-quoted tokens."""
    tokens: list[str] = []
    buf = ""
    in_quote = False
    for ch in inner:
        if ch == "'":
            in_quote = not in_quote
            buf += ch
        elif ch == "," and not in_quote:
            tok = buf.strip()
            if tok:
                tokens.append(tok)
            buf = ""
        else:
            buf += ch
    tok = buf.strip()
    if tok:
        tokens.append(tok)
    return tokens


def _tool_key(token: str) -> str:
    return token.strip().strip("'\"")


def _agent_files(settings: Settings) -> list[Path]:
    agents_dir = settings.repo_root / ".github" / "agents"
    return sorted(agents_dir.glob("*.agent.md")) if agents_dir.is_dir() else []


def scan_agents(settings: Settings, tool: str | None = None) -> dict:
    """Report each agent's tool grants (optionally filtered to one tool)."""
    result: list[dict] = []
    target = _tool_key(tool) if tool else None
    for path in _agent_files(settings):
        text = path.read_text(encoding="utf-8", errors="replace")
        fm = _FRONTMATTER_RE.match(text)
        tokens: list[str] = []
        if fm:
            m = _TOOLS_LINE_RE.search(fm.group(1))
            if m:
                tokens = [_tool_key(t) for t in _split_tools(m.group(2))]
        agent_id = path.name[: -len(".agent.md")]
        entry = {"agentId": agent_id, "toolCount": len(tokens)}
        if target is not None:
            entry["hasTool"] = target in tokens
        else:
            entry["tools"] = tokens
        result.append(entry)
    summary: dict = {"agentCount": len(result), "agents": result}
    if target is not None:
        summary["tool"] = target
        summary["granted"] = [a["agentId"] for a in result if a.get("hasTool")]
        summary["missing"] = [a["agentId"] for a in result if not a.get("hasTool")]
    return summary


def update_agents(
    settings: Settings,
    add: list[str] | None = None,
    remove: list[str] | None = None,
    agent_ids: list[str] | None = None,
) -> dict:
    """Add/remove tool grants in the frontmatter ``tools:`` list of the given
    agents (all agents when ``agent_ids`` is omitted). Preserves ordering and
    everything else in the file. Returns a per-agent change report.
    """
    add = [_tool_key(t) for t in (add or []) if t.strip()]
    remove = [_tool_key(t) for t in (remove or []) if t.strip()]
    if not add and not remove:
        return {"changed": [], "unchanged": [], "error": "nothing to add or remove"}
    wanted = set(agent_ids) if agent_ids else None
    changed: list[dict] = []
    unchanged: list[str] = []

    for path in _agent_files(settings):
        agent_id = path.name[: -len(".agent.md")]
        if wanted is not None and agent_id not in wanted:
            continue
        text = path.read_text(encoding="utf-8")
        fm = _FRONTMATTER_RE.match(text)
        if not fm:
            unchanged.append(agent_id)
            continue
        front = fm.group(1)
        m = _TOOLS_LINE_RE.search(front)
        if not m:
            unchanged.append(agent_id)
            continue
        tokens = _split_tools(m.group(2))
        keys = [_tool_key(t) for t in tokens]
        added: list[str] = []
        removed: list[str] = []

        # Remove first.
        new_tokens: list[str] = []
        for tok, key in zip(tokens, keys):
            if key in remove:
                removed.append(key)
                continue
            new_tokens.append(tok)
        # Then add (append before a trailing 'todo' if present, else at end),
        # skipping any already granted.
        present = {_tool_key(t) for t in new_tokens}
        to_add = [a for a in add if a not in present]
        if to_add:
            # Quote namespaced tools (containing '/') to match repo convention.
            formatted = [f"'{a}'" if "/" in a else a for a in to_add]
            if new_tokens and _tool_key(new_tokens[-1]) == "todo":
                new_tokens = new_tokens[:-1] + formatted + [new_tokens[-1]]
            else:
                new_tokens = new_tokens + formatted
            added = to_add

        if not added and not removed:
            unchanged.append(agent_id)
            continue

        new_line = f"{m.group(1)}{', '.join(new_tokens)}{m.group(3).rstrip()}"
        new_front = front[: m.start()] + new_line + front[m.end() :]
        new_text = text[: fm.start(1)] + new_front + text[fm.end(1) :]
        path.write_text(new_text, encoding="utf-8")
        changed.append({"agentId": agent_id, "added": added, "removed": removed})
        log(_LOG, logging.INFO, "agent tool grant updated", agentId=agent_id, added=added, removed=removed)

    return {"changed": changed, "unchanged": unchanged, "add": add, "remove": remove}
