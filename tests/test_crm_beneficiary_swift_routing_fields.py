from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = REPO_ROOT / "services" / "crm-portal" / "app.py"
TEMPLATE_PATH = REPO_ROOT / "services" / "crm-portal" / "templates" / "index.html"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_beneficiary_schema_includes_swift_and_routing_columns() -> None:
    app_src = _read(APP_PATH)

    assert "swift_code              TEXT" in app_src
    assert "routing_number          TEXT" in app_src
    assert "ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS swift_code TEXT;" in app_src
    assert "ALTER TABLE crm_beneficiaries ADD COLUMN IF NOT EXISTS routing_number TEXT;" in app_src


def test_beneficiary_create_persists_swift_and_routing() -> None:
    app_src = _read(APP_PATH)

    assert "swift_code = (body.get(\"swift_code\") or bic).strip().upper()" in app_src
    assert "bic_value = bic or swift_code" in app_src
    assert "(beneficiary_id, contact_id, name, account_number, bic, swift_code, bank_name," in app_src
    assert "routing_number, branch_code, beneficiary_type, status, country, currency," in app_src


def test_beneficiary_update_paths_handle_swift_and_routing() -> None:
    app_src = _read(APP_PATH)

    # PATCH allowlist + validation
    assert 'if "swift_code" in body:' in app_src
    assert '"swift_code",' in app_src
    assert '"routing_number",' in app_src

    # PUT persistence
    assert "swift_code = (data.get(\"swift_code\") or bic).strip().upper()" in app_src
    assert "routing_number=$6" in app_src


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
