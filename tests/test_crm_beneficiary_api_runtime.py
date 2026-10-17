from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CRM_APP_PATH = REPO_ROOT / "services" / "crm-portal" / "app.py"
CRM_APP_DIR = CRM_APP_PATH.parent
SERVICE_KEY = "test-service-key"


def _install_optional_stubs(monkeypatch) -> None:
    stubs = {}

    def _ensure_module(name: str) -> types.ModuleType:
        if name in stubs:
            return stubs[name]
        module = types.ModuleType(name)
        existing = sys.modules.get(name)
        if existing is not None:
            module.__dict__.update(vars(existing))
        module.__dict__.setdefault("__path__", [])
        stubs[name] = module
        monkeypatch.setitem(sys.modules, name, module)
        parent_name, _, child_name = name.rpartition(".")
        if parent_name:
            setattr(_ensure_module(parent_name), child_name, module)
        return module

    ai_chat_popout = _ensure_module("ai_chat_popout")
    ai_chat_popout.register = lambda *args, **kwargs: None

    crypto_assets = _ensure_module("korenet_crypto_assets")
    crypto_assets.get_supported_crypto_assets = lambda: []

    forensic_pack = _ensure_module("forensic_pack")
    forensic_pack.generate_forensic_pack = lambda *args, **kwargs: None

    sovereign_profile = _ensure_module("portal_sovereign_profile")
    sovereign_profile.build_sovereign_ui_config = lambda *args, **kwargs: {
        "public_url": kwargs.get("public_url", "https://crm.korenet.cloud")
    }
    sovereign_profile.get_omega777_frameworks = lambda: []
    sovereign_profile.merge_health_payload = lambda payload, *args, **kwargs: payload
    sovereign_profile.render_sovereign_banner_html = lambda *args, **kwargs: ""

    if "msal" not in sys.modules:
        msal = _ensure_module("msal")

        class _FakeConfidentialClientApplication:
            def __init__(self, *args, **kwargs):
                pass

            def initiate_auth_code_flow(self, *args, **kwargs):
                return {"auth_uri": "/auth/login"}

            def acquire_token_by_auth_code_flow(self, *args, **kwargs):
                return {"id_token_claims": {}}

            def acquire_token_for_client(self, *args, **kwargs):
                return {"access_token": "fake-token", "expires_in": 3600}

        msal.ConfidentialClientApplication = _FakeConfidentialClientApplication

    if "asyncpg" not in sys.modules:
        asyncpg = _ensure_module("asyncpg")

        class DuplicateTableError(Exception):
            pass

        class DuplicateColumnError(Exception):
            pass

        class UniqueViolationError(Exception):
            pass

        async def create_pool(*args, **kwargs):
            raise RuntimeError("create_pool should not be called in runtime API tests")

        asyncpg.create_pool = create_pool
        asyncpg.Pool = object
        asyncpg.exceptions = types.SimpleNamespace(
            DuplicateTableError=DuplicateTableError,
            DuplicateColumnError=DuplicateColumnError,
            UniqueViolationError=UniqueViolationError,
        )

    if "reportlab" not in sys.modules:
        _ensure_module("reportlab")
        _ensure_module("reportlab.lib")
        colors = _ensure_module("reportlab.lib.colors")
        colors.black = "black"
        enums = _ensure_module("reportlab.lib.enums")
        enums.TA_CENTER = 1
        enums.TA_JUSTIFY = 2
        enums.TA_LEFT = 3
        pagesizes = _ensure_module("reportlab.lib.pagesizes")
        pagesizes.A4 = (595, 842)
        styles = _ensure_module("reportlab.lib.styles")
        styles.ParagraphStyle = lambda *args, **kwargs: {"args": args, "kwargs": kwargs}
        styles.getSampleStyleSheet = lambda: {}
        units = _ensure_module("reportlab.lib.units")
        units.cm = 1
        units.mm = 0.1
        platypus = _ensure_module("reportlab.platypus")

        class _Dummy:
            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs

        platypus.HRFlowable = _Dummy
        platypus.Paragraph = _Dummy
        platypus.SimpleDocTemplate = _Dummy
        platypus.Spacer = _Dummy
        platypus.Table = _Dummy
        platypus.TableStyle = _Dummy


class _AcquireCtx:
    def __init__(self, conn: "FakeConn"):
        self._conn = conn

    async def __aenter__(self) -> "FakeConn":
        return self._conn

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False


