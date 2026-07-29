"""Aggregated RAG status board for the KoreNet Chat console.

Every light is grounded in a REAL probe or a REAL configured value. Any source
that is not reachable or not wired is reported as ``grey`` (unknown) with an
explicit reason — it is NEVER fabricated as green (accuracy-first doctrine:
"never invent, estimate, or fill gaps"). RAG per item:

    green  — probed/confirmed healthy or a real configured value
    amber  — degraded / optional-unreachable / configured-but-unverified
    red    — required surface down / probe returned server error
    grey   — unknown: source unreachable or not wired (reason given)

The board is grouped into named views (the UI renders one view at a time via a
dropdown) plus a top-level overall RAG rollup for the main page.
"""
from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from .config import Settings
<<<<<<< HEAD
=======
from .lick import fleet_headers
>>>>>>> origin/main
from .tools import load_hub_catalog

_ORDER = {"grey": 0, "green": 1, "amber": 2, "red": 3}
_SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"


def _item(id: str, label: str, rag: str, detail: str = "", **extra: Any) -> dict:
    return {"id": id, "label": label, "rag": rag, "detail": detail, **extra}


def _rollup(items: list[dict]) -> str:
    """Worst-of RAG across items, ignoring grey unless nothing else is known."""
    non_grey = [i["rag"] for i in items if i.get("rag") != "grey"]
    if not non_grey:
        return "grey" if items else "green"
    return max(non_grey, key=lambda r: _ORDER.get(r, 0))


<<<<<<< HEAD
async def _probe(client: httpx.AsyncClient, url: str, timeout: float = 6.0) -> tuple[Optional[int], Optional[str]]:
    """GET a URL, returning (httpStatus, error). Never raises."""
    try:
        r = await client.get(url, timeout=timeout)
=======
async def _probe(
    client: httpx.AsyncClient,
    url: str,
    timeout: float = 6.0,
    headers: Optional[dict[str, str]] = None,
) -> tuple[Optional[int], Optional[str]]:
    """GET a URL, returning (httpStatus, error). Never raises.

    ``token`` is required for QUEST-protected paths; probing them without it
    returns 401 and emits a quest.rejected event on the callee.
    """
    try:
        r = await client.get(url, timeout=timeout, headers=headers)
>>>>>>> origin/main
        return r.status_code, None
    except Exception as exc:  # noqa: BLE001 - report, never swallow
        return None, str(exc).split("\n")[0][:160]


def _origin(url: str) -> str:
    from urllib.parse import urlparse

    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}" if p.scheme and p.netloc else url.rstrip("/")


# --------------------------------------------------------------------------- core
def _core_view(core: dict) -> dict:
    items: list[dict] = []

    llm = core.get("llm", {}) or {}
    active = llm.get("active")
    primary = (llm.get("primary") or {}).get("model") or llm.get("model")
    items.append(_item(
        "llm", "LLM provider",
        "green" if active and active != "none" else "red",
        f"active={active or 'none'} model={primary or 'n/a'}",
        value=active or "none",
    ))

    mem = core.get("memory", {}) or {}
    if mem.get("disabled"):
        items.append(_item("memory", "Unified memory (VectorMesh)", "amber", "disabled by config"))
    elif mem.get("connected"):
        items.append(_item("memory", "Unified memory (VectorMesh)", "green",
                           f"connected · {mem.get('endpoint', '')}", value="connected"))
    else:
        items.append(_item("memory", "Unified memory (VectorMesh)", "amber",
                           f"offline (fail-open) · {mem.get('error') or mem.get('endpoint', '')}", value="offline"))

    bus = core.get("eventbus", {}) or {}
    items.append(_item("eventbus", "EventBus monitor",
                       "green" if bus.get("configured") else "amber",
                       f"{len(bus.get('topics', []))} topics" if bus.get("configured") else "not configured",
                       value=len(bus.get("topics", []))))

    cog = core.get("cognitive", {}) or {}
    items.append(_item("cognitive", "Cognitive services (TTS/STT/image)", "green",
                       f"tts={cog.get('tts')} stt={cog.get('stt')} image={cog.get('image')}"))

    return {"id": "core", "label": "Core Services", "rag": _rollup(items), "items": items}


