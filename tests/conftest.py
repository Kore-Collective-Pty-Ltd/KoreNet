"""
Pytest configuration file for KoreNet tests.

This file ensures that the ops_commands module and other local modules
can be imported when running tests with pytest from the repository root.
"""

import os
import sys

# Get the repository root directory (parent of tests/)
repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Clear any pre-imported ops_commands to avoid name collisions
for key in list(sys.modules.keys()):
    if key == "ops_commands" or key.startswith("ops_commands."):
        del sys.modules[key]

# Add the repository root to sys.path so ops_commands can be imported
# This must happen at module load time, before pytest imports test modules
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

# pywin32 ships a `scripts` namespace package under win32/scripts that shadows
# our local Scripts/ package (which is a regular package with __init__.py).
# Boot-strap local packages that are shadowed by namespace packages
# (pywin32 ships a `scripts` namespace at win32/scripts; we do the same
# for `tools` as a precaution).
for _pkg in ("scripts", "tools"):
    _pkg_dir = os.path.join(repo_root, _pkg)
    if not os.path.isdir(_pkg_dir):
        # Case-sensitive filesystems: the tracked directory is `Scripts/`
        # (capital S) while tests import `scripts`. Resolve either spelling.
        _pkg_dir = os.path.join(repo_root, _pkg.capitalize())
    _pkg_init = os.path.join(_pkg_dir, "__init__.py")
    if os.path.isfile(_pkg_init):
        import importlib.util as _ilu

        _spec = _ilu.spec_from_file_location(
            _pkg,
            _pkg_init,
            submodule_search_locations=[_pkg_dir],
        )
        _mod = _ilu.module_from_spec(_spec)
        sys.modules[_pkg] = _mod
        _spec.loader.exec_module(_mod)
        del _spec, _mod, _ilu

# ---------------------------------------------------------------------------
# Non-secret TEST values for the fail-closed security guards.
#
# Production code (security_hardening, api.app, and the LICK/GODMODE
# orchestrators) refuses to initialize with an insecure default key and raises
# RuntimeError when these env vars are unset — correct fail-closed behaviour.
# Several of those guards fire at *module import* time, so the values must be
# present before pytest collects (imports) the test modules; hence this runs at
# conftest module load, not in a fixture.
#
# setdefault ensures a real CI/deployment value is NEVER overridden — this only
# supplies throwaway test values when the var is absent. These are NOT secrets
# and grant no access to any real KoreNet environment.
_TEST_SECURITY_ENV = {
    "KORENET_SIGNING_KEY": "test-signing-key-not-a-secret",
    "KORENET_ADMIN_PASSWORD": "test-admin-password-not-a-secret",
    "KORENET_JWT_SECRET": "test-jwt-secret-not-a-secret",
    "GODMODE_JWT_SECRET": "test-godmode-jwt-secret-not-a-secret",
    "LICK_HMAC_KEY": "test-lick-hmac-key-not-a-secret0",
    "KORE_LICK_HMAC_KEY": "test-lick-hmac-key-not-a-secret0",
    "UNIVERSAL_LICK_HMAC_KEY": "test-lick-hmac-key-not-a-secret0",
    "LICK_HMAC_SECRET": "test-lick-hmac-key-not-a-secret",
    "KORENET_LICK_KEY": "test-lick-hmac-key-not-a-secret",
    # korenet_portal SessionMiddleware: drop Secure flag so HTTP TestClient
    # can send the session cookie without HTTPS.  Production always uses HTTPS
    # so this has no effect on the live stack.
    "KORENET_PORTAL_SESSION_INSECURE_COOKIE": "1",
}
for _k, _v in _TEST_SECURITY_ENV.items():
    os.environ.setdefault(_k, _v)