class _TransactionCtx:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False


class FakePool:
    def __init__(self, conn: "FakeConn"):
        self._conn = conn

    def acquire(self) -> _AcquireCtx:
        return _AcquireCtx(self._conn)

    async def close(self) -> None:
        return None


class FakeConn:
    def __init__(
        self,
        *,
        fetchrow_results: list[Any] | None = None,
        fetch_results: list[Any] | None = None,
        fetchval_results: list[Any] | None = None,
        execute_results: list[str] | None = None,
    ):
        self.fetchrow_results = list(fetchrow_results or [])
        self.fetch_results = list(fetch_results or [])
        self.fetchval_results = list(fetchval_results or [])
        self.execute_results = list(execute_results or [])
        self.fetchrow_calls: list[tuple[str, tuple[Any, ...]]] = []
        self.fetch_calls: list[tuple[str, tuple[Any, ...]]] = []
        self.fetchval_calls: list[tuple[str, tuple[Any, ...]]] = []
        self.execute_calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *args: Any) -> Any:
        self.fetchrow_calls.append((sql, args))
        if not self.fetchrow_results:
            return None
        result = self.fetchrow_results.pop(0)
        return result(sql, *args) if callable(result) else result

    async def fetch(self, sql: str, *args: Any) -> Any:
        self.fetch_calls.append((sql, args))
        if not self.fetch_results:
            return []
        result = self.fetch_results.pop(0)
        return result(sql, *args) if callable(result) else result

    async def fetchval(self, sql: str, *args: Any) -> Any:
        self.fetchval_calls.append((sql, args))
        if not self.fetchval_results:
            return 0
        result = self.fetchval_results.pop(0)
        return result(sql, *args) if callable(result) else result

    async def execute(self, sql: str, *args: Any) -> str:
        self.execute_calls.append((sql, args))
        if self.execute_results:
            return self.execute_results.pop(0)
        return "UPDATE 1"

    def transaction(self) -> _TransactionCtx:
        return _TransactionCtx()


def _load_crm_module(monkeypatch):
    _install_optional_stubs(monkeypatch)
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("KORENET_SERVICE_SECRET", SERVICE_KEY)
    monkeypatch.syspath_prepend(str(CRM_APP_DIR))
    auth_spec = importlib.util.spec_from_file_location("korenet_auth", CRM_APP_DIR / "korenet_auth.py")
    assert auth_spec is not None and auth_spec.loader is not None
    auth = importlib.util.module_from_spec(auth_spec)
    auth_spec.loader.exec_module(auth)
    monkeypatch.setitem(sys.modules, "korenet_auth", auth)
    module_name = f"crm_portal_runtime_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, CRM_APP_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _build_client(module, conn: FakeConn):
    module.app.config.update(TESTING=True)
    module._pool = FakePool(conn)
    module.run_async = lambda coro, timeout=15.0: asyncio.run(coro)
    client = module.app.test_client()
    headers = {"X-KoreNet-Service-Key": SERVICE_KEY, "Accept": "application/json"}
    return client, headers


def test_runtime_loader_ignores_other_portal_auth_module(monkeypatch):
    def incompatible_register(app, service_name):
        raise AssertionError("Wrong portal authentication module was used")

    monkeypatch.setitem(sys.modules, "korenet_auth", types.SimpleNamespace(register_auth=incompatible_register))
    module = _load_crm_module(monkeypatch)
    assert module.app is not None
    assert Path(sys.modules["korenet_auth"].__file__).resolve() == CRM_APP_DIR / "korenet_auth.py"


def test_payroll_koreid_normalizer_is_bound_at_module_scope(monkeypatch):
    module = _load_crm_module(monkeypatch)

    from payroll_card_vault_policy import normalize_employee_kore_id

    assert module.normalize_employee_kore_id is normalize_employee_kore_id


def test_framework_http_errors_keep_status_and_headers_instead_of_becoming_500(monkeypatch):
    monkeypatch.setenv("KORENET_CRM_SQL_CONNECTION_STRING", "Server=tcp:fixture.database.windows.net,1433;Database=Fixture;Encrypt=yes;")
    monkeypatch.setenv("KORENET_CRM_TENANT_ID", "11111111-1111-4111-8111-111111111111")
    module = _load_crm_module(monkeypatch)
    client, headers = _build_client(module, FakeConn())
    rejected = client.post("/auth/login", headers=headers)
    assert rejected.status_code == 405
    assert "GET" in rejected.headers["Allow"]
    from werkzeug.exceptions import NotFound

    with module.app.test_request_context("/fixture-missing"):
        missing = module.handle_exception(NotFound())
        assert missing.get_response().status_code == 404


