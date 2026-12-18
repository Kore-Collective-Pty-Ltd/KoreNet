# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Supernode, node and global pipeline desk (OMEGA777 section 9, workstreams 19-20).

Read-only. Node inventory comes from ``config/fleet/service-inventory.option3.yaml``
(supernodes are its ``serviceDomains``); node health is probed live against each
inventoried host with LICK-signed requests. Pipeline status is read from the Azure
DevOps Build API (definitions for ``pipelines/*.yml``) and the GitHub Actions API.
Deploy triggers are out of scope: this desk never queues, re-runs or cancels a run.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
from flask import Flask, Response, g, jsonify, request, session
from workflow_fabric import actor_assertion, sign

NAV = [("Infrastructure", "Nodes & Pipelines", "/node-pipelines")]

LOG = logging.getLogger("korenet.console.node_pipelines")

ADO_API_VERSION = "7.1"
GITHUB_API_VERSION = "2022-11-28"
DEFAULT_ADO_ORG = "KoreNet"
DEFAULT_ADO_PROJECT = "KoreNet"
DEFAULT_GITHUB_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
PIPELINES_DIR = "pipelines/"

_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_NODE_KEY = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_HOST = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+korenet\.cloud$")
_PROBE_PATH = re.compile(r"^/[A-Za-z0-9/_.-]{0,127}$")
_ADO_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_BRANCH = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")
_GH_STATUSES = {
    "queued",
    "in_progress",
    "completed",
    "success",
    "failure",
    "cancelled",
    "skipped",
    "timed_out",
    "action_required",
    "waiting",
    "pending",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _correlation() -> str:
    value = request.headers.get("X-Correlation-Id", "")
    return value if _CORRELATION.match(value) else str(uuid.uuid4())


def _reply(payload: Dict[str, Any], status: int, correlation: str) -> Response:
    payload.setdefault("correlationId", correlation)
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = correlation
    return resp


def _activation(dependency: str, detail: str, correlation: str) -> Response:
    return _reply(
        {"error": "activation_required", "dependency": dependency, "detail": detail},
        503,
        correlation,
    )


def _event(name: str, correlation: str, **fields: Any) -> None:
    LOG.info(
        json.dumps(
            {"event": f"node_pipelines.{name}", "correlationId": correlation, **fields},
            default=str,
        )
    )


def _default_inventory_path() -> Optional[Path]:
    parents = Path(__file__).resolve().parents
    if len(parents) < 4:
        return None
    return parents[3] / "config" / "fleet" / "service-inventory.option3.yaml"


def _inventory_path() -> Optional[Path]:
    configured = os.getenv("FLEET_INVENTORY_PATH", "").strip()
    return Path(configured) if configured else _default_inventory_path()


def load_inventory() -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[str, str]]]:
    """Return (inventory, None) or (None, (dependency, detail))."""
    path = _inventory_path()
    if path is None or not path.is_file():
        return None, (
            "FLEET_INVENTORY_PATH",
            "Fleet inventory not found"
            + (f" at {path}" if path else "")
            + ". Mount config/fleet/service-inventory.option3.yaml into the "
            "command-dashboard pod and set FLEET_INVENTORY_PATH to it.",
        )
    try:
        import yaml  # type: ignore
    except ImportError:
        return None, (
            "pyyaml",
            "PyYAML is not installed in the command-dashboard image; add pyyaml "
            "to services/command-dashboard/requirements.txt.",
        )
    try:
        with path.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError) as exc:
        return None, (
            "FLEET_INVENTORY_PATH",
            f"Fleet inventory at {path} is unreadable: {type(exc).__name__}",
        )
    if not isinstance(data.get("services"), list):
        return None, (
            "FLEET_INVENTORY_PATH",
            f"Fleet inventory at {path} has no services list",
        )
    return data, None


def _expected(value: Any) -> Optional[int]:
    return (
        value
        if isinstance(value, int) and not isinstance(value, bool) and value > 0
        else None
    )


def _node(raw: Dict[str, Any]) -> Dict[str, Any]:
    expected = raw.get("expected") or {}
    host = raw.get("host")
    return {
        "key": raw.get("key"),
        "aliases": list(raw.get("aliases") or []),
        "host": host,
        "namespace": raw.get("namespace"),
        "domain": raw.get("domain"),
        "healthPath": raw.get("healthPath") or "/health",
        "readinessPath": raw.get("readinessPath"),
        "expected": {"root": expected.get("root"), "health": expected.get("health")},
        "adapterHints": list(raw.get("adapterHints") or []),
        "probeable": bool(host and _HOST.match(str(host))),
    }


def _lick_key() -> str:
    return (
        os.getenv("NODE_PIPELINES_LICK_KEY", "").strip()
        or os.getenv("LICK_HMAC_KEY", "").strip()
    )


def _signed_headers(
    key: str, path: str, user: dict, correlation: str
) -> Dict[str, str]:
    ts = str(int(time.time()))
    nonce = secrets.token_hex(16)
    actor = actor_assertion(user)
    return {
        "Accept": "application/json",
        "X-Kore-LICK-Signature": sign(key, "GET", path, ts, nonce, b"", actor),
        "X-Kore-LICK-Timestamp": ts,
        "X-Kore-LICK-Nonce": nonce,
        "X-Kore-Actor": actor,
        "X-Correlation-Id": correlation,
    }


def _reported_status(resp: Any) -> Optional[str]:
    try:
        body = json.loads(resp.content[:4096] or b"null")
    except (ValueError, TypeError):
        return None
    if isinstance(body, dict) and isinstance(body.get("status"), str):
        return body["status"][:64]
    return None


def _ado_auth(pat: str) -> str:
    return "Basic " + base64.b64encode(f":{pat}".encode()).decode()


def _ado_build(b: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not b:
        return None
    return {
        "id": b.get("id"),
        "buildNumber": b.get("buildNumber"),
        "status": b.get("status"),
        "result": b.get("result"),
        "sourceBranch": b.get("sourceBranch"),
        "sourceVersion": b.get("sourceVersion"),
        "reason": b.get("reason"),
        "queueTime": b.get("queueTime"),
        "startTime": b.get("startTime"),
        "finishTime": b.get("finishTime"),
        "definition": (b.get("definition") or {}).get("name"),
        "requestedFor": (b.get("requestedFor") or {}).get("displayName"),
        "url": ((b.get("_links") or {}).get("web") or {}).get("href"),
    }


def _gh_run(r: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": r.get("id"),
        "name": r.get("name"),
        "workflowPath": r.get("path"),
        "runNumber": r.get("run_number"),
        "event": r.get("event"),
        "status": r.get("status"),
        "conclusion": r.get("conclusion"),
        "headBranch": r.get("head_branch"),
        "headSha": r.get("head_sha"),
        "actor": (r.get("actor") or {}).get("login"),
        "createdAt": r.get("created_at"),
        "runStartedAt": r.get("run_started_at"),
        "updatedAt": r.get("updated_at"),
        "url": r.get("html_url"),
    }


def register_node_pipelines(
    app: Flask,
    page: Callable[[str, str, str], str],
    http: Optional[requests.Session] = None,
) -> None:
    client = http or requests.Session()

    def _guard() -> Tuple[Optional[dict], str, Optional[Response]]:
        correlation = _correlation()
        user = _current_user()
        if not user or not (user.get("email") or user.get("sub")):
            return (
                None,
                correlation,
                _reply({"error": "unauthorized"}, 401, correlation),
            )
        return user, correlation, None

    def _get(
        url: str, headers: Dict[str, str], params: Optional[Dict[str, Any]] = None
    ):
        return client.request(
            "GET",
            url,
            params=params,
            headers=headers,
            timeout=10,
            allow_redirects=False,
        )

    @app.route("/node-pipelines")
    def node_pipelines_page():  # noqa: ANN202
        return page("Nodes & Pipelines", "/node-pipelines", _BODY)

    @app.route("/api/node-pipelines/dependencies")
    def node_pipelines_dependencies():  # noqa: ANN202
        _user, correlation, denied = _guard()
        if denied:
            return denied
        _inv, missing = load_inventory()
        deps = {
            "FLEET_INVENTORY_PATH": (
                "missing: " + missing[1] if missing else "configured"
            ),
            "NODE_PIPELINES_LICK_KEY (or LICK_HMAC_KEY)": (
                "configured"
                if _lick_key()
                else "missing: required to LICK-sign node health probes"
            ),
            "AZURE_DEVOPS_PAT": (
                "configured"
                if os.getenv("AZURE_DEVOPS_PAT", "").strip()
                else "missing: Azure DevOps PAT with Build (Read) scope, synced from Key Vault"
            ),
            "GITHUB_TOKEN": (
                "configured"
                if (os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN") or "").strip()
                else "missing: GitHub token with actions:read on the repository, synced from Key Vault"
            ),
        }
        return _reply(
            {
                "dependencies": deps,
                "azureDevOps": {
                    "organization": os.getenv("AZURE_DEVOPS_ORG", DEFAULT_ADO_ORG),
                    "project": os.getenv("AZURE_DEVOPS_PROJECT", DEFAULT_ADO_PROJECT),
                },
                "github": {
                    "repository": os.getenv(
                        "GITHUB_REPOSITORY", DEFAULT_GITHUB_REPOSITORY
                    )
                },
            },
            200,
            correlation,
        )

    @app.route("/api/node-pipelines/inventory")
    def node_pipelines_inventory():  # noqa: ANN202
        _user, correlation, denied = _guard()
        if denied:
            return denied
        inv, missing = load_inventory()
        if missing:
            return _activation(missing[0], missing[1], correlation)
        nodes = [
            _node(s) for s in inv["services"] if isinstance(s, dict) and s.get("key")
        ]
        supernodes = [
            {"name": d.get("name"), "services": list(d.get("services") or [])}
            for d in inv.get("serviceDomains") or []
            if isinstance(d, dict)
        ]
        health = ((inv.get("sharedCore") or {}).get("healthContract") or {}).get(
            "endpoints"
        )
        _event("inventory.read", correlation, nodes=len(nodes))
        return _reply(
            {
                "source": "config/fleet/service-inventory.option3.yaml",
                "updatedAt": str(inv.get("updatedAt") or ""),
                "healthContract": list(health or []),
                "supernodes": supernodes,
                "nodes": nodes,
                "verificationPriorities": list(inv.get("verificationPriorities") or []),
            },
            200,
            correlation,
        )

    @app.route("/api/node-pipelines/nodes/<key>/health")
    def node_pipelines_node_health(key: str):  # noqa: ANN202
        user, correlation, denied = _guard()
        if denied:
            return denied
        if not _NODE_KEY.match(key):
            return _reply({"error": "not_found"}, 404, correlation)
        inv, missing = load_inventory()
        if missing:
            return _activation(missing[0], missing[1], correlation)
        raw = next(
            (s for s in inv["services"] if isinstance(s, dict) and s.get("key") == key),
            None,
        )
        if raw is None:
            return _reply({"error": "not_found"}, 404, correlation)
        node = _node(raw)
        if not node["probeable"]:
            return _reply(
                {
                    "key": key,
                    "probed": False,
                    "reason": "inventory records no *.korenet.cloud host for this node",
                },
                200,
                correlation,
            )
        lick = _lick_key()
        if not lick:
            return _activation(
                "NODE_PIPELINES_LICK_KEY",
                "NODE_PIPELINES_LICK_KEY (or LICK_HMAC_KEY) must be configured from Key "
                "Vault to LICK-sign node health probes",
                correlation,
            )

        def probe(path: str) -> Dict[str, Any]:
            if not _PROBE_PATH.match(path):
                return {"path": path, "error": "invalid_probe_path"}
            url = f"https://{node['host']}{path}"
            started = time.perf_counter()
            resp = _get(url, _signed_headers(lick, path, user, correlation))
            return {
                "path": path,
                "url": url,
                "statusCode": resp.status_code,
                "latencyMs": int((time.perf_counter() - started) * 1000),
                "reportedStatus": _reported_status(resp),
            }

        try:
            health = probe(node["healthPath"])
            readiness = probe(node["readinessPath"]) if node["readinessPath"] else None
        except requests.RequestException as exc:
            _event("node.unreachable", correlation, node=key, error=type(exc).__name__)
            return _reply(
                {
                    "error": "node_unreachable",
                    "key": key,
                    "host": node["host"],
                    "detail": type(exc).__name__,
                },
                502,
                correlation,
            )
        expected = _expected(node["expected"]["health"])
        status = health.get("statusCode")
        result = {
            "key": key,
            "host": node["host"],
            "probed": True,
            "probedAt": _now(),
            "health": health,
            "readiness": readiness,
            "expectedHealth": expected,
            "matchesExpected": (status == expected) if expected else None,
            "healthy": isinstance(status, int) and 200 <= status < 300,
        }
        _event("node.probed", correlation, node=key, statusCode=status)
        return _reply(result, 200, correlation)

    @app.route("/api/node-pipelines/azure-devops/pipelines")
    def node_pipelines_ado():  # noqa: ANN202
        _user, correlation, denied = _guard()
        if denied:
            return denied
        pat = os.getenv("AZURE_DEVOPS_PAT", "").strip()
        if not pat:
            return _activation(
                "AZURE_DEVOPS_PAT",
                "AZURE_DEVOPS_PAT (Build: Read scope) must be configured from Key Vault "
                "to read Azure DevOps pipeline runs",
                correlation,
            )
        org = os.getenv("AZURE_DEVOPS_ORG", DEFAULT_ADO_ORG).strip()
        project = os.getenv("AZURE_DEVOPS_PROJECT", DEFAULT_ADO_PROJECT).strip()
        if not (_ADO_NAME.match(org) and _ADO_NAME.match(project)):
            return _activation(
                "AZURE_DEVOPS_ORG",
                "AZURE_DEVOPS_ORG / AZURE_DEVOPS_PROJECT are not valid Azure DevOps names",
                correlation,
            )
        base = f"https://dev.azure.com/{org}/{project}/_apis/build"
        headers = {
            "Authorization": _ado_auth(pat),
            "Accept": "application/json",
            "X-Correlation-Id": correlation,
            "X-TFS-Session": correlation,
        }
        try:
            defs = _get(
                f"{base}/definitions",
                headers,
                {
                    "includeAllProperties": "true",
                    "includeLatestBuilds": "true",
                    "api-version": ADO_API_VERSION,
                },
            )
            builds = None
            if defs.status_code == 200:
                builds = _get(
                    f"{base}/builds",
                    headers,
                    {
                        "$top": "50",
                        "queryOrder": "queueTimeDescending",
                        "api-version": ADO_API_VERSION,
                    },
                )
        except requests.RequestException as exc:
            _event("ado.unreachable", correlation, error=type(exc).__name__)
            return _reply(
                {"error": "azure_devops_unreachable", "detail": type(exc).__name__},
                502,
                correlation,
            )
        failed = defs if defs.status_code != 200 else builds
        if failed is not None and failed.status_code != 200:
            # Azure DevOps answers a rejected PAT with 203 + an HTML sign-in page.
            auth = failed.status_code in (203, 401, 403)
            _event("ado.rejected", correlation, upstreamStatus=failed.status_code)
            return _reply(
                {
                    "error": "azure_devops_rejected" if auth else "azure_devops_error",
                    "upstreamStatus": failed.status_code,
                    "detail": (
                        "AZURE_DEVOPS_PAT was rejected or lacks Build (Read) scope"
                        if auth
                        else "Azure DevOps returned an error"
                    ),
                },
                502,
                correlation,
            )
        try:
            def_items = (defs.json() or {}).get("value") or []
            build_items = (builds.json() or {}).get("value") or []
        except ValueError:
            return _reply(
                {"error": "azure_devops_error", "detail": "non-JSON response"},
                502,
                correlation,
            )
        definitions = []
        for d in def_items:
            yaml_path = (d.get("process") or {}).get("yamlFilename") or ""
            definitions.append(
                {
                    "id": d.get("id"),
                    "name": d.get("name"),
                    "path": d.get("path"),
                    "yamlFilename": yaml_path,
                    "fromPipelinesDir": yaml_path.lstrip("/").startswith(PIPELINES_DIR),
                    "queueStatus": d.get("queueStatus"),
                    "latestBuild": _ado_build(d.get("latestBuild")),
                    "latestCompletedBuild": _ado_build(d.get("latestCompletedBuild")),
                    "url": ((d.get("_links") or {}).get("web") or {}).get("href"),
                }
            )
        _event("ado.read", correlation, definitions=len(definitions))
        return _reply(
            {
                "organization": org,
                "project": project,
                "fetchedAt": _now(),
                "definitions": definitions,
                "recentRuns": [_ado_build(b) for b in build_items],
            },
            200,
            correlation,
        )

    @app.route("/api/node-pipelines/github/runs")
    def node_pipelines_github():  # noqa: ANN202
        _user, correlation, denied = _guard()
        if denied:
            return denied
        token = (os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN") or "").strip()
        if not token:
            return _activation(
                "GITHUB_TOKEN",
                "GITHUB_TOKEN (actions:read) must be configured from Key Vault to read "
                "GitHub Actions runs",
                correlation,
            )
        repo = os.getenv("GITHUB_REPOSITORY", DEFAULT_GITHUB_REPOSITORY).strip()
        if not _REPOSITORY.match(repo):
            return _activation(
                "GITHUB_REPOSITORY", "GITHUB_REPOSITORY must be owner/name", correlation
            )
        params: Dict[str, Any] = {"per_page": 50}
        branch = request.args.get("branch", "").strip()
        if branch:
            if not _BRANCH.match(branch):
                return _reply({"error": "invalid_branch"}, 400, correlation)
            params["branch"] = branch
        status = request.args.get("status", "").strip()
        if status:
            if status not in _GH_STATUSES:
                return _reply({"error": "invalid_status"}, 400, correlation)
            params["status"] = status
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
            "User-Agent": "KoreNet-Command-Dashboard",
            "X-Correlation-Id": correlation,
        }
        try:
            resp = _get(
                f"https://api.github.com/repos/{repo}/actions/runs", headers, params
            )
        except requests.RequestException as exc:
            _event("github.unreachable", correlation, error=type(exc).__name__)
            return _reply(
                {"error": "github_unreachable", "detail": type(exc).__name__},
                502,
                correlation,
            )
        if resp.status_code != 200:
            auth = resp.status_code in (401, 403, 404)
            _event("github.rejected", correlation, upstreamStatus=resp.status_code)
            return _reply(
                {
                    "error": "github_rejected" if auth else "github_error",
                    "upstreamStatus": resp.status_code,
                    "detail": (
                        "GITHUB_TOKEN was rejected or lacks actions:read on the repository"
                        if auth
                        else "GitHub returned an error"
                    ),
                },
                502,
                correlation,
            )
        try:
            body = resp.json() or {}
        except ValueError:
            return _reply(
                {"error": "github_error", "detail": "non-JSON response"},
                502,
                correlation,
            )
        runs = [_gh_run(r) for r in body.get("workflow_runs") or []]
        _event("github.read", correlation, runs=len(runs))
        return _reply(
            {
                "repository": repo,
                "fetchedAt": _now(),
                "totalCount": body.get("total_count"),
                "runs": runs,
            },
            200,
            correlation,
        )


def register(app: Flask, page: Callable[[str, str, str], str]) -> None:
    register_node_pipelines(app, page)


_BODY = r"""
<style>
.np-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:18px}
.np-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.np-card b{display:block;font-size:22px}
.np-sec{margin:22px 0 8px;font-weight:600}
.np-t{width:100%;border-collapse:collapse;font-size:13px}
.np-t th,.np-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px 8px;text-align:left;vertical-align:top}
.np-t code{font-size:11px}
.np-btn{padding:4px 10px;border-radius:4px;border:1px solid #4a90d9;background:transparent;color:inherit;cursor:pointer;margin-right:4px}
.np-btn[disabled]{opacity:.45;cursor:not-allowed}
.np-err{color:#ff8080}.np-ok{color:#5fd08a}.np-warn{color:#e0b050}.np-dim{color:#5a7a9e}
.np-dep{overflow-wrap:anywhere;font-size:12px}
.np-filter input,.np-filter select{padding:5px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px;margin-right:6px}
</style>
<div id="np-banner"></div>

<div class="np-sec">Activation dependencies</div>
<div class="np-grid" id="np-deps"></div>

<div class="np-sec">Supernodes (fleet service domains)</div>
<div class="np-grid" id="np-supernodes"></div>

<div class="np-sec">Nodes <button class="np-btn" id="np-probe">Probe live health</button> <span id="np-probe-msg" class="np-dim"></span></div>
<div class="np-card np-filter" style="margin-bottom:8px">
  <select id="np-domain"><option value="">All supernodes</option></select>
  <input id="np-q" placeholder="Filter by key, alias or host">
  <span class="np-dim" id="np-source"></span>
</div>
<table class="np-t"><thead><tr><th>Node</th><th>Supernode</th><th>Host</th><th>Namespace</th><th>Expected health</th><th>Live health</th><th>Readiness</th><th>Latency</th></tr></thead><tbody id="np-nodes"></tbody></table>
<div class="np-card" style="margin-top:8px" id="np-priorities"></div>

<div class="np-sec">Azure DevOps pipelines (production deploy path) <span class="np-dim" id="np-ado-meta"></span></div>
<table class="np-t"><thead><tr><th>Pipeline</th><th>YAML</th><th>Latest run</th><th>Status</th><th>Result</th><th>Branch</th><th>Queued</th><th>Finished</th></tr></thead><tbody id="np-ado"></tbody></table>
<div class="np-sec">Azure DevOps recent runs</div>
<table class="np-t"><thead><tr><th>Run</th><th>Pipeline</th><th>Status</th><th>Result</th><th>Branch</th><th>Reason</th><th>Requested for</th><th>Queued</th></tr></thead><tbody id="np-ado-runs"></tbody></table>

<div class="np-sec">GitHub Actions runs <span class="np-dim" id="np-gh-meta"></span></div>
<div class="np-card np-filter" style="margin-bottom:8px">
  <input id="np-gh-branch" placeholder="Branch (optional)">
  <select id="np-gh-status"><option value="">Any status</option><option>queued</option><option>in_progress</option><option>completed</option><option>success</option><option>failure</option><option>cancelled</option><option>action_required</option></select>
  <button class="np-btn" id="np-gh-apply">Apply</button>
</div>
<table class="np-t"><thead><tr><th>Run</th><th>Workflow</th><th>Event</th><th>Status</th><th>Conclusion</th><th>Branch</th><th>Actor</th><th>Started</th></tr></thead><tbody id="np-gh"></tbody></table>

<div class="np-sec">Deploy actions</div>
<div class="np-card">
  <button class="np-btn" disabled title="Out of scope for this desk">Trigger deployment</button>
  <button class="np-btn" disabled title="Out of scope for this desk">Re-run pipeline</button>
  <div class="np-dim" style="margin-top:6px">Disabled: this desk is read-only. Deploy triggers and re-runs are out of scope and no Workflow Fabric governed action exists for them; production deploys run through the Azure DevOps pipelines in <code>pipelines/</code> under their own approval gates.</div>
</div>

<script>
(function(){
const API='/api/node-pipelines/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
const link=(u,t)=>u&&/^https:\/\//.test(u)?'<a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(t)+'</a>':esc(t);
let nodes=[];const live={};
class ApiError extends Error{constructor(j,status){super((j&&(j.detail||j.error))||('HTTP '+status));this.body=j||{};this.status=status;}}
async function call(path){
  const r=await fetch(API+path,{headers:{'X-Correlation-Id':uid()},credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){throw new ApiError(j,r.status);}
  return j;
}
function describe(e){const b=e.body||{};return (b.error==='activation_required'?'activation_required · '+(b.dependency||'')+' · ':(b.error?b.error+' · ':''))+e.message+(b.correlationId?' (correlation '+b.correlationId+')':'');}
function banner(msg){document.getElementById('np-banner').innerHTML=msg?'<div class="np-card np-err">'+esc(msg)+'</div>':'';}
function errRow(id,cols,e){document.getElementById(id).innerHTML='<tr><td colspan="'+cols+'" class="'+(e.body&&e.body.error==='activation_required'?'np-warn':'np-err')+'">'+esc(describe(e))+'</td></tr>';}
const tone=v=>v==='succeeded'||v==='success'?'np-ok':(v==='failed'||v==='failure'||v==='canceled'||v==='cancelled'||v==='timed_out'?'np-err':'np-warn');
async function loadDeps(){
  const d=await call('dependencies');
  document.getElementById('np-deps').innerHTML=Object.entries(d.dependencies).map(([k,v])=>'<div class="np-card">'+esc(k)+'<div class="np-dep '+(v==='configured'?'np-ok':'np-err')+'">'+esc(v)+'</div></div>').join('');
  document.getElementById('np-ado-meta').textContent=d.azureDevOps.organization+' / '+d.azureDevOps.project;
  document.getElementById('np-gh-meta').textContent=d.github.repository;
}
function renderNodes(){
  const dom=document.getElementById('np-domain').value;const q=document.getElementById('np-q').value.toLowerCase();
  const rows=nodes.filter(n=>(!dom||n.domain===dom)&&(!q||[n.key,n.host||''].concat(n.aliases).join(' ').toLowerCase().includes(q)));
  document.getElementById('np-nodes').innerHTML=rows.length?rows.map(n=>{
    const l=live[n.key];let h='<span class="np-dim">not probed</span>',rd='',lat='';
    if(!n.probeable){h='<span class="np-dim">no host in inventory</span>';}
    else if(l&&l.error){h='<span class="'+(l.activation?'np-warn':'np-err')+'">'+esc(l.error)+'</span>';}
    else if(l){
      const s=l.health.statusCode;const cls=l.matchesExpected===true||(l.matchesExpected===null&&l.healthy)?'np-ok':'np-err';
      h='<span class="'+cls+'">'+esc(s)+(l.health.reportedStatus?' · '+esc(l.health.reportedStatus):'')+'</span>'+(l.matchesExpected===false?' <small class="np-err">≠ expected</small>':'');
      rd=l.readiness?esc(l.readiness.statusCode)+(l.readiness.reportedStatus?' · '+esc(l.readiness.reportedStatus):''):'';
      lat=esc(l.health.latencyMs)+' ms';
    }
    return '<tr><td><b>'+esc(n.key)+'</b>'+(n.aliases.length?'<br><small class="np-dim">'+esc(n.aliases.join(', '))+'</small>':'')+'</td><td>'+esc(n.domain)+'</td><td>'+(n.host?'<code>'+esc(n.host)+'</code><br><small class="np-dim">'+esc(n.healthPath)+(n.readinessPath?' · '+esc(n.readinessPath):'')+'</small>':'—')+'</td><td>'+esc(n.namespace)+'</td><td>'+esc(n.expected.health)+'</td><td>'+h+'</td><td>'+rd+'</td><td>'+lat+'</td></tr>';
  }).join(''):'<tr><td colspan="8">No nodes match.</td></tr>';
}
async function loadInventory(){
  try{
    const inv=await call('inventory');nodes=inv.nodes;
    document.getElementById('np-source').textContent=inv.source+(inv.updatedAt?' · updated '+inv.updatedAt:'')+' · health contract '+inv.healthContract.join(', ');
    const sel=document.getElementById('np-domain');
    sel.innerHTML='<option value="">All supernodes</option>'+inv.supernodes.map(s=>'<option>'+esc(s.name)+'</option>').join('');
    document.getElementById('np-supernodes').innerHTML=inv.supernodes.map(s=>{
      const ns=nodes.filter(n=>n.domain===s.name);
      return '<div class="np-card" data-sn="'+esc(s.name)+'">'+esc(s.name)+'<b>'+esc(s.services.length)+'</b><small class="np-dim">'+esc(ns.filter(n=>n.probeable).length)+' probeable</small><div class="np-dep" data-sn-live="'+esc(s.name)+'"></div></div>';
    }).join('');
    document.getElementById('np-priorities').innerHTML=inv.verificationPriorities.length?'<b style="font-size:13px">Inventory verification priorities</b><ul style="margin:6px 0 0 18px">'+inv.verificationPriorities.map(p=>'<li>'+esc(p)+'</li>').join('')+'</ul>':'';
    renderNodes();
  }catch(e){errRow('np-nodes',8,e);document.getElementById('np-supernodes').innerHTML='';}
}
function rollup(){
  document.querySelectorAll('[data-sn-live]').forEach(el=>{
    const ns=nodes.filter(n=>n.domain===el.dataset.snLive&&live[n.key]&&!live[n.key].error);
    const ok=ns.filter(n=>live[n.key].matchesExpected===true||(live[n.key].matchesExpected===null&&live[n.key].healthy)).length;
    el.innerHTML=ns.length?'<span class="'+(ok===ns.length?'np-ok':'np-err')+'">'+ok+'/'+ns.length+' live as expected</span>':'';
  });
}
async function probeAll(){
  const targets=nodes.filter(n=>n.probeable);let done=0;const msg=document.getElementById('np-probe-msg');
  const queue=targets.slice();
  async function worker(){
    while(queue.length){
      const n=queue.shift();
      try{live[n.key]=await call('nodes/'+encodeURIComponent(n.key)+'/health');}
      catch(e){live[n.key]={error:describe(e),activation:e.body&&e.body.error==='activation_required'};if(live[n.key].activation){queue.length=0;}}
      done++;msg.textContent=done+' / '+targets.length+' probed';renderNodes();rollup();
    }
  }
  await Promise.all([1,2,3,4,5,6].map(worker));
  msg.textContent='Probed '+done+' node(s) at '+new Date().toISOString();
}
async function loadAdo(){
  try{
    const a=await call('azure-devops/pipelines');
    const defs=a.definitions.slice().sort((x,y)=>(y.fromPipelinesDir-x.fromPipelinesDir)||String(x.name).localeCompare(String(y.name)));
    document.getElementById('np-ado').innerHTML=defs.length?defs.map(d=>{const b=d.latestBuild||{};return '<tr><td>'+link(d.url,d.name)+'</td><td><code>'+esc(d.yamlFilename)+'</code>'+(d.fromPipelinesDir?'':' <small class="np-dim">outside pipelines/</small>')+'</td><td>'+link(b.url,b.buildNumber||'—')+'</td><td>'+esc(b.status)+'</td><td class="'+tone(b.result)+'">'+esc(b.result)+'</td><td>'+esc(b.sourceBranch)+'</td><td>'+esc(b.queueTime)+'</td><td>'+esc(b.finishTime)+'</td></tr>';}).join(''):'<tr><td colspan="8">No pipeline definitions in this project.</td></tr>';
    document.getElementById('np-ado-runs').innerHTML=a.recentRuns.length?a.recentRuns.map(b=>'<tr><td>'+link(b.url,b.buildNumber)+'</td><td>'+esc(b.definition)+'</td><td>'+esc(b.status)+'</td><td class="'+tone(b.result)+'">'+esc(b.result)+'</td><td>'+esc(b.sourceBranch)+'</td><td>'+esc(b.reason)+'</td><td>'+esc(b.requestedFor)+'</td><td>'+esc(b.queueTime)+'</td></tr>').join(''):'<tr><td colspan="8">No runs.</td></tr>';
  }catch(e){errRow('np-ado',8,e);document.getElementById('np-ado-runs').innerHTML='';}
}
async function loadGh(){
  const p=new URLSearchParams();const br=document.getElementById('np-gh-branch').value.trim();const st=document.getElementById('np-gh-status').value;
  if(br)p.set('branch',br);if(st)p.set('status',st);
  try{
    const g=await call('github/runs'+(p.toString()?'?'+p:''));
    document.getElementById('np-gh').innerHTML=g.runs.length?g.runs.map(r=>'<tr><td>'+link(r.url,'#'+r.runNumber)+'</td><td>'+esc(r.name)+'<br><small class="np-dim">'+esc(r.workflowPath)+'</small></td><td>'+esc(r.event)+'</td><td>'+esc(r.status)+'</td><td class="'+tone(r.conclusion)+'">'+esc(r.conclusion)+'</td><td>'+esc(r.headBranch)+'</td><td>'+esc(r.actor)+'</td><td>'+esc(r.runStartedAt)+'</td></tr>').join(''):'<tr><td colspan="8">No runs match.</td></tr>';
  }catch(e){errRow('np-gh',8,e);}
}
document.getElementById('np-domain').addEventListener('change',renderNodes);
document.getElementById('np-q').addEventListener('input',renderNodes);
document.getElementById('np-probe').addEventListener('click',()=>probeAll());
document.getElementById('np-gh-apply').addEventListener('click',()=>loadGh());
(async()=>{
  try{await loadDeps();}catch(e){banner(describe(e));return;}
  await Promise.all([loadInventory().then(()=>probeAll()),loadAdo(),loadGh()]);
})();
setInterval(()=>{loadAdo();loadGh();},60000);
})();
</script>
"""