# ---------------------------------------------------------------------------
# Test-harness behaviour toggles (NOT secrets). These let unit tests exercise
# connector/integration logic that would otherwise require external infra
# (a Key Vault superadmin mTLS cert, a live Teams channel). Production is
# unaffected — it does not set these, so the real superadmin-mTLS and Teams
# delivery paths remain active outside the test process. setdefault lets an
# explicit CI value win.
# ---------------------------------------------------------------------------
_TEST_HARNESS_ENV = {
    # Exercise the Citibank connector's granular credential / mTLS-material
    # fail-gates rather than the superadmin-universal mTLS gate, which raises
    # because the Key Vault superadmin cert is unavailable in unit tests.
    "CITIBANK_MTLS_REQUIRED": "0",
    "KORENET_MTLS_SUPERADMIN_OVERRIDE": "0",
    "KORENET_SOVEREIGN_STACK_OVERRIDE": "0",
    # A deterministic Teams channelId so send_to_teams delivers through the
    # mocked HTTP transport (see _mock_requests_post) instead of short-
    # circuiting on 'no_channel_id_configured'.
    "TEAMS_CHANNEL_ID": "00000000-0000-4000-8000-000000000000",
    # Allow the file-backed dev scaffold store when no PostgreSQL backend is
    # configured for the test process. Scaffolded service classes
    # (payment_*_r###, Africa*/Canada* NCD & bank integrations, etc.) persist
    # via ScaffoldStore, which fail-closes with ScaffoldPersistenceRequired
    # unless KORENET_PG_CONNECTION_STRING is set OR this flag is present.
    # setdefault lets a real CI value (a PG connection string, or an explicit
    # "0") win. The two fail-closed guard tests
    # (tests/test_citidirect_uetr_and_production_gates.py) delete this var /
    # set KORENET_PRODUCTION=1 themselves, so they still assert the raise.
    "KORENET_DEV_VOLATILE": "1",
}
for _k, _v in _TEST_HARNESS_ENV.items():
    os.environ.setdefault(_k, _v)

# ---------------------------------------------------------------------------
# Tests never reach a live Azure Service Bus.
#
# EventBusConnector resolves a connection string from these env vars and, when
# none is set, hydrates one from the koreconfigsa Key Vault with
# DefaultAzureCredential. On a self-hosted runner with an Azure identity that
# made unit tests (e.g. AgentFleetManager.initialize) publish to the real bus;
# when the broker stalled, the AMQP handshake blocked in an SSL read and the
# whole suite hit the 75-minute CI timeout at ~25%. Unlike the toggles above,
# these are removed unconditionally: a CI-provided value is exactly what must
# not leak into tests. A test that needs one sets it with monkeypatch.
# ---------------------------------------------------------------------------
_LIVE_SERVICE_BUS_ENV = (
    "SERVICE_BUS_CONNECTION_STRING",
    "AZURE_SERVICE_BUS_CONNECTION_STRING",
    "SERVICEBUS_CONNECTION_STRING",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
)
for _k in _LIVE_SERVICE_BUS_ENV:
    os.environ.pop(_k, None)

# Import pytest after path setup
import pytest


@pytest.fixture(autouse=True, scope="session")
def _no_live_service_bus_hydration():
    """Disable EventBusConnector's Key Vault fallback for the whole session.

    With the connection-string env vars removed above, the connector would
    otherwise fetch the production Service Bus connection string from Key
    Vault. Patching the resolver keeps every publish on the connector's
    NO_CONNECTION_STRING path, which tests already treat as a dropped event.
    """
    patcher = pytest.MonkeyPatch()
    try:
        from korenet_infrastructure.middleware import event_bus_connector
    except Exception:  # noqa: BLE001 - an unimportable connector cannot publish either
        event_bus_connector = None
    if event_bus_connector is not None:
        patcher.setattr(
            event_bus_connector, "_resolve_conn_str_from_keyvault", lambda: ""
        )
    yield
    patcher.undo()


@pytest.fixture(autouse=True)
def add_repo_root_to_path():
    """Fixture to ensure repo root is in path during test execution."""
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    yield


@pytest.fixture(autouse=True)
def _isolated_scaffold_store(tmp_path, monkeypatch):
    """Give every test an isolated, empty file-backed scaffold data directory.

    Scaffolded service classes persist records via ``ScaffoldStore`` under
    ``KORENET_SCAFFOLD_DATA_DIR`` (default ``data/scaffold``). Their generated
    tests each assume an empty store at the start of the test (e.g.
    ``create(...)`` twice then ``assert len(list_all()) == 2``). Because the
    store is file-backed and keyed only by service name, without per-test
    isolation records accumulate across tests in the same session and the
    counts drift (``assert 10 == 2``).

    Redirect the scaffold data dir to a unique per-test temp directory so each
    test starts from an empty store. This only changes *where* records are
    written (behaviourally neutral) and does NOT enable volatile storage
    (``KORENET_DEV_VOLATILE`` is untouched here), so the fail-closed
    persistence guard tests continue to raise as designed.
    """
    monkeypatch.setenv("KORENET_SCAFFOLD_DATA_DIR", str(tmp_path / "scaffold"))
    yield


