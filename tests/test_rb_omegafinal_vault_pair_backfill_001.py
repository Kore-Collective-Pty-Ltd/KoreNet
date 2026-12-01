"""Unit tests for RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001.

No database required — connections are faked. Covers the dualwrite hash
contract, drift computation, projection semantics (bankLegRef / status /
packSha), intent validation, allowlist bounding, and fail-closed refusals.
"""

import hashlib
import importlib.util
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "rb_backfill",
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "rb_omegafinal_vault_pair_backfill_001.py",
)
rb = importlib.util.module_from_spec(SPEC)
sys.modules["rb_backfill"] = rb
SPEC.loader.exec_module(rb)


# ---------- dualwrite hash contract ----------

def test_dualwrite_hash_matches_interceptor_canonical():
    # Byte-identical to OmegaFinalVaultMirrorInterceptor.RowHash
    canonical = "dualwrite|public.Vaults|VLT-1|ZAR|100.5"
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert rb._dualwrite_row_hash("VLT-1", "ZAR", Decimal("100.5")) == expected


def test_dualwrite_hash_strips_trailing_zeros():
    # {bal:0.########}: 100.50000000 -> "100.5", not "100.50000000"
    a = rb._dualwrite_row_hash("V", "USD", Decimal("100.50000000"))
    b = rb._dualwrite_row_hash("V", "USD", Decimal("100.5"))
    assert a == b


def test_dualwrite_hash_zero_balance():
    canonical = "dualwrite|public.Vaults|V|ZAR|0"
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert rb._dualwrite_row_hash("V", "ZAR", Decimal("0.00000000")) == expected


def test_dualwrite_hash_none_balance_and_currency():
    canonical = "dualwrite|public.Vaults|V||0"
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert rb._dualwrite_row_hash("V", None, None) == expected


def test_dualwrite_hash_rounds_to_8dp():
    a = rb._dualwrite_row_hash("V", "USD", Decimal("1.234567895"))
    b = rb._dualwrite_row_hash("V", "USD", Decimal("1.23456790"))
    assert a == b


# ---------- drift computation ----------

def test_drift_missing_extras_currency():
    source = {"A": ("ZAR", 1), "B": ("USD", 2), "C": ("EUR", 3)}
    mirror = {
        "A": {"currency": "ZAR"},
        "X": {"currency": "GBP"},
        "B": {"currency": "EUR"},  # drift
    }
    missing, extras, drift = rb._drift_check(source, mirror)
    assert missing == ["C"]
    assert extras == ["X"]
    assert drift == ["B"]


def test_drift_empty_when_converged():
    source = {"A": ("ZAR", 1)}
    mirror = {"A": {"currency": "ZAR"}}
    assert rb._drift_check(source, mirror) == ([], [], [])


# ---------- projection (write contract) ----------

def test_project_row_with_bank_leg_active():
    row = rb._project_row("VLT-9", "USD", Decimal("7"), {"VLT-9": "NSREF-1"})
    assert row["bankLegRef"] == "NSREF-1"
    assert row["status"] == "ACTIVE"
    assert row["korenetVaultRef"] == '"public"."Vaults"'
    assert row["sourceRowSha256"] == row["packSha"]
    assert row["sourceRowSha256"] == rb._dualwrite_row_hash("VLT-9", "USD", Decimal("7"))


def test_project_row_without_leg_orphan():
    row = rb._project_row("VLT-9", "USD", Decimal("7"), {})
    assert row["bankLegRef"] is None
    assert row["status"] == "ORPHAN"


# ---------- intent / gate validation ----------

GOOD_ENV = {
    "KORENET_RUNBOOK_ID": "RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001",
    "KORENET_CONFIRMATION_PHRASE": "CONFIRM RUNBOOK EXECUTION: RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001",
}
GOOD_INTENT = {
    "executionIntentObject": {
        "runbookId": "RB-OMEGAFINAL-VAULT-PAIR-BACKFILL-001",
        "requestedAction": "BACKFILL_VAULT_PAIR_MIRROR",
        "verificationOnly": False,
        "movesMoney": False,
        "executeMode": False,
    }
}


