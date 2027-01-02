"""Evidence-based rail-health probing tests.

These tests use isolated network doubles. They verify proof semantics, fail-closed
states, evidence persistence, secret hygiene, and API wiring without submitting
real transactions or contacting real bank endpoints.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api.rails_router import rail_evidence_router
from korenet_infrastructure.banking_rails.base import BankingRailType
from korenet_infrastructure.banking_rails.fnb_connector import FNBConnector
from korenet_infrastructure.banking_rails.rail_evidence import (
    RailEvidenceConfig,
    RailEvidenceService,
    RailHealthState,
)
from korenet_infrastructure.banking_rails.standard_bank_connector import (
    StandardBankConnector,
)


class FakeEvidenceDb:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def save_monitoring_metric(self, metric_data: Dict[str, Any]) -> str:
        metric_id = str(uuid.uuid4())
        self.rows.insert(
            0,
            {
                "metric_id": metric_id,
                "metric_type": metric_data.get("metric_type"),
                "value": metric_data.get("value"),
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "data": json.dumps(metric_data, default=str),
            },
        )
        return metric_id

    def get_monitoring_metrics(self, metric_type=None, limit=100):
        rows = self.rows
        if metric_type:
            rows = [row for row in rows if row.get("metric_type") == metric_type]
        return rows[:limit]


class FakeConnector:
    def __init__(
        self,
        bic: str = "TESTXX99",
        endpoint: str = "",
        *,
        client_id: str = "",
        client_secret: str = "",
        auth_url: str = "",
    ) -> None:
        self._bank_name = "Evidence Test Bank"
        self._bic = bic
        self._rail_type = BankingRailType.SAMOS_RTGS
        self._api_base_url = endpoint
        self._client_id = client_id
        self._client_secret = client_secret
        self._auth_url = auth_url
        self._oauth_scope = None
        self._connected = False
        self._connectivity_status = "INTEGRATION_READY"

    def get_supported_rails(self):
        return [BankingRailType.SAMOS_RTGS]


class FakeResponse:
    def __init__(self, status_code: int, payload: Dict[str, Any]) -> None:
        self.status_code = status_code
        self.payload = payload
        self.text = json.dumps(payload)
        self.headers = {"content-type": "application/json"}

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


def _service(
    connector: FakeConnector, bic: str = "TESTXX99"
) -> tuple[RailEvidenceService, FakeEvidenceDb]:
    db = FakeEvidenceDb()
    service = RailEvidenceService(
        {bic: connector},
        database=db,
        config=RailEvidenceConfig(publish_events=False, proof_max_age_seconds=60),
    )
    return service, db


def _proof_layer() -> Dict[str, Any]:
    return {"checked": True, "proof": True}


def test_missing_endpoint_is_unconfigured_with_event_law_envelope() -> None:
    connector = FakeConnector(endpoint="")
    service, db = _service(connector)

    evidence = service.probe("TESTXX99")

    assert evidence["state"] == RailHealthState.UNCONFIGURED.value
    assert evidence["eventType"] == "RailHealthEvidenceProbed"
    assert evidence["correlationId"]
    assert evidence["causationId"]
    assert evidence["timestampUtc"]
    assert evidence["transportProof"] is False
    assert evidence["evidenceHash"]
    assert evidence["evidenceRef"].startswith("monitoring_metrics/")
    assert len(db.rows) == 1


def test_korenet_self_endpoint_fails_closed_before_network_io() -> None:
    connector = FakeConnector(endpoint="https://api.korenet.cloud/api/v1")
    service, _ = _service(connector)

    evidence = service.probe("TESTXX99")

    assert evidence["state"] == RailHealthState.FAIL_CLOSED.value
    assert "KoreNet itself" in evidence["failureReason"]
    assert evidence["endpoint"]["selfReferential"] is True
    assert evidence["transport"]["checked"] is False


def test_oauth_and_application_probe_succeed_without_secret_or_token_leakage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connector = FakeConnector(
        endpoint="https://bank.example.test/open-banking/v1",
        client_id="client-id-1",
        client_secret="super-secret-value",
        auth_url="https://bank.example.test/oauth/token",
    )
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        assert url == "https://bank.example.test/oauth/token"
        assert kwargs["data"]["client_secret"] == "super-secret-value"
        return FakeResponse(
            200,
            {
                "access_token": "access-token-1",
                "token_type": "Bearer",
                "expires_in": 300,
            },
        )

    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        assert kwargs["headers"]["Authorization"] == "Bearer access-token-1"
        return FakeResponse(200, {"status": "ready", "instance": "bank-production"})

    monkeypatch.setattr(
        "korenet_infrastructure.banking_rails.rail_evidence.requests.post", fake_post
    )
    monkeypatch.setattr(
        "korenet_infrastructure.banking_rails.rail_evidence.requests.get", fake_get
    )

    evidence = service.probe("TESTXX99")
    serialized = json.dumps(evidence)

    assert evidence["authProof"] is True
    assert evidence["applicationProof"] is True
    assert evidence["state"] == RailHealthState.APP_UNPROVEN.value
    assert "no connector technical_probe" in evidence["failureReason"]
    assert "super-secret-value" not in serialized
    assert "access-token-1" not in serialized
    assert "_accessToken" not in serialized


def test_valid_valueless_technical_probe_marks_rail_technically_proven(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ProbeConnector(FakeConnector):
        def technical_probe(self) -> Dict[str, Any]:
            return {
                "probeId": "probe-1",
                "acknowledgementId": "ack-1",
                "technicalStatus": "TECHNICAL_ACCEPTED",
            }

    connector = ProbeConnector(endpoint="https://bank.example.test/api")
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service, "_probe_auth", lambda conn, bic, endpoint: _proof_layer()
    )
    monkeypatch.setattr(
        service,
        "_probe_application",
        lambda conn, endpoint, auth, access_token="": {
            **_proof_layer(),
            "schemaValid": True,
        },
    )

    evidence = service.probe("TESTXX99", include_round_trip=True)

    assert evidence["state"] == RailHealthState.TECHNICALLY_PROVEN.value
    assert evidence["roundTripProof"] is True
    assert evidence["roundTrip"]["ackMessageId"] == "ack-1"
    assert evidence["failureReason"] is None


def test_synthetic_application_evidence_is_never_marked_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connector = FakeConnector(endpoint="https://bank.example.test/api")
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service, "_probe_auth", lambda conn, bic, endpoint: _proof_layer()
    )
    monkeypatch.setattr(
        service,
        "_probe_application",
        lambda conn, endpoint, auth, access_token="": {
            "checked": True,
            "proof": False,
            "schemaValid": True,
            "synthetic": True,
            "fallback": False,
        },
    )

    evidence = service.probe("TESTXX99")

    assert evidence["state"] == RailHealthState.SYNTHETIC_ONLY.value
    assert evidence["synthetic"] is True
    assert evidence["roundTripProof"] is False


def test_authentication_failure_is_distinct_from_application_unproven(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connector = FakeConnector(endpoint="https://bank.example.test/api")
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service,
        "_probe_auth",
        lambda conn, bic, endpoint: {
            "checked": True,
            "proof": False,
            "required": True,
            "error": "OAuth rejected credentials with HTTP 401",
        },
    )

    evidence = service.probe("TESTXX99")

    assert evidence["state"] == RailHealthState.AUTH_FAILED.value
    assert evidence["authProof"] is False
    assert evidence["application"]["checked"] is False


def test_connector_technical_probe_requires_explicit_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ProbeConnector(FakeConnector):
        def technical_probe(self) -> Dict[str, Any]:
            raise AssertionError("technical probe must not run without opt-in")

    connector = ProbeConnector(endpoint="https://bank.example.test/api")
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service, "_probe_auth", lambda conn, bic, endpoint: _proof_layer()
    )
    monkeypatch.setattr(
        service,
        "_probe_application",
        lambda conn, endpoint, auth, access_token="": {
            **_proof_layer(),
            "schemaValid": True,
        },
    )

    evidence = service.probe("TESTXX99")

    assert evidence["state"] == RailHealthState.APP_UNPROVEN.value
    assert evidence["roundTrip"]["checked"] is False
    assert "not enabled" in evidence["roundTrip"]["error"]


def test_valid_roundtrip_can_supply_application_proof_when_readiness_endpoint_is_absent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ProbeConnector(FakeConnector):
        def technical_probe(self, access_token: str = "") -> Dict[str, Any]:
            assert access_token == ""
            return {
                "probeId": "probe-1",
                "acknowledgementId": "ack-1",
                "technicalStatus": "TECHNICAL_ACCEPTED",
            }

    connector = ProbeConnector(endpoint="https://bank.example.test/api")
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service, "_probe_auth", lambda conn, bic, endpoint: _proof_layer()
    )
    monkeypatch.setattr(
        service,
        "_probe_application",
        lambda conn, endpoint, auth, access_token="": {
            "checked": True,
            "proof": False,
            "schemaValid": False,
            "synthetic": False,
            "fallback": False,
            "error": "no application readiness endpoint responded",
        },
    )

    evidence = service.probe("TESTXX99", include_round_trip=True)

    assert evidence["state"] == RailHealthState.TECHNICALLY_PROVEN.value
    assert evidence["applicationProof"] is True
    assert evidence["application"]["proofDerivation"] == "technical_roundtrip"


def test_sql_monitoring_metric_store_round_trips_in_volatile_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from korenet_infrastructure.persistence.rail_evidence_store import (
        RailEvidenceSqlStore,
    )

    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    store = RailEvidenceSqlStore(schema="monitoring")

    metric_id = store.save_monitoring_metric(
        {
            "metric_type": "rail_health_evidence",
            "value": 4,
            "evidence": {"bankBic": "TESTXX99"},
        }
    )
    rows = store.get_monitoring_metrics(metric_type="rail_health_evidence", limit=5)

    assert metric_id
    assert rows[0]["evidence"]["bankBic"] == "TESTXX99"


def test_stale_evidence_is_not_accepted_as_current_proof() -> None:
    connector = FakeConnector(endpoint="https://bank.example.test/api")
    service, _ = _service(connector)
    stale = service._base_evidence("TESTXX99", connector, "cid", "cid")
    stale["timestampUtc"] = (
        datetime.now(timezone.utc) - timedelta(seconds=3600)
    ).isoformat()
    stale["state"] = RailHealthState.TECHNICALLY_PROVEN.value
    service._latest["TESTXX99"] = stale

    latest = service.latest("TESTXX99")

    assert latest is not None
    assert latest["state"] == RailHealthState.STALE.value
    assert "stale" in latest["failureReason"]


def test_standard_bank_technical_probe_uses_read_only_status_query() -> None:
    connector = StandardBankConnector()
    connector._api_base_url = "https://bank.example.test/open-banking/v3.1"
    connector._client_id = "client-id"
    connector._client_secret = "secret"
    connector._token_url = "https://bank.example.test/oauth/token"
    seen: dict[str, Any] = {}

    def fake_get(url: str, token: str = "", timeout: int = 15, extra_headers=None):
        seen["url"] = url
        seen["token"] = token
        return {
            "ok": False,
            "status_code": 404,
            "body": json.dumps({"status": "NOT_FOUND", "correlationId": "sb-ack-1"}),
        }

    connector._http_get = fake_get  # type: ignore[method-assign]

    result = connector.technical_probe(access_token="live-token")

    assert result["technicalStatus"] == "TECHNICAL_ACCEPTED"
    assert result["negativeAcknowledgement"] is True
    assert result["acknowledgementId"] == "sb-ack-1"
    assert "/payments/RHP-" in seen["url"]
    assert seen["url"].endswith("/status")
    assert seen["token"] == "live-token"


def test_fnb_technical_probe_uses_read_only_transfer_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FNB_RAIL_EVIDENCE_STATUS_PATH", "/transfers/{probe_id}")
    connector = FNBConnector()
    connector._client_id = "client-id"
    connector._client_secret = "secret"
    seen: dict[str, Any] = {}

    def fake_get(url: str, token: str = "", timeout: int = 15):
        seen["url"] = url
        seen["token"] = token
        return {
            "ok": False,
            "status_code": 404,
            "body": {"status": "NOT_FOUND", "correlationId": "fnb-ack-1"},
        }

    connector._http_get = fake_get  # type: ignore[method-assign]

    result = connector.technical_probe(access_token="live-token")

    assert result["technicalStatus"] == "TECHNICAL_ACCEPTED"
    assert result["negativeAcknowledgement"] is True
    assert result["acknowledgementId"] == "fnb-ack-1"
    assert "/transfers/RHP-" in seen["url"]
    assert seen["token"] == "live-token"


def test_fnb_technical_probe_refuses_unconfigured_route_and_missing_ack(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connector = FNBConnector()
    monkeypatch.delenv("FNB_RAIL_EVIDENCE_STATUS_PATH", raising=False)

    def unexpected(*args, **kwargs):
        raise AssertionError("network must not be touched without a reviewed binding")

    connector._http_get = unexpected
    with pytest.raises(ConnectionError, match="not configured"):
        connector.technical_probe(access_token="fixture-token")
    monkeypatch.setenv("FNB_RAIL_EVIDENCE_STATUS_PATH", "/transfers/{probe_id}")
    connector._http_get = lambda *args, **kwargs: {
        "status_code": 404,
        "ok": False,
        "body": {"status": "NOT_FOUND"},
    }
    with pytest.raises(ConnectionError, match="external acknowledgement"):
        connector.technical_probe(access_token="fixture-token")
    with pytest.raises(PermissionError, match="authenticated FNB token"):
        connector.technical_probe(access_token="SOVEREIGN_OVERRIDE")


def test_rail_evidence_store_refuses_missing_production_sql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from korenet_infrastructure.persistence import rail_evidence_store

    monkeypatch.setattr(
        rail_evidence_store, "resolve_sql_connection_string", lambda: ""
    )
    monkeypatch.delenv("AZURE_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    with pytest.raises(
        RuntimeError, match="production rail evidence requires Azure SQL"
    ):
        rail_evidence_store.RailEvidenceSqlStore()


def test_rail_evidence_sql_adapter_only_reads_and_inserts_metrics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys
    from types import SimpleNamespace

    from korenet_infrastructure.persistence import rail_evidence_store

    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace())
    monkeypatch.setattr(
        rail_evidence_store,
        "resolve_sql_connection_string",
        lambda: "Server=tcp:test.database.windows.net,1433;Database=KoreNetProd;Encrypt=yes",
    )
    queries = []

    class Cursor:
        description = [
            (key,)
            for key in ("metric_id", "metric_type", "value", "recorded_at", "data")
        ]

        def execute(self, query, params):
            queries.append((query, params))

        def fetchall(self):
            return [
                (
                    "fixture",
                    "rail_health_evidence",
                    1,
                    "date",
                    '{"evidence":{"bankBic":"TESTXX99"}}',
                )
            ]

    class Conn:
        def cursor(self):
            return Cursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    def connect(raw):
        assert "Database=KoreNetProd" in raw
        return Conn()

    monkeypatch.setattr(rail_evidence_store, "pyodbc_connect", connect)
    store = rail_evidence_store.RailEvidenceSqlStore()
    assert store.backend == "azure_sql"
    assert store.save_monitoring_metric(
        {"metric_type": "rail_health_evidence", "value": 1}
    )
    assert (
        store.get_monitoring_metrics("rail_health_evidence", 5)[0]["data"]["evidence"][
            "bankBic"
        ]
        == "TESTXX99"
    )
    assert [query.split()[0] for query, _ in queries] == ["INSERT", "SELECT"]
    assert all("[monitoring].[monitoring_metrics]" in query for query, _ in queries)

    def unavailable(_):
        raise ConnectionError("fixture DB unavailable")

    monkeypatch.setattr(rail_evidence_store, "pyodbc_connect", unavailable)
    with pytest.raises(ConnectionError, match="fixture DB unavailable"):
        store.get_monitoring_metrics()
    assert store.backend == "azure_sql"


class FakeDispatcher:
    def __init__(self) -> None:
        self._connectors = {"TESTXX99": FakeConnector(endpoint="")}

    def connector_objects(self) -> Dict[str, Any]:
        return dict(self._connectors)


def test_evidence_endpoints_are_mounted_and_return_fail_closed_summary() -> None:
    app = FastAPI()
    app.state.rail_dispatcher = FakeDispatcher()
    app.include_router(rail_evidence_router)
    client = TestClient(app)

    response = client.get("/api/v1/rails/evidence-health")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["eventType"] == "RailHealthEvidenceSummary"
    assert body["total"] == 1
    assert body["stateCounts"][RailHealthState.UNCONFIGURED.value] == 1
    assert (
        body["rails"][0]["failureReason"] == "no persisted rail-health evidence exists"
    )


def test_probe_endpoint_accepts_selected_bics(monkeypatch: pytest.MonkeyPatch) -> None:
    app = FastAPI()
    app.state.rail_dispatcher = FakeDispatcher()
    app.include_router(rail_evidence_router)
    client = TestClient(app)

    def fake_probe_many(self, bics=None, include_round_trip=False):
        assert bics == ["TESTXX99"]
        assert include_round_trip is True
        return {
            "eventType": "RailHealthEvidenceSummary",
            "correlationId": "cid",
            "causationId": "cid",
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "total": 1,
            "stateCounts": {RailHealthState.TECHNICALLY_PROVEN.value: 1},
            "proven": 1,
            "unproven": 0,
            "failures": [],
            "rails": [],
        }

    monkeypatch.setattr(RailEvidenceService, "probe_many", fake_probe_many)

    response = client.post(
        "/api/v1/rails/evidence-health/probe",
        json={"bics": ["TESTXX99"], "includeRoundTrip": True},
    )

    assert response.status_code == 200, response.text
    assert response.json()["proven"] == 1


def test_agent_node_status_surface_supplies_bank_side_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connector = FakeConnector(
        endpoint="http://standardbank-agent-node.korenet.svc.cluster.local:8080"
    )
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service, "_probe_auth", lambda conn, bic, endpoint: _proof_layer()
    )

    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        if url.endswith("/health/ready") or url.endswith("/readyz"):
            return FakeResponse(
                200,
                {
                    "status": "ready",
                    "degraded": False,
                    "serviceBusConnected": False,
                    "healthDimensions": {"externalConnectivity": "not-applicable"},
                },
            )
        if url.endswith("/health"):
            return FakeResponse(
                200,
                {
                    "status": "ok",
                    "service": "bank-agent-node",
                    "bank": "standardbank",
                    "bic": "TESTXX99",
                },
            )
        if url.endswith("/api/v1/bank/status"):
            return FakeResponse(
                200,
                {
                    "service": "bank-agent-node",
                    "bank": {"key": "STANDARD_BANK", "bic": "TESTXX99"},
                    "forwarding": {
                        "ingestorUrl": "http://ingestor.svc.cluster.local",
                        "webhookSecretConfigured": True,
                    },
                    "rtn": {"byClass": {"UNKNOWN": 4}, "lastCallbackAt": None},
                    "counters": {"eventsForwarded": 4},
                },
            )
        return FakeResponse(404, {})

    monkeypatch.setattr(
        "korenet_infrastructure.banking_rails.rail_evidence.requests.get", fake_get
    )

    evidence = service.probe("TESTXX99")

    assert evidence["applicationProof"] is True
    assert evidence["application"]["schemaValid"] is True
    assert evidence["application"]["observedStatus"] == "agent-node-status"
    assert evidence["state"] == RailHealthState.APP_UNPROVEN.value
    assert (
        evidence["failureReason"]
        == "no connector technical_probe or per-BIC round-trip path configured"
    )


def test_agent_node_bic_mismatch_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    connector = FakeConnector(
        endpoint="http://otherbank-agent-node.korenet.svc.cluster.local:8080"
    )
    service, _ = _service(connector)
    monkeypatch.setattr(
        service, "_probe_transport", lambda endpoint, conn: _proof_layer()
    )
    monkeypatch.setattr(
        service, "_probe_auth", lambda conn, bic, endpoint: _proof_layer()
    )

    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        return FakeResponse(
            200,
            {
                "service": "bank-agent-node",
                "bank": {"key": "OTHER_BANK", "bic": "WRONGBIC"},
                "rtn": {"byClass": {"UNKNOWN": 1}},
            },
        )

    monkeypatch.setattr(
        "korenet_infrastructure.banking_rails.rail_evidence.requests.get", fake_get
    )

    evidence = service.probe("TESTXX99")

    assert evidence["applicationProof"] is False
    assert evidence["application"]["bankBicMismatch"] == "WRONGBIC"
    assert evidence["state"] == RailHealthState.APP_UNPROVEN.value


def test_stored_evidence_ref_is_reconstructed_from_metric_row() -> None:
    connector = FakeConnector(endpoint="")
    service, db = _service(connector)

    evidence = service.probe("TESTXX99")
    ref = evidence["evidenceRef"]

    assert ref.startswith("monitoring_metrics/")
    service._latest.clear()

    latest = service.latest("TESTXX99")

    assert latest is not None
    assert latest["evidenceRef"] == ref
    assert db.rows


def test_pacs008_generate_rejects_invalid_body_with_422() -> None:
    from korenet_infrastructure.api.rails_router import swift_pacs_router

    app = FastAPI()
    app.include_router(swift_pacs_router)
    client = TestClient(app)

    response = client.post("/api/v1/swift-pacs/pacs008/generate", json={})

    assert response.status_code == 422, response.text
    assert response.json()["detail"]["error"] == "INVALID_PACS008_REQUEST"


def test_iban_transfer_rejects_invalid_amount_with_422() -> None:
    from korenet_infrastructure.api.rails_router import transfer_router

    app = FastAPI()
    app.include_router(transfer_router)
    client = TestClient(app)

    response = client.post(
        "/api/Transfer/iban-transfer",
        json={"Amount": "not-a-number", "BeneficiaryIban": "DE89370400440532013000"},
    )

    assert response.status_code == 422, response.text
    body = response.json()
    assert body["detail"]["error"] == "INVALID_IBAN_TRANSFER_REQUEST"
    assert "Amount" in body["detail"]["message"]


def test_iban_transfer_maps_upstream_transport_failure_to_502(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx

    import korenet_infrastructure.api.korenet_upstream_proxy as proxy_module
    from korenet_infrastructure.api.rails_router import transfer_router

    async def failing_proxy(*args: Any, **kwargs: Any) -> Any:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(proxy_module, "proxy_to_korenet_api", failing_proxy)

    app = FastAPI()
    app.include_router(transfer_router)
    client = TestClient(app)

    response = client.post(
        "/api/Transfer/iban-transfer",
        json={"Amount": 10.0, "BeneficiaryIban": "DE89370400440532013000"},
    )

    assert response.status_code == 502, response.text
    assert response.json()["detail"]["error"] == "IBAN_TRANSFER_UPSTREAM_UNREACHABLE"


def test_iban_transfer_maps_upstream_timeout_to_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx

    import korenet_infrastructure.api.korenet_upstream_proxy as proxy_module
    from korenet_infrastructure.api.rails_router import transfer_router

    async def timing_out_proxy(*args: Any, **kwargs: Any) -> Any:
        raise httpx.ReadTimeout("upstream timed out")

    monkeypatch.setattr(proxy_module, "proxy_to_korenet_api", timing_out_proxy)

    app = FastAPI()
    app.include_router(transfer_router)
    client = TestClient(app)

    response = client.post(
        "/api/Transfer/iban-transfer",
        json={"Amount": 10.0, "BeneficiaryIban": "DE89370400440532013000"},
    )

    assert response.status_code == 503, response.text
    assert response.json()["detail"]["error"] == "IBAN_TRANSFER_UPSTREAM_TIMEOUT"


class CountingEvidenceDb(FakeEvidenceDb):
    def __init__(self) -> None:
        super().__init__()
        self.get_calls = 0

    def get_monitoring_metrics(self, metric_type=None, limit=100):
        self.get_calls += 1
        return super().get_monitoring_metrics(metric_type=metric_type, limit=limit)


def test_summary_reads_store_once_not_per_bic() -> None:
    """Regression: aggregate GET /evidence-health must not issue one
    SELECT-per-connector — with ~30 connectors that pushed the endpoint
    past 120s (N fresh SQL connections x 1000-row scans)."""
    db = CountingEvidenceDb()
    connectors = {
        f"BIC{n:02d}XXX": FakeConnector(bic=f"BIC{n:02d}XXX", endpoint="")
        for n in range(10)
    }
    service = RailEvidenceService(
        connectors,
        database=db,
        config=RailEvidenceConfig(publish_events=False, proof_max_age_seconds=60),
    )
    result = service.summary()
    assert result["total"] == 10
    assert db.get_calls <= 1, (
        f"summary() issued {db.get_calls} store reads for 10 connectors; "
        "rows must be batch-loaded in a single query"
    )
