"""ChatGPT tool policy enforced by services/mcp-entra-edge (fail-closed)."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import httpx
import jwt
import pytest
import yaml
from fastapi.testclient import TestClient

SERVICE = Path(__file__).resolve().parents[1] / "services" / "mcp-entra-edge"
POLICY_FILE = SERVICE / "chatgpt-tool-policy.v1.yaml"
GATEWAY_SRC = (
    Path(__file__).resolve().parents[1]
    / "Tools"
    / "mcp-sovereign-gateway-server"
    / "src"
    / "index.ts"
)
sys.path.insert(0, str(SERVICE))

import chatgpt_policy  # noqa: E402

TENANT = "00000000-0000-0000-0000-000000000001"
CORR = "6f1c7c1e-2b7a-4a43-9d5c-2c9f7a1b0e11"


def _load_app(monkeypatch, policy_path=POLICY_FILE, stub_auth=True):
    monkeypatch.setenv("ENTRA_TENANT_ID", TENANT)
    monkeypatch.setenv("ENTRA_CLIENT_ID", "00000000-0000-0000-0000-000000000002")
    monkeypatch.setenv("MCP_UPSTREAM", "https://upstream.invalid/mcp")
    monkeypatch.setenv("MCP_UPSTREAM_TOKEN", "test-upstream-token")
    monkeypatch.setenv("CHATGPT_TOOL_POLICY_PATH", str(policy_path))
    spec = importlib.util.spec_from_file_location(
        "mcp_entra_edge_app", SERVICE / "app.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if stub_auth:
        module.verify_token = lambda token: {
            "oid": "user",
            "tid": TENANT,
            "azp": "chatgpt",
        }
    return module


class FakeUpstream:
    def __init__(self, body=None, content_type="application/json"):
        self.calls = []
        self.body = (
            body if body is not None else {"jsonrpc": "2.0", "id": 1, "result": {}}
        )
        self.content_type = content_type

    async def __call__(self, method, body, headers):
        self.calls.append({"method": method, "body": body, "headers": headers})
        content = (
            self.body
            if isinstance(self.body, bytes)
            else json.dumps(self.body).encode()
        )
        return httpx.Response(
            200, content=content, headers={"content-type": self.content_type}
        )


@pytest.fixture
def edge(monkeypatch):
    module = _load_app(monkeypatch)
    upstream = FakeUpstream()
    module.forward = upstream
    return module, upstream, TestClient(module.app)


AUTH = {"authorization": "Bearer x.y.z", "content-type": "application/json"}


def _call(name, args=None, msg_id=7):
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "method": "tools/call",
        "params": {"name": name, "arguments": args or {}},
    }


# --- policy file ---------------------------------------------------------


def test_policy_file_loads_and_only_non_prohibited_tiers_are_exposed():
    policy = chatgpt_policy.load_policy(POLICY_FILE)
    # Owner decision 2026-11-29 ("all"): every non-prohibited tier is exposed.
    assert policy.exposed_tiers == {
        "READ",
        "READ_SENSITIVE",
        "MEMORY_READ",
        "FEDERATION_QUERY",
        "WORKFLOW_INITIATION",
    }
    for tool in ("korenet.mcp_invoke", "korenet.mcp_call", "korenet.mcp_tools"):
        assert policy.tier_of(tool) == "UNBOUNDED_PROXY"
    assert policy.tier_of("benjii.ask") == "WORKFLOW_INITIATION"
    assert policy.tier_of("global_benjii.ask") == "FEDERATION_QUERY"
    assert policy.tier_of("agents.memory_search") == "MEMORY_READ"


def test_every_gateway_tool_is_classified():
    """A tool added to the gateway must be classified before ChatGPT can use it."""
    source = GATEWAY_SRC.read_text(encoding="utf-8")
    declared = set(re.findall(r"(?:tool\(|name:\s*)'([a-z_]+\.[a-z_]+)'", source))
    assert declared, "no tool names found in gateway source"
    policy = chatgpt_policy.load_policy(POLICY_FILE)
    unclassified = sorted(declared - set(policy.tools))
    assert not unclassified, f"classify these in {POLICY_FILE.name}: {unclassified}"


def test_no_prohibited_tier_tool_is_exposed():
    policy = chatgpt_policy.load_policy(POLICY_FILE)
    prohibited = {"UNBOUNDED_PROXY", "FINANCIAL_EXECUTION"}
    exposed = [t for t in policy.tools if policy.is_exposed(t)]
    assert exposed
    assert not [
        t for t in exposed if policy.tier_of(t) in prohibited
    ], "prohibited-tier tools must never reach ChatGPT (rule XX.12)"


def test_review_required_tools_stay_denied_and_unlisted(tmp_path):
    def add_pending(raw):
        raw["tools"]["fixture.pending_review"] = "REVIEW_REQUIRED"

    policy = chatgpt_policy.load_policy(_write(tmp_path, add_pending))
    pending = {"fixture.pending_review"}
    assert all(not policy.decide(_call(name)).allowed for name in pending)
    response = {"result": {"tools": [{"name": name} for name in sorted(pending)]}}
    filtered, removed = policy.filter_tools_list(response)
    assert filtered["result"]["tools"] == []
    assert set(removed) == pending


def test_older_policy_without_review_tier_retains_default_denial(tmp_path):
    def remove_review_tier(raw):
        raw["tiers"].pop("REVIEW_REQUIRED")
        # Model a legacy file that predates the tier and its assignments.
        raw["tools"] = {k: v for k, v in raw["tools"].items() if v != "REVIEW_REQUIRED"}

    policy = chatgpt_policy.load_policy(_write(tmp_path, remove_review_tier))
    for name in (
        "fixture.pending_review",
        "nodedesk.crossing_evidence",
        "nodedesk.ledger_sync",
    ):
        assert policy.tier_of(name) == chatgpt_policy.UNCLASSIFIED
        assert not policy.decide(_call(name)).allowed


def test_dangling_review_assignment_is_invalid(tmp_path):
    def remove_tier_only(raw):
        raw["tiers"].pop("REVIEW_REQUIRED")
        raw["tools"]["fixture.pending_review"] = "REVIEW_REQUIRED"

    with pytest.raises(chatgpt_policy.PolicyError, match="unknown tier"):
        chatgpt_policy.load_policy(_write(tmp_path, remove_tier_only))


def _write(tmp_path, mutate):
    raw = yaml.safe_load(POLICY_FILE.read_text(encoding="utf-8"))
    mutate(raw)
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(schema="other/v1"),
        lambda r: r.update(mode="PERMISSIVE"),
        lambda r: r.update(allowedMethods=["*"]),
        lambda r: r.update(allowedMethods=["initialize"]),
        lambda r: r["tiers"]["UNBOUNDED_PROXY"].update(exposed=True),
        lambda r: r["tiers"]["FINANCIAL_EXECUTION"].update(prohibited=False),
        lambda r: r["tiers"].pop("FINANCIAL_EXECUTION"),
        lambda r: r["tiers"]["READ"].pop("exposed"),
        lambda r: r["tools"].update({"korenet.discover": "NO_SUCH_TIER"}),
        lambda r: r.update(tools={}),
        lambda r: r["tools"].update({"korenet.discover": ["READ"]}),
        lambda r: r["tools"].update({"korenet.discover": {"tier": "READ"}}),
    ],
)
def test_invalid_policy_is_rejected(tmp_path, mutate):
    with pytest.raises(chatgpt_policy.PolicyError):
        chatgpt_policy.load_policy(_write(tmp_path, mutate))


def test_missing_policy_is_rejected(tmp_path):
    with pytest.raises(chatgpt_policy.PolicyError):
        chatgpt_policy.load_policy(tmp_path / "absent.yaml")


# --- edge enforcement ----------------------------------------------------


def test_missing_policy_fails_closed_with_503(monkeypatch, tmp_path):
    module = _load_app(monkeypatch, tmp_path / "absent.yaml")
    upstream = FakeUpstream()
    module.forward = upstream
    client = TestClient(module.app)
    resp = client.post("/mcp", headers=AUTH, json=_call("korenet.discover"))
    assert resp.status_code == 503
    assert resp.json()["status"] == "FAIL_CLOSED"
    assert client.get("/readyz").status_code == 503
    assert client.get("/health").json()["policyLoaded"] is False
    assert upstream.calls == []


def test_readyz_reports_policy_version(edge):
    _, _, client = edge
    assert client.get("/readyz").json() == {"status": "ready", "policyVersion": "1.0.0"}


def test_unauthenticated_request_is_rejected(edge):
    _, upstream, client = edge
    resp = client.post("/mcp", json=_call("korenet.discover"))
    assert resp.status_code == 401
    assert upstream.calls == []


def test_read_tool_is_forwarded_with_correlation_id(edge):
    _, upstream, client = edge
    resp = client.post(
        "/mcp",
        headers={**AUTH, "x-correlation-id": CORR},
        json=_call("korenet.system_status"),
    )
    assert resp.status_code == 200
    assert resp.headers["x-correlation-id"] == CORR
    sent = upstream.calls[0]
    assert sent["headers"]["Authorization"] == "Bearer test-upstream-token"
    assert sent["headers"]["X-Correlation-Id"] == CORR
    assert json.loads(sent["body"])["params"]["arguments"]["correlationId"] == CORR


@pytest.mark.parametrize(
    "tool",
    [
        "benjii.ask",
        "global_benjii.ask",
        "agents.memory_search",
        "bank.recent_transactions",
        "payroll.roster_summary",
        "nodedesk.crossing_create",
    ],
)
def test_owner_opened_tier_tools_are_forwarded(edge, tool):
    """Owner decision 2026-11-29 opened all non-prohibited tiers to ChatGPT."""
    _, upstream, client = edge
    resp = client.post("/mcp", headers=AUTH, json=_call(tool))
    assert resp.status_code == 200
    assert "error" not in resp.json()
    assert len(upstream.calls) == 1


@pytest.mark.parametrize(
    "tool,tier",
    [
        ("korenet.mcp_invoke", "UNBOUNDED_PROXY"),
        ("korenet.mcp_call", "UNBOUNDED_PROXY"),
        ("korenet.mcp_tools", "UNBOUNDED_PROXY"),
        ("nodedesk.sovereign_call", "UNBOUNDED_PROXY"),
        ("nodedesk.controlplane_call", "UNBOUNDED_PROXY"),
        ("treasury.initiate_payment", None),
    ],
)
def test_non_exposed_tools_are_denied_before_upstream(edge, tool, tier):
    _, upstream, client = edge
    resp = client.post("/mcp", headers=AUTH, json=_call(tool))
    assert resp.status_code == 200
    error = resp.json()["error"]
    assert error["data"]["status"] == "DENIED_BY_POLICY"
    assert error["data"]["tool"] == tool
    assert error["data"]["tier"] == (tier or "UNCLASSIFIED")
    assert resp.json()["id"] == 7
    assert upstream.calls == []


@pytest.mark.parametrize(
    "method", ["resources/read", "sampling/createMessage", "admin/reload"]
)
def test_methods_outside_allow_list_are_denied(edge, method):
    _, upstream, client = edge
    resp = client.post(
        "/mcp", headers=AUTH, json={"jsonrpc": "2.0", "id": 3, "method": method}
    )
    assert resp.json()["error"]["data"]["reason"] == "method not allowed"
    assert upstream.calls == []


def test_batch_with_one_denied_call_forwards_nothing(edge):
    _, upstream, client = edge
    batch = [_call("korenet.discover", msg_id=1), _call("korenet.mcp_call", msg_id=2)]
    resp = client.post("/mcp", headers=AUTH, json=batch)
    assert resp.json()["error"]["data"]["tool"] == "korenet.mcp_call"
    assert upstream.calls == []


def test_get_event_stream_is_not_offered(edge):
    _, upstream, client = edge
    resp = client.get("/mcp", headers={**AUTH, "accept": "text/event-stream"})
    assert resp.status_code == 405
    assert resp.headers["allow"] == "POST, DELETE"
    assert upstream.calls == []


def test_malformed_json_is_rejected(edge):
    _, upstream, client = edge
    resp = client.post("/mcp", headers=AUTH, content=b"{not json")
    assert resp.status_code == 400
    assert upstream.calls == []


TOOLS_LIST = {
    "jsonrpc": "2.0",
    "id": 2,
    "result": {
        "tools": [
            {"name": "korenet.discover", "description": "d"},
            {"name": "korenet.mcp_call", "description": "proxy"},
            {"name": "benjii.ask", "description": "ask"},
            {"name": "brand.new_tool", "description": "unclassified"},
        ]
    },
}


def test_tools_list_is_filtered_to_exposed_tools(edge):
    module, upstream, client = edge
    upstream.body = TOOLS_LIST
    resp = client.post(
        "/mcp", headers=AUTH, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
    )
    tools = resp.json()["result"]["tools"]
    assert [t["name"] for t in tools] == ["korenet.discover", "benjii.ask"]
    assert tools[0]["annotations"]["readOnlyHint"] is True
    assert "annotations" not in tools[1]


def test_tools_list_over_sse_is_filtered(edge):
    _, upstream, client = edge
    upstream.body = (
        "event: message\ndata: " + json.dumps(TOOLS_LIST) + "\n\n"
    ).encode()
    upstream.content_type = "text/event-stream"
    resp = client.post(
        "/mcp", headers=AUTH, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
    )
    data_line = next(l for l in resp.text.split("\n") if l.startswith("data:"))
    names = [t["name"] for t in json.loads(data_line[5:])["result"]["tools"]]
    assert names == ["korenet.discover", "benjii.ask"]


def test_upstream_errors_pass_through_unchanged(edge):
    _, upstream, client = edge
    upstream.body = {
        "jsonrpc": "2.0",
        "id": 7,
        "error": {"code": -32000, "message": "gateway down"},
    }
    resp = client.post("/mcp", headers=AUTH, json=_call("korenet.discover"))
    assert resp.json()["error"]["message"] == "gateway down"


# --- token validation ----------------------------------------------------


def _signed(module, **claims):
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class _Jwks:
        def get_signing_key_from_jwt(self, token):
            return type("SigningKey", (), {"key": key.public_key()})()

    module.jwks = _Jwks()
    base = {
        "iss": module.ISSUER,
        "aud": f"api://{module.CLIENT_ID}",
        "tid": TENANT,
        "exp": 4102444800,
        "scp": "user_impersonation",
    }
    return jwt.encode({**base, **claims}, key, algorithm="RS256")


def test_delegated_connector_token_is_accepted(monkeypatch):
    module = _load_app(monkeypatch, stub_auth=False)
    assert module.verify_token(_signed(module))["tid"] == TENANT


@pytest.mark.parametrize(
    "claims",
    [
        {"scp": ""},
        {"scp": "openid profile"},
        {"aud": "00000000-0000-0000-0000-00000000000f"},
        {"tid": "00000000-0000-0000-0000-00000000000e"},
    ],
)
def test_id_tokens_and_foreign_tokens_are_rejected(monkeypatch, claims):
    module = _load_app(monkeypatch, stub_auth=False)
    with pytest.raises(jwt.PyJWTError):
        module.verify_token(_signed(module, **claims))


# --- OAuth discovery: clients must be challenged before MCP initialization ---


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_missing_bearer_returns_discoverable_oauth_challenge(edge, method):
    module, upstream, client = edge
    resp = client.request(method, "/mcp", headers={"x-correlation-id": CORR})
    assert resp.status_code == 401
    assert resp.headers["x-correlation-id"] == CORR
    assert resp.headers["cache-control"] == "no-store"
    challenge = resp.headers["www-authenticate"]
    assert f'resource_metadata="{module.RESOURCE_METADATA}"' in challenge
    assert f'scope="{module.CONNECTOR_SCOPE}"' in challenge
    assert upstream.calls == []


def test_protected_resource_metadata_matches_canonical_mcp_endpoint(edge):
    module, _, client = edge
    scoped = client.get("/.well-known/oauth-protected-resource/mcp")
    root = client.get("/.well-known/oauth-protected-resource")
    assert scoped.status_code == root.status_code == 200
    assert scoped.json() == root.json()
    assert scoped.json()["resource"] == module.CONNECTOR_RESOURCE
    assert scoped.json()["authorization_servers"] == [module.ISSUER]
    assert module.CONNECTOR_SCOPE in scoped.json()["scopes_supported"]


def test_invalid_bearer_challenge_does_not_expose_token_or_exception(edge):
    module, upstream, client = edge

    def reject(token):
        raise jwt.InvalidTokenError("private diagnostic text")

    module.verify_token = reject
    resp = client.post("/mcp", headers=AUTH, json=_call("korenet.discover"))
    assert resp.status_code == 401
    assert 'error="invalid_token"' in resp.headers["www-authenticate"]
    assert "private diagnostic text" not in resp.text
    assert "x.y.z" not in resp.text
    assert upstream.calls == []


# --- Benjii interface regression contracts (source-level; runtime probes are separate) ---


def test_benjii_status_uses_same_presence_handler_in_mcp_and_rest():
    source = GATEWAY_SRC.read_text(encoding="utf-8")
    assert (
        "return tool('global_benjii.status', corrId, () => generalBenjiiPresence(corrId))"
        in source
    )
    assert (
        "case 'global_benjii.status':\n      return generalBenjiiPresence(corrId);"
        in source
    )
    assert (
        "count === paths.length ? 'REACHABLE_INTERNAL_AUTHORITATIVE' : count ? 'DEGRADED' : 'UNAVAILABLE'"
        in source
    )


def test_unverified_external_benjii_query_is_blocked_before_internal_dispatch():
    source = GATEWAY_SRC.read_text(encoding="utf-8")
    helper = source.split("async function globalBenjiiAsk(", 1)[1].split(
        "// ---------------------------------------------------------------------------",
        1,
    )[0]
    assert helper.index("if (target === 'external')") < helper.index(
        "await generalBenjiiRequest('POST'"
    )
    assert "'BLOCKED_UNVERIFIED_IDENTITY'" in helper
    assert "fetch(" not in helper
    assert "!generalBenjiiConfigured() || !BENJII_LICK_HMAC_KEY" in helper


# --- Sovereign Identity Fabric delegated proof ----------------------------


def test_workiq_proof_rejects_unauthenticated(edge):
    _, upstream, client = edge
    assert client.get("/identity/workiq/me").status_code == 401
    assert upstream.calls == []


def test_workiq_proof_is_opt_in(edge, monkeypatch):
    monkeypatch.delenv("ENTRA_OBO_CLIENT_SECRET", raising=False)
    _, upstream, client = edge
    resp = client.get("/identity/workiq/me", headers=AUTH)
    assert resp.status_code == 503
    assert resp.json()["status"] == "OBO_NOT_CONFIGURED"
    assert upstream.calls == []


@pytest.mark.parametrize(
    "graph_id,expected,state",
    [
        ("user", 200, "DELEGATED_IDENTITY_VERIFIED"),
        ("different-user", 403, "DELEGATED_IDENTITY_MISMATCH"),
    ],
)
def test_workiq_proof_matches_caller(edge, monkeypatch, graph_id, expected, state):
    module, upstream, client = edge
    monkeypatch.setenv("ENTRA_OBO_CLIENT_SECRET", "test-secret")

    async def graph_me(http_client, assertion, secret):
        assert assertion == "x.y.z"
        assert secret == "test-secret"
        return {"id": graph_id, "userPrincipalName": "test@example.invalid"}

    monkeypatch.setattr(module, "delegated_graph_me", graph_me)
    resp = client.get("/identity/workiq/me", headers=AUTH)
    assert resp.status_code == expected
    assert resp.json()["status"] == state
    assert "test-secret" not in resp.text and "x.y.z" not in resp.text
    assert resp.headers["cache-control"] == "no-store"
    assert upstream.calls == []


def test_workiq_proof_never_falls_back(edge, monkeypatch):
    module, upstream, client = edge
    monkeypatch.setenv("ENTRA_OBO_CLIENT_SECRET", "test-secret")

    async def denied(*args):
        raise httpx.ConnectError("downstream unavailable")

    monkeypatch.setattr(module, "delegated_graph_me", denied)
    resp = client.get("/identity/workiq/me", headers=AUTH)
    assert resp.status_code == 502
    assert resp.json()["status"] == "DELEGATED_GRAPH_UNAVAILABLE"
    assert upstream.calls == []


def test_workiq_proof_requires_object_id(edge, monkeypatch):
    module, upstream, client = edge
    monkeypatch.setattr(module, "verify_token", lambda token: {"tid": TENANT})
    assert client.get("/identity/workiq/me", headers=AUTH).status_code == 401
    assert upstream.calls == []


def test_unified_operational_tools_remain_read_only():
    policy = chatgpt_policy.load_policy(POLICY_FILE)
    for name in (
        "executor.requirements",
        "executor.readiness",
        "finality.requirements",
        "finality.overview",
        "ledger.truth",
        "ledger.finality",
        "sentinel.overview",
    ):
        assert policy.tier_of(name) == "READ"
        assert policy.is_exposed(name)


def test_workiq_tools_never_reach_app_only_upstream(edge, monkeypatch):
    module, upstream, client = edge
    monkeypatch.delenv("ENTRA_OBO_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("ENTRA_OBO_CLIENT_SECRET_FILE", raising=False)
    response = client.post("/mcp", headers=AUTH, json=_call("m365.onedrive_drive"))
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["isError"]
    assert json.loads(result["content"][0]["text"])["status"] == "OBO_NOT_CONFIGURED"
    assert not upstream.calls


def test_workiq_mixed_batch_denied_before_dispatch(edge):
    _, upstream, client = edge
    response = client.post(
        "/mcp",
        headers=AUTH,
        json=[_call("m365.onedrive_drive"), _call("executor.readiness")],
    )
    assert response.status_code == 400
    assert not upstream.calls


def test_workiq_dispatch_binds_verified_caller(edge, monkeypatch):
    module, upstream, client = edge
    calls = []

    async def delegated(message, assertion, oid, corr_id):
        calls.append((message["params"]["name"], assertion, oid))
        return {"jsonrpc": "2.0", "id": message["id"], "result": {"content": []}}

    monkeypatch.setattr(module, "delegated_workiq_call", delegated)
    response = client.post("/mcp", headers=AUTH, json=_call("m365.onedrive_drive"))
    assert response.status_code == 200
    assert calls == [("m365.onedrive_drive", "x.y.z", "user")]
    assert not upstream.calls


def test_workiq_delegated_route_inventory_covers_policy(edge):
    module, _, _ = edge
    args = {
        "teamId": "team",
        "channelId": "channel",
        "siteId": "site",
        "driveId": "drive",
        "itemId": "item",
        "query": "test",
    }
    names = [n for n in module.POLICY.tools if n.startswith("m365.")]
    assert len(names) == 20
    for name in names:
        method, path, _, _ = module.delegated_workiq.graph_request(name, args, "user")
        assert path.startswith("/")
        assert method == "GET" or (method == "POST" and path == "/search/query")


def test_workiq_no_cross_user_or_path_injection(edge):
    module, _, _ = edge
    with pytest.raises(ValueError):
        module.delegated_workiq.graph_request(
            "m365.onedrive_drive", {"userId": "other"}, "user"
        )
    with pytest.raises(ValueError):
        module.delegated_workiq.graph_request(
            "m365.teams_get", {"teamId": "../me"}, "user"
        )


def test_workiq_mount_is_preferred_and_fails_closed(edge, monkeypatch, tmp_path):
    module, _, _ = edge
    path = tmp_path / "obo"
    monkeypatch.setenv("ENTRA_OBO_CLIENT_SECRET_FILE", str(path))
    monkeypatch.setenv("ENTRA_OBO_CLIENT_SECRET", "fallback")
    assert module.obo_secret() is None
    path.write_text("test-mounted")
    assert module.obo_secret() == "test-mounted"


def test_workiq_redacts_download_links(edge):
    module, _, _ = edge
    value = {"value": [{"@microsoft.graph.downloadUrl": "private", "name": "x"}]}
    assert module.delegated_workiq.redact_links(value) == {"value": [{"name": "x"}]}


@pytest.mark.parametrize(
    "name,canonical",
    [
        ("korenet_discover", "korenet.discover"),
        ("korenet_system_status", "korenet.system_status"),
        ("fabric_health", "fabric.health"),
    ],
)
def test_compliant_diagnostic_alias_matches_read_contract(edge, name, canonical):
    module, upstream, client = edge
    assert module.POLICY.tier_of(name) == module.POLICY.tier_of(canonical) == "READ"
    response = client.post("/mcp", headers=AUTH, json=_call(name))
    assert response.status_code == 200
    assert len(upstream.calls) == 1
    assert json.loads(upstream.calls[0]["body"])["params"]["name"] == name


@pytest.mark.parametrize(
    "name", ["payments_initiate", "fabric_execute", "m365_teams_list"]
)
def test_other_underscore_aliases_are_not_implicitly_enabled(edge, name):
    _, upstream, client = edge
    resp = client.post("/mcp", headers=AUTH, json=_call(name))
    assert resp.json()["error"]["data"]["status"] == "DENIED_BY_POLICY"
    assert upstream.calls == []


def test_read_aliases_filter_tools_list_without_exposing_write_aliases(edge):
    _, upstream, client = edge
    upstream.body = {
        "jsonrpc": "2.0",
        "id": 7,
        "result": {
            "tools": [
                {"name": "korenet_discover"},
                {"name": "fabric_health"},
                {"name": "fabric_execute"},
            ]
        },
    }
    resp = client.post(
        "/mcp", headers=AUTH, json={"jsonrpc": "2.0", "id": 7, "method": "tools/list"}
    )
    assert [t["name"] for t in resp.json()["result"]["tools"]] == [
        "korenet_discover",
        "fabric_health",
    ]


@pytest.mark.parametrize(
    "kind,state",
    [
        (httpx.ConnectError, "UPSTREAM_UNAVAILABLE"),
        (httpx.ReadTimeout, "UPSTREAM_TIMEOUT"),
    ],
)
def test_upstream_transport_error_is_correlated_and_not_retried(edge, kind, state):
    module, _, client = edge
    calls = []

    async def fail(method, body, headers):
        calls.append(body)
        raise kind("synthetic secret-shaped diagnostic")

    module.forward = fail
    resp = client.post(
        "/mcp",
        headers={**AUTH, "x-correlation-id": CORR},
        json=_call("korenet_discover"),
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == 7
    assert resp.json()["error"]["data"] == {
        "status": state,
        "correlationId": CORR,
        "outcome": "UNKNOWN",
    }
    assert "synthetic secret" not in resp.text
    assert resp.headers["x-correlation-id"] == CORR
    assert len(calls) == 1


def test_transport_error_batch_preserves_ids_and_skips_notification(edge):
    module, _, client = edge

    async def fail(method, body, headers):
        raise httpx.ConnectError("synthetic")

    module.forward = fail
    resp = client.post(
        "/mcp",
        headers=AUTH,
        json=[
            _call("korenet_discover", msg_id=7),
            _call("fabric_health", msg_id=8),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
        ],
    )
    assert [obj["id"] for obj in resp.json()] == [7, 8]
    assert all(obj["error"]["data"]["outcome"] == "UNKNOWN" for obj in resp.json())


def test_diagnostic_aliases_follow_canonical_tiers(edge):
    module, _, _ = edge
    raw = yaml.safe_load(POLICY_FILE.read_text(encoding="utf-8"))
    names = raw["diagnosticAliases"]
    assert len(names) == 33
    for name in names:
        alias = name.replace(".", "_")
        assert module.POLICY.tier_of(alias) == raw["tools"][name]
        assert module.POLICY.decide(_call(alias)).allowed
    for denied in ("korenet_mcp_tools", "agents_ask", "memory_write", "fabric_execute"):
        assert not module.POLICY.decide(_call(denied)).allowed


@pytest.mark.parametrize(
    "name",
    ["korenet.mcp_call", "payments.initiate", "fabric.execute", "unknown.tool"],
)
def test_diagnostic_alias_cannot_promote_non_read_contract(tmp_path, name):
    def add_alias(raw):
        raw["diagnosticAliases"].append(name)

    with pytest.raises(chatgpt_policy.PolicyError):
        chatgpt_policy.load_policy(_write(tmp_path, add_alias))


def test_delegated_alias_never_uses_installation_bearer(edge, monkeypatch):
    module, upstream, client = edge
    seen = []

    async def delegated(message, assertion, oid, corr_id):
        seen.append((message["params"]["name"], oid))
        return {"jsonrpc": "2.0", "id": message["id"], "result": {"content": []}}

    monkeypatch.setattr(module, "delegated_workiq_call", delegated)
    call = _call("m365_onedrive_drive")
    assert client.post("/mcp", headers=AUTH, json=call).status_code == 200
    mixed = [call, _call("fabric_health", msg_id=8)]
    assert client.post("/mcp", headers=AUTH, json=mixed).status_code == 400
    assert seen == [("m365.onedrive_drive", "user")]
    assert not upstream.calls


def test_non_object_arguments_are_denied_before_forwarding(edge):
    _, upstream, client = edge
    bad = _call("agents_discover", args="invalid")
    resp = client.post("/mcp", headers=AUTH, json=bad)
    assert resp.json()["error"]["data"]["status"] == "DENIED_BY_POLICY"
    assert not upstream.calls


@pytest.mark.parametrize("bus_down", [False, True])
def test_edge_publishes_sanitized_transport_failure_once(edge, monkeypatch, bus_down):
    module, _, client = edge
    events = []
    calls = []
    namespace = "korenet-sbus-alias.servicebus.windows.net"
    monkeypatch.setenv("SERVICE_BUS_NAMESPACE_FQDN", namespace)

    async def publish(host, event):
        events.append((host, event))
        if bus_down:
            raise RuntimeError("private bus detail")

    async def fail(*args):
        calls.append(1)
        raise httpx.ReadTimeout("private transport detail")

    monkeypatch.setattr(module, "send_infrastructure_event", publish)
    monkeypatch.setattr(module, "forward", fail)
    msg = _call("fabric_health", {"correlationId": CORR})
    resp = client.post("/mcp", headers=AUTH, json=msg)
    assert calls == [1]
    assert len(events) == 1
    assert events[0][0] == namespace
    assert events[0][1]["correlationId"] == CORR
    assert events[0][1]["error"]["code"] == "UPSTREAM_TIMEOUT"
    assert "private" not in json.dumps(events) + resp.text
    assert resp.json()["error"]["data"]["outcome"] == "UNKNOWN"


def test_graph_transport_failure_is_uncertain_and_never_replayed(edge, monkeypatch):
    module, upstream, client = edge
    monkeypatch.setattr(module, "obo_secret", lambda: "fixture")
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    calls = []

    async def unavailable(*args):
        calls.append(1)
        raise httpx.ConnectError("private transport detail")

    monkeypatch.setattr(module, "delegated_graph_token", unavailable)
    msg = _call("m365_onedrive_drive", {"correlationId": CORR})
    resp = client.post("/mcp", headers=AUTH, json=msg)
    info = json.loads(resp.json()["result"]["content"][0]["text"])
    assert info["correlationId"] == CORR
    assert info["outcome"] == "UNKNOWN"
    assert "private" not in resp.text
    assert calls == [1]
    assert not upstream.calls


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_unstructured_gateway_failure_preserves_read_correlation(edge, status):
    module, _, client = edge
    calls = []

    async def fail(method, body, headers):
        calls.append(json.loads(body))
        return httpx.Response(status, text="internal diagnostic must not escape")

    module.forward = fail
    response = client.post(
        "/mcp",
        headers=AUTH,
        json=_call("treasury.reconciliation", {"correlationId": CORR}, msg_id=0),
    )
    assert len(calls) == 1
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    error = response.json()["error"]
    assert response.json()["id"] == 0
    assert error["code"] == -32001
    assert error["data"] == {
        "correlationId": CORR,
        "outcome": "UNKNOWN",
        "status": f"UPSTREAM_HTTP_{status}",
    }
    assert "internal diagnostic" not in response.text


@pytest.mark.parametrize("status", [401, 403, 429])
def test_auth_and_throttling_status_is_preserved(edge, status):
    module, _, client = edge

    async def deny(method, body, headers):
        return httpx.Response(status, json={"error": "denied"})

    module.forward = deny
    response = client.post("/mcp", headers=AUTH, json=_call("treasury.reconciliation"))
    assert response.status_code == status


def test_gateway_rpc_failure_preserves_stage_and_outcome(edge):
    module, _, client = edge
    rpc = {
        "jsonrpc": "2.0",
        "id": 7,
        "error": {
            "code": -32603,
            "message": "Internal MCP transport error",
            "data": {
                "stage": "REGISTER",
                "outcome": "NOT_DISPATCHED",
                "correlationId": CORR,
            },
        },
    }

    async def fail(method, body, headers):
        return httpx.Response(500, json=rpc)

    module.forward = fail
    response = client.post(
        "/mcp",
        headers=AUTH,
        json=_call("treasury.reconciliation", {"correlationId": CORR}),
    )
    assert response.status_code == 500
    assert response.json() == rpc


def test_executor_is_closed_by_default_and_never_uses_installation_bearer(edge):
    module, upstream, client = edge
    assert module.POLICY.tier_of("executor.execute") == "OPERATIONAL_EXECUTION"
    response = client.post("/mcp", headers=AUTH, json=_call("executor.execute"))
    assert response.json()["error"]["data"]["status"] == "DENIED_BY_POLICY"
    assert not upstream.calls


def test_executor_policy_cannot_be_reclassified(tmp_path):
    with pytest.raises(chatgpt_policy.PolicyError):
        chatgpt_policy.load_policy(_write(tmp_path, lambda raw: raw["tools"].update({"executor.execute": "WORKFLOW_INITIATION"})))
    with pytest.raises(chatgpt_policy.PolicyError):
        chatgpt_policy.load_policy(_write(tmp_path, lambda raw: raw["tools"].update({"fabric.execute": "OPERATIONAL_EXECUTION"})))


def test_execution_delegation_preserves_signed_request_and_original_correlation(monkeypatch, tmp_path):
    def opened(raw):
        raw["tiers"]["OPERATIONAL_EXECUTION"]["exposed"] = True

    module = _load_app(monkeypatch, _write(tmp_path, opened))
    module.verify_token = lambda token: {"oid": "11111111-1111-4111-8111-111111111111", "tid": TENANT}
    upstream = FakeUpstream()
    module.forward = upstream
    calls = []

    async def delegated(assertion):
        calls.append(assertion)
        return "fixture-delegated-execution-token"

    module.execution_gateway_token = delegated
    client = TestClient(module.app)
    msg = _call("executor.execute", {"request": {"correlationId": CORR, "approvalEnvelope": {"fixture": "immutable"}}})
    response = client.post("/mcp", headers=AUTH, json=msg)
    assert response.status_code == 200
    assert calls == ["x.y.z"]
    assert len(upstream.calls) == 1
    sent = upstream.calls[0]
    assert sent["headers"]["Authorization"] == "Bearer fixture-delegated-execution-token"
    assert sent["headers"]["X-Correlation-Id"] == CORR
    assert json.loads(sent["body"]) == msg
    for payload in ([msg, _call("executor.readiness")], [msg], _call("executor.execute", {"request": {"correlationId": "invalid"}})):
        assert client.post("/mcp", headers=AUTH, json=payload).status_code == 403
    assert len(upstream.calls) == 1
    assert len(calls) == 1


def test_execution_delegation_disabled_fails_before_network(monkeypatch, tmp_path):
    def opened(raw):
        raw["tiers"]["OPERATIONAL_EXECUTION"]["exposed"] = True

    module = _load_app(monkeypatch, _write(tmp_path, opened))
    module.verify_token = lambda token: {"oid": "11111111-1111-4111-8111-111111111111", "tid": TENANT}
    monkeypatch.delenv("CHATGPT_OPERATIONAL_EXECUTION_ENABLED", raising=False)
    upstream = FakeUpstream()
    module.forward = upstream
    client = TestClient(module.app)
    response = client.post("/mcp", headers=AUTH, json=_call("executor.execute", {"request": {"correlationId": CORR}}))
    assert response.status_code == 403
    assert not upstream.calls


@pytest.mark.parametrize("media", ["application/json", "text/event-stream"])
@pytest.mark.parametrize(
    "enabled,endpoint,client_id,visible",
    [
        ("false", "https://mcp-sovereign.korenet.cloud/mcp", TENANT, False),
        ("true", "https://upstream.invalid/mcp", TENANT, False),
        ("true", "https://mcp-sovereign.korenet.cloud/mcp", "", False),
        ("true", "https://mcp-sovereign.korenet.cloud/mcp",
         "00000000-0000-0000-0000-000000000000", False),
        ("true", "https://mcp-sovereign.korenet.cloud/mcp", TENANT, True),
    ],
)
def test_execution_discovery_requires_local_binding(
    monkeypatch, tmp_path, media, enabled, endpoint, client_id, visible
):
    def opened(raw):
        raw["tiers"]["OPERATIONAL_EXECUTION"]["exposed"] = True

    module = _load_app(monkeypatch, _write(tmp_path, opened))
    monkeypatch.setenv("CHATGPT_OPERATIONAL_EXECUTION_ENABLED", enabled)
    monkeypatch.setenv("EXECUTION_GATEWAY_CLIENT_ID", client_id)
    module.UPSTREAM = endpoint
    listing = {
        "jsonrpc": "2.0", "id": 2,
        "result": {"tools": [
            {"name": "executor.execute"},
            {"name": "executor.requirements"},
            {"name": "fabric.execute"},
        ]},
    }
    body = listing if media == "application/json" else (
        "data: " + json.dumps(listing) + "\n\n"
    ).encode()
    upstream = FakeUpstream(body, media)
    module.forward = upstream
    response = TestClient(module.app).post(
        "/mcp", headers=AUTH,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert response.status_code == 200
    returned = response.json() if media == "application/json" else json.loads(
        next(line[5:] for line in response.text.splitlines()
             if line.startswith("data:"))
    )
    names = {tool["name"] for tool in returned["result"]["tools"]}
    assert "executor.requirements" in names
    assert ("executor.execute" in names) is visible
    assert "fabric.execute" not in names
    assert module.POLICY.is_exposed("executor.execute")  # no policy mutation
    assert len(upstream.calls) == 1  # list only; no execution or token exchange