@pytest.fixture
def env(monkeypatch):
    for k in list(os.environ):
        if k.startswith("KORENET_"):
            monkeypatch.delenv(k, raising=False)
    for k, v in GOOD_ENV.items():
        monkeypatch.setenv(k, v)
    return monkeypatch


def test_intent_plan_mode_returns_false(env):
    assert rb.validate_intent(dict(GOOD_INTENT)) is False


def test_intent_execute_requires_execute_mode(env):
    params = dict(GOOD_INTENT)
    params["execute"] = True
    params["executionIntentObject"] = dict(GOOD_INTENT["executionIntentObject"], executeMode=True)
    assert rb.validate_intent(params) is True


def test_intent_execute_without_execute_mode_refused(env):
    params = dict(GOOD_INTENT)
    params["execute"] = True
    with pytest.raises(rb.BackfillRefused):
        rb.validate_intent(params)


def test_intent_wrong_phrase_refused(env):
    env.setenv("KORENET_CONFIRMATION_PHRASE", "nope")
    with pytest.raises(rb.BackfillRefused):
        rb.validate_intent(dict(GOOD_INTENT))


def test_intent_wrong_runbook_refused(env):
    env.setenv("KORENET_RUNBOOK_ID", "RB-OTHER")
    with pytest.raises(rb.BackfillRefused):
        rb.validate_intent(dict(GOOD_INTENT))


def test_intent_moves_money_true_refused(env):
    params = dict(GOOD_INTENT)
    params["executionIntentObject"] = dict(GOOD_INTENT["executionIntentObject"], movesMoney=True)
    with pytest.raises(rb.BackfillRefused):
        rb.validate_intent(params)


def test_intent_unknown_keys_refused(env):
    params = dict(GOOD_INTENT)
    params["executionIntentObject"] = dict(GOOD_INTENT["executionIntentObject"], sneak=True)
    with pytest.raises(rb.BackfillRefused):
        rb.validate_intent(params)


def test_intent_missing_object_refused(env):
    with pytest.raises(rb.BackfillRefused):
        rb.validate_intent({})


# ---------- mirror DSN resolution ----------

def test_mirror_dsn_dedicated_wins(env, monkeypatch):
    monkeypatch.setenv("OMEGAFINAL_SQL_CONNECTION_STRING", "Server=x;Database=Y")
    dsn, db = rb._mirror_dsn()
    assert dsn == "Server=x;Database=Y" and db == "KoreNetLedgerDb"


def test_mirror_dsn_rewrite(env, monkeypatch):
    monkeypatch.setattr(
        rb, "_sql_env",
        lambda: type("M", (), {
            "try_sql_connection_string": staticmethod(
                lambda e: "Server=tcp:other,1433;Database=Src;User Id=u;Password=p")
        })(),
    )
    monkeypatch.setenv("OMEGAFINAL_SQL_SERVER", "koresql0001.database.windows.net")
    monkeypatch.setenv("OMEGAFINAL_SQL_DATABASE", "KoreNetLedgerDb")
    dsn, db = rb._mirror_dsn()
    assert "koresql0001.database.windows.net" in dsn
    assert "Database=KoreNetLedgerDb" in dsn
    assert db == "KoreNetLedgerDb"


def test_mirror_dsn_no_source_refused(env, monkeypatch):
    monkeypatch.setattr(
        rb, "_sql_env",
        lambda: type("M", (), {"try_sql_connection_string": staticmethod(lambda e: None)})(),
    )
    with pytest.raises(rb.BackfillRefused):
        rb._mirror_dsn()


# ---------- main() fail-closed behaviour ----------

