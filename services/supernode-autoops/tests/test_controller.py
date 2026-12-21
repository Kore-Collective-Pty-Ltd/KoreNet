import io
import json
import urllib.error
from pathlib import Path

import pytest
import yaml
from supernode_autoops import __main__ as cli
from supernode_autoops.controller import (
    FULL,
    HALTED,
    OBSERVE_ONLY,
    RegistryInvalid,
    Settings,
    load_registry,
    run_cycle,
    work_order_id,
)
from supernode_autoops.events import EventPublisher, PublishError
from supernode_autoops.gates import (
    ARMED,
    CLEAR,
    UNREADABLE,
    GateState,
    read_kill_switch,
)
from supernode_autoops.omegaprime import CREATED, EXISTS, OmegaPrimeSink, SinkError
from supernode_autoops.probes import CONNECTION_ERROR, OK, ProbeResult, approved_targets

REPO = Path(__file__).resolve().parents[3]
REGISTRY = REPO / "config/supernodes/supernode-registry.v1.yaml"
MATRIX = REPO / "config/supernodes/certification-matrix.v1.json"


def _registry(tmp_path, nodes, **over):
    doc = {
        "schema": "korenet.supernode-registry/v1",
        "version": "t",
        "mode": "FAIL_CLOSED",
        "nodes": nodes,
    }
    doc.update(over)
    p = tmp_path / "registry.yaml"
    p.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return p


NODES = [
    {
        "id": "SN-LIVE",
        "category": "CORE",
        "hosting": "KORENET_HOSTED",
        "host": "live.korenet.cloud",
        "status": "LIVE_HTTP",
        "evidence": [
            {
                "kind": "HTTP_PROBE",
                "authority": "PUBLIC_PROBE",
                "result": "OK",
                "ref": "GET /healthz 200",
            }
        ],
    },
    {
        "id": "SN-REPO",
        "category": "CORE",
        "hosting": "KORENET_HOSTED",
        "host": "repo.korenet.cloud",
        "status": "REPO_ONLY",
        "blockers": [{"owner": "Engineering", "requirement": "Deploy the workload"}],
    },
    {
        "id": "SN-EXT",
        "category": "AI_FEDERATION",
        "hosting": "EXTERNAL_OPERATOR",
        "host": "ext.korenet.cloud",
        "status": "NOT_VERIFIED",
        "blockers": [
            {"owner": "Bryan (owner)", "requirement": "Agent ID and endpoint"}
        ],
    },
    {
        "id": "SN-OFFSITE",
        "category": "CORE",
        "hosting": "KORENET_HOSTED",
        "host": "example.com",
        "status": "LIVE_HTTP",
    },
    {
        "id": "SN-BANK",
        "category": "INSTITUTIONAL",
        "hosting": "KORENET_HOSTED_BANK_FACING",
        "status": "EXTERNALLY_BLOCKED",
        "blockers": [{"owner": "FNB", "requirement": "Bank-issued credentials"}],
    },
]


class FakeSink:
    def __init__(self, existing=(), fail=False):
        self.existing = set(existing)
        self.calls = []
        self.fail = fail

    def configured(self):
        return True

    def register(self, wo, cid):
        if self.fail:
            raise SinkError("OmegaPrime unreachable: boom")
        self.calls.append((wo["workOrderId"], cid))
        if wo["workOrderId"] in self.existing:
            return EXISTS, wo["workOrderId"]
        self.existing.add(wo["workOrderId"])
        return CREATED, wo["workOrderId"]


class FakePublisher:
    def __init__(self, fail_on=None):
        self.events = []
        self.fail_on = fail_on

    def posture(self):
        return "FAKE"

    def publish(self, topic, event):
        if self.fail_on and self.fail_on in event["eventType"]:
            raise PublishError("bus down")
        self.events.append((topic, event))
        return True


def _probe(outcomes):
    def fn(t):
        outcome, status, days = outcomes.get(t.node_id, (OK, 200, 300))
        return ProbeResult(
            t.node_id,
            t.host,
            t.path,
            outcome,
            httpStatus=status,
            latencyMs=5,
            certNotAfter="2027-01-01T00:00:00+00:00",
            certDaysRemaining=days,
            detail=f"{outcome}",
        )

    return fn