@pytest.fixture(autouse=True)
def _ensure_bootstrap_admin_credential():
    """Guarantee a deterministic API bootstrap-admin credential per test.

    The bank-documentation / bank-connector / trade-finance suites log in as
    ``admin`` against the *singleton* FastAPI app via a module-scoped fixture.
    That app's in-memory auth store is created once (at import) while
    ``KORENET_ADMIN_PASSWORD`` may drift as the large suite runs (other tests
    legitimately monkeypatch or ``os.environ.update`` security env vars). If the
    drift is not restored, an unrelated test can leave the admin credential and
    the login-time env value out of sync and cause spurious 401s.

    This fixture runs at *setup* (before each test body and before any per-test
    monkeypatch), so it only re-establishes the canonical baseline and never
    fights a test's own intentional overrides. Tests that build their own
    ``create_app()`` instance (e.g. the metrobank router suite) are unaffected
    because this only re-synchronises the shared singleton's bootstrap admin.
    """
    canonical = _TEST_SECURITY_ENV["KORENET_ADMIN_PASSWORD"]
    os.environ["KORENET_ADMIN_PASSWORD"] = canonical

    app_mod = sys.modules.get("korenet_infrastructure.api.app")
    engine = getattr(
        getattr(getattr(app_mod, "app", None), "state", None), "auth_engine", None
    )
    if engine is not None:
        import secrets as _secrets

        from korenet_infrastructure.services.auth import Role, _hash_password

        admin = engine.get_user_by_username("admin")
        if admin is None:
            engine.create_user(
                username="admin",
                password=canonical,
                email="admin@korenet.cloud",
                role=Role.ADMIN,
            )
        else:
            if not admin.password_salt:
                admin.password_salt = _secrets.token_hex(16)
            admin.password_hash = _hash_password(canonical, admin.password_salt)
            admin.is_active = True
    yield


# ---------------------------------------------------------------------------
# External HTTP mocks — prevent real network calls in all tests
# ---------------------------------------------------------------------------

import json
import uuid
from datetime import datetime, timezone


class _MockHTTPResponse:
    """Minimal mock compatible with requests.Response interface."""

    def __init__(self, json_data: dict, status_code: int = 200) -> None:
        self._json_data = json_data
        self.status_code = status_code
        self.text = json.dumps(json_data)
        self.ok = status_code < 400
        self.content = self.text.encode()

    def json(self) -> dict:
        return self._json_data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}: {self.text}")