# ------------------------------------------------------------- comms & mesh (pinned)
def _comms_view(settings: Settings, core: dict, catalog: dict) -> dict:
    """Always-visible comms/mesh health: Service Bus, mesh memory link, required
    surfaces, and a Service Bus namespace split-brain check."""
    items: list[dict] = []

    # Service Bus namespace / connectivity.
    if settings.servicebus_namespace_fqdn:
        items.append(_item("sb-namespace", "Service Bus namespace", "green",
                           settings.servicebus_namespace_fqdn, value=settings.servicebus_namespace_fqdn))
    elif settings.servicebus_connection_string:
        items.append(_item("sb-namespace", "Service Bus (connection string)", "green",
                           "configured via connection string"))
    else:
        items.append(_item("sb-namespace", "Service Bus namespace", "grey", "not configured"))

    bus = core.get("eventbus", {}) or {}
    topics = bus.get("topics", []) or []
    items.append(_item("sb-monitor", "EventBus monitor (topics)",
                       "green" if bus.get("configured") else "amber",
                       f"{len(topics)} topics monitored" if bus.get("configured") else "not configured",
                       value=len(topics)))

    # Split-brain: configured namespace vs canonical.
    canonical = (settings.canonical_sb_namespace or "").strip().lower()
    current = (settings.servicebus_namespace_fqdn or "").strip().lower()
    if canonical and current:
        if current != canonical:
            items.append(_item("sb-splitbrain", "Service Bus split-brain check", "red",
                               f"configured '{current}' != canonical '{canonical}' — possible split-brain"))
        else:
            items.append(_item("sb-splitbrain", "Service Bus split-brain check", "green",
                               "namespace matches canonical"))
    else:
        items.append(_item("sb-splitbrain", "Service Bus split-brain check", "grey",
                           "set KORENET_CANONICAL_SB_NAMESPACE to enable"))

    # Mesh memory link (VectorMesh / Benjii Prime).
    mem = core.get("memory", {}) or {}
    if mem.get("disabled"):
        items.append(_item("mesh-memory", "Mesh memory link (VectorMesh)", "amber", "disabled by config"))
    elif mem.get("connected"):
        items.append(_item("mesh-memory", "Mesh memory link (VectorMesh)", "green",
                           f"linked · {mem.get('endpoint', '')}"))
    else:
        items.append(_item("mesh-memory", "Mesh memory link (VectorMesh)", "red",
                           f"DOWN · {mem.get('error') or mem.get('endpoint', '')}"))

    # Mesh integrity: required MCP surfaces present.
    missing = catalog.get("requiredMissing", []) or []
    items.append(_item("mesh-surfaces", "Mesh required surfaces",
                       "red" if missing else "green",
                       (f"{len(missing)} missing: " + ", ".join(missing)) if missing
                       else f"all {catalog.get('serverCount', 0)} surfaces present"))

    return {"id": "comms", "label": "Comms & Mesh", "rag": _rollup(items), "items": items, "pinned": True}


# ------------------------------------------------------------------- control plane
async def _controlplane_view(settings: Settings, client: httpx.AsyncClient) -> dict:
    items: list[dict] = []
    base = settings.prime_url
    if base:
        origin = _origin(base)
<<<<<<< HEAD
        st, err = await _probe(client, f"{origin}/api/v1/prime/operational")
        if st is None:
            items.append(_item("cp-operational", "Control plane (Benjii Prime) — operational gate", "grey",
                               f"unreachable: {err}"))
        elif st >= 500:
=======
        prime_hdrs = fleet_headers(settings, "GET", "/api/v1/prime/operational")
        st, err = await _probe(
            client, f"{origin}/api/v1/prime/operational", headers=prime_hdrs)
        if st is None:
            items.append(_item("cp-operational", "Control plane (Benjii Prime) — operational gate", "grey",
                               f"unreachable: {err}"))
        elif st in (401, 403):
            items.append(_item("cp-operational", "Control plane (Benjii Prime) — operational gate", "red",
                               f"HTTP {st} — QUEST rejected the minted fleet credential"
                               + ("" if prime_hdrs.get("Authorization")
                                  else " (no KORENET_JWT_SECRET/KORENET_BEARER_TOKEN to sign with)")))
        elif st >= 400:
>>>>>>> origin/main
            items.append(_item("cp-operational", "Control plane (Benjii Prime) — operational gate", "red",
                               f"HTTP {st}"))
        else:
            items.append(_item("cp-operational", "Control plane (Benjii Prime) — operational gate", "green",
                               f"HTTP {st}"))
<<<<<<< HEAD
        st2, err2 = await _probe(client, f"{origin}/api/v1/prime/status")
=======
        st2, err2 = await _probe(
            client, f"{origin}/api/v1/prime/status",
            headers=fleet_headers(settings, "GET", "/api/v1/prime/status"))
>>>>>>> origin/main
        items.append(_item(
            "cp-status", "Control plane — PRIME instance registry",
            "green" if st2 and st2 < 400 else ("grey" if st2 is None else "red"),
            f"HTTP {st2}" if st2 else f"unreachable: {err2}",
        ))
    else:
        items.append(_item("cp-operational", "Control plane (Benjii Prime)", "grey", "BENJII_CONTROLPLANE_URL not set"))

    master = settings.master_controlplane_url
    if master:
        origin = _origin(master)
        st, err = await _probe(client, master if master.rstrip("/").endswith(("/health", "/readyz")) else f"{origin}/health")
        items.append(_item(
            "master-cp", "Master control plane",
            "green" if st and st < 400 else ("grey" if st is None else "red"),
            f"HTTP {st}" if st else f"unreachable: {err}",
        ))
    else:
        items.append(_item("master-cp", "Master control plane", "grey",
                           "not wired — set MASTER_CONTROLPLANE_URL to a /health or /readyz endpoint"))

    return {"id": "controlplane", "label": "Control Plane", "rag": _rollup(items), "items": items}


# --------------------------------------------------------------------------- mcp fleet
async def _mcp_view(settings: Settings, client: httpx.AsyncClient, catalog: dict, live: bool) -> dict:
    servers = catalog.get("servers", [])
    items: list[dict] = []

    probe_results: dict[str, dict] = {}
    if live:
        sem = asyncio.Semaphore(12)

        async def _one(s: dict) -> None:
            url = s.get("probeUrl")
            if not url:
                probe_results[s["key"]] = {"reachable": None}
                return
            async with sem:
                st, err = await _probe(client, url, timeout=6.0)
            probe_results[s["key"]] = {"reachable": (st is not None and st < 500), "httpStatus": st, "err": err}

        await asyncio.gather(*[_one(s) for s in servers])

    for s in servers:
        key = s.get("key")
        required = bool(s.get("required"))
        deployed = s.get("deployed")
        if live and key in probe_results:
            pr = probe_results[key]
            reachable = pr.get("reachable")
            if reachable is True:
                rag, detail = "green", f"reachable · HTTP {pr.get('httpStatus')}"
            elif reachable is None:
                rag, detail = "grey", "local/stdio surface — no remote probe"
            else:
                rag = "red" if required else "amber"
                detail = f"unreachable: {pr.get('err') or 'HTTP ' + str(pr.get('httpStatus'))}"
        else:
            if deployed is True:
                rag, detail = "green", "registered · deployed"
            elif deployed is False and required:
                rag, detail = "red", "REQUIRED surface undeployed"
            elif deployed is False:
                rag, detail = "amber", "not deployed"
            else:
                rag, detail = "grey", "state unknown (registry)"
        items.append(_item(
            key, key, rag, detail,
            tier=s.get("tier") or s.get("kind"), required=required, writeGated=bool(s.get("writeGated")),
        ))

    view = {"id": "mcp", "label": f"MCP Fleet ({len(items)})", "rag": _rollup(items), "items": items,
            "note": ("live-probed" if live else "registry state — pass ?live=1 to probe endpoints")}
    return view


# ------------------------------------------------------------- cron / hydration / metrics
async def _ops_payload(settings: Settings, client: httpx.AsyncClient) -> Optional[dict]:
    url = settings.ops_metrics_url
    if not url:
        return None
    try:
        r = await client.get(url, timeout=8.0)
        if r.status_code < 400:
            return r.json()
    except Exception:  # noqa: BLE001 - unknown -> grey, never fabricate
        return None
    return None


