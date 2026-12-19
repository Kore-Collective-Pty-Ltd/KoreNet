"""Tests for the multi-plane mesh fan-out (KoreMesh/GlobalMesh/NEXUS/graph/etc.)."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from korenet_infrastructure.services.benjii_mesh_fanout import MeshFanout
from korenet_infrastructure.services.benjii_vectormesh import BenjiiVectorMesh

GOOD_KOREID = "KID-benjii-alpha-01"


def _entry(text: str = "corridor liquidity") -> Dict[str, Any]:
    return {
        "memoryId": "m1",
        "koreId": GOOD_KOREID,
        "kind": "semantic",
        "text": text,
        "metadata": {},
    }


def test_fanout_disabled_when_no_planes_configured():
    fo = MeshFanout(env={})
    assert fo.enabled is False
    rep = fo.planes_report()
    assert rep["configuredCount"] == 0
    assert rep["totalPlanes"] == 5
    # Honest: unconfigured planes report not-configured, never fabricated success.
    out = fo.fan_out_batch([_entry()])
    assert out == {"enabled": False, "entries": 0, "totalSynced": 0}


def test_fanout_mirrors_to_configured_planes():
    calls: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        calls.append({"url": url, "headers": headers})
        return {"ok": True}

    env = {
        "MEMORY_MESH_URL": "http://mesh.local",
        "SOVEREIGN_GATEWAY_URL": "http://gateway.local",
        "KNOWLEDGE_GRAPH_URL": "http://kg.local",
    }
    fo = MeshFanout(transport=fake, env=env)
    assert fo.enabled is True
    out = fo.fan_out(_entry())
    assert out["synced"] == 3
    synced_planes = {r["plane"] for r in out["planes"] if r.get("synced")}
    assert synced_planes == {"memory-mesh", "sovereign-gateway", "knowledge-graph"}
    # unconfigured planes present but not-configured
    not_conf = {
        r["plane"] for r in out["planes"] if r.get("reason") == "not-configured"
    }
    assert "nexus-fabric" in not_conf


def test_fanout_posts_directly_and_mirrors_consolidated_audit_to_fabric():
    seen: List[Dict[str, Any]] = []
    fabric_calls: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        seen.append({"url": url, "payload": payload, "headers": headers})
        return {"ok": True}

    class FakeFabricBinding:
        def execute(self, *, entity, operation, payload, correlation_id, required):
            fabric_calls.append(
                {
                    "entity": entity,
                    "operation": operation,
                    "payload": payload,
                    "correlation_id": correlation_id,
                    "required": required,
                }
            )
            return {
                "ok": True,
                "correlationId": correlation_id,
                "result": {"stored": True},
            }

    env = {
        "MEMORY_MESH_URL": "http://mesh.local",
        "FABRIC_PROXY_URL": "http://mcp-fabric-proxy.local/mcp",
        "KORE_LICK_HMAC_KEY": "dev-lick-key",
    }
    fo = MeshFanout(transport=fake, env=env, fabric_binding=FakeFabricBinding())
    rep = fo.planes_report()
    assert rep["fabricMirrorConfigured"] is True
    assert rep["lickSigned"] is True
    out = fo.fan_out(_entry())

    # Plane traffic is direct: fabric-proxy is an MCP write gate, not an HTTP relay.
    assert seen[0]["url"] == "http://mesh.local/api/v1/mesh/store"
    assert "targetUrl" not in seen[0]["payload"]
    assert "viaFabricProxy" not in out["planes"][0]
    assert "X-Kore-LICK-Signature" in seen[0]["headers"]
    assert "X-Correlation-Id" in seen[0]["headers"]

    assert out["fabricMirror"]["ok"] is True
    assert out["fabricMirror"]["lane"] == "hash-only"  # unclassified by default
    assert out["fabricMirror"]["mirrorTable"]["written"] is True
    assert len(fabric_calls) == 2  # audit pointer + typed mirror row
    assert fabric_calls[0]["entity"] == "memory/m1"
    assert fabric_calls[0]["operation"] == "sql.execute"
    assert fabric_calls[0]["required"] is False
    sql_payload = fabric_calls[0]["payload"]
    assert sql_payload["sql"].startswith("INSERT INTO [fabric].[audit_events]")
    assert "$7" in sql_payload["sql"]
    params = sql_payload["parameters"]
    assert params[1] == "mesh.mirror"
    assert params[2] == "m1"
    details = json.loads(params[6])
    assert "text" not in details
    assert len(details["fanoutSha256"]) == 64
    assert len(params[6]) <= 255  # live fabric.audit_events.details_json ceiling

    # Typed analytics mirror row: hash-only lane carries no raw text.
    mirror_sql = fabric_calls[1]["payload"]
    assert mirror_sql["sql"].startswith("INSERT INTO [fabric].[mesh_memory_mirror]")
    mp = mirror_sql["parameters"]
    assert mp[0] == "m1"
    assert mp[4] is not None and len(mp[4]) == 64  # text_sha256 always present
    assert mp[5] is None  # text_full NULL on the hash-only lane
    assert mp[7] == "hash-only"
    assert json.loads(mp[10])  # plane_statuses_json parses


def test_fanout_failclosed_per_plane():
    events: List[Dict[str, Any]] = []

    def boom(url, payload, headers, timeout):
        raise RuntimeError("plane down")

    env = {"MEMORY_MESH_URL": "http://mesh.local"}
    fo = MeshFanout(transport=boom, env=env, event_sink=events.append)
    out = fo.fan_out(_entry())
    assert out["synced"] == 0
    assert any(e["eventType"] == "mesh.fanout.failed" for e in events)
    assert events[0]["auditTopic"] == "korenet-infrastructure-errors"


def test_vectormesh_fans_out_admissible_ingest():
    calls: List[str] = []

    def fake(url, payload, headers, timeout):
        calls.append(url)
        return {"ok": True}

    env = {
        "MEMORY_MESH_URL": "http://mesh.local",
        "SOVEREIGN_GATEWAY_URL": "http://gateway.local",
    }
    fo = MeshFanout(transport=fake, env=env)
    vm = BenjiiVectorMesh(mesh_fanout=fo)
    res = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "one fact", "kind": "semantic"}],
    )
    assert res["trained"] == 1
    assert res["fannedOut"] == 2  # 2 configured planes
    assert res["fanout"]["totalSynced"] == 2
    assert res["fanout"]["results"][0]["memoryId"] == res["memoryIds"][0]
    assert {
        p["plane"] for p in res["fanout"]["results"][0]["planes"] if p["synced"]
    } == {"memory-mesh", "sovereign-gateway"}


def test_vectormesh_no_fanout_when_quarantined():
    calls: List[str] = []

    def fake(url, payload, headers, timeout):
        calls.append(url)
        return {"ok": True}

    fo = MeshFanout(transport=fake, env={"MEMORY_MESH_URL": "http://mesh.local"})
    vm = BenjiiVectorMesh(mesh_fanout=fo)
    res = vm.ingest(
        instance_id="b1", kore_id=None, aligned=False, entries=[{"text": "x"}]
    )
    assert res["fannedOut"] == 0
    assert calls == []  # nothing fanned out for quarantined data


# --------------------------------------------------------------------------- #
# NEXUS cross-integration + sovereign gateway validation + monitoring
# --------------------------------------------------------------------------- #


def test_nexus_receives_consolidated_audit_last():
    seen: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        seen.append({"url": url, "payload": payload})
        return {"ok": True}

    env = {
        "MEMORY_MESH_URL": "http://mesh.local",
        "SOVEREIGN_GATEWAY_URL": "http://gateway.local",
        "NEXUS_FABRIC_URL": "http://nexus.local",
    }
    fo = MeshFanout(transport=fake, env=env)
    out = fo.fan_out(_entry())
    # nexus is the LAST plane result and carries the consolidated audit.
    assert out["planes"][-1]["plane"] == "nexus-fabric"
    nexus_call = seen[-1]
    assert nexus_call["url"].endswith("/api/v1/nexus/audit")
    audit = nexus_call["payload"]["nexusAudit"]
    assert audit["planesSynced"] == 2  # memory-mesh + gateway synced before nexus
    assert {p["plane"] for p in audit["planeStatuses"]} >= {
        "memory-mesh",
        "sovereign-gateway",
    }


def test_sovereign_gateway_validates_before_mirror():
    posted: List[str] = []

    def fake(url, payload, headers, timeout):
        posted.append(url)
        return {"ok": True}

    env = {"SOVEREIGN_GATEWAY_URL": "http://gw.local"}
    fo = MeshFanout(transport=fake, env=env)

    # invalid envelope (missing koreId) -> gateway refuses, nothing posted.
    bad = {"memoryId": "m1", "kind": "semantic", "text": "x"}
    out = fo.fan_out(bad)
    gw = [r for r in out["planes"] if r["plane"] == "sovereign-gateway"][0]
    assert gw["synced"] is False
    assert gw["reason"].startswith("validation-failed")
    assert posted == []

    # valid envelope -> mirrored.
    out2 = fo.fan_out(_entry())
    gw2 = [r for r in out2["planes"] if r["plane"] == "sovereign-gateway"][0]
    assert gw2["synced"] is True
    assert posted and posted[0].endswith("/api/v1/gateway/mirror")


def test_monitor_probes_configured_planes():
    def health(url, timeout):
        if "down" in url:
            raise RuntimeError("unreachable")
        return {"status": 200}

    env = {
        "MEMORY_MESH_URL": "http://mesh.local",
        "KNOWLEDGE_GRAPH_URL": "http://kg.down",
    }
    fo = MeshFanout(health_transport=health, env=env)
    rep = fo.monitor()
    assert rep["up"] == 1
    assert rep["down"] == 1
    assert rep["notConfigured"] == 3  # remaining planes unset
    states = {s["plane"]: s["state"] for s in rep["planes"]}
    assert states["memory-mesh"] == "up"
    assert states["knowledge-graph"] == "down"
    assert states["nexus-fabric"] == "not-configured"


def test_korechain_anchor_uses_live_api_contract_and_honest_finality_fields():
    seen = []

    def fake(url, payload, headers, timeout):
        seen.append({"url": url, "payload": payload})
        return {
            "success": True,
            "anchorHash": "a" * 64,
            "txId": "korechain-" + "a" * 16,
            "blockHeight": 7,
            "timestamp": "2026-12-18T00:00:00Z",
            "uetr": payload["uetr"],
            "trn": payload["trn"],
            "network": "korechain",
            "anchorType": "LOCAL_HASH_CHAIN",
            "externallyAnchored": False,
            "durable": True,
        }

    fo = MeshFanout(
        transport=fake,
        env={"KORECHAIN_ANCHOR_URL": "http://korechain-api.default.svc:8080"},
    )
    out = fo.fan_out(_entry())
    plane = [r for r in out["planes"] if r["plane"] == "korechain"][0]
    assert seen[0]["url"] == "http://korechain-api.default.svc:8080/api/v1/anchor"
    payload = seen[0]["payload"]
    assert "anchor" not in payload
    assert payload["uetr"] == "m1"
    assert payload["trn"] == "memory-m1"
    assert payload["koreId"] == GOOD_KOREID
    assert payload["metadata"]["memoryId"] == "m1"
    assert len(payload["metadata"]["textSha256"]) == 64
    assert plane["synced"] is True
    assert plane["anchorType"] == "LOCAL_HASH_CHAIN"
    assert plane["externallyAnchored"] is False
    assert plane["localAnchorOnly"] is True


def test_monitor_uses_plane_specific_health_paths():
    seen = []

    def health(url, timeout):
        seen.append(url)
        return {"status": 200}

    fo = MeshFanout(
        health_transport=health,
        env={
            "SOVEREIGN_GATEWAY_URL": "http://fastapi.local:8000",
            "NEXUS_FABRIC_URL": "http://fastapi.local:8000",
            "KORECHAIN_ANCHOR_URL": "http://korechain.local:8080",
        },
    )
    rep = fo.monitor()
    assert rep["up"] == 3
    assert "http://fastapi.local:8000/api/v1/gateway/health" in seen
    assert "http://fastapi.local:8000/api/v1/nexus/health" in seen
    assert "http://korechain.local:8080/health" in seen


def test_default_health_probe_carries_lick_service_auth(monkeypatch):
    import urllib.request

    captured = {}

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    def fake_urlopen(req, timeout):
        captured["headers"] = dict(req.headers)
        return FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    fo = MeshFanout(env={"KORE_LICK_HMAC_KEY": "dev-lick-key"})
    assert fo._signed_health("http://nexus.local/api/v1/nexus/health", 1.0) == {
        "status": 200
    }
    headers = {k.lower(): v for k, v in captured["headers"].items()}
    assert headers.get("x-lick-sig")
    assert headers.get("x-lick-ts")
    assert headers.get("x-lick-variant") == "sovereign"


def test_fanout_batch_returns_privacy_safe_plane_evidence():
    def fake(url, payload, headers, timeout):
        return {"ok": True, "echo": payload}

    fo = MeshFanout(
        transport=fake,
        env={
            "MEMORY_MESH_URL": "http://mesh.local",
            "KORECHAIN_ANCHOR_URL": "http://korechain.local",
        },
    )
    out = fo.fan_out_batch([_entry("sensitive memory text")], correlation_id="corr-1")
    assert out["enabled"] is True
    assert out["entries"] == 1
    assert len(out["results"]) == 1
    evidence = out["results"][0]
    assert evidence["memoryId"] == "m1"
    assert evidence["correlationId"] == "corr-1"
    assert "fabricMirror" in evidence
    assert any(p["plane"] == "memory-mesh" and p["synced"] for p in evidence["planes"])
    serialized = json.dumps(evidence)
    assert "sensitive memory text" not in serialized
    assert "echo" not in serialized


def test_knowledge_graph_plane_targets_ekg_ingest_contract():
    """The knowledge-graph plane must target the real omega10 EKG write API."""
    calls: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        calls.append({"url": url, "payload": payload})
        return {"ingested": 1}

    fo = MeshFanout(transport=fake, env={"KNOWLEDGE_GRAPH_URL": "http://ekg.local"})
    out = fo.fan_out(_entry(text="corridor ZAR liquidity thinning"))
    assert out["synced"] == 1
    assert calls[0]["url"] == "http://ekg.local/api/v1/ekg/ingest"
    snap = calls[0]["payload"]
    # EKG GraphSnapshot shape: nodes/edges/capturedAt (extra correlationId ignored
    # by the receiver's extra="ignore" model config).
    assert isinstance(snap["nodes"], list) and len(snap["nodes"]) == 1
    assert snap["edges"] == []
    assert "capturedAt" in snap
    node = snap["nodes"][0]
    assert node["id"].startswith("memory:")
    assert node["type"] == "TOPIC"
    assert node["source"] == "benjii-mesh-fanout"
    assert "benjii-memory" in node["labels"]
    props = node["properties"]
    assert props["text"] == "corridor ZAR liquidity thinning"
    assert props["koreId"]
    assert len(props["textSha256"]) == 64
    assert "updatedAt" in node


def test_fanout_attaches_fleet_service_token_when_secret_present():
    """KORENET_JWT_SECRET present -> HS256 service token on plane calls."""
    import jwt as pyjwt

    calls: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        calls.append({"headers": headers})
        return {"ok": True}

    secret = "test-fleet-jwt-secret-key-material"
    fo = MeshFanout(
        transport=fake,
        env={"KNOWLEDGE_GRAPH_URL": "http://ekg.local", "KORENET_JWT_SECRET": secret},
    )
    fo.fan_out(_entry())
    auth = calls[0]["headers"].get("Authorization", "")
    assert auth.startswith("Bearer ")
    claims = pyjwt.decode(
        auth[len("Bearer ") :],
        secret,
        algorithms=["HS256"],
        options={"verify_aud": False},
    )
    assert claims["iss"] == "korenet.cloud"
    assert claims["aud"] == "api.korenet.cloud"
    assert claims["sub"] == "korenet-infrastructure-mesh-fanout"
    assert claims["exp"] - claims["iat"] == 300


def test_fanout_no_authorization_header_without_jwt_secret():
    """Absent secret means no token — never a fabricated one."""
    calls: List[Dict[str, Any]] = []

    def fake(url, payload, headers, timeout):
        calls.append({"headers": headers})
        return {"ok": True}

    fo = MeshFanout(transport=fake, env={"KNOWLEDGE_GRAPH_URL": "http://ekg.local"})
    fo.fan_out(_entry())
    assert "Authorization" not in calls[0]["headers"]


def test_knowledge_graph_plane_uses_cold_path_tolerant_timeout():
    """The graph plane must tolerate the EKG cold-start path (observed live:
    the write lands server-side beyond the default 5s client timeout)."""
    seen: List[float] = []

    def fake(url, payload, headers, timeout):
        seen.append(timeout)
        return {"ok": True}

    fo = MeshFanout(
        transport=fake,
        env={
            "KNOWLEDGE_GRAPH_URL": "http://ekg.local",
            "SOVEREIGN_GATEWAY_URL": "http://gw.local",
        },
    )
    fo.fan_out(_entry())
    # first call is the graph plane (declared before the gateway in PLANES),
    # second is the gateway at the default timeout.
    assert seen[0] == 15.0
    assert seen[1] == 5.0


def test_default_timeout_env_override():
    """MESH_FANOUT_TIMEOUT_SECONDS overrides the default, not plane-specific."""
    seen: List[float] = []

    def fake(url, payload, headers, timeout):
        seen.append(timeout)
        return {"ok": True}

    fo = MeshFanout(
        transport=fake,
        env={
            "SOVEREIGN_GATEWAY_URL": "http://gw.local",
            "MESH_FANOUT_TIMEOUT_SECONDS": "9",
        },
    )
    fo.fan_out(_entry())
    assert seen[0] == 9.0


class _FakeFabricCapture:
    def __init__(self, fail_mirror: bool = False):
        self.calls: List[Dict[str, Any]] = []
        self._fail_mirror = fail_mirror

    def execute(self, *, entity, operation, payload, correlation_id, required):
        self.calls.append({"entity": entity, "payload": payload})
        if self._fail_mirror and "mesh_memory_mirror" in payload.get("sql", ""):
            return {
                "ok": False,
                "error": "Invalid object name 'fabric.mesh_memory_mirror'.",
                "correlationId": correlation_id,
            }
        return {"ok": True, "correlationId": correlation_id, "result": {"stored": True}}


def _fabric_fanout(binding, env_extra=None):
    env = {
        "MEMORY_MESH_URL": "http://mesh.local",
        "FABRIC_PROXY_URL": "http://mcp-fabric-proxy.local/mcp",
        "KORE_LICK_HMAC_KEY": "dev-lick-key",
    }
    env.update(env_extra or {})
    return MeshFanout(
        transport=lambda u, p, h, t: {"ok": True}, env=env, fabric_binding=binding
    )


def test_fabric_fulltext_lane_opens_only_for_classified_memory():
    binding = _FakeFabricCapture()
    fo = _fabric_fanout(binding)
    entry = _entry("exportable corridor fact")
    entry["metadata"] = {"sensitivity": "operational-public"}
    out = fo.fan_out(entry)
    assert out["fabricMirror"]["lane"] == "full-text"
    mirror_params = binding.calls[1]["payload"]["parameters"]
    assert mirror_params[5] == "exportable corridor fact"  # text_full present
    assert mirror_params[6] == "operational-public"
    assert mirror_params[7] == "full-text"


def test_fabric_fulltext_lane_closed_for_unclassified_or_unknown_labels():
    binding = _FakeFabricCapture()
    fo = _fabric_fanout(binding)
    for metadata in (
        {},
        {"sensitivity": "internal"},
        {"sensitivity": "OPERATIONAL-PUBLIC-secret-typo"},
        {"classification": "confidential"},
    ):
        entry = _entry("sensitive memory text")
        entry["metadata"] = metadata
        binding.calls.clear()
        out = fo.fan_out(entry)
        assert out["fabricMirror"]["lane"] == "hash-only"
        mirror_params = binding.calls[1]["payload"]["parameters"]
        assert mirror_params[5] is None  # never raw text by default
        # evidence serialization never leaks the text either
        assert "sensitive memory text" not in json.dumps(out["fabricMirror"])


def test_fabric_fulltext_allowlist_is_env_configurable():
    binding = _FakeFabricCapture()
    fo = _fabric_fanout(binding, {"FABRIC_FULLTEXT_CLASSIFICATIONS": "public-only"})
    entry = _entry("some fact")
    entry["metadata"] = {"sensitivity": "operational-public"}
    out = fo.fan_out(entry)
    assert out["fabricMirror"]["lane"] == "hash-only"  # not in custom allowlist
    entry["metadata"] = {"sensitivity": "public-only"}
    out = fo.fan_out(entry)
    assert out["fabricMirror"]["lane"] == "full-text"


def test_fabric_mirror_table_missing_degrades_honestly_without_failing():
    binding = _FakeFabricCapture(fail_mirror=True)
    fo = _fabric_fanout(binding)
    out = fo.fan_out(_entry())
    assert out["fabricMirror"]["ok"] is True  # audit pointer still written
    mirror = out["fabricMirror"]["mirrorTable"]
    assert mirror["written"] is False
    assert "mirror-table-not-migrated" in mirror["reason"]
    # no raw text inside the failure evidence either
    assert "corridor liquidity" not in json.dumps(mirror)


def test_batch_evidence_carries_lane_and_mirror_table_privacy_safe():
    binding = _FakeFabricCapture()
    fo = _fabric_fanout(binding)
    entry = _entry("batch lane probe text")
    entry["metadata"] = {"sensitivity": "operational-public"}
    out = fo.fan_out_batch([entry], correlation_id="corr-batch")
    ev = out["results"][0]["fabricMirror"]
    assert ev["lane"] == "full-text"
    assert ev["mirrorTable"]["written"] is True
    assert ev["mirrorTable"]["lane"] == "full-text"
    # privacy: the batch evidence never carries raw memory text anywhere
    assert "batch lane probe text" not in json.dumps(out)


def test_batch_evidence_hash_only_for_unclassified():
    binding = _FakeFabricCapture()
    fo = _fabric_fanout(binding)
    out = fo.fan_out_batch([_entry("unclassified batch text")])
    ev = out["results"][0]["fabricMirror"]
    assert ev["lane"] == "hash-only"
    assert "unclassified batch text" not in json.dumps(out)