def _run(tmp_path, gate=CLEAR, outcomes=None, sink=None, publisher=None, **kw):
    settings = Settings(
        registry_path=_registry(tmp_path, NODES), matrix_path=None, **kw
    )
    return run_cycle(
        settings,
        gate=lambda: GateState(gate, "test"),
        probe_fn=_probe(outcomes or {}),
        sink=sink if sink is not None else FakeSink(),
        publisher=publisher or FakePublisher(),
        correlation_id="corr-1",
    )


# --------------------------------------------------------------- probes
def test_probe_targets_are_allowlisted_and_never_external_operator():
    reg = {"nodes": NODES}
    targets = {t.node_id: t for t in approved_targets(reg, ["korenet.cloud"])}
    assert set(targets) == {"SN-LIVE", "SN-REPO"}
    assert targets["SN-LIVE"].path == "/healthz"
    assert targets["SN-REPO"].path == "/health"


def test_probe_suffix_match_is_label_bounded():
    reg = {"nodes": [{"id": "X", "host": "evilkorenet.cloud"}]}
    assert approved_targets(reg, ["korenet.cloud"]) == []


def test_canonical_registry_targets_exclude_external_and_bank_facing_without_host():
    reg = load_registry(REGISTRY)
    targets = approved_targets(reg, ["korenet.cloud"])
    ids = {t.node_id for t in targets}
    assert "SN-AI-GENERAL-BENJII-EXTERNAL" not in ids
    assert all(t.host.endswith(".korenet.cloud") for t in targets)
    assert "SN-CORE-KOREID" in ids


# --------------------------------------------------------------- gate
class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_gate_states():
    ok = read_kill_switch(
        "http://pnr", opener=lambda r, timeout: _Resp(b'{"killSwitchArmed": false}')
    )
    armed = read_kill_switch(
        "http://pnr", opener=lambda r, timeout: _Resp(b'{"killSwitchArmed": true}')
    )

    def boom(r, timeout):
        raise OSError("refused")

    assert ok.state == CLEAR
    assert armed.state == ARMED
    assert read_kill_switch("http://pnr", opener=boom).state == UNREADABLE
    assert read_kill_switch("").state == UNREADABLE
    assert read_kill_switch("", required=False).state == CLEAR


# --------------------------------------------------------------- cycle
def test_kill_switch_armed_halts_everything(tmp_path):
    sink, pub = FakeSink(), FakePublisher()
    probed = []
    settings = Settings(registry_path=_registry(tmp_path, NODES))
    res = run_cycle(
        settings,
        gate=lambda: GateState(ARMED, "armed"),
        probe_fn=lambda t: probed.append(t),
        sink=sink,
        publisher=pub,
        correlation_id="c",
    )
    assert res.exit_code == 0 and res.report["mode"] == HALTED
    assert probed == [] and sink.calls == []
    assert [e["eventType"] for _, e in pub.events] == [
        "korenet.supernode.autoops.cycle.halted.v1"
    ]


def test_unreadable_gate_is_observe_only(tmp_path):
    sink = FakeSink()
    res = _run(
        tmp_path,
        gate=UNREADABLE,
        outcomes={"SN-LIVE": (CONNECTION_ERROR, None, None)},
        sink=sink,
    )
    assert res.report["mode"] == OBSERVE_ONLY
    assert sink.calls == []
    assert res.report["workOrders"]
    assert {w["state"] for w in res.report["workOrders"]} == {"HELD_OBSERVE_ONLY"}


def test_full_cycle_findings_and_work_orders(tmp_path):
    sink, pub = FakeSink(), FakePublisher()
    res = _run(
        tmp_path,
        outcomes={"SN-LIVE": (CONNECTION_ERROR, None, None), "SN-REPO": (OK, 200, 5)},
        sink=sink,
        publisher=pub,
    )
    r = res.report
    assert res.exit_code == 0 and r["mode"] == FULL
    codes = {(f["nodeId"], f["code"]) for f in r["findings"]}
    assert ("SN-LIVE", "LIVE_NODE_PROBE_FAILED") in codes
    assert ("SN-REPO", "PROBE_OK_REGISTRY_NOT_LIVE") in codes
    assert ("SN-REPO", "TLS_CERT_EXPIRING") in codes
    assert ("SN-REPO", "ENGINEERING_BLOCKER_OPEN") in codes
    assert ("*", "CERTIFICATION_MATRIX_MISSING") in codes
    assert not any(
        f["nodeId"] in ("SN-EXT", "SN-BANK") and f["workOrder"] for f in r["findings"]
    )
    assert r["findings"][0]["severity"] == "CRITICAL"
    ext = {d["nodeId"]: d for d in r["externalDependencies"]}
    assert (
        ext["SN-EXT"]["state"] == "OPEN" and not ext["SN-EXT"]["internallyActionable"]
    )
    assert ext["SN-BANK"]["owner"] == "FNB"
    assert r["summary"]["openExternalDependencies"] == 2
    assert all(w["state"] == CREATED for w in r["workOrders"])
    types = [e["eventType"] for _, e in pub.events]
    assert types[-1] == "korenet.supernode.autoops.cycle.completed.v1"
    assert "korenet.supernode.autoops.alert.v1" in types
    assert all(e["correlationId"] == "corr-1" for _, e in pub.events)


