import json
import os
import sys
import types
from pathlib import Path

import pytest

SERVICE = Path(__file__).resolve().parents[1] / "services" / "koreacademy"
sys.path.insert(0, str(SERVICE))

import store
from factory.exam_engine import ExamEngine
from mssql_store import MssqlLearnerStore


@pytest.fixture
def isolated_environment(monkeypatch):
    for key in (
        "KOREACADEMY_DB_PROVIDER",
        "KORENET_DB_PROVIDER",
        "KOREACADEMY_SQL_CONNECTION_STRING",
        "KORENET_SQL_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "KUBERNETES_SERVICE_HOST",
        "KORENET_ENVIRONMENT",
    ):
        monkeypatch.delenv(key, raising=False)


def test_unconfigured_local_development_is_explicitly_volatile(isolated_environment):
    assert store._build_store().backend == "memory"


def test_production_never_falls_back_without_sql(isolated_environment, monkeypatch):
    monkeypatch.setenv("KUBERNETES_SERVICE_HOST", "test-cluster")
    with pytest.raises(RuntimeError, match="production cannot"):
        store._build_store()


def test_legacy_connection_cannot_select_postgres(isolated_environment, monkeypatch):
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "Host=legacy")
    with pytest.raises(RuntimeError, match="legacy"):
        store._build_store()


def test_blank_primary_configuration_does_not_mask_sql(
    isolated_environment, monkeypatch
):
    monkeypatch.setenv("KOREACADEMY_SQL_CONNECTION_STRING", " ")
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", "Driver={SQL Server};Server=test"
    )
    assert isinstance(store._build_store(), MssqlLearnerStore)


@pytest.mark.parametrize("provider", ["postgres", "", "unknown"])
def test_unapproved_provider_is_rejected(isolated_environment, monkeypatch, provider):
    monkeypatch.setenv("KOREACADEMY_DB_PROVIDER", provider)
    with pytest.raises(RuntimeError, match="requires MSSQL"):
        store._build_store()


def test_driver_error_is_sanitized_and_does_not_return_memory(monkeypatch):
    try:
        import pyodbc
    except ImportError:
        # The sanitization contract is exercised through monkeypatching, so a
        # stand-in module is enough when the ODBC driver stack is absent (the
        # CI runners do not ship libodbc).
        pyodbc = types.ModuleType("pyodbc")
        pyodbc.connect = None
        monkeypatch.setitem(sys.modules, "pyodbc", pyodbc)
    import mssql_store

    reports = []
    monkeypatch.setattr(
        mssql_store._LOGGER,
        "error",
        lambda *args, **kwargs: reports.append((args, kwargs)),
    )

    def failed(*args, **kwargs):
        raise RuntimeError("Password=sensitive-test-value")

    monkeypatch.setattr(pyodbc, "connect", failed)
    backend = MssqlLearnerStore("Driver={SQL Server};Server=test")
    with pytest.raises(RuntimeError, match="get_credentials") as error:
        backend.get_credentials("test@example.invalid")
    assert "sensitive-test-value" not in str(error.value)
    assert len(reports) == 1
    assert "sensitive-test-value" not in json.dumps(reports)
    assert reports[0][1]["correlationId"]