def _patched(monkeypatch, env, source, mirror_rows, legs=None, params=None, dbname="KoreNetLedgerDb"):
    """Wire fakes into main(); returns (fake_conn, exit_code via run)."""
    env.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params if params is not None else GOOD_INTENT))

    class Cur:
        def __init__(self, conn):
            self.conn = conn
        def execute(self, q, *a):
            self._q = q
            self._a = a
            if "DB_NAME" in q:
                self._res = [(dbname,)]
            elif "omafinal" in q:
                self._res = []
            else:
                self._res = []
            return self
        def fetchall(self):
            return getattr(self, "_res", [])
        def fetchone(self):
            return (getattr(self, "_res", [(None,)]) or [(None,)])[0]

    class Conn:
        def __init__(self):
            self.committed = False
            self.rolled = False
            self.mirror_rows = {r["vaultPairId"]: r for r in mirror_rows}
            self.inserted = []
            self.timeout = 60
        def cursor(self):
            outer = self
            class C(Cur):
                def execute(self, q, *a):
                    if "DB_NAME" in q:
                        self._res = [(dbname,)]
                    elif q.strip().startswith("INSERT"):
                        outer.inserted.append(a)
                    elif "vault_pair" in q:
                        self._res = [
                            (r["vaultPairId"], r["bankLegRef"], r["currency"],
                             r["openingBalance"], r["status"],
                             r["sourceRowSha256"], r["packSha"])
                            for r in outer.mirror_rows.values()
                        ] + [
                            (a[0], a[1], a[3], a[4], a[5], a[6], a[7])
                            for a in outer.inserted
                        ]
                    return self
            return C(self)
        def commit(self): self.committed = True
        def rollback(self): self.rolled = True
        def close(self): pass

    conn = Conn()
    monkeypatch.setattr(rb, "_source_rows", lambda: source)
    monkeypatch.setattr(rb, "_bank_legs", lambda: legs or {})
    monkeypatch.setattr(rb, "_mirror_connect", lambda: conn)
    monkeypatch.setattr(rb, "_resolve_out_dir", lambda: Path(os.environ.get("TMPDIR", "/tmp")))
    return conn


def test_main_plan_mode_no_writes(monkeypatch, env, capsys):
    src = {"A": ("ZAR", Decimal("1")), "B": ("USD", Decimal("2"))}
    conn = _patched(monkeypatch, env, src, [{"vaultPairId": "A", "bankLegRef": "L", "currency": "ZAR",
                    "openingBalance": Decimal("1"), "status": "ACTIVE",
                    "sourceRowSha256": "h", "packSha": "h"}])
    code = rb.main()
    out = capsys.readouterr().out
    assert code == 0
    assert "PLAN_ONLY" in out
    assert conn.committed is False and not conn.inserted


def test_main_execute_inserts_and_commits(monkeypatch, env, capsys):
    src = {"A": ("ZAR", Decimal("1")), "B": ("USD", Decimal("2"))}
    params = dict(GOOD_INTENT)
    params["execute"] = True
    params["executionIntentObject"] = dict(GOOD_INTENT["executionIntentObject"], executeMode=True)
    conn = _patched(monkeypatch, env, src, [{"vaultPairId": "A", "bankLegRef": "L", "currency": "ZAR",
                    "openingBalance": Decimal("1"), "status": "ACTIVE",
                    "sourceRowSha256": "h", "packSha": "h"}], params=params)
    code = rb.main()
    out = capsys.readouterr().out
    assert code == 0 and "BACKFILLED" in out
    assert conn.committed is True
    assert len(conn.inserted) == 1 and conn.inserted[0][0] == "B"


def test_main_already_converged(monkeypatch, env, capsys):
    src = {"A": ("ZAR", Decimal("1"))}
    conn = _patched(monkeypatch, env, src, [{"vaultPairId": "A", "bankLegRef": None, "currency": "ZAR",
                    "openingBalance": Decimal("1"), "status": "ORPHAN",
                    "sourceRowSha256": "h", "packSha": "h"}])
    code = rb.main()
    assert code == 0
    assert "ALREADY_CONVERGED" in capsys.readouterr().out
    assert not conn.inserted


def test_main_extras_refused(monkeypatch, env, capsys):
    src = {"A": ("ZAR", Decimal("1"))}
    conn = _patched(monkeypatch, env, src, [
        {"vaultPairId": "A", "bankLegRef": None, "currency": "ZAR", "openingBalance": Decimal("1"), "status": "ORPHAN", "sourceRowSha256": "h", "packSha": "h"},
        {"vaultPairId": "ZZZ", "bankLegRef": None, "currency": "ZAR", "openingBalance": Decimal("1"), "status": "ORPHAN", "sourceRowSha256": "h", "packSha": "h"},
    ])
    code = rb.main()
    assert code == 2
    assert not conn.inserted and conn.committed is False


