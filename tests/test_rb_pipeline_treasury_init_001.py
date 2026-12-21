"""Refusal-path harness for RB-PIPELINE-TREASURY-INIT-001 (no database required).

Every gate and every config check runs before the script opens a connection, so a
case that reaches "KORENET_SQL_CONNECTION_STRING is required" has passed all
validation. That is the assertion for the positive cases; it is not a claim that
the registration itself succeeded, which needs a database.
"""

import json
import os
import subprocess
import sys

RB = "RB-PIPELINE-TREASURY-INIT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RB}"
ACTION = "REGISTER_PIPELINE_TREASURY_VAULTS_ZERO_BALANCE"
INTENT = {"runbookId": RB, "requestedAction": ACTION}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "Scripts", "rb_pipeline_treasury_init_001.py")
REACHED_DB = "KORENET_SQL_CONNECTION_STRING is required"
# Every variable _sql_env resolves a connection string from; all are cleared so
# the harness can never open a real database connection.
SQL_ENV_VARS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
    "SQL_SERVER",
    "SQL_DATABASE",
)

VALID = {"executionIntentObject": INTENT}


def run(params, phrase=PHRASE, runbook_id=RB):
    env = {k: v for k, v in os.environ.items() if k not in SQL_ENV_VARS}
    env.update(
        {
            "KORENET_RUNBOOK_ID": runbook_id,
            "KORENET_CORRELATION_ID": "harness",
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
        }
    )
    proc = subprocess.run(
        [sys.executable, SCRIPT], env=env, capture_output=True, text=True, timeout=120
    )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"status": "NO_JSON", "reason": proc.stdout + proc.stderr}


CASES = [
    (
        "wrong confirmation phrase",
        dict(VALID),
        {"phrase": "CONFIRM RUNBOOK EXECUTION: RB-OTHER"},
        "confirmation phrase mismatch",
    ),
    (
        "runbook id mismatch",
        dict(VALID),
        {"runbook_id": "RB-SOMETHING-ELSE"},
        "runbook id mismatch",
    ),
    ("missing execution intent", {}, {}, "executionIntentObject is required"),
    (
        "intent for another runbook",
        {"executionIntentObject": {"runbookId": "RB-OTHER", "requestedAction": ACTION}},
        {},
        "execution intent mismatch",
    ),
    (
        "intent with another action",
        {
            "executionIntentObject": {
                "runbookId": RB,
                "requestedAction": "FUND_TREASURY",
            }
        },
        {},
        "execution intent mismatch",
    ),
    (
        "balance parameter refused",
        {**VALID, "balance": 500_000_000},
        {},
        "refuses funding or unlock parameters",
    ),
    (
        "amount parameter refused",
        {**VALID, "amount": 500_000_000},
        {},
        "refuses funding or unlock parameters",
    ),
    (
        "hydrate parameter refused",
        {**VALID, "hydrate": True},
        {},
        "refuses funding or unlock parameters",
    ),
    (
        "unlock parameter refused",
        {**VALID, "isLocked": False},
        {},
        "refuses funding or unlock parameters",
    ),
    (
        "daily limit parameter refused",
        {**VALID, "dailyLimit": 500_000_000},
        {},
        "refuses funding or unlock parameters",
    ),
    (
        "per-tx limit parameter refused",
        {**VALID, "perTxLimit": 1},
        {},
        "refuses funding or unlock parameters",
    ),
    (
        "empty currency list",
        {**VALID, "currencies": []},
        {},
        "currencies must be a non-empty list",
    ),
    (
        "currency not a list",
        {**VALID, "currencies": "USD"},
        {},
        "currencies must be a non-empty list",
    ),
    (
        "malformed currency code",
        {**VALID, "currencies": ["DOLLARS"]},
        {},
        "3-letter code",
    ),
    ("numeric currency code", {**VALID, "currencies": ["12 "]}, {}, "3-letter code"),
    ("valid params reach the db step", dict(VALID), {}, REACHED_DB),
    (
        "valid multi-currency reaches the db step",
        {**VALID, "currencies": ["USD", "ZAR", "EUR", "GBP"]},
        {},
        REACHED_DB,
    ),
]