def test_rerun_is_idempotent(tmp_path):
    sink, pub = FakeSink(), FakePublisher()
    out = {"SN-LIVE": (CONNECTION_ERROR, None, None)}
    first = _run(tmp_path, outcomes=out, sink=sink, publisher=pub)
    n_events = len(pub.events)
    second = _run(tmp_path, outcomes=out, sink=sink, publisher=pub)
    ids1 = [w["workOrderId"] for w in first.report["workOrders"]]
    ids2 = [w["workOrderId"] for w in second.report["workOrders"]]
    assert ids1 == ids2
    assert {w["state"] for w in second.report["workOrders"]} == {EXISTS}
    new_types = [e["eventType"] for _, e in pub.events[n_events:]]
    assert new_types == ["korenet.supernode.autoops.cycle.completed.v1"]
    assert work_order_id("A", "B") == work_order_id("A", "B") != work_order_id("A", "C")


def test_financial_node_work_orders_are_high_risk(tmp_path):
    nodes = [
        {
            "id": "SN-VAULT",
            "category": "TREASURY",
            "hosting": "KORENET_HOSTED",
            "host": "vaults.korenet.cloud",
            "status": "LIVE_HTTP",
        }
    ]
    settings = Settings(registry_path=_registry(tmp_path, nodes))
    res = run_cycle(
        settings,
        gate=lambda: GateState(CLEAR, ""),
        probe_fn=_probe({"SN-VAULT": (CONNECTION_ERROR, None, None)}),
        sink=FakeSink(),
        publisher=FakePublisher(),
        correlation_id="c",
    )
    wo = [w for w in res.report["workOrders"] if w["nodeId"] == "SN-VAULT"][0]
    assert wo["risk"] == "HIGH"
    assert "requires human approval" in wo["description"]


def test_work_order_cap(tmp_path):
    res = _run(
        tmp_path,
        outcomes={"SN-LIVE": (CONNECTION_ERROR, None, None), "SN-REPO": (OK, 200, 5)},
        max_work_orders=2,
    )
    states = [w["state"] for w in res.report["workOrders"]]
    assert states.count(CREATED) == 2 and "DEFERRED_CAP" in states


def test_no_sink_holds_work_orders(tmp_path):
    class NoSink(FakeSink):
        def configured(self):
            return False

    res = _run(
        tmp_path, outcomes={"SN-LIVE": (CONNECTION_ERROR, None, None)}, sink=NoSink()
    )
    assert {w["state"] for w in res.report["workOrders"]} == {"HELD_NO_SINK"}


def test_invalid_registry_fails_closed(tmp_path):
    pub = FakePublisher()
    settings = Settings(registry_path=_registry(tmp_path, NODES, mode="PERMISSIVE"))
    res = run_cycle(
        settings,
        gate=lambda: GateState(CLEAR, ""),
        probe_fn=_probe({}),
        sink=FakeSink(),
        publisher=pub,
        correlation_id="c",
    )
    assert res.exit_code == 2
    assert pub.events[-1][0] == "korenet-infrastructure-errors"
    with pytest.raises(RegistryInvalid):
        load_registry(_registry(tmp_path, NODES + [dict(NODES[0])]))


def test_sink_failure_routes_to_error_topic(tmp_path):
    pub = FakePublisher()
    res = _run(
        tmp_path,
        outcomes={"SN-LIVE": (CONNECTION_ERROR, None, None)},
        sink=FakeSink(fail=True),
        publisher=pub,
    )
    assert res.exit_code == 1
    assert pub.events[-1][1]["eventType"] == "korenet.supernode.autoops.cycle.failed.v1"
    assert res.report["errors"][0]["stage"] == "omegaprime"