def test_main_currency_drift_refused(monkeypatch, env):
    src = {"A": ("ZAR", Decimal("1"))}
    conn = _patched(monkeypatch, env, src, [{"vaultPairId": "A", "bankLegRef": None, "currency": "USD",
                    "openingBalance": Decimal("1"), "status": "ORPHAN",
                    "sourceRowSha256": "h", "packSha": "h"}])
    assert rb.main() == 2 and not conn.inserted


def test_main_allowlist_uncovered_refused(monkeypatch, env):
    src = {"A": ("ZAR", Decimal("1")), "B": ("USD", Decimal("2"))}
    params = dict(GOOD_INTENT)
    params["vaultIds"] = ["A"]  # B is missing but not in the allowlist
    conn = _patched(monkeypatch, env, src, [{"vaultPairId": "A", "bankLegRef": None, "currency": "ZAR",
                    "openingBalance": Decimal("1"), "status": "ORPHAN",
                    "sourceRowSha256": "h", "packSha": "h"}], params=params)
    assert rb.main() == 2 and not conn.inserted



# ---------- mirror connect DSN normalisation ----------

_SQL_ENV_SPEC = importlib.util.spec_from_file_location(
    "_sql_env_mod",
    Path(__file__).resolve().parents[1] / "Scripts" / "_sql_env.py",
)
_sql_env_mod = importlib.util.module_from_spec(_SQL_ENV_SPEC)
_SQL_ENV_SPEC.loader.exec_module(_sql_env_mod)


def test_mirror_connect_normalises_ado_encrypt(env, monkeypatch):
    """The executor pod's canonical DSN is ADO-style (Encrypt=True); ODBC
    Driver 18 rejects boolean Encrypt values — the connstr reaching pyodbc
    must already be Driver-18 valid."""
    monkeypatch.setenv(
        "OMEGAFINAL_SQL_CONNECTION_STRING",
        "Server=tcp:koresql0001.database.windows.net,1433;"
        "Database=KoreNetLedgerDb;"
        "Authentication=Active Directory Service Principal;"
        "User Id=u;Password=p;Encrypt=True;TrustServerCertificate=False;"
        "Connection Timeout=30",
    )
    captured = {}

    class _Cur:
        def execute(self, _q):
            return self

        def fetchone(self):
            return ("KoreNetLedgerDb",)

    class _Conn:
        timeout = 0

        def cursor(self):
            return _Cur()

        def close(self):
            pass

    def _fake_connect(connstr, timeout=None, autocommit=None):
        captured["connstr"] = connstr
        return _Conn()

    fake_pyodbc = type(
        "pyodbc",
        (),
        {
            "connect": staticmethod(_fake_connect),
            "drivers": staticmethod(
                lambda: ["ODBC Driver 18 for SQL Server"]
            ),
        },
    )
    monkeypatch.setitem(sys.modules, "pyodbc", fake_pyodbc)
    monkeypatch.setattr(rb, "_sql_env", lambda: _sql_env_mod)

    conn = rb._mirror_connect()
    connstr = captured["connstr"]
    assert "DRIVER={ODBC Driver 18 for SQL Server}" in connstr
    assert "Encrypt=yes" in connstr
    assert "Encrypt=True" not in connstr
    assert "Encrypt=true" not in connstr.lower() or "Encrypt=yes" in connstr
    assert "Authentication=ActiveDirectoryServicePrincipal" in connstr
    assert "koresql0001.database.windows.net" in connstr
    assert "TrustServerCertificate=no" in connstr
    conn.close()


def test_connect_with_retry_recovers_from_hyt00(monkeypatch):
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise Exception("('HYT00', 'Login timeout expired (0)')")
        return "conn"

    monkeypatch.setattr(rb.time, "sleep", lambda _s: None)
    assert rb._connect_with_retry(flaky, "mirror") == "conn"
    assert len(calls) == 3


def test_connect_with_retry_does_not_retry_other_errors(monkeypatch):
    calls = []

    def boom():
        calls.append(1)
        raise Exception("('28000', 'Login failed for user')")

    monkeypatch.setattr(rb.time, "sleep", lambda _s: None)
    with pytest.raises(Exception):
        rb._connect_with_retry(boom, "mirror")
    assert len(calls) == 1