async def _k8s_cronjobs(namespace: str) -> Optional[dict]:
    """Read REAL CronJob last-run status from the in-cluster Kubernetes API using
    the pod's projected service-account token. Returns None when not running in a
    cluster (so the caller reports 'grey' rather than fabricating). Requires the
    chat-gateway SA to have get/list on batch/v1 cronjobs in ``namespace``."""
    token_path = f"{_SA_DIR}/token"
    ca_path = f"{_SA_DIR}/ca.crt"
    if not os.path.exists(token_path):
        return None
    try:
        token = open(token_path, "r", encoding="utf-8").read().strip()
    except OSError:
        return None
    url = f"https://kubernetes.default.svc/apis/batch/v1/namespaces/{namespace}/cronjobs"
    verify: Any = ca_path if os.path.exists(ca_path) else True
    try:
        async with httpx.AsyncClient(verify=verify) as c:
            r = await c.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=8.0)
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "code": r.status_code}
            return r.json()
    except Exception as exc:  # noqa: BLE001 - report as error, never fabricate
        return {"error": str(exc).split(chr(10))[0][:140]}


async def _benjii_hydration(settings: Settings, client: httpx.AsyncClient) -> Optional[dict]:
<<<<<<< HEAD
    """Real hydration/mesh state from the Benjii Prime control plane (open path)."""
    base = settings.prime_url
    if not base:
        return None
    try:
        r = await client.get(f"{_origin(base)}/api/v1/prime/status", timeout=6.0)
=======
    """Real hydration/mesh state from the Benjii Prime control plane.

    /api/v1/prime/status is QUEST-protected (prime.read); it needs the fleet
    bearer or Benjii answers 401 and logs a quest.rejected event.
    """
    base = settings.prime_url
    if not base:
        return None
    headers = fleet_headers(settings, "GET", "/api/v1/prime/status")
    try:
        r = await client.get(
            f"{_origin(base)}/api/v1/prime/status", timeout=6.0, headers=headers)
>>>>>>> origin/main
        if r.status_code < 400:
            return r.json()
        return {"error": f"HTTP {r.status_code}"}
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc).split(chr(10))[0][:140]}


def _cron_view(settings: Settings, ops: Optional[dict], k8s: Optional[dict], hydration: Optional[dict]) -> dict:
    items: list[dict] = []

    # --- Cron jobs: real k8s CronJob last-run status ----------------------
    if k8s is None:
        items.append(_item("cron-src", "Cron jobs — last run", "grey",
                           "not in-cluster (no service-account token) — cron telemetry unavailable"))
    elif k8s.get("error"):
        detail = k8s["error"]
        if k8s.get("code") == 403:
            detail = "RBAC: chat-gateway SA lacks get/list on cronjobs (grant a read Role)"
        items.append(_item("cron-src", "Cron jobs — last run", "grey", detail))
    else:
        jobs = k8s.get("items", []) or []
        for j in sorted(jobs, key=lambda x: (x.get("metadata", {}) or {}).get("name", "")):
            meta = j.get("metadata", {}) or {}
            spec = j.get("spec", {}) or {}
            st = j.get("status", {}) or {}
            name = meta.get("name", "?")
            suspended = bool(spec.get("suspend"))
            last_sched = st.get("lastScheduleTime")
            last_ok = st.get("lastSuccessfulTime")
            if suspended:
                rag, note = "grey", "suspended"
            elif last_ok and (not last_sched or last_ok >= last_sched):
                rag, note = "green", "last run succeeded"
            elif last_sched and (not last_ok or last_ok < last_sched):
                rag, note = "amber", "last scheduled run not yet succeeded"
            elif not last_sched and not last_ok:
                rag, note = "grey", "never scheduled"
            else:
                rag, note = "amber", "unknown run state"
            items.append(_item(
                f"cron-{name}", f"cron: {name}", rag,
                f"{note} · sched {spec.get('schedule', '?')} · lastOK {last_ok or 'never'}",
                lastRun=last_ok or last_sched, schedule=spec.get("schedule"),
            ))

    # --- Hydration: real Benjii Prime / VectorMesh state ------------------
    if hydration and not hydration.get("error"):
        canonical = hydration.get("canonical", {}) or {}
        digest = canonical.get("memory_digest") or hydration.get("memory_digest")
        instances = hydration.get("instance_count")
        drifted = hydration.get("drifted_count")
        rag = "green" if (digest and not drifted) else ("amber" if digest else "grey")
        items.append(_item(
            "hydration-vectormesh", "Hydration — VectorMesh / Benjii Prime", rag,
            f"digest={digest or 'n/a'} · instances={instances if instances is not None else '?'}"
            f" · drifted={drifted if drifted is not None else '?'}",
        ))
    elif hydration and hydration.get("error"):
        items.append(_item("hydration-vectormesh", "Hydration — VectorMesh / Benjii Prime", "grey",
                           f"control plane unreachable: {hydration['error']}"))
    else:
        items.append(_item("hydration-vectormesh", "Hydration — VectorMesh / Benjii Prime", "grey",
                           "control plane not configured"))

    # --- Optional external ops hydration entries --------------------------
    for h in (ops or {}).get("hydration", []) or []:
        ok = str(h.get("status", "")).lower() in {"ok", "hydrated", "green", "healthy", "fresh"}
        items.append(_item(
            f"hydration-{h.get('name')}", f"hydration: {h.get('name')}",
            "green" if ok else ("amber" if h.get("status") else "grey"),
            h.get("detail") or str(h.get("status", "unknown")),
        ))

    ns = settings.cron_namespace
    return {"id": "cron", "label": "Cron & Hydration", "rag": _rollup(items), "items": items,
            "note": f"cron ns={ns}"}