def test_payroll_dry_run_processes_canonical_koreid_without_writes(monkeypatch):
    module = _load_crm_module(monkeypatch)
    monkeypatch.setattr(module, "_publish_payroll_control_event", lambda _payload: None)
    beneficiary_id = uuid.uuid4()
    employee_id = uuid.uuid4()
    employee = {
        "id": employee_id,
        "employee_id": "EMP-PAYROLL-001",
        "full_name": "Payroll Test Employee",
        "position": "Test Analyst",
        "email": "payroll.test@example.com",
        "beneficiary_id": beneficiary_id,
        "salary_usd": 1000,
        "currency": "ZAR",
        "account_number": "1002003004",
        "branch_code": "051001",
        "swift_bic": "SBZAZAJJ",
        "kore_id": "30072608/01140001-3486-abcd-1234-0123456789ab",
    }
    conn = FakeConn(fetchrow_results=[None], fetch_results=[[employee], []])
    client, headers = _build_client(module, conn)

    response = client.post(
        "/api/payroll/run",
        headers=headers,
        json={
            "dry_run": True,
            "period_label": "2026-08",
            "value_date": "14/08/2026",
            "payment_type": "AUTO",
            "run_by": "runtime-test",
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total_paid"] == 1
    assert payload["total_skipped"] == 0
    assert payload["paid"][0]["employee_id"] == "EMP-PAYROLL-001"
    assert conn.execute_calls == []


def test_sql_splitter_ignores_semicolons_in_comments_and_quotes(monkeypatch):
    module = _load_crm_module(monkeypatch)
    script = """
-- Demote UGX linked accounts; USD 9030028229428 is sole primary account
UPDATE crm_accounts SET is_primary = FALSE;
INSERT INTO audit_log(message, "odd;identifier") VALUES ('salary; approved', 1);
/* outer; comment /* nested; comment */ still; comment */
DO $BODY$ BEGIN PERFORM 'inside; block'; END; $BODY$;
SELECT 1;
"""

    statements = module._split_sql_statements(script)

    assert len(statements) == 4
    assert statements[0].startswith("-- Demote UGX linked accounts;")
    assert "UPDATE crm_accounts" in statements[0]
    assert "salary; approved" in statements[1]
    assert "inside; block" in statements[2]
    assert statements[3] == "SELECT 1;"
    assert all(
        not statement.lstrip().startswith("USD 9030028229428")
        for statement in statements
    )

    payroll_statements = module._split_sql_statements(
        module.PATCH_PAYROLL_EMPLOYEE_OVERRIDES_SQL
    )
    assert all(
        not statement.lstrip().startswith("USD 9030028229428")
        for statement in payroll_statements
    )
    assert any(
        "-- Demote UGX linked accounts;" in statement
        and "UPDATE crm_accounts" in statement
        for statement in payroll_statements
    )


def test_create_beneficiary_runtime_persists_swift_and_routing(monkeypatch):
    module = _load_crm_module(monkeypatch)

    def _inserted_row(sql: str, *args: Any) -> dict[str, Any]:
        return {
            "id": uuid.uuid4(),
            "beneficiary_id": args[0],
            "name": args[2],
            "account_number": args[3],
            "bic": args[4],
            "swift_code": args[5],
            "bank_name": args[6],
            "routing_number": args[7],
            "branch_code": args[8],
        }

    conn = FakeConn(fetchrow_results=[_inserted_row])
    client, headers = _build_client(module, conn)

    response = client.post(
        "/api/beneficiaries",
        headers=headers,
        json={
            "name": "Acme Treasury",
            "account_number": "9030028229428",
            "bic": "SBICUGKX",
            "swift_code": "SBICUGKX",
            "bank_name": "Stanbic Bank Uganda Limited",
            "routing_number": "021000021",
            "branch_code": "KLA-001",
        },
    )

    assert response.status_code == 201
    payload = response.get_json()
    assert payload["swift_code"] == "SBICUGKX"
    assert payload["routing_number"] == "021000021"
    assert payload["branch_code"] == "KLA-001"

    insert_sql, insert_args = conn.fetchrow_calls[0]
    assert "INSERT INTO crm_beneficiaries" in insert_sql
    assert insert_args[4] == "SBICUGKX"
    assert insert_args[5] == "SBICUGKX"
    assert insert_args[7] == "021000021"
    assert insert_args[8] == "KLA-001"


def test_patch_beneficiary_runtime_keeps_branch_code_distinct(monkeypatch):
    module = _load_crm_module(monkeypatch)
    beneficiary_uuid = uuid.uuid4()
    conn = FakeConn(
        fetchrow_results=[
            {"id": beneficiary_uuid},
            {
                "id": beneficiary_uuid,
                "routing_number": "110000000",
                "branch_code": "BR-009",
                "swift_code": "CHASUS33",
                "bic": "CHASUS33",
            },
        ]
    )
    client, headers = _build_client(module, conn)

    response = client.patch(
        "/api/beneficiaries/BEN-12345",
        headers=headers,
        json={
            "routing_number": "110000000",
            "branch_code": "BR-009",
            "swift_code": "CHASUS33",
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["routing_number"] == "110000000"
    assert payload["branch_code"] == "BR-009"
    assert payload["swift_code"] == "CHASUS33"

    update_sql, update_args = conn.fetchrow_calls[1]
    assert "UPDATE crm_beneficiaries SET" in update_sql
    assert "routing_number=$" in update_sql
    assert "branch_code=$" in update_sql
    assert "110000000" in update_args
    assert "BR-009" in update_args
    assert update_args.index("110000000") != update_args.index("BR-009")
    assert update_args[-1] == beneficiary_uuid


def test_put_beneficiary_runtime_uses_distinct_routing_and_branch(monkeypatch):
    module = _load_crm_module(monkeypatch)
    beneficiary_uuid = uuid.uuid4()
    conn = FakeConn(fetchrow_results=[{"id": beneficiary_uuid}])
    client, headers = _build_client(module, conn)

    response = client.put(
        "/api/beneficiaries/BEN-67890",
        headers=headers,
        json={
            "name": "JPM Treasury",
            "account_number": "1234567890",
            "swift_code": "CHASUS33",
            "bank_name": "JPMorgan Chase",
            "routing_number": "021000021",
            "branch_code": "NYC-001",
            "country": "US",
            "currency": "USD",
            "status": "ACTIVE",
        },
    )

    assert response.status_code == 200
    assert response.get_json() == {"ok": True}

    execute_sql, execute_args = conn.execute_calls[0]
    assert "routing_number=$6" in execute_sql
    assert "branch_code=$7" in execute_sql
    assert execute_args[2] == "CHASUS33"
    assert execute_args[3] == "CHASUS33"
    assert execute_args[5] == "021000021"
    assert execute_args[6] == "NYC-001"
    assert execute_args[-1] == beneficiary_uuid


def test_list_beneficiaries_runtime_searches_swift_and_routing(monkeypatch):
    module = _load_crm_module(monkeypatch)
    conn = FakeConn(
        fetchval_results=[1],
        fetch_results=[
            [
                {
                    "id": uuid.uuid4(),
                    "beneficiary_id": "BEN-SEARCH1",
                    "name": "Search Result",
                    "swift_code": "CHASUS33",
                    "routing_number": "021000021",
                }
            ]
        ],
    )
    client, headers = _build_client(module, conn)

    response = client.get(
        "/api/beneficiaries?q=CHASUS33&limit=25",
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] == 1
    assert payload["data"][0]["swift_code"] == "CHASUS33"
    assert payload["data"][0]["routing_number"] == "021000021"

    count_sql, count_args = conn.fetchval_calls[0]
    list_sql, list_args = conn.fetch_calls[0]
    assert "b.swift_code ILIKE" in count_sql
    assert "b.routing_number ILIKE" in count_sql
    assert "%CHASUS33%" in count_args
    assert "%CHASUS33%" in list_args


def test_create_crypto_transaction_requires_authoritative_identifier(monkeypatch):
    module = _load_crm_module(monkeypatch)
    conn = FakeConn()
    client, headers = _build_client(module, conn)

    response = client.post(
        "/api/crypto/transactions",
        headers=headers,
        json={"asset": "USDT", "amount": "10.00", "tx_type": "SEND"},
    )

    assert response.status_code == 400
    assert "tx_hash or payment_ref is required" in response.get_json()["error"]
    assert conn.fetchrow_calls == []


def test_create_crypto_transaction_returns_conflict_for_duplicate(monkeypatch):
    module = _load_crm_module(monkeypatch)
    conn = FakeConn(fetchrow_results=[None])
    client, headers = _build_client(module, conn)

    response = client.post(
        "/api/crypto/transactions",
        headers=headers,
        json={
            "asset": "USDT",
            "amount": "10.00",
            "tx_hash": "0xauthoritative",
            "tx_type": "SEND",
        },
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "Transaction identifier already exists"


def test_create_crypto_transaction_persists_optional_source_and_vault(monkeypatch):
    module = _load_crm_module(monkeypatch)
    transaction_id = uuid.uuid4()
    vault_id = uuid.uuid4()
    conn = FakeConn(fetchrow_results=[{"id": transaction_id}])
    client, headers = _build_client(module, conn)

    response = client.post(
        "/api/crypto/transactions",
        headers=headers,
        json={
            "asset": "BTC:BITCOIN",
            "amount": "0.125",
            "tx_hash": "0xauthoritative-source",
            "tx_type": "SEND",
            "wallet_address": "bc1-source",
            "from_address": "bc1-manual-override",
            "vault_id": str(vault_id),
            "network": "BITCOIN",
        },
    )

    assert response.status_code == 201
    assert response.get_json() == {
        "id": str(transaction_id),
        "tx_hash": "0xauthoritative-source",
        "payment_ref": None,
        "status": "PENDING",
    }
    insert_sql, insert_args = conn.fetchrow_calls[0]
    assert "wallet_address,from_address" in insert_sql
    assert insert_args[2] == "bc1-source"
    assert insert_args[3] == "bc1-manual-override"
    assert insert_args[4] == "BTC"
    assert insert_args[6] == 0.125
    assert insert_args[11] == vault_id


def test_create_crypto_transaction_rejects_invalid_amount_before_write(monkeypatch):
    module = _load_crm_module(monkeypatch)
    conn = FakeConn()
    client, headers = _build_client(module, conn)

    response = client.post(
        "/api/crypto/transactions",
        headers=headers,
        json={
            "asset": "BTC",
            "amount": "not-a-number",
            "tx_hash": "0xinvalid-amount",
        },
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "amount must be a positive number"
    assert conn.fetchrow_calls == []


def test_reconcile_crypto_transactions_applies_terminal_fabric_status(monkeypatch):
    module = _load_crm_module(monkeypatch)
    module.KORENET_DSN = "postgresql://test@localhost/postgres"
    source_conn = FakeConn(
        fetch_results=[
            [
                {
                    "transaction_id": "CRYPTO-100",
                    "tx_hash": "0xconfirmed",
                    "status": "confirmed",
                    "confirmations": 18,
                    "block_number": 123456,
                    "confirmed_at": None,
                }
            ]
        ]
    )
    crm_conn = FakeConn(execute_results=["UPDATE 1", "UPDATE 1"])
    module._pool = FakePool(crm_conn)

    async def _create_pool(*args, **kwargs):
        return FakePool(source_conn)

    monkeypatch.setattr(module.asyncpg, "create_pool", _create_pool)

    result = asyncio.run(
        module._reconcile_crypto_transactions_from_fabric("test-correlation-id")
    )

    assert result == {
        "correlationId": "test-correlation-id",
        "sourceRecords": 1,
        "updated": 1,
        "paymentUpdates": 1,
        "unmatchedOrUnchanged": 0,
    }
    source_sql, source_args = source_conn.fetch_calls[0]
    assert "UPPER(status) = ANY" in source_sql
    assert set(source_args[0]) == module._CRYPTO_TERMINAL_STATUSES
    update_sql, update_args = crm_conn.execute_calls[0]
    assert "UPDATE crm_crypto_transactions" in update_sql
    assert update_args[0] == "CONFIRMED"
    assert update_args[1] == 123456
    assert update_args[3] == "0xconfirmed"
    assert update_args[4] == "CRYPTO-100"
    payment_sql, payment_args = crm_conn.execute_calls[1]
    assert "UPDATE crm_payments" in payment_sql
    assert payment_args == ("CONFIRMED", "CRYPTO-100")