def test_refusal_and_acceptance_paths():
    failures = []
    for name, params, kwargs, expected in CASES:
        result = run(params, **kwargs)
        reason = str(result.get("reason", ""))
        if result.get("status") != "FAILED" or expected not in reason:
            failures.append(
                f"{name}: status={result.get('status')} reason={reason[:200]}"
            )
    assert not failures, "\n".join(failures)


def test_forbidden_parameters_are_refused_before_intent_is_checked():
    """A funding parameter must be refused even when the intent object is absent.

    Checking intent first would let a caller with a malformed intent believe the
    funding argument was the acceptable part of the request.
    """
    result = run({"balance": 500_000_000})
    assert result.get("status") == "FAILED"
    assert "refuses funding or unlock parameters" in str(result.get("reason"))


def test_dry_run_is_the_default_and_execute_is_not_implied():
    """Reaching the database step without `execute` must not imply execution.

    The script opens a read-only session unless execute is exactly True, so the
    contract is that a caller who omits it cannot write.
    """
    source = open(SCRIPT, encoding="utf-8").read()
    assert 'parameters.get("execute") is True' in source
    assert "readonly=not should_execute" in source


def test_script_never_writes_a_non_zero_balance():
    """The insert statements must be literal zeros, not parameters.

    A bound parameter here would make funding reachable by changing a caller
    argument rather than by changing this file.
    """
    source = open(SCRIPT, encoding="utf-8").read()
    assert "VALUES (?, ?, 0, 0, SYSUTCDATETIME())" in source
    assert "?, ?, 0, ?, 0, 0, ?, '[]'" in source


def test_execute_is_refused_while_registry_limits_violate_the_sql_constraint():
    """fabric.Vaults enforces CK_Vault_Limits_Positive; zero registry limits cannot insert.

    The script must refuse before connecting, with the constraint named, rather than
    inventing limits or surfacing a raw database error mid-transaction.
    """
    result = run({**VALID, "execute": True})
    assert result.get("status") == "FAILED"
    assert "CK_Vault_Limits_Positive" in str(result.get("reason"))
    assert set(result.get("nonPositiveLimits", {})) == {
        "dailyLimit",
        "weeklyLimit",
        "perTxLimit",
    }


def test_sql_is_t_sql_for_the_fabric_schema():
    """Statements target SQL Server: fabric schema, no Postgres-only syntax."""
    mod = _module()
    statements = (mod.INSERT_VAULT_SQL, mod.INSERT_BALANCE_SQL)
    source = open(SCRIPT, encoding="utf-8").read()
    for text in (*statements, source):
        assert "ON CONFLICT" not in text
        assert 'dbo."Vaults"' not in text
        assert 'dbo."VaultBalances"' not in text
        assert "ANY(?)" not in text
    assert 'fabric."Vaults"' in mod.INSERT_VAULT_SQL
    assert 'fabric."VaultBalances"' in mod.INSERT_BALANCE_SQL
    assert "isolation_level=" not in source
    assert 'set_isolation_level("SERIALIZABLE")' in source


def test_vault_insert_supplies_a_value_for_every_listed_column():
    """Column list and VALUES row must align, including NOT NULL no-default columns."""
    mod = _module()
    columns = [c.strip() for c in mod.VAULT_COLUMNS.split(",")]
    values_block = mod.INSERT_VAULT_SQL.split("(VALUES (", 1)[1].split("))", 1)[0]
    values = [v.strip() for v in values_block.replace("()", "").split(",")]
    assert len(columns) == len(values) == 31
    for required in (
        '"EncryptedOwnerId"',
        '"CallableInsuranceBondId"',
        '"EnableInfinityFeatures"',
        '"EnableDrawdownManagement"',
        '"EnableImmediateSettlement"',
        '"OwnershipTier"',
        '"OwnershipEvidenceRef"',
    ):
        assert required in columns
    assert values[columns.index('"Balance"')] == "0"
    assert values[columns.index('"IsLocked"')] == "1"
    assert values.count("?") == 13


