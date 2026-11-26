from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRM_ROOT = REPO_ROOT / "services" / "crm-portal"
APP_PATH = CRM_ROOT / "app.py"
TEMPLATE_PATH = CRM_ROOT / "templates" / "index.html"
SCHEMA_PATH = CRM_ROOT / "migrations" / "001_main_sqlserver.sql"
CATALOG_PATH = CRM_ROOT / "main_pool_catalog.json"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _catalog_sql(plan_id: str) -> str:
    return json.loads(_read(CATALOG_PATH))[plan_id]["sql"]


def _call_site(app_src: str, plan_id: str) -> str:
    start = app_src.index(f'"{plan_id}"')
    return app_src[start : app_src.index("\n            )", start)]


def test_beneficiary_schema_includes_swift_and_routing_columns() -> None:
    schema = _read(SCHEMA_PATH)
    start = schema.index("CREATE TABLE crm.[crm_beneficiaries] (")
    table = schema[start : schema.index(");", start)]

    assert re.search(r"^\s*swift_code NVARCHAR\(", table, re.MULTILINE)
    assert re.search(r"^\s*routing_number NVARCHAR\(", table, re.MULTILINE)


def test_beneficiary_create_persists_swift_and_routing() -> None:
    app_src = _read(APP_PATH)

    assert 'swift_code = (body.get("swift_code") or bic).strip().upper()' in app_src
    assert "bic_value = bic or swift_code" in app_src

    insert = _catalog_sql("CRM_3945")
    assert insert.startswith(
        "INSERT INTO crm.crm_beneficiaries (beneficiary_id, contact_id, name, "
        "account_number, bic, swift_code, bank_name, routing_number, branch_code, "
        "beneficiary_type, status, country, currency,"
    )
    call = _call_site(app_src, "CRM_3945")
    ordered = [
        "bic_value,",
        "swift_code or None,",
        'body.get("bank_name", ""),',
        'body.get("routing_number"),',
    ]
    positions = [call.index(item) for item in ordered]
    assert positions == sorted(positions)


def test_beneficiary_update_paths_handle_swift_and_routing() -> None:
    app_src = _read(APP_PATH)

    # PATCH allowlist + validation
    assert 'if "swift_code" in body:' in app_src
    assert '"swift_code",' in app_src
    assert '"routing_number",' in app_src

    # PUT persistence
    assert 'swift_code = (data.get("swift_code") or bic).strip().upper()' in app_src
    update = _catalog_sql("CRM_15107")
    assert "swift_code = __crm_parameter_4__" in update
    assert "routing_number = __crm_parameter_6__" in update
    call = _call_site(app_src, "CRM_15107")
    ordered = [
        'data.get("name"),',
        'data.get("account_number"),',
        "bic_value,",
        "swift_code or None,",
        'data.get("bank_name"),',
        'data.get("routing_number"),',
    ]
    positions = [call.index(item) for item in ordered]
    assert positions == sorted(positions)


def test_beneficiary_export_and_search_include_new_fields() -> None:
    app_src = _read(APP_PATH)

    assert "OR b.swift_code ILIKE" in app_src
    assert "OR b.routing_number ILIKE" in app_src
    assert '"swift_code",' in app_src
    assert '"routing_number",' in app_src


def test_beneficiary_ui_payload_keeps_branch_code_separate_from_routing() -> None:
    html = _read(TEMPLATE_PATH)

    assert "<label>Routing Number</label>" in html
    assert "<label>SWIFT Code</label>" in html
    assert "swift_code:swift || bicInput" in html
    assert "routing_number:routing" in html
    assert "branch_code:branch" in html
    assert "value=\"${esc(r.routing_number||'')}\"" in html
    assert "r.routing_number||r.branch_code" not in html
    assert "branch_code:routing || branch" not in html
