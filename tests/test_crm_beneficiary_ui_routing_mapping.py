from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = REPO_ROOT / "services" / "crm-portal" / "templates" / "index.html"


def test_edit_form_routing_prefill_does_not_fallback_to_branch_code() -> None:
    html = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert "value=\"${esc(r.routing_number||'')}\"" in html
    assert "r.routing_number||r.branch_code" not in html


def test_create_and_edit_payload_keep_routing_and_branch_distinct() -> None:
    html = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert "routing_number:routing" in html
    assert "branch_code:branch" in html
    assert "branch_code:routing || branch" not in html


def test_swift_payload_prefers_dedicated_swift_input() -> None:
    html = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert "swift_code:swift || bicInput" in html
    assert "swift_code:bic" not in html
