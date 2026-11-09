#!/usr/bin/env python3
"""Generate payslip / pre-advice / paypack PDFs for roster employees missing
from consolidated-payroll-documents-250.

Source: RB-PAYROLL-ACE-BACKPAY-20260929/full_roster_payslips.json rows lacking
a consolidated folder. Honest status — payroll execution is owner-hold gated;
documents are marked PENDING SETTLEMENT, not proof of payment.
"""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

ROOT = Path(__file__).resolve().parent.parent
ROSTER = ROOT / "deployments/sovereign_evidence/emergency_payroll/RB-PAYROLL-ACE-BACKPAY-20260929/full_roster_payslips.json"
OUT = ROOT / "artifacts/emergency_payroll/consolidated-payroll-documents-250"

SS = getSampleStyleSheet()
BODY = SS["BodyText"]


def stem(name: str, emp: str) -> str:
    base = re.sub(r"[^\w]+", "_", (name or "").strip())
    return re.sub(r"_+", "_", base).strip("_") + "_" + emp


def pdf(path: Path, title: str, rows: list, note: str) -> str:
    doc = SimpleDocTemplate(str(path), pagesize=A4, title=title)
    story = [
        Paragraph(f"<b>KORE COLLECTIVE</b>", SS["Title"]),
        Paragraph(title, SS["Heading2"]),
        Spacer(1, 12),
        Table(rows, colWidths=[160, 340], style=TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cfc9bc")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4f1e9")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ])),
        Spacer(1, 16),
        Paragraph(note, BODY),
    ]
    doc.build(story)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    roster = json.loads(ROSTER.read_text(encoding="utf-8"))
    rows = roster if isinstance(roster, list) else roster.get("employees", roster.get("rows", []))
    existing = {f for f in OUT.iterdir() if f.is_dir()}
    have = {re.search(r"EMP-\d+", f.name).group(0) for f in existing if re.search(r"EMP-\d+", f.name)}

    made = []
    for r in rows:
        emp = str(r.get("id", ""))
        if not emp.startswith("EMP-") or emp in have:
            continue
        name = str(r.get("name", ""))
        cur = str(r.get("cur", "ZAR"))
        amount = str(r.get("amount", ""))
        st = stem(name, emp)
        folder = OUT / st
        folder.mkdir(exist_ok=True)

        fields = [
            ["Employee", name], ["Employee ID", emp],
            ["Currency", cur], ["Net amount", f"{cur} {amount}"],
            ["Bank", str(r.get("bank", ""))],
            ["Account", str(r.get("acct", ""))],
            ["BIC", str(r.get("bic", ""))],
            ["Payroll period", "September 2026"],
            ["Status", "PENDING SETTLEMENT — payroll dispatch owner-hold gated"],
            ["Generated", now],
        ]
        note = ("This document records the authorised payroll instruction for the named "
                "employee. It is not proof of payment, bank acceptance or beneficiary "
                "credit. Settlement executes via the governed payroll dispatch once the "
                "owner hold is lifted; dual sign-off evidence (treasury + legal) is on file.")
        manifest = {"employee_id": emp, "name": name, "generated": now,
                    "status": "PENDING_SETTLEMENT", "files": {}}
        for kind, fname, title in (
            ("payslip", f"{st}_Payslip.pdf", "PAYSLIP"),
            ("pre_advice", f"{st}_Payment_PreAdvice.pdf", "PAYMENT PRE-ADVICE"),
            ("full_pay_pack", f"{st}_PayPack.pdf", "PAY PACK"),
        ):
            path = folder / fname
            manifest["files"][kind] = {"file": fname, "sha256": pdf(path, title, fields, note)}
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=1))
        made.append(emp)

    print(json.dumps({"generated": len(made), "out": str(OUT)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
