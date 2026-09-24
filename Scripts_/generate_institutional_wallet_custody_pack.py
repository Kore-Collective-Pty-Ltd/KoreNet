#!/usr/bin/env python3
"""Generate a redacted institutional wallet custody PDF pack."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.koresafe.wallet_provisioner import (
    DEFAULT_INSTITUTIONAL_EVM_CHAINS,
    KoreSafeWalletProvisioner,
    ProvisionedWalletSet,
)
from korenet_infrastructure.sovereign._evidence import (
    canonical_sha256,
    evidence_dir,
    lick_sign,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)

KORE_BLUE = colors.HexColor("#003366")
KORE_GREEN = colors.HexColor("#00A676")
KORE_DARK = colors.HexColor("#111827")
KORE_LIGHT = colors.HexColor("#F8FAFC")


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "WalletPackTitle",
            parent=base["Title"],
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=26,
            textColor=KORE_BLUE,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "WalletPackSubtitle",
            parent=base["Normal"],
            alignment=TA_CENTER,
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#475569"),
            spaceAfter=12,
        ),
        "h1": ParagraphStyle(
            "WalletPackH1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            textColor=KORE_BLUE,
            spaceBefore=8,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "WalletPackH2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=KORE_DARK,
            spaceBefore=5,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "WalletPackBody",
            parent=base["BodyText"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#1F2937"),
            spaceAfter=5,
        ),
        "small": ParagraphStyle(
            "WalletPackSmall",
            parent=base["BodyText"],
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#475569"),
        ),
        "mono": ParagraphStyle(
            "WalletPackMono",
            parent=base["BodyText"],
            fontName="Courier",
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#111827"),
            wordWrap="CJK",
        ),
        "warning": ParagraphStyle(
            "WalletPackWarning",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#7F1D1D"),
            backColor=colors.HexColor("#FEE2E2"),
            borderColor=colors.HexColor("#FCA5A5"),
            borderWidth=0.5,
            borderPadding=6,
            spaceBefore=4,
            spaceAfter=8,
        ),
    }


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_escape(text), style)


def _markup(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def _escape(text: Any) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _wallet_rows(wallet_set: ProvisionedWalletSet, styles: Dict[str, ParagraphStyle]):
    rows = [
        [
            _p("Rail", styles["small"]),
            _p("Address", styles["small"]),
            _p("Address Type", styles["small"]),
            _p("KoreID / Evidence", styles["small"]),
        ]
    ]
    for wallet in sorted(wallet_set.wallets, key=lambda w: w.chain):
        rows.append(
            [
                _p(wallet.chain, styles["body"]),
                _p(wallet.address, styles["mono"]),
                _p(wallet.address_type, styles["body"]),
                _markup(
                    f"{_escape(wallet.kore_id)}<br/>SHA256 {_escape(wallet.evidence_sha256)}",
                    styles["mono"],
                ),
            ]
        )
    return rows


def _table(rows: List[List[Any]], widths: List[float]) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), KORE_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, KORE_LIGHT]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _api_access_rows(styles: Dict[str, ParagraphStyle]) -> List[List[Any]]:
    key_specs = [
        (
            "KORENET_INST_WALLET_READ",
            "wallets:read, balances:read, custody-pack:read",
            "Read-only institutional wallet visibility.",
        ),
        (
            "KORENET_INST_DEPOSIT_INITIATE",
            "deposits:create, address:read, attestations:read",
            "Deposit instruction and address retrieval.",
        ),
        (
            "KORENET_INST_TREASURY_APPROVER",
            "withdrawals:request, approvals:sign, runbooks:propose",
            "Human-gated treasury approval; no autonomous fund movement.",
        ),
    ]
    rows: List[List[Any]] = [
        [
            _p("Key ID", styles["small"]),
            _p("Scopes", styles["small"]),
            _p("Secret Delivery", styles["small"]),
        ]
    ]
    for name, scopes, purpose in key_specs:
        key_id = f"ak_{uuid.uuid4().hex[:24]}"
        rows.append(
            [
                _markup(f"{_escape(name)}<br/>{_escape(key_id)}", styles["mono"]),
                _markup(f"{_escape(scopes)}<br/>{_escape(purpose)}", styles["small"]),
                _p(
                    "REDACTED — provision in Azure Key Vault / HSM and reveal once "
                    "through the approved secure channel.",
                    styles["small"],
                ),
            ]
        )
    return rows


def _header_footer(canvas, doc, title: str, pack_id: str) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(KORE_BLUE)
    canvas.rect(0, height - 15 * mm, width, 15 * mm, fill=True, stroke=False)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(14 * mm, height - 9 * mm, "KORENET INSTITUTIONAL CUSTODY")
    canvas.setFont("Helvetica", 7)
    canvas.drawRightString(width - 14 * mm, height - 9 * mm, title[:70])
    canvas.setFillColor(KORE_GREEN)
    canvas.rect(0, 0, width, 10 * mm, fill=True, stroke=False)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(14 * mm, 3.4 * mm, f"Pack {pack_id} | Confidential")
    canvas.drawRightString(width - 14 * mm, 3.4 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _build_payload(wallet_set: ProvisionedWalletSet, pack_id: str) -> Dict[str, Any]:
    return {
        "api_access": {
            "secret_policy": "redacted_pdf_key_ids_only",
            "secret_storage": "Azure Key Vault or HSM/MPC custody",
            "rotation_days": 30,
        },
        "created_at": utcnow(),
        "custody_model": {
            "api_credential_material_exported": False,
            "wallet_secret_material_exported": False,
            "wallet_secret_storage": "encrypted_koresafe_keystore",
            "release_path": "one_time_reveal_or_HSM_MPC_approval",
            "signing_threshold": "2-of-3 minimum for large quantity movement",
        },
        "pack_id": pack_id,
        "wallet_manifest_path": wallet_set.manifest_path,
        "wallets": [w.to_canonical_dict() for w in wallet_set.wallets],
    }


def generate_pack(output_dir: Path, force: bool = False) -> Dict[str, Any]:
    env = dict(os.environ)
    evidence_root = evidence_dir(env) / "institutional_wallet"
    wallet_set = KoreSafeWalletProvisioner(
        evm_chains=DEFAULT_INSTITUTIONAL_EVM_CHAINS,
        include_tron=True,
        include_btc=True,
        env=env,
        evidence_root=evidence_root / "koresafe",
    ).provision_all(force=force)

    output_dir.mkdir(parents=True, exist_ok=True)
    pack_id = f"KORE-INST-WALLET-{uuid.uuid4().hex[:12].upper()}"
    payload = _build_payload(wallet_set, pack_id)
    hmac_key = load_hmac_key_from_env(env)
    seal = seal_phase(
        hmac_key, evidence_root / "seals", "institutional_wallet_pack", payload
    )
    payload_sha = canonical_sha256(payload)
    payload_sig = lick_sign(hmac_key, payload_sha, payload)

    manifest_path = output_dir / f"{pack_id}_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "canonical_sha256": payload_sha,
                "lick_signature_hex": payload_sig,
                "pack": payload,
                "seal": seal,
            },
            indent=2,
            sort_keys=True,
        )
    )

    pdf_path = output_dir / f"{pack_id}_custody_pack.pdf"
    styles = _styles()
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=23 * mm,
        bottomMargin=17 * mm,
        title=f"{pack_id} Custody Pack",
        author="Kore Collective Pty Ltd",
    )
    story: List[Any] = []
    story.append(_p("Institutional Multi-Rail Wallet Custody Pack", styles["title"]))
    story.append(
        _p(
            "TRON, Ethereum, KoreChain, and BTC public deposit addresses with "
            "redacted key-custody and API-access attestations.",
            styles["subtitle"],
        )
    )
    story.append(
        _p(
            "No private keys, seed phrases, API secrets, bearer tokens, or "
            "decryptable credentials are contained in this PDF.",
            styles["warning"],
        )
    )
    story.append(_p("Pack Control", styles["h1"]))
    story.append(
        _table(
            [
                [_p("Pack ID", styles["small"]), _p(pack_id, styles["mono"])],
                [
                    _p("Generated", styles["small"]),
                    _p(payload["created_at"], styles["mono"]),
                ],
                [
                    _p("Canonical SHA-256", styles["small"]),
                    _p(payload_sha, styles["mono"]),
                ],
                [
                    _p("LICK Signature", styles["small"]),
                    _p(payload_sig, styles["mono"]),
                ],
                [
                    _p("Custody Boundary", styles["small"]),
                    _p(
                        "PDF contains public routing information only; secret material "
                        "remains encrypted in KoreSafe custody.",
                        styles["body"],
                    ),
                ],
            ],
            [45 * mm, 136 * mm],
        )
    )

    story.append(_p("Public Deposit Addresses", styles["h1"]))
    story.append(
        _p(
            "Share only the public address for inbound deposits. Large movements "
            "remain subject to KoreNet treasury approval, LICK evidence sealing, "
            "and fail-closed runbook gates.",
            styles["body"],
        )
    )
    story.append(
        _table(_wallet_rows(wallet_set, styles), [24 * mm, 60 * mm, 27 * mm, 70 * mm])
    )

    story.append(PageBreak())
    story.append(_p("API Access Register", styles["h1"]))
    story.append(
        _p(
            "API key IDs and scopes are listed for onboarding and audit. API "
            "secrets must be created and delivered through Azure Key Vault, HSM, "
            "or a one-time secure reveal flow, then rotated at least every 30 days.",
            styles["body"],
        )
    )
    story.append(_table(_api_access_rows(styles), [47 * mm, 68 * mm, 66 * mm]))

    story.append(_p("Secure Delivery Procedure", styles["h1"]))
    delivery_steps = [
        "Use this PDF for public wallet routing, custody policy, and key-ID audit.",
        "Store encrypted wallet keystore material only in KoreSafe/HSM custody.",
        "Create live API secrets in Azure Key Vault with least-privilege scopes.",
        "Reveal any initial API secret once through the approved secure channel.",
        "Require dual approval and LICK-sealed runbook evidence before withdrawals.",
    ]
    for step in delivery_steps:
        story.append(KeepTogether([_p(f"- {step}", styles["body"])]))

    story.append(_p("Redacted Key Custody Attestation", styles["h1"]))
    story.append(
        _table(
            [
                [_p("Material", styles["small"]), _p("Status", styles["small"])],
                [
                    _p("Wallet private keys", styles["body"]),
                    _p(
                        "Encrypted in KoreSafe keystore; not present in PDF.",
                        styles["body"],
                    ),
                ],
                [
                    _p("Seed phrases", styles["body"]),
                    _p("Not generated or exported by this pack.", styles["body"]),
                ],
                [
                    _p("API secrets", styles["body"]),
                    _p(
                        "Redacted; provision via secure secret manager.", styles["body"]
                    ),
                ],
                [
                    _p("Manifest and evidence", styles["body"]),
                    _p("LICK-signed and SHA-256 anchored.", styles["body"]),
                ],
            ],
            [55 * mm, 126 * mm],
        )
    )

    doc.build(
        story,
        onFirstPage=lambda canvas, doc: _header_footer(
            canvas, doc, "Institutional Wallet Custody Pack", pack_id
        ),
        onLaterPages=lambda canvas, doc: _header_footer(
            canvas, doc, "Institutional Wallet Custody Pack", pack_id
        ),
    )
    return {
        "manifest_path": str(manifest_path),
        "pdf_path": str(pdf_path),
        "wallet_manifest_path": wallet_set.manifest_path,
        "wallet_count": len(wallet_set.wallets),
        "pack_id": pack_id,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate an institutional multi-rail wallet custody PDF pack."
    )
    parser.add_argument(
        "--output-dir",
        default="institutional_wallet_custody_packs",
        help="Directory for the PDF and redacted manifest.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rotate wallet keys instead of reusing an existing verified keystore.",
    )
    args = parser.parse_args()
    result = generate_pack(Path(args.output_dir), force=args.force)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
