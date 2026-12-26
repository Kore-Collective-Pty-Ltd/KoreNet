import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pool_converter", ROOT / "tools" / "convert_pool_queries.py")
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


def test_repeated_parameter_and_pagination_bind_order():
    sql, order, arrays = converter.compile_sql("SELECT * FROM t WHERE x=$2 OR y=$2 ORDER BY id LIMIT $1 OFFSET $3")
    assert order == (1, 1, 2, 0)
    assert arrays == ()
    assert "$" not in sql


def test_bound_array_is_json_membership():
    sql, order, arrays = converter.compile_sql("SELECT * FROM t WHERE id=ANY($1::text[])")
    assert "OPENJSON(?)" in sql
    assert order == (0,)
    assert arrays == (0,)
    assert "dbo.OPENJSON" not in sql


def test_json_parameters_use_unbounded_unicode():
    sql, order, arrays = converter.compile_sql("INSERT INTO crm_case_events (meta) VALUES ($1::jsonb)")
    assert "NVARCHAR(MAX)" in sql
    assert "JSONB" not in sql
    assert order == (0,)
    assert arrays == ()


def test_upsert_authored_merge_and_output():
    sql, order, arrays = converter.compile_sql("INSERT INTO t (id, amount) VALUES ($1,$2) ON CONFLICT (id) DO UPDATE SET amount=EXCLUDED.amount RETURNING *")
    assert "WITH (HOLDLOCK)" in sql
    assert "OUTPUT inserted.*" in sql
    assert "amount = crm_source.amount" in sql
    assert order == (0, 1)


def test_merge_values_use_bits_not_predicates_and_utc_clock():
    sql, order, arrays = converter.compile_sql("INSERT INTO t (id, enabled, primary_flag, updated_at) VALUES ($1, TRUE, NOT $2, NOW() AT TIME ZONE 'utc') ON CONFLICT (id) DO NOTHING")
    assert "(1 = 1)" not in sql
    assert "CASE WHEN ? = 0 THEN 1 ELSE 0 END" in sql
    assert "SYSUTCDATETIME()" in sql
    assert order == (0, 1)