"""D4 (owner-approved): the CRM PNR go-live anchor lives in crm.crm_pnr_go_live_anchor."""

import asyncio
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

LEGACY = "crm_pnr_go_live_state"
ANCHOR = "crm_pnr_go_live_anchor"


def _sql_lines(path):
    return [line for line in (ROOT / path).read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("--")]


def test_physical_mapping_is_single_and_explicit():
    from main_schema import PHYSICAL_TABLES, physical_table

    assert PHYSICAL_TABLES == {LEGACY: ANCHOR}
    assert physical_table("crm_payments") == "crm_payments"


def test_catalog_pnr_plans_use_anchor_and_never_the_legacy_table():
    from main_pool_queries import CATALOG

    for key in ("CRM_7558", "CRM_7591", "CRM_7607"):
        assert f"crm.{ANCHOR}" in CATALOG[key]["sql"]
    assert not [key for key, plan in CATALOG.items() if LEGACY in json.dumps(plan)]


def test_schema_binding_renames_only_the_exact_table():
    from main_overrides import bind_main_schema

    assert bind_main_schema(f"SELECT * FROM dbo.{LEGACY}") == f"SELECT * FROM crm.{ANCHOR}"
    assert bind_main_schema(f"SELECT * FROM crm.[{LEGACY}]") == f"SELECT * FROM crm.[{ANCHOR}]"
    assert bind_main_schema(f"SELECT * FROM crm.{LEGACY}_history") == f"SELECT * FROM crm.{LEGACY}_history"


def test_startup_probe_targets_anchor():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert f'SELECT TOP (0) id FROM crm.{ANCHOR}' in source
    assert LEGACY not in source


def test_migrations_create_anchor_and_never_touch_legacy_table():
    for path in ("migrations/001_main_sqlserver.sql", "migrations/004_crm_pnr_go_live_anchor.sql"):
        statements = "\n".join(_sql_lines(path))
        assert f"CREATE TABLE crm.[{ANCHOR}]" in statements
        assert LEGACY not in statements
    production = "\n".join(_sql_lines("migrations/004_crm_pnr_go_live_anchor.sql"))
    assert re.search(r"COL_LENGTH\(N'crm\.crm_card_fund_settlements', N'apo_visible_at'\) IS NULL", production)
    assert production.index("THROW") < production.index("CREATE TABLE")
    assert not re.search(r"\b(DROP|ALTER|DELETE|UPDATE|TRUNCATE)\b", production, re.I)


def test_validator_requires_anchor_shape_and_ignores_legacy_table():
    from main_schema import require_main_schema
    from test_sqlserver_store import _SchemaPool, _schema_rows

    rows = _schema_rows("datetime2", 6)
    legacy = [{"schema_name": "crm", "table_name": LEGACY, "column_name": c, "type_name": t, "precision": 0, "scale": 0}
              for c, t in (("id", "uniqueidentifier"), ("state", "nvarchar"), ("kill_switch_armed", "bit"))]
    asyncio.run(require_main_schema(_SchemaPool(rows + legacy)))
    without_anchor = [row for row in rows if row["table_name"] != ANCHOR] + legacy
    with pytest.raises(RuntimeError, match=f"missing crm.{ANCHOR}.id"):
        asyncio.run(require_main_schema(_SchemaPool(without_anchor)))


def test_parity_reads_anchor_for_the_logical_contract_table():
    import crm_parity

    assert crm_parity.physical_table(LEGACY) == ANCHOR