def test_publish_failure_is_not_silent(tmp_path):
    res = _run(tmp_path, publisher=FakePublisher(fail_on="cycle.completed"))
    assert res.exit_code == 1
    assert any(e["stage"] == "publish" for e in res.report["errors"])


def test_canonical_registry_and_matrix_reconcile(tmp_path):
    settings = Settings(registry_path=REGISTRY, matrix_path=MATRIX, probe_enabled=False)
    res = run_cycle(
        settings,
        gate=lambda: GateState(CLEAR, ""),
        probe_fn=_probe({}),
        sink=FakeSink(),
        publisher=FakePublisher(),
        correlation_id="c",
    )
    r = res.report
    assert res.exit_code == 0
    assert r["registry"]["nodes"] == r["certification"]["nodes"]
    assert not any(f["code"].startswith("CERTIFICATION_MATRIX") for f in r["findings"])
    ext = {
        d["nodeId"] for d in r["externalDependencies"] if not d["internallyActionable"]
    }
    assert "SN-AI-GENERAL-BENJII-EXTERNAL" in ext
    assert r["recommendations"]


# --------------------------------------------------------------- sinks
class _HTTPError(urllib.error.HTTPError):
    def __init__(self, code):
        super().__init__("http://x", code, "err", {}, io.BytesIO(b"detail"))


def test_omegaprime_sink_contract():
    seen = {}

    def opener(req, timeout):
        seen["url"], seen["body"] = req.full_url, json.loads(req.data)
        resp = _Resp(b"{}")
        resp.status = 201
        return resp

    sink = OmegaPrimeSink("http://op/", opener=opener)
    wo = {
        "workOrderId": "AUTOOPS-1",
        "missionType": "operational",
        "title": "t",
        "description": "d",
        "priority": 300,
        "risk": "HIGH",
        "observed": "o",
        "desired": "x",
        "acceptance": "x",
    }
    assert sink.register(wo, "corr") == (CREATED, "AUTOOPS-1")
    assert seen["url"] == "http://op/api/v1/missions"
    assert seen["body"]["missionId"] == "AUTOOPS-1"
    assert seen["body"]["approvalRequirements"]["humanApprovalRequired"] is True
    assert seen["body"]["correlationId"] == "corr"

    def conflict(req, timeout):
        if req.get_method() == "GET":
            return _Resp(b'{"executionStatus": "PROPOSED"}')
        raise _HTTPError(409)

    def server_error(req, timeout):
        raise _HTTPError(500)

    assert OmegaPrimeSink("http://op", opener=conflict).register(wo, "c") == (
        EXISTS,
        "AUTOOPS-1",
    )
    with pytest.raises(SinkError):
        OmegaPrimeSink("http://op", opener=server_error).register(wo, "c")


def test_event_publisher_writes_structured_stdout_without_bus():
    buf = io.StringIO()
    pub = EventPublisher("", stream=buf)
    from supernode_autoops.events import build_event

    assert (
        pub.publish("korenet-audit-events", build_event("x", correlation_id="c"))
        is False
    )
    line = json.loads(buf.getvalue())
    assert line["korenet_event"]["correlationId"] == "c"
    assert pub.posture() == "NOT_CONFIGURED"
    with pytest.raises(ValueError):
        build_event("x", correlation_id="")


# --------------------------------------------------------------- CLI
def test_cli_dry_run_writes_report(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PNR_STATUS_URL", raising=False)
    out = tmp_path / "report.json"
    rc = cli.main(
        [
            "--registry",
            str(REGISTRY),
            "--matrix",
            str(MATRIX),
            "--no-probes",
            "--dry-run",
            "--output",
            str(out),
        ]
    )
    report = json.loads(out.read_text())
    assert rc == 0
    assert report["mode"] == OBSERVE_ONLY
    assert report["gate"]["state"] == UNREADABLE
    assert report["sinks"] == {
        "omegaprime": "NOT_CONFIGURED",
        "eventBus": "NOT_CONFIGURED",
    }


def test_gate_malformed_status_is_unreadable():
    for body in (b"{}", b'{"killSwitchArmed": "false"}', b"[]", b"null"):
        st = read_kill_switch("http://pnr", opener=lambda r, timeout, b=body: _Resp(b))
        assert st.state == UNREADABLE, body


def _serve(handler_body):
    import socketserver
    import threading

    class H(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.recv(4096)
            self.request.sendall(handler_body)
            self.request.close()

    srv = socketserver.TCPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_probe_malformed_response_is_a_result_not_a_crash():
    from supernode_autoops.probes import ProbeTarget, probe

    srv = _serve(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n")
    try:
        r = probe(
            ProbeTarget("N", "127.0.0.1", "/health"),
            scheme="http",
            port=srv.server_address[1],
            timeout=2,
        )
    finally:
        srv.shutdown()
        srv.server_close()
    assert r.outcome == CONNECTION_ERROR


def test_probe_reads_cert_before_connection_close(monkeypatch):
    from supernode_autoops import probes

    captured = {}

    def fake_expiry(sock, now):
        captured["sock"] = sock
        return ("2027-01-01T00:00:00+00:00", 10)

    monkeypatch.setattr(probes, "_cert_expiry", fake_expiry)
    srv = _serve(b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: 2\r\n\r\nok")
    try:
        r = probes.probe(
            probes.ProbeTarget("N", "127.0.0.1", "/health"),
            scheme="http",
            port=srv.server_address[1],
            timeout=2,
        )
    finally:
        srv.shutdown()
        srv.server_close()
    assert r.outcome == OK and captured["sock"] is not None
    assert r.certDaysRemaining == 10


def test_recurrence_after_terminal_mission_opens_new_work_order():
    missions = {"AUTOOPS-1": "COMPLETED", "AUTOOPS-1-R1": "CANCELLED"}
    posted = []

    def opener(req, timeout):
        mid = req.full_url.rsplit("/", 1)[-1]
        if req.get_method() == "GET":
            return _Resp(json.dumps({"executionStatus": missions[mid]}).encode())
        mid = json.loads(req.data)["missionId"]
        posted.append(mid)
        if mid in missions:
            raise _HTTPError(409)
        missions[mid] = "PROPOSED"
        resp = _Resp(b"{}")
        resp.status = 201
        return resp

    wo = {
        "workOrderId": "AUTOOPS-1",
        "missionType": "operational",
        "title": "t",
        "description": "d",
        "priority": 300,
        "risk": "HIGH",
        "observed": "o",
        "desired": "x",
        "acceptance": "x",
    }
    sink = OmegaPrimeSink("http://op", opener=opener)
    assert sink.register(wo, "c") == (CREATED, "AUTOOPS-1-R2")
    assert sink.register(wo, "c") == (EXISTS, "AUTOOPS-1-R2")
    assert posted == ["AUTOOPS-1", "AUTOOPS-1-R1", "AUTOOPS-1-R2"] + [
        "AUTOOPS-1",
        "AUTOOPS-1-R1",
        "AUTOOPS-1-R2",
    ]


def test_open_missions_do_not_consume_cap(tmp_path):
    out = {"SN-LIVE": (CONNECTION_ERROR, None, None), "SN-REPO": (OK, 200, 5)}
    sink = FakeSink()
    first = _run(tmp_path, outcomes=out, sink=sink, max_work_orders=2)
    total = len(first.report["workOrders"])
    assert total > 2
    for _ in range(total):
        r = _run(tmp_path, outcomes=out, sink=sink, max_work_orders=2)
    assert len(sink.existing) == total
    assert {w["state"] for w in r.report["workOrders"]} == {EXISTS}


def test_recurrence_limit_is_reported_not_fatal_and_correlated():
    from supernode_autoops.omegaprime import MAX_RECURRENCES, RECURRENCE_LIMIT

    headers = []

    def opener(req, timeout):
        headers.append(req.get_header("X-correlation-id"))
        if req.get_method() == "GET":
            return _Resp(b'{"executionStatus": "COMPLETED"}')
        raise _HTTPError(409)

    wo = {
        "workOrderId": "AUTOOPS-1",
        "missionType": "operational",
        "title": "t",
        "description": "d",
        "priority": 300,
        "risk": "HIGH",
        "observed": "o",
        "desired": "x",
        "acceptance": "x",
    }
    state, mid = OmegaPrimeSink("http://op", opener=opener).register(wo, "corr-9")
    assert state == RECURRENCE_LIMIT and mid == f"AUTOOPS-1-R{MAX_RECURRENCES}"
    assert headers and set(headers) == {"corr-9"}
