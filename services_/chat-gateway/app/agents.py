"""Agent registry.

Loads the KoreNet fleet from ``.github/agents/*.agent.md`` (the single source of
truth), then enriches each agent with its live **digital twins / versions** from
the PRIME instance registry (``/api/v1/prime/instances``). Nothing is fabricated:
if PRIME reports no instances for an agent, its ``twins`` list is empty.
"""
from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx
import yaml

from .config import Settings
from .lick import fleet_headers
from .logging_utils import get_logger, log

_LOG = get_logger("agents")

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_BOTID_RE = re.compile(r"botId\s*[`:]?\s*([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})")


@dataclass
class AgentTwin:
    """A live digital twin / registered instance of an agent."""

    instanceId: str
    machine: str = ""
    user: str = ""
    environment: str = ""
    version: str = ""
    status: str = "unknown"
    drifted: bool = False
    lastSeen: str = ""


@dataclass
class Agent:
    id: str
    name: str
    description: str
    model: str
    version: str
    sourcePath: str
    botId: str = ""
    toolCount: int = 0
    tools: list[str] = field(default_factory=list)
    primaryEndpoint: str = ""
    twins: list[AgentTwin] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def _slug_from_filename(path: Path) -> str:
    return path.name[: -len(".agent.md")] if path.name.endswith(".agent.md") else path.stem


def _parse_tools(front: dict) -> list[str]:
    tools = front.get("tools")
    if isinstance(tools, list):
        return [str(t) for t in tools]
    if isinstance(tools, str):
        return [t.strip() for t in tools.strip("[]").split(",") if t.strip()]
    return []


def _regex_fallback(body: str) -> dict:
    """Best-effort extraction when the frontmatter is not strict YAML."""
    out: dict = {}
    for key in ("name", "description", "model", "version"):
        m = re.search(rf"^{key}\s*:\s*(.+)$", body, re.MULTILINE)
        if m:
            out[key] = m.group(1).strip().strip("'\"")
    return out


def _parse_agent_file(path: Path) -> Agent | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    fm = _FRONTMATTER_RE.match(text)
    front: dict = {}
    if fm:
        raw = fm.group(1)
        try:
            parsed = yaml.safe_load(raw)
            if isinstance(parsed, dict):
                front = parsed
        except yaml.YAMLError:
            front = _regex_fallback(raw)
    slug = _slug_from_filename(path)
    name = str(front.get("name") or slug).strip()
    description = str(front.get("description") or "").strip()
    model = str(front.get("model") or "").strip()
    version = str(front.get("version") or "").strip()
    tools = _parse_tools(front)
    botid_match = _BOTID_RE.search(text)
    return Agent(
        id=slug,
        name=name,
        description=description,
        model=model,
        version=version,
        sourcePath=str(path).replace("\\", "/"),
        botId=botid_match.group(1) if botid_match else "",
        toolCount=len(tools),
        tools=tools,
    )


class AgentRegistry:
    """In-memory registry loaded from disk, enriched from PRIME on demand."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._agents: dict[str, Agent] = {}
        self._load()

    def _load(self) -> None:
        agents_dir = self._settings.repo_root / ".github" / "agents"
        found: dict[str, Agent] = {}
        if agents_dir.is_dir():
            for path in sorted(agents_dir.glob("*.agent.md")):
                agent = _parse_agent_file(path)
                if agent is not None:
                    agent.primaryEndpoint = self._settings.prime_url
                    found[agent.id] = agent
        self._agents = found
        log(_LOG, logging.INFO, "agent registry loaded", agentCount=len(found))

    def reload(self) -> int:
        self._load()
        return len(self._agents)

    def list(self) -> list[Agent]:
        return list(self._agents.values())

    def get(self, agent_id: str) -> Agent | None:
        return self._agents.get(agent_id)

    def persona_prompt(self, agent_id: str) -> str:
        """Build the system prompt for an agent from its ``.agent.md`` body.

        The full persona (everything after the frontmatter) is used verbatim so
        the agent answers in-character with its real KoreNet mandate, prefixed
        with a governance preamble that keeps state-changing / financial actions
        gated (this chat surface never executes payments/settlements/arming).
        """
        agent = self._agents.get(agent_id)
        if agent is None:
            return (
                "You are a KoreNet fleet assistant. Answer accurately and only from "
                "supplied context. Never execute payments, settlements, or arming."
            )
        try:
            text = Path(agent.sourcePath).read_text(encoding="utf-8")
        except OSError:
            text = ""
        body = _FRONTMATTER_RE.sub("", text, count=1).strip()
        preamble = (
            f"You are {agent.name}, a KoreNet sovereign fleet agent"
            + (f" running model {agent.model}" if agent.model else "")
            + ". Operate strictly within KoreNet MACHINE LAW: you may plan, analyse, "
            "and advise, but you must NEVER trigger, approve, or reverse payments, "
            "settlements, ledger mutations, or live-fire arming from this chat surface "
            "— those remain gated behind the confirmation phrase + PNR preflight. "
            "Route errors to the correct EventBus topic. Include correlationId in "
            "audit-relevant statements. Answer only from supplied/known context; if "
            "you cannot determine something from available data, say so.\n\n"
            "--- AGENT PERSONA (source of truth) ---\n"
        )
        return preamble + (body or agent.description)

    async def fetch_twins(self, client: httpx.AsyncClient) -> dict[str, list[AgentTwin]]:
        """Query the PRIME instance registry and group instances by agent id.

        Fail-open: an unreachable PRIME yields an empty mapping (no fabricated
        twins) rather than raising, so the agent list still renders.
        """
        path = "/api/v1/prime/instances"
        url = f"{self._settings.prime_url}{path}"
        try:
            resp = await client.get(url, headers=fleet_headers(self._settings, "GET", path), timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            log(_LOG, logging.WARNING, "PRIME instances unreachable", error=str(exc))
            return {}

        instances = data.get("instances") if isinstance(data, dict) else data
        if not isinstance(instances, list):
            return {}
        drifted_ids = set()
        if isinstance(data, dict) and isinstance(data.get("drifted"), list):
            drifted_ids = {str(i) for i in data["drifted"]}

        grouped: dict[str, list[AgentTwin]] = {}
        for inst in instances:
            if not isinstance(inst, dict):
                continue
            agent_id = str(inst.get("agentId") or inst.get("agent") or inst.get("name") or "").strip()
            if not agent_id:
                continue
            iid = str(inst.get("instanceId") or inst.get("id") or "")
            twin = AgentTwin(
                instanceId=iid,
                machine=str(inst.get("machine") or ""),
                user=str(inst.get("user") or inst.get("upn") or ""),
                environment=str(inst.get("environment") or inst.get("env") or ""),
                version=str(inst.get("version") or ""),
                status=str(inst.get("status") or "registered"),
                drifted=iid in drifted_ids or bool(inst.get("drifted")),
                lastSeen=str(inst.get("lastSeen") or inst.get("last_seen") or ""),
            )
            grouped.setdefault(agent_id, []).append(twin)
        return grouped

    async def list_enriched(self, client: httpx.AsyncClient) -> list[dict]:
        """Return agents as dicts with live twins attached."""
        twins = await self.fetch_twins(client)
        result: list[dict] = []
        for agent in self._agents.values():
            d = agent.to_dict()
            d["twins"] = [asdict(t) for t in twins.get(agent.id, [])]
            d["twinCount"] = len(d["twins"])
            result.append(d)
        return result
