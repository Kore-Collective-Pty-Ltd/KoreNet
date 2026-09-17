"""A beneficiary save must not discard beneficial ownership.

The edit form collects `f-holder`, so the payload has to carry it, and the
handler must not null the stored value when a caller omits it.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

# Loaded by explicit path: several same-named test modules exist in this repo.
_HARNESS_PATH = Path(__file__).resolve().parent / "test_crm_beneficiary_api_runtime.py"
_spec = importlib.util.spec_from_file_location("crm_beneficiary_holder_harness", _HARNESS_PATH)
assert _spec is not None and _spec.loader is not None
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)

TEMPLATE = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "crm-portal"
    / "templates"
    / "index.html"
)


def _put(monkeypatch, payload):
    module = harness._load_crm_module(monkeypatch)
    conn = harness.FakeConn(fetchrow_results=[{"id": "11111111-1111-4111-8111-111111111111"}])
    client, headers = harness._build_client(module, conn)
    response = client.put("/api/beneficiaries/BEN-1", json=payload, headers=headers)
    return response, conn


def test_omitted_beneficial_holder_is_preserved_not_nulled(monkeypatch):
    response, conn = _put(monkeypatch, {"name": "Acme Ltd", "bic": "ABCDZAJJ"})

    assert response.status_code == 200
    statement, _ = conn.execute_calls[-1]
    assert "beneficial_holder=COALESCE($18, beneficial_holder)" in statement, (
        "an omitted beneficial_holder would overwrite stored beneficial ownership"
    )


def test_supplied_beneficial_holder_is_still_written(monkeypatch):
    response, conn = _put(
        monkeypatch,
        {"name": "Acme Ltd", "bic": "ABCDZAJJ", "beneficial_holder": "Jane Doe"},
    )

    assert response.status_code == 200
    _, args = conn.execute_calls[-1]
    assert "Jane Doe" in args


def test_edit_form_submits_the_beneficial_holder_input():
    text = TEMPLATE.read_text(encoding="utf-8")

    assert 'id="f-holder"' in text, "edit form no longer collects the beneficial holder"
    # Anchored on the PUT itself: a looser pattern runs past viewBeneficiary into
    # the create payload and asserts against the wrong call.
    save = re.search(
        r"api\(`/beneficiaries/\$\{benId\}`,\s*\{method:'PUT'.*?\}\)\}\);", text, re.S
    )
    assert save is not None, "beneficiary PUT payload not found"
    assert "beneficial_holder:v('f-holder')" in save.group(0), (
        "form collects f-holder but the save payload drops it"
    )
def test_create_form_submits_the_beneficial_holder_input():
    text = TEMPLATE.read_text(encoding="utf-8")

    create = re.search(
        r"api\('/beneficiaries',\s*\{method:'POST'.*?\}\)\}\);", text, re.S
    )
    assert create is not None, "beneficiary POST payload not found"
    assert "beneficial_holder:v('f-holder')" in create.group(0), (
        "create form collects f-holder but the POST payload drops it"
    )