def test_entra_modes_use_access_token_instead_of_driver_login(monkeypatch):
    import mssql_store

    issued = []

    class Credential:
        def __init__(self, *args, **kwargs):
            issued.append((type(self).__name__, args))

        def get_token(self, scope):
            return types.SimpleNamespace(token="tok", expires_on=9_999_999_999)

    class ClientSecretCredential(Credential):
        pass

    class DefaultAzureCredential(Credential):
        pass

    identity = types.ModuleType("azure.identity")
    identity.ClientSecretCredential = ClientSecretCredential
    identity.DefaultAzureCredential = DefaultAzureCredential
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setattr(mssql_store, "_TOKEN_CACHE", {})
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")

    sp = MssqlLearnerStore(
        "Server=tcp:db.database.windows.net,1433;Database=KoreNetProd;"
        "Authentication=Active Directory Service Principal;User Id=app;Password=secret;"
    )
    assert sp._entra and "authentication" not in sp._dsn.lower()
    assert "uid=" not in sp._dsn.lower() and "pwd=" not in sp._dsn.lower()
    assert mssql_store._TOKEN_ATTR in mssql_store._entra_token_attrs(
        sp._client_id, sp._client_secret
    )
    assert issued[-1] == ("ClientSecretCredential", ("tenant", "app", "secret"))

    default = MssqlLearnerStore(
        "Server=db.database.windows.net;Database=KoreNetProd;Authentication=Active Directory Default;"
    )
    assert default._entra and "authentication" not in default._dsn.lower()
    mssql_store._entra_token_attrs(default._client_id, default._client_secret)
    assert issued[-1][0] == "DefaultAzureCredential"

    assert not MssqlLearnerStore("Driver={SQL Server};Server=test;UID=u;PWD=p")._entra


@pytest.mark.parametrize("score", [-1, 101, True, 1.5])
def test_invalid_score_is_not_coerced(score):
    with pytest.raises(ValueError, match="integer"):
        MssqlLearnerStore._score(score)


@pytest.mark.skipif(
    not os.environ.get("KOREACADEMY_SQL_TEST_CONNECTION"),
    reason="Requires an explicitly provisioned disposable Azure SQL test database",
)
def test_real_sql_parity_restart_and_exam_idempotency():
    connection = os.environ["KOREACADEMY_SQL_TEST_CONNECTION"]
    assert ".database.windows.net" in connection.lower()
    assert "database=koreacademysqltest_" in connection.lower()
    assert "pwd=" not in connection.lower() and "password=" not in connection.lower()
    first = MssqlLearnerStore(connection)
    second = MssqlLearnerStore(connection)
    email = "sql-test@example.invalid"
    first.record_enrollment(email, "course")
    second.record_enrollment(email, "course")
    first.record_attempt(email, "course", 80, True)
    record = {
        "email": email,
        "course_id": "course",
        "credential_id": "credential-1",
        "score": 90,
        "issued": "2026-10-05T00:00:00+00:00",
        "anchor": {"id": "test-anchor"},
    }
    assert first.save_credential(email, record) == record
    assert second.save_credential(email, dict(record, score=70)) == record
    newer = dict(record, credential_id="credential-2")
    assert second.save_credential(email, newer) == newer
    assert first.get_credentials(email)["course"] == newer
    assert first.all_credentials() == [newer]
    assert first.progress(email) == {
        "enrolled": 1,
        "passed": 1,
        "attempts": 1,
        "credentials": 1,
    }
    assert first.stats()["backend"] == "mssql"
    assert first.health()["status"] == "ok"

    bank = {
        "meta": {"version": "test"},
        "questions": [
            {
                "question_id": "Q-1",
                "type": "mcq",
                "stem": "Fixture",
                "options": ["A", "B"],
                "answer": 0,
                "explanation": "Fixture answer",
                "difficulty": 2,
                "tags": {"courses": ["test-course"], "school": "test", "level": 2},
            }
        ],
    }
    engine = ExamEngine(bank, attempt_store=first)
    form = engine.build_form(
        target="test-course", n_questions=1, seed=1, candidate=email
    )
    other = engine.build_form(
        target="test-course", n_questions=1, seed=1, candidate="other@example.invalid"
    )
    assert form["form_id"] != other["form_id"]
    restarted = ExamEngine(bank, attempt_store=second)
    with pytest.raises(PermissionError):
        restarted.grade(form["form_id"], {}, candidate="other@example.invalid")
    grade = restarted.grade(form["form_id"], {"Q-1": 0}, candidate=email)
    assert grade["score"] == 100
    replay = engine.grade(form["form_id"], {"Q-1": 1}, candidate=email)
    assert replay == grade
    key = engine._attempt_key(email, "test-course", "final")
    assert len(first.list(key)) == 1
    assert second.exposure_counts()["Q-1"] == 2
    assert restarted.stats()["forms_issued"] == 2