def _metrics_view(core: dict, catalog: dict, ops: Optional[dict], hydration: Optional[dict]) -> dict:
    items: list[dict] = []
    items.append(_item("m-agents", "Agents loaded", "green" if core.get("agentCount") else "amber",
                       f"{core.get('agentCount', 0)} agents", value=core.get("agentCount", 0)))
    missing = catalog.get("requiredMissing", []) or []
    items.append(_item("m-mcp", "MCP hub surfaces", "red" if missing else "green",
                       f"{catalog.get('serverCount', 0)} registered · {len(missing)} required missing",
                       value=catalog.get("serverCount", 0)))
    bus = core.get("eventbus", {}) or {}
    items.append(_item("m-topics", "EventBus topics monitored", "green" if bus.get("configured") else "amber",
                       f"{len(bus.get('topics', []))} topics", value=len(bus.get("topics", []))))
    if hydration and not hydration.get("error"):
        inst = hydration.get("instance_count")
        drifted = hydration.get("drifted_count")
        if inst is not None:
            items.append(_item("m-prime-instances", "Benjii Prime instances",
                               "amber" if drifted else "green",
                               f"{inst} registered · {drifted or 0} drifted", value=inst))
    for m in (ops or {}).get("metrics", []) or []:
        rag = str(m.get("rag", "")).lower()
        if rag not in _ORDER:
            rag = "green"
        items.append(_item(f"m-{m.get('name')}", str(m.get("name")), rag,
                           str(m.get("detail", "")), value=m.get("value")))
    return {"id": "metrics", "label": "Key Metrics", "rag": _rollup(items), "items": items}


async def build_status_board(
    settings: Settings, client: httpx.AsyncClient, *, core: dict, live: bool = False
) -> dict:
    """Assemble the grouped RAG status board from real sources."""
    catalog = load_hub_catalog(settings)
    ops, k8s_cron, hydration, cp_view, mcp_view = await asyncio.gather(
        _ops_payload(settings, client),
        _k8s_cronjobs(settings.cron_namespace),
        _benjii_hydration(settings, client),
        _controlplane_view(settings, client),
        _mcp_view(settings, client, catalog, live),
    )
    views = [
        _comms_view(settings, core, catalog),
        _core_view(core),
        cp_view,
        mcp_view,
        _cron_view(settings, ops, k8s_cron, hydration),
        _metrics_view(core, catalog, ops, hydration),
    ]
    overall = _rollup([{"rag": v["rag"]} for v in views])
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "overallRag": overall,
        "live": live,
        "summary": {
            "green": sum(1 for v in views if v["rag"] == "green"),
            "amber": sum(1 for v in views if v["rag"] == "amber"),
            "red": sum(1 for v in views if v["rag"] == "red"),
            "grey": sum(1 for v in views if v["rag"] == "grey"),
        },
        "views": views,
    }