def test_any_predicate_expands_to_a_parameterised_in_list():
    """ANY($1) is rewritten by _sql_env into IN (?, ...) with one bound value each."""
    sys.path.insert(0, os.path.join(ROOT, "Scripts"))
    from _sql_env import _CompatCursor

    sql, params = _CompatCursor._translate(
        'SELECT "Id" FROM fabric."Vaults" WHERE "Id" = ANY($1)', (["A", "B", "C"],)
    )
    assert sql.endswith('"Id" IN (?, ?, ?)')
    assert params == ("A", "B", "C")


def _module():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "rb_pipeline_treasury_init_001", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_plan_is_built_from_the_real_config_files():
    """Plan generation runs against the committed registry and proposal, not fixtures.

    A fixture would pass while the real registry declared something else.
    """
    mod = _module()
    registry = mod.load_yaml(mod.REGISTRY_PATH, "test")
    proposal = mod.load_yaml(mod.PROPOSAL_PATH, "test")
    plan, context = mod.build_plan(
        registry, proposal, {"currencies": ["USD", "ZAR"]}, "test"
    )

    ids = [entry["vaultId"] for entry in plan]
    assert "KORENET-MASTER-VAULT-001" in ids
    assert "VAULT-PIPELINE-TREASURY-20260805-001" in ids
    assert "VAULT-PIPELINE-TREASURY-20260805-001-ZAR" in ids
    assert len(ids) == len(set(ids))
    assert context["koreId"] == "KORE-PIPELINE-TREASURY-20260805-001"
    assert len(context["registrySha256"]) == 64
    assert len(context["proposalSha256"]) == 64


def test_limits_come_from_the_registry_and_are_currently_zero():
    """Limits must equal what the registry declares.

    The pipeline treasury is declared with movementAllowed=false and zero limits, so
    zero is the correct result today. If someone raises the registry limits this test
    fails and the change is read rather than absorbed silently.
    """
    mod = _module()
    registry = mod.load_yaml(mod.REGISTRY_PATH, "test")
    proposal = mod.load_yaml(mod.PROPOSAL_PATH, "test")
    _, context = mod.build_plan(registry, proposal, {}, "test")
    assert context["movementAllowed"] is False
    assert context["dailyLimit"] == 0
    assert context["weeklyLimit"] == 0
    assert context["perTxLimit"] == 0


def test_non_zero_limit_on_an_immovable_treasury_is_refused():
    """Config that grants headroom to a treasury that may not move funds must fail.

    This is the path by which a config edit alone could hand a vault spend authority.
    """
    mod = _module()
    proposal = mod.load_yaml(mod.PROPOSAL_PATH, "test")
    registry = {
        "masterTreasury": {
            "vaultId": "KORENET-MASTER-VAULT-001",
            "baseCurrency": "USD",
        },
        "treasuryAccounts": [
            {
                "treasuryId": mod.PIPELINE_TREASURY_ID,
                "limits": {"dailyOutflowLimit": 500_000_000, "maximumBalance": 0},
                "mirror": {"movementAllowed": False},
            }
        ],
    }
    try:
        mod.build_plan(registry, proposal, {}, "test")
    except SystemExit as exc:
        assert exc.code == 1
    else:
        raise AssertionError("non-zero limit with movementAllowed=false was accepted")


if __name__ == "__main__":
    test_refusal_and_acceptance_paths()
    test_forbidden_parameters_are_refused_before_intent_is_checked()
    test_dry_run_is_the_default_and_execute_is_not_implied()
    test_script_never_writes_a_non_zero_balance()
    test_execute_is_refused_while_registry_limits_violate_the_sql_constraint()
    test_sql_is_t_sql_for_the_fabric_schema()
    test_vault_insert_supplies_a_value_for_every_listed_column()
    test_any_predicate_expands_to_a_parameterised_in_list()
    test_plan_is_built_from_the_real_config_files()
    test_limits_come_from_the_registry_and_are_currently_zero()
    test_non_zero_limit_on_an_immovable_treasury_is_refused()
    print(f"all {len(CASES) + 10} checks passed")
