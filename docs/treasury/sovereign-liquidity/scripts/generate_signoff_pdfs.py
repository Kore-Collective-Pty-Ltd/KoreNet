"""Generate PDF sign-off forms for sovereign liquidity governance (non-executable)."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = REPO_ROOT / "evidence" / "sovereign-liquidity" / "signatures"

PREFLIGHT_REF = "sl-preflight-20260613-482917"
POLICY_VERSION = "1.0.0"


def _styles():
    base = getSampleStyleSheet()
    base.add(
        ParagraphStyle(
            name="DocTitle",
            parent=base["Heading1"],
            fontSize=14,
            spaceAfter=10,
            alignment=TA_CENTER,
        )
    )
    base.add(
        ParagraphStyle(
            name="Section",
            parent=base["Heading2"],
            fontSize=11,
            spaceBefore=8,
            spaceAfter=6,
        )
    )
    base.add(
        ParagraphStyle(
            name="Body",
            parent=base["Normal"],
            fontSize=9,
            leading=11,
        )
    )
    base.add(
        ParagraphStyle(
            name="Small",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.grey,
        )
    )
    return base


def _field_table(rows: list[tuple[str, str]], col_widths=None):
    data = [[Paragraph(f"<b>{k}</b>", _styles()["Body"]), v] for k, v in rows]
    widths = col_widths or [1.6 * inch, 4.9 * inch]
    t = Table(data, colWidths=widths)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f4f8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def _checkpoint_table(headers: list[str], rows: list[list[str]]):
    data = [headers] + rows
    col_count = len(headers)
    width = 6.5 / col_count
    t = Table(data, colWidths=[width * inch] * col_count, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def _signature_block(fields: list[str]):
    rows = [(f, "_" * 48) for f in fields]
    return _field_table(rows)


def _build_commander(story, s):
    story.append(Paragraph("Commander Sign-Off  -  Sovereign Multi-Chain Liquidity", s["DocTitle"]))
    story.append(Paragraph(f"Document ID: SL-SIGN-COMMANDER-v1 | Policy: {POLICY_VERSION} | Status: Pending signature", s["Small"]))
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("Document control", s["Section"]))
    story.append(
        _field_table(
            [
                ("Correlation ID", ""),
                ("Approval window", ""),
                ("Pack preflight ref", PREFLIGHT_REF),
                ("Governance", "2-of-3 multisig  -  Commander role"),
            ]
        )
    )
    story.append(Spacer(1, 0.12 * inch))

    story.append(Paragraph("Role attestation", s["Section"]))
    story.append(
        Paragraph(
            "I hold the Commander role. I confirm strategic authority over corridors, go-live arming, "
            "and kill-switch posture; I will not unilaterally seed liquidity; I have reviewed the governance pack.",
            s["Body"],
        )
    )
    story.append(Spacer(1, 0.08 * inch))
    story.append(_signature_block(["Signer name", "Signer ID", "Organisation", "Date / time (UTC)", "Signature"]))
    story.append(Spacer(1, 0.12 * inch))

    cp_hdr = ["Checkpoint", "Evidence artifact", "SHA-256", "Reviewed", "Sign date", "Notes"]
    story.append(Paragraph("Phase A  -  Pre-deployment (quorum: Commander + Operator)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["A1", "vault-charter-vii-x.pdf", "", "Yes / No", "", ""],
                ["A2", "corridor-register-v1.json", "", "Yes / No", "", ""],
                ["A6", "AUDIT_EVIDENCE_PACK.md", "", "Yes / No", "", ""],
                ["A8", "multisig-roster-v1.json + ceremony", "", "Yes / No", "", "joint Operator"],
            ],
        )
    )
    story.append(Spacer(1, 0.08 * inch))
    story.append(Paragraph("Phase A risk gates: RG-A1 | RG-A4 | RG-A5  -  Green / HOLD / Notes", s["Body"]))
    story.append(Paragraph("Phase A completion date: ___________________", s["Body"]))

    story.append(Paragraph("Phase B  -  Contract authorisation", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["B6", "bridge-escrow-binding-v1.json", "", "Yes / No", "", ""],
                ["B8", "contract-review-v1.pdf", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(Paragraph("Phase B completion date: ___________________", s["Body"]))

    story.append(Paragraph("Phase C  -  Liquidity authorisation (quorum: Treasurer + Commander)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["C6", "pool-risk-params-v1.json", "", "Yes / No", "", ""],
                ["C7", "exchange-envelope-v1.json", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(Paragraph("Phase C completion date: ___________________", s["Body"]))

    story.append(PageBreak())
    story.append(Paragraph("Phase D  -  Bridge activation (quorum: Commander + Operator)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["D1", "bridges/corridor-register-v1.json", "", "Yes / No", "", ""],
                ["D7", "bridge-failure-playbook-v1.pdf", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(Paragraph("Phase D risk gates: RG-D1 | RG-D3", s["Body"]))
    story.append(Paragraph("Phase D completion date: ___________________", s["Body"]))

    story.append(Paragraph("Phase E  -  Go-live (quorum: Commander + Treasurer)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["E1", "Full evidence tree", "", "Yes / No", "", ""],
                ["E4", "escalation-roster-v1.json", "", "Yes / No", "", ""],
                ["E5", "compliance-go-live-v1.pdf", "", "Yes / No", "", ""],
                ["E7", "go-live-arming-v1.json", "", "Yes / No", "", "joint Treasurer"],
            ],
        )
    )
    story.append(Paragraph("RG-E1 through RG-E5  -  Green / FAIL / Notes", s["Body"]))
    story.append(Paragraph("Phase E completion date: ___________________", s["Body"]))
    story.append(Spacer(1, 0.12 * inch))

    story.append(Paragraph("SPENDABLE authorisation", s["Section"]))
    story.append(
        Paragraph(
            "I authorise SPENDABLE only when all Commander checkpoints are signed, co-signatures filed, "
            "APPROVAL_PLAYBOOK section 9.2 satisfied, PNR Armed and kill-switch not armed.",
            s["Body"],
        )
    )
    story.append(Spacer(1, 0.08 * inch))
    story.append(_field_table([("Authorise SPENDABLE", "Yes / No"), ("If No, HOLD code", "")]))
    story.append(Spacer(1, 0.08 * inch))
    story.append(
        _signature_block(
            ["Commander name", "Commander signature", "Date / time (UTC)", "Multisig tx ref (E7)"]
        )
    )
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph("De-arm / HOLD authority (with Treasurer co-sign)", s["Section"]))
    story.append(_signature_block(["Acknowledged Yes/No", "Signature", "Date"]))


def _build_operator(story, s):
    story.append(Paragraph("Operator Sign-Off  -  Sovereign Multi-Chain Liquidity", s["DocTitle"]))
    story.append(Paragraph(f"Document ID: SL-SIGN-OPERATOR-v1 | Policy: {POLICY_VERSION}", s["Small"]))
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("Document control", s["Section"]))
    story.append(
        _field_table(
            [
                ("Correlation ID", ""),
                ("Approval window", ""),
                ("Pack preflight ref", PREFLIGHT_REF),
                ("Governance", "2-of-3 multisig  -  Operator role"),
            ]
        )
    )
    story.append(Spacer(1, 0.12 * inch))

    story.append(Paragraph("Role attestation", s["Section"]))
    story.append(
        Paragraph(
            "I hold the Operator role for technical readiness, deployment integrity, and bridge/pool configuration.",
            s["Body"],
        )
    )
    story.append(Spacer(1, 0.08 * inch))
    story.append(_signature_block(["Signer name", "Signer ID", "Organisation", "Date / time (UTC)", "Signature"]))

    cp_hdr = ["Checkpoint", "Evidence artifact", "SHA-256", "Reviewed", "Sign date", "Notes"]
    story.append(Paragraph("Phase A (quorum: Commander + Operator)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["A4", "bridge-escrow-design-v1.pdf", "", "Yes / No", "", ""],
                ["A7", "TREASURY_DASHBOARD_SPEC.md", "", "Yes / No", "", ""],
                ["A8", "multisig-roster-v1.json", "", "Yes / No", "", "joint Commander"],
            ],
        )
    )
    story.append(Paragraph("Dependencies: Vault paths, PNR fail-closed  -  Validated Yes/No", s["Body"]))
    story.append(Paragraph("RG-A3 Key ceremony  -  Green / BLOCK", s["Body"]))

    story.append(Paragraph("Phase B (quorum: Operator + Treasurer)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["B1", "contract-manifest-v1.json", "", "Yes / No", "", ""],
                ["B2", "contracts/verification/", "", "Yes / No", "", ""],
                ["B3", "contracts/deployment/", "", "Yes / No", "", ""],
                ["B7", "admin-key-audit-v1.json", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(Paragraph("RG-B1 - B5 risk gates  -  Green / BLOCK / HOLD", s["Body"]))

    story.append(Paragraph("Phase C  -  Technical attestation (no checkpoint IDs)", s["Section"]))
    story.append(
        _field_table(
            [
                ("Pools match manifest", "Yes / No"),
                ("bridgeActive = false", "Yes / No"),
                ("Observers ready", "Yes / No"),
                ("Attestation date", ""),
            ]
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("Phase D (quorum: Commander + Operator)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["D3", "confirmation-policy-v1.json", "", "Yes / No", "", ""],
                ["D4", "bridge-params-v1.json", "", "Yes / No", "", ""],
                ["D5", "observer-attestation-v1.json", "", "Yes / No", "", ""],
                ["D6", "bridges/dry-run-v1/", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(Paragraph("RG-D2, RG-D4, RG-D5  -  Green / HOLD / BLOCK", s["Body"]))

    story.append(Paragraph("Phase E", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["E2", "Dashboard state attestation", "", "Yes / No", "", "screenshot hash"],
                ["E3", "exchange-health-v1.json", "", "Yes / No", "", "Kraken, Bybit"],
            ],
        )
    )
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph("Preflight runbook sovereign-liquidity-preflight-v1", s["Section"]))
    story.append(_signature_block(["Preflight PASS reviewed", "Scaffold validated", "Operator signature", "Date UTC"]))


def _build_treasurer(story, s):
    story.append(Paragraph("Treasurer Sign-Off  -  Sovereign Multi-Chain Liquidity", s["DocTitle"]))
    story.append(
        Paragraph(
            f"Document ID: SL-SIGN-TREASURER-v1 | Policy: {POLICY_VERSION} | DA-HVP-001-PROD aligned",
            s["Small"],
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("Document control", s["Section"]))
    story.append(
        _field_table(
            [
                ("Correlation ID", ""),
                ("Approval window", ""),
                ("Pack preflight ref", PREFLIGHT_REF),
                ("Governance", "2-of-3 multisig  -  Treasurer role"),
            ]
        )
    )
    story.append(Spacer(1, 0.12 * inch))

    story.append(Paragraph("Role attestation", s["Section"]))
    story.append(
        Paragraph(
            "I hold the Treasurer role for Vault VII - IX allocations, reserve backing, and exchange exposure caps.",
            s["Body"],
        )
    )
    story.append(Spacer(1, 0.08 * inch))
    story.append(_signature_block(["Signer name", "Signer ID", "Organisation", "Date / time (UTC)", "Signature"]))

    cp_hdr = ["Checkpoint", "Evidence artifact", "SHA-256", "Reviewed", "Sign date", "Notes"]
    story.append(Paragraph("Phase A", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["A3", "pool-catalogue-v1.json", "", "Yes / No", "", ""],
                ["A5", "exchange-envelope-v1.json", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(
        Paragraph(
            "CEX caps: Kraken 40% | Bybit 35% | Total 60% | Internal pool min 40%",
            s["Body"],
        )
    )
    story.append(Paragraph("RG-A1, RG-A2, RG-A5  -  Green / HOLD", s["Body"]))

    story.append(Paragraph("Phase B (quorum: Operator + Treasurer)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["B4", "multisig-binding-v1.json", "", "Yes / No", "", ""],
                ["B5", "kbtc-governance-v1.json", "", "Yes / No", "", ""],
            ],
        )
    )

    story.append(Paragraph("Phase C (quorum: Treasurer + Commander)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["C1", "seed-authorisation-v1.json", "", "Yes / No", "", ""],
                ["C2", "pricing-assumptions-v1.json", "", "Yes / No", "", ""],
                ["C3", "treasury-ownership-v1.json", "", "Yes / No", "", ""],
                ["C4", "kbtc-mint-v1.json", "", "Yes / No", "", "if applicable"],
                ["C5", "deployed-vs-reserved-v1.json", "", "Yes / No", "", ""],
            ],
        )
    )
    story.append(Paragraph("Post-C state: AVAILABLE (not SPENDABLE)  -  Confirmed Yes/No", s["Body"]))
    story.append(Paragraph("RG-C1 through RG-C5", s["Body"]))

    story.append(PageBreak())
    story.append(Paragraph("Phase D", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [["D2", "vault-x-allocation-v1.json", "", "Yes / No", "", "escrow allocation"]],
        )
    )
    story.append(_field_table([("Escrow ZAR equivalent", ""), ("SL band B1 - B4", ""), ("Within authority", "Yes / No")]))

    story.append(Paragraph("Phase E (quorum: Commander + Treasurer)", s["Section"]))
    story.append(
        _checkpoint_table(
            cp_hdr,
            [
                ["E6", "go-live-reconciliation-v1.json", "", "Yes / No", "", ""],
                ["E7", "go-live-arming-v1.json", "", "Yes / No", "", "joint Commander"],
            ],
        )
    )
    story.append(Paragraph("Vault reconciliation VII / VIII / IX / X  -  MATCH Yes/No per vault", s["Body"]))
    story.append(Paragraph("Withdrawal tiers SL-B1 R1M | B2 R10M | B3 R25M | B3-X R50M | B4 + CFO", s["Body"]))
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph("SPENDABLE co-authorisation (E7)", s["Section"]))
    story.append(_field_table([("Co-authorise SPENDABLE", "Yes / No"), ("If No, HOLD code", "")]))
    story.append(Spacer(1, 0.08 * inch))
    story.append(
        _signature_block(
            ["Treasurer name", "Treasurer signature", "Date / time (UTC)", "Multisig tx ref (E7)"]
        )
    )
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph("Reconciliation / HOLD authority", s["Section"]))
    story.append(_signature_block(["Acknowledged", "Signature", "Date"]))


def generate_pdf(role: str, builder, filename: str):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / filename
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"Sovereign Liquidity {role} Sign-Off",
    )
    s = _styles()
    story = []
    builder(story, s)
    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph(
            "File signed PDF to evidence/sovereign-liquidity/signatures/. "
            "Update matching JSON approval records. Do not include PII or secrets.",
            s["Small"],
        )
    )
    doc.build(story)
    return path


def main():
    paths = [
        generate_pdf("Commander", _build_commander, "COMMANDER_SIGN_OFF.pdf"),
        generate_pdf("Operator", _build_operator, "OPERATOR_SIGN_OFF.pdf"),
        generate_pdf("Treasurer", _build_treasurer, "TREASURER_SIGN_OFF.pdf"),
    ]
    for p in paths:
        print(p)


if __name__ == "__main__":
    main()