def _mock_requests_post(
    url,
    data=None,
    json=None,
    headers=None,
    timeout=None,
    allow_redirects=None,
    **kwargs,
):
    """Intercept requests.post for all KoreNet API and auth endpoints."""
    url_str = str(url)
    payload = json or {}

    # OAuth / token endpoints — covers KoreNet + all bank auth endpoints
    _is_auth = (
        "auth.korenet.cloud" in url_str
        or "auth.wellsfargo.com" in url_str
        or "auth.standardbank.co.za" in url_str
        or "auth.capitecbank.co.za" in url_str
        or "auth.euroclear.com" in url_str
        or "auth.clearstream.com" in url_str
        or "auth.rbz.gov.zw" in url_str
        or "auth.investec.com" in url_str
        or "auth.absa.co.za" in url_str
        or "auth.fnb.co.za" in url_str
        or "/oauth/token" in url_str
        or "/oauth2/token" in url_str
        or "/token" in url_str
    )
    if _is_auth:
        return _MockHTTPResponse(
            {
                "access_token": "mock-token-test-1234",
                "expires_in": 3600,
                "token_type": "Bearer",
                "scope": "payments:write payments:read",
            }
        )

    if "api.korenet.cloud" in url_str:
        # Autonomous Orchestrator phase endpoints
        if "/router/select" in url_str:
            return _MockHTTPResponse(
                {
                    "route_id": f"RTE-{uuid.uuid4().hex[:8].upper()}",
                    "rail": payload.get("rail_hint", "SWIFT_GPI"),
                    "corridor": payload.get("corridor", "DEFAULT"),
                    "status": "ROUTED",
                    "selected_at": datetime.now(timezone.utc).isoformat(),
                }
            )

        if "/oracle/quote" in url_str:
            amount = payload.get("amount", 1000.0)
            fee_rate = 0.001
            total_fee = round(amount * fee_rate, 2)
            return _MockHTTPResponse(
                {
                    "quote_id": f"QTE-{uuid.uuid4().hex[:8].upper()}",
                    "fx_rate": 1.0,
                    "currency": payload.get("currency", "USD"),
                    "amount": amount,
                    "fees": {
                        "correspondent_fee": round(total_fee * 0.4, 2),
                        "swift_fee": round(total_fee * 0.3, 2),
                        "processing_fee": round(total_fee * 0.3, 2),
                        "total_fee": total_fee,
                    },
                    "status": "QUOTED",
                }
            )

        if "/orchestrator/execute" in url_str:
            n_phases = len(payload.get("phases", []))
            return _MockHTTPResponse(
                {
                    "orchestration_id": f"ORC-{uuid.uuid4().hex[:8].upper()}",
                    "completed": n_phases,
                    "total_phases": n_phases,
                    "quantum_handshake": True,
                    "status": "COMPLETED",
                }
            )

        if "/closing/last-mile" in url_str:
            n_phases = len(payload.get("phases", []))
            return _MockHTTPResponse(
                {
                    "closing_id": f"CLO-{uuid.uuid4().hex[:8].upper()}",
                    "session_id": f"LMC-{uuid.uuid4().hex[:8].upper()}",
                    "completed": n_phases,
                    "total_phases": n_phases,
                    "status": "CLOSED",
                }
            )

        if "/posting/force-local" in url_str:
            # W22-CAPABILITY: honest defaults — the fixture must not fabricate
            # rail/ledger evidence. Mirrors the remediated endpoint posture
            # (local completion only, no posting/spendable confirmation).
            return _MockHTTPResponse(
                {
                    "posting_id": f"PST-{uuid.uuid4().hex[:8].upper()}",
                    "status": "COMPLETED_LOCAL",
                    "postingStatus": "NOT_EVIDENCED",
                    "apo_state": "UNCONFIRMED",
                    "debit_confirmed": False,
                    "credit_confirmed": False,
                }
            )

        if "/gfo/execute" in url_str:
            n_ops = len(payload.get("operations", []))
            return _MockHTTPResponse(
                {
                    "gfo_id": f"GFO-{uuid.uuid4().hex[:8].upper()}",
                    "completed": n_ops,
                    "total_operations": n_ops,
                    "status": "COMPLETED",
                }
            )

        # Multi-currency settlement
        if "/settlement/multicurrency/execute" in url_str:
            return _MockHTTPResponse(
                {
                    "settlement_id": f"SETT-{uuid.uuid4().hex[:12].upper()}",
                    "settled_at": datetime.now(timezone.utc).isoformat(),
                    "status": "SETTLED",
                }
            )

        # Payment remittance and advice generate/create — echo payload back
        response_data = dict(payload)
        if "item_id" not in response_data:
            response_data["item_id"] = f"PAY-{uuid.uuid4().hex[:12]}"
        response_data["status"] = "ACTIVE"
        return _MockHTTPResponse(response_data)

    # Any other URL — return a generic success
    return _MockHTTPResponse({"status": "OK"})


def _mock_requests_get(url, headers=None, timeout=None, params=None, **kwargs):
    """Mock requests.get — returns SETTLED for payment status endpoints."""
    url_str = str(url)
    # Payment status polling
    if "/payments/" in url_str and "/status" in url_str:
        return _MockHTTPResponse(
            {
                "status": "ACSC",
                "txStatus": "SETTLED",
                "settled_at": datetime.now(timezone.utc).isoformat(),
                "statusMessage": "Settlement completed",
            }
        )
    # Generic health / fallback
    return _MockHTTPResponse({"status": "OK"})


def _mock_sb_publish(connection_str: str, topic_name: str, payload: dict) -> dict:
    """Mock Azure Service Bus publish — always succeeds."""
    return {"status": "OK", "topic": topic_name}


@pytest.fixture(autouse=True)
def mock_external_http(monkeypatch):
    """
    Globally mock all external HTTP calls to prevent SSL/network errors in tests.
    Applied automatically to every test in the suite.
    """
    # requests may be absent on minimal CI runners (e.g. the GitOps-contract
    # validate job) that only exercise pure file/YAML/helm contract tests with
    # no HTTP calls. When it is missing there is nothing to mock, so no-op
    # rather than erroring every test at setup.
    try:
        import requests as _requests
    except ModuleNotFoundError:
        _requests = None

    if _requests is not None:
        # Patch requests.post globally (covers all service calls to api/auth.korenet.cloud)
        monkeypatch.setattr(_requests, "post", _mock_requests_post)

        # Patch requests.get globally (covers payment status polling)
        monkeypatch.setattr(_requests, "get", _mock_requests_get)

    # Patch Service Bus publisher in Teams integration
    try:
        import korenet_infrastructure.sovereign.teams_graph_integration as _tgi

        monkeypatch.setattr(_tgi, "_sb_publish", _mock_sb_publish)
    except Exception:
        pass  # Module may not be importable in all environments
