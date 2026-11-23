import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO_ROOT / "services" / "crm-portal"


def _crm_table_ddl(table: str) -> str:
    """Column block of a CRM table in the SQL Server baseline migration."""
    schema = (CRM_PORTAL / "migrations" / "001_main_sqlserver.sql").read_text(
        encoding="utf-8"
    )
    match = re.search(rf"CREATE TABLE crm\.\[{table}\] \((.*?)\n\);", schema, re.DOTALL)
    assert match, f"crm.{table} missing from 001_main_sqlserver.sql"
    return match.group(1)


def _crm_plans(app_source: str, prefix: str) -> list[str]:
    """SQL of authored catalog plans starting with prefix that app.py binds."""
    catalog = json.loads(
        (CRM_PORTAL / "main_pool_catalog.json").read_text(encoding="utf-8")
    )
    return [
        plan["sql"]
        for plan_id, plan in catalog.items()
        if plan["sql"].startswith(prefix) and f'"{plan_id}"' in app_source
    ]


def test_ncd_capture_and_edit_keep_owner_separate_from_beneficiary():
    app_source = (REPO_ROOT / "services" / "ncd-portal" / "app.py").read_text(
        encoding="utf-8"
    )
    registry_source = (
        REPO_ROOT / "services" / "ncd-portal" / "identifier_registry.py"
    ).read_text(encoding="utf-8")
    pdf_source = (
        REPO_ROOT / "services" / "ncd-portal" / "ncd_final_pack_pdf.py"
    ).read_text(encoding="utf-8")

    assert 'name="owner_name"' in app_source
    assert 'name="beneficiary_name"' in app_source
    assert "_editInp('owner_name', 'Legal Owner Name'" in app_source
    assert "_editInp('beneficiary_name', 'Beneficiary Name'" in app_source
    assert '"owner_name": owner_name' in app_source
    assert '"beneficiary_name": beneficiary_name' in app_source
    assert '"owner_name": metadata.get("owner_name")' in registry_source
    assert '"beneficiary_name": metadata.get("beneficiary_name")' in registry_source
    assert '["Owner:", owner_name]' in pdf_source
    assert '["Beneficiary:", ben_name]' in pdf_source


def test_crm_capture_and_edit_keep_owner_separate_from_beneficiary():
    app_source = (REPO_ROOT / "services" / "crm-portal" / "app.py").read_text(
        encoding="utf-8"
    )
    html_source = (
        REPO_ROOT / "services" / "crm-portal" / "templates" / "index.html"
    ).read_text(encoding="utf-8")

    instruments = _crm_table_ddl("crm_instruments")
    assert "owner_id UNIQUEIDENTIFIER," in instruments
    assert "beneficiary_id UNIQUEIDENTIFIER," in instruments
    assert any(
        "issuer_entity_id, owner_id, beneficiary_id," in sql
        for sql in _crm_plans(app_source, "INSERT INTO crm.crm_instruments")
    )
    assert any(
        "owner_id = __crm_parameter_3__, beneficiary_id = __crm_parameter_4__" in sql
        for sql in _crm_plans(app_source, "UPDATE crm.crm_instruments")
    )
    assert '("Owner", parties["owner_name"]' in app_source
    assert '("Beneficiary", parties["beneficiary_name"]' in app_source
    assert 'id="f-ownerid"' in html_source
    assert 'id="f-benid"' in html_source
    assert "owner_id:ownerid, beneficiary_id:benid" in html_source
    assert "owner_id:v('f-ownerid'), beneficiary_id:v('f-benid')" in html_source


def test_crypto_capture_uses_real_sources_and_optional_from_address():
    app_source = (REPO_ROOT / "services" / "crm-portal" / "app.py").read_text(
        encoding="utf-8"
    )
    html_source = (
        REPO_ROOT / "services" / "crm-portal" / "templates" / "index.html"
    ).read_text(encoding="utf-8")
    ncd_source = (REPO_ROOT / "services" / "ncd-portal" / "app.py").read_text(
        encoding="utf-8"
    )

    assert "from_address NVARCHAR(MAX)," in _crm_table_ddl("crm_crypto_transactions")
    assert 'str(data.get("from_address") or "").strip() or None' in app_source
    assert 'asset_selection.split(":", 1)[0]' in app_source
    assert 'id="f-txsource"' in html_source
    assert 'id="f-txfrom"' in html_source
    assert "api('/wallets?limit=500')" in html_source
    assert "api('/vaults?limit=500')" in html_source
    assert "from_address:v('f-txfrom')||null" in html_source
    assert 'request.args.get("include_archived", "true")' in app_source
    assert "window._insShowArchive = true" in html_source
    assert "var _showArchive = true" in ncd_source
    assert (
        "if ((m.status || '').toUpperCase() === 'HIDDEN') return false"
        not in ncd_source
    )
