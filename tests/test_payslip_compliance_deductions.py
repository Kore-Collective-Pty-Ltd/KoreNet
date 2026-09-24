# -*- coding: utf-8 -*-
"""Payslip gross / statutory deductions / net integrity."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CRM = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM))

from kore_collective_payslip import build_payslip_context  # noqa: E402
from payroll_sovereign_policy import compute_payslip_statutory_deductions  # noqa: E402


def test_payslip_shows_gross_minus_paye_equals_net():
    profile = {
        "employee": {
            "employee_id": "EMP-PS-1",
            "full_name": "Payslip Test",
            "salary_usd": 1000.0,
            "currency": "ZAR",
        },
        "benefits": [],
    }
    funding = {
        "jurisdiction": "ZA",
        "employer_of_record": "KORE COLLECTIVE (PTY) LTD",
        "currency": "ZAR",
    }
    rows, summary = compute_payslip_statutory_deductions(profile, funding_vault=funding)
    ctx = build_payslip_context(
        profile,
        funding={"exists": True, **funding},
        pay_run={"statutory_deductions": rows, "compliance_summary": summary},
        statutory_deductions=rows,
    )
    assert "1,000.00" in ctx["net_pay"]
    assert "0.00" in ctx["total_deductions"]
    assert "1,000.00" in ctx["gross_total"]


def test_html_payslip_keeps_benefits_visible_when_earnings_only_show_net(monkeypatch):
    import ast
    import datetime
    import logging
    import types
    from typing import Optional

    import kore_collective_payslip
    import payroll_sovereign_policy

    source = (CRM / "app.py").read_text(encoding="utf-8-sig")
    function = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "_build_payslip_html"
    )
    namespace = {
        "Optional": Optional,
        "log": logging.getLogger(__name__),
        "_kore_repo_root": lambda: REPO,
        "_resolve_payslip_sovereign_registration": lambda employee_id: "TEST-REG",
        "SOVEREIGN_SALARY_PURPOSE_CODE": "SALA",
        "KORE_COLLECTIVE_REGISTRATION": "TEST-REG",
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(CRM / "app.py"), "exec"), namespace)
    from collections import defaultdict

    context = defaultdict(str, {
        "earnings_rows": [{"label": "Net salary (as paid)", "amount": "$1,000.00"}],
        "net_pay": "$1,000.00",
        "gross_total": "$1,000.00",
        "total_deductions": "$0.00",
        "benefits_summary": "Full medical: $500.00 / month\nTravel: $200.00 / month\nHome office: $200.00 / month\nStudy <aid>: $0.00 / month",
    })
    monkeypatch.setattr(kore_collective_payslip, "build_payslip_context", lambda *args, **kwargs: context)
    monkeypatch.setattr(payroll_sovereign_policy, "compute_payslip_statutory_deductions", lambda *args, **kwargs: ([], {}))

    class PortableDateTime(datetime.datetime):
        def strftime(self, format_string):
            return super().strftime(format_string.replace("%-d", "%d"))

    monkeypatch.setitem(sys.modules, "datetime", types.SimpleNamespace(datetime=PortableDateTime))
    html = namespace["_build_payslip_html"](
        {"employee": {"employee_id": "TEST", "currency": "USD"}, "benefits": []},
        funding={"exists": False},
    )
    assert "Full medical: $500.00 / month" in html
    assert "Travel: $200.00 / month" in html
    assert "Home office: $200.00 / month" in html
    assert "Study &lt;aid&gt;: $0.00 / month" in html
    assert "not additional payment or proof of insurer cover" in html
    earnings = html.split("<th>Earnings</th>", 1)[1].split("</table>", 1)[0]
    assert "Full medical" not in earnings
    assert "$1,000.00" in earnings


@pytest.mark.parametrize("extra_benefits", [0, 60])
def test_document_renderers_preserve_informational_benefits(monkeypatch, tmp_path, extra_benefits):
    from collections import defaultdict

    from docx import Document
    from pypdf import PdfReader
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    import kore_collective_payslip as payslip

    summary = "Full medical: $500.00 / month\nTravel: $200.00 / month\nHome office: $200.00 / month\nStudy <aid>: $0.00 / month\nTraining: $2,000.00 / year"
    summary += "".join(
        f"\nSynthetic benefit {index:02d}: Included (non-cash)"
        for index in range(extra_benefits)
    )
    context = defaultdict(str, {
        "employee_name": "Test Employee",
        "employee_id": "TEST",
        "earnings_rows": [{"label": "Net salary (as paid)", "amount": "$1,000.00"}],
        "base_salary": "$1,000.00",
        "net_pay": "$1,000.00",
        "gross_total": "$1,000.00",
        "total_deductions": "$0.00",
        "benefits_summary": summary,
    })
    html = payslip.render_payslip_html(context)
    assert "Study &lt;aid&gt;: $0.00 / month" in html
    assert "Full medical" not in html.split('<div class="section-title">Deductions')[0]

    for renderer in (payslip._populate_payslip_template_body, payslip._apply_mandate_template_body):
        document = Document()
        document.add_paragraph("PAYSLIP")
        renderer(document, context)
        path = tmp_path / f"{renderer.__name__}.docx"
        document.save(path)
        reopened = Document(path)
        paragraphs = "\n".join(paragraph.text for paragraph in reopened.paragraphs)
        assert summary in paragraphs
        assert "not additional payment or proof of insurer cover" in paragraphs
        for table in reopened.tables:
            assert "Full medical" not in "\n".join(cell.text for row in table.rows for cell in row.cells)

    rendered_paragraphs = []
    original_build = SimpleDocTemplate.build

    def capture_build(document, flowables, *args, **kwargs):
        rendered_paragraphs.extend(item.getPlainText() for item in flowables if isinstance(item, Paragraph))
        return original_build(document, flowables, *args, **kwargs)

    monkeypatch.setattr(payslip, "build_payslip_context", lambda *args, **kwargs: context)
    monkeypatch.setattr(SimpleDocTemplate, "build", capture_build)
    output = tmp_path / "benefits.pdf"
    assert payslip.generate_payslip_pdf_reportlab(output, {}) == output
    assert output.read_bytes().startswith(b"%PDF")
    pdf = PdfReader(output)
    pdf_text = "\n".join(page.extract_text() for page in pdf.pages)
    if extra_benefits:
        assert len(pdf.pages) > 1
    for line in summary.splitlines():
        assert line in rendered_paragraphs
        assert line in pdf_text
    assert "not additional payment or proof of insurer cover" in pdf_text
    assert context["net_pay"] == "$1,000.00"


def test_real_profile_benefits_remain_informational_in_net_pay_mode(monkeypatch):
    from copy import deepcopy

    from kore_collective_payslip import render_payslip_html

    monkeypatch.delenv("KORENET_PAYROLL_AMOUNTS_ARE_USD", raising=False)
    monkeypatch.setenv("KORENET_PAYROLL_PAYSLIP_WITHHOLD_AT_SOURCE", "false")
    profile = {
        "employee": {
            "employee_id": "TEST-BENEFITS",
            "full_name": "Test Employee",
            "salary_usd": 1000,
            "currency": "USD",
        },
        "benefits": [
            {"name": "Full medical", "value_type": "FIXED_MONTHLY", "effective_value_usd": 500},
            {"name": "Travel", "value_type": "FIXED_MONTHLY", "effective_value_usd": 200},
            {"name": "Home office", "value_type": "FIXED_MONTHLY", "effective_value_usd": 200},
            {"name": "Study <aid>", "value_type": "FIXED_MONTHLY", "effective_value_usd": 0},
            {"name": "Training", "value_type": "ANNUAL_LUMP", "effective_value_usd": 2000},
            {"name": "Medical service", "value_type": "SERVICE"},
        ],
    }
    original = deepcopy(profile)
    arguments = {
        "funding": {"exists": True, "currency": "USD", "jurisdiction": "ZA"},
        "pay_run": {"period_label": "TEST PERIOD", "tax_jurisdiction": "ZA"},
        "statutory_deductions": [],
    }
    context = build_payslip_context(profile, **arguments)
    baseline = build_payslip_context({**profile, "benefits": []}, **arguments)
    for field in ("net_pay", "gross_total", "total_deductions", "earnings_rows"):
        assert context[field] == baseline[field]
    assert profile == original
    html = render_payslip_html(context)
    benefits_section = html.split('<div class="section-title">Enrolled benefits</div>', 1)[1]
    for name in ("Full medical", "Travel", "Home office", "Study &lt;aid&gt;", "Training", "Medical service"):
        assert name in benefits_section
    training = next(line for line in context["benefits_summary"].splitlines() if line.startswith("Training:"))
    study = next(line for line in context["benefits_summary"].splitlines() if line.startswith("Study <aid>:"))
    assert "year" in training
    assert "2,000.00" in training
    assert "0.00" in study
    assert "Included (non-cash)" in context["benefits_summary"]
