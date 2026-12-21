#!/usr/bin/env python3
"""Generate the controlled requested-identity directory as JSON and PDF."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE = REPO_ROOT / "_all_employees_extracted.json"
OUTPUT_DIR = REPO_ROOT / "artifacts" / "identity-directory" / "2026-07-11"

REQUESTED_EMAILS = {
    "brett.riley@korenet.cloud",
    "bryan@korenet.cloud",
    "buddyf@korenet.cloud",
    "erwin.mulde@korenet.cloud",
    "francis.hendrika.can.heerden@korenet.cloud",
    "guy@korenet.cloud",
    "millicent@korenet.cloud",
    "phillip@korenet.cloud",
    "sandra.coetzee@korenet.cloud",
    "tina.sutcliffe@korenet.cloud",
    "zaheer@korenet.cloud",
}

CANONICAL_NAMES = {
    "guy@korenet.cloud": "Guy R Vandal",
    "millicent@korenet.cloud": "Millicent E Bozeman",
}

ADDITIONAL_IDENTITIES = [
    {
        "name": "Kate Maiden",
        "email": "katemaiden10@gmail.com",
        "username": None,
        "recordId": "EMP-484172",
        "identityType": "WORKFORCE_ROSTER",
        "status": "DOMAIN_ACCOUNT_NOT_ASSIGNED",
    },
    {
        "name": "Luke Maiden",
        "email": "lukemaiden06@gmail.com",
        "username": None,
        "recordId": "EMP-163941",
        "identityType": "WORKFORCE_ROSTER",
        "status": "DOMAIN_ACCOUNT_NOT_ASSIGNED",
    },
    {
        "name": "Zaayed al Hassan",
        "email": None,
        "username": None,
        "recordId": None,
        "identityType": "CANDIDATE",
        "status": "PENDING_IDENTITY_PROOFING",
    },
    {
        "name": "Benjii Prime",
        "email": None,
        "username": "benjii-prime",
        "recordId": "0f9e7c3a-5b1d-4e28-9a6f-2c8d4b7e1a35",
        "identityType": "FLEET_SERVICE_IDENTITY",
        "status": "REGISTERED",
        "lickKeyVault": "koreconfigsa",
        "lickKeyReference": "agents/benjii-prime/lick-hmac-key",
    },
    {
        "name": "Green Mamba",
        "email": None,
        "username": None,
        "recordId": None,
        "identityType": "CANDIDATE_SERVICE_IDENTITY",
        "status": "PENDING_IDENTITY_PROOFING",
    },
    {
        "name": "Superman",
        "displayName": "Dan",
        "email": "superman@korenet.cloud",
        "username": "superman",
        "recordId": "PRODUCTION-USERS-REGISTRY-4",
        "identityType": "PRODUCTION_SERVICE_IDENTITY",
        "status": "REGISTERED_ACTIVE",
        "lickSignatureId": "LICK-SUPERMAN",
        "lickSignatureStatus": "ROTATION_REQUIRED_NOT_ACTIVE",
        "lickKeyVault": "koreconfigsa",
        "lickKeyReference": "identities-superman-lick-hmac-key",
        "lickKeyStatus": "ROTATION_REQUIRED_NOT_ACTIVE",
    },
]


def load_identities() -> list[dict[str, Any]]:
    roster = json.loads(SOURCE.read_text(encoding="utf-8"))
    by_email: dict[str, dict[str, Any]] = {}
    for row in roster:
        email = str(row.get("email") or "").lower()
        if email not in REQUESTED_EMAILS or email in by_email:
            continue
        by_email[email] = {
            "name": CANONICAL_NAMES.get(email, row["full_name"]),
            "email": email,
            "username": email.removesuffix("@korenet.cloud"),
            "recordId": row["employee_id"],
            "identityType": "WORKFORCE_DOMAIN_ROSTER",
            "status": "ROSTER_VERIFIED",
        }

    missing = REQUESTED_EMAILS - by_email.keys()
    if missing:
        raise ValueError(f"Requested roster identities missing: {sorted(missing)}")

    identities = list(by_email.values()) + [dict(row) for row in ADDITIONAL_IDENTITIES]
    for identity in identities:
        identity.update(
            {
                "phone": "NOT_VERIFIED",
                "koreId": "NOT_VERIFIED",
                "lickSignature": "GENERATED_PER_SIGNED_REQUEST"
                if identity["status"]
                in {"ROSTER_VERIFIED", "REGISTERED", "REGISTERED_ACTIVE"}
                else "NOT_ISSUED",
                "lickSignatureId": identity.get(
                    "lickSignatureId", "NOT_VERIFIED"
                ),
                "lickSignatureStatus": identity.get(
                    "lickSignatureStatus", "NOT_VERIFIED"
                ),
                "lickKeyVault": identity.get("lickKeyVault", "NOT_VERIFIED"),
                "lickKeyReference": identity.get("lickKeyReference", "NOT_VERIFIED"),
                "lickKeyStatus": identity.get("lickKeyStatus", "NOT_VERIFIED"),
                "passportStatus": "NOT_VERIFIED",
                "biometricStatus": "NOT_VERIFIED"
                if identity["identityType"].startswith("WORKFORCE")
                else "NOT_APPLICABLE_OR_NOT_ENROLLED",
                "esimStatus": "NOT_PROVISIONED"
                if identity["status"]
                in {"ROSTER_VERIFIED", "REGISTERED", "REGISTERED_ACTIVE"}
                else "NOT_PROVISIONABLE",
                "requiredLifecycle": {
                    "koreId": "REQUIRED",
                    "passport": "REQUIRED",
                    "biometrics": "REQUIRED_FOR_HUMAN_IDENTITIES"
                    if identity["identityType"].startswith("WORKFORCE")
                    or identity["identityType"] == "CANDIDATE"
                    else "NOT_APPLICABLE_UNLESS_HUMAN_OPERATOR_BOUND",
                    "esim": "REQUIRED",
                },
            }
        )
    return sorted(identities, key=lambda item: item["name"].casefold())


def write_json(path: Path, identities: list[dict[str, Any]], generated_at: str) -> None:
    payload = {
        "classification": "LEGAL_REVIEW_CONTROLLED",
        "generatedAtUtc": generated_at,
        "source": "_all_employees_extracted.json and infra/agent-registry/agents.yaml",
        "securityNotice": "No LICK key material, biometric payload, or passport number is included.",
        "count": len(identities),
        "identities": identities,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _cell(value: Any, style: ParagraphStyle) -> Paragraph:
    text = "-" if value is None else str(value)
    return Paragraph(text.replace("&", "&amp;"), style)


def write_pdf(path: Path, identities: list[dict[str, Any]], generated_at: str) -> None:
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "DirectoryTitle",
        parent=styles["Heading1"],
        fontSize=16,
        leading=19,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0f315c"),
    )
    subtitle = ParagraphStyle(
        "DirectorySubtitle",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#64748b"),
    )
    cell = ParagraphStyle("DirectoryCell", parent=styles["Normal"], fontSize=6.5, leading=8)
    header = ParagraphStyle(
        "DirectoryHeader", parent=cell, textColor=colors.white, alignment=TA_CENTER
    )
    doc = SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        leftMargin=9 * mm,
        rightMargin=9 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )
    columns = [
        ("Name", "name", 31),
        ("Email / username", "email", 38),
        ("Type / status", "identityType", 31),
        ("KoreID", "koreId", 23),
        ("LICK signature", "lickSignature", 31),
        ("LICK key vault / reference", "lickKeyReference", 44),
        ("Passport", "passportStatus", 22),
        ("Biometrics", "biometricStatus", 28),
        ("eSIM", "esimStatus", 23),
    ]
    data = [[_cell(label, header) for label, _, _ in columns]]
    for identity in identities:
        row: list[Paragraph] = []
        for _, key, _ in columns:
            value = identity.get(key)
            if key == "email":
                value = identity.get("email") or identity.get("username")
            elif key == "identityType":
                value = f"{identity['identityType']} / {identity['status']}"
            elif key == "lickSignature":
                value = (
                    f"{identity['lickSignatureId']} / "
                    f"{identity['lickSignatureStatus']}"
                )
            elif key == "lickKeyReference":
                value = (
                    f"{identity['lickKeyVault']} / {identity['lickKeyReference']} / "
                    f"{identity['lickKeyStatus']}"
                )
            row.append(_cell(value, cell))
        data.append(row)

    table = Table(data, colWidths=[width * mm for _, _, width in columns], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f315c")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d6dee8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story = [
        Paragraph("<b>KORE COLLECTIVE</b>", title),
        Paragraph("CONTROLLED IDENTITY DIRECTORY", title),
        Paragraph(
            f"Legal review copy | Generated {generated_at} | No secret or biometric payloads",
            subtitle,
        ),
        Spacer(1, 6),
        table,
        Spacer(1, 6),
        Paragraph(
            "Status values report verified metadata only. NOT_VERIFIED is not proof of absence. "
            "Live provisioning requires approved runbooks and identity proofing.",
            subtitle,
        ),
    ]
    doc.build(story)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    identities = load_identities()
    write_json(args.output_dir / "requested-identity-directory.json", identities, generated_at)
    write_pdf(args.output_dir / "requested-identity-directory.pdf", identities, generated_at)
    print(json.dumps({"count": len(identities), "outputDir": str(args.output_dir)}))


if __name__ == "__main__":
    main()