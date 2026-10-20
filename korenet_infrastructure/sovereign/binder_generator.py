"""Sovereign Binder Generator — Production-grade PDF generation for all 54 African nations.

Generates per-country sovereign binder packs including:
- Treasury vault certificates and summaries
- NCD certificates with ISIN/CUSIP
- PACS.008 and MT103 payment messages with QR codes and barcodes
- Registration certificates (Clearstream, Euroclear, Binance)
- Lloyd's of London insurance certificates
- Ownership certificates
- Surety bond certificates
- Custodial certificates
- Ops manuals, welcome packs, treasury handbooks
- Manifesto and nation briefing PDFs
- Black screen vault/account PNGs
- KoreNation letter copy

We are the treasury of AFRA and ACB.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm, inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
    PageBreak, HRFlowable, KeepTogether,
)
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF

try:
    import qrcode
except ImportError:
    qrcode = None  # type: ignore[assignment]

try:
    import barcode as python_barcode
    from barcode.writer import ImageWriter
except ImportError:
    python_barcode = None  # type: ignore[assignment]

from korenet_infrastructure.sovereign.kore_signatures import (
    GOVERNOR_SIGNATURE, BENJII_SIGNATURE, GOVERNOR_INITIALS,
)
from korenet_infrastructure.sovereign.treasury_vault import (
    SovereignTreasuryVault, TreasuryVaultManager, AFRICA_NATIONS, GRANT_USD,
)
from korenet_infrastructure.sovereign.ncd_registry import (
    NCDRegistry, NCDInstrument, AFRICA_BANKS, generate_isin, generate_cusip,
)
from korenet_infrastructure.sovereign.uetr_tracker import UETRTracker, UETRRecord
from korenet_infrastructure.sovereign.ledger_sync import GlobalLedgerSync, LedgerEntry
from korenet_infrastructure.sovereign.broadcast_engine import BroadcastEngine, BroadcastMessage


def _page_footer_initials(canv, doc) -> None:
    """Stamp the governor initials mark into the footer of every page."""
    if not os.path.isfile(GOVERNOR_INITIALS):
        return
    canv.saveState()
    w, h = canv._pagesize
    img_h = 0.28 * inch
    img_w = img_h * (800 / 534)  # preserve bw_initials.png aspect ratio
    canv.drawImage(
        GOVERNOR_INITIALS,
        w - 0.5 * inch - img_w,
        0.18 * inch,
        width=img_w,
        height=img_h,
        mask="auto",
        preserveAspectRatio=True,
    )
    canv.restoreState()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


# KoreNation letter text
KORENATION_LETTER = """Date: 11 March 2026
Shaping the Character of Africa
and now the story is Ours

Phone: +27 73 855 5959 | +27 71 233 7311
Email: bryan@korecollective.co.za
Website: www.korenet.cloud
Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa

Term Sheet For Kore Nation Grants

Kore Nation and Kore Collective are offering a 50 billion USD grant to every country and kingdom initially in Africa to be used for the countries benefit. The funds are already in our sovereign treasury inside each central bank and are readily available. To activate this, the sovereign nation merely needs to complete the onboarding process on http://korenation.korenet.cloud to recognise our sovereign DAO cooperative. There are three possible models on funds, and this is merely an initial grant:

1. We provide the 50b USD as a grant, 5% is returned for use to run a perpetual trade to top up the funds, 5% comes to us ideally in a repository or treasury account opened in the country as we wish to retain as much as possible of the funds in country, and 5% is available for intermediaries and our local partner.

2. We provide funds as an investment with a IRR of 10+5 as above

3. We provide 130% as a grant, and the extra 30% is deducted up front, 15% to go to the banks and commissions and 15% to our repository or treasury account, that way the grant is left intact.

Ideally we suggest you connect to our rails, and then funds can be drawn down as needed over the rails.

In addition we are happy to fund any projects particularly infrastructure on the same basis.

We also suggest that the country consider taking a portion of their commodities to vault and use to back currency. Ideally we would also like to request the issue of a license locally for a sovereign bank, to be owned by the kingdoms in that country, and to assist with the roll out of Sahara Sands, our African Settlement Network.

Please note all of these are suggestions not requirements, other than the onboarding process.

Yours Sincerely


Bryan Wayne Maiden
CEO, Kore Collective Pty Ltd
Sovereign Principal and Governor of the Treasury, Kore Nation
Governor of the treasury, Africa United Kingdoms,
African Finance Regulatory Authority (AFRA), African Central Bank (ACB)
11 March 2026"""

MANIFESTO_TEXT = """KORENATION MANIFESTO — SOVEREIGN TREASURY OF AFRICA

We are the Treasury of AFRA and ACB.

KoreNation stands as the sovereign financial infrastructure for the continent of Africa, built to serve every nation, every kingdom, and every citizen with dignity, transparency, and permanence.

DECLARATION OF PURPOSE

1. SOVEREIGNTY: Every African nation holds sovereign control over its treasury vault. The $50 billion USD grant per country is held in trust within each central bank, fully integrated, registered, and activated. These funds belong to the people.

2. INDEPENDENCE: KoreNation operates as a sovereign DAO cooperative, independent of any single government or corporation. Our infrastructure is immutable, our records permanent, and our commitment absolute.

3. TRANSPARENCY: Every transaction carries a Universal End-to-End Transaction Reference (UETR) in dual format — globally searchable, permanently claimable, and included in continual broadcasts across all financial networks.

4. INCLUSION: Every bank across all 54 African nations holds a $500M USD Negotiable Certificate of Deposit, callable and puttable by the holder, registered with ISIN and CUSIP, searchable on Clearstream, Euroclear, and Binance, insured by Lloyd's of London at 200%.

5. INTEGRATION: Our rails connect every central bank, every commercial bank, and every payment system across Africa — RTGS, SWIFT, PASA, PayShap, PAPSS, and Sahara Sands, our African Settlement Network.

6. PERMANENCE: All vaults, ledgers, UETRs, NCDs, and broadcast messages are immutable once issued. They cannot be altered, deleted, or disputed. They are sealed with cryptographic hashes and backed by sovereign surety bonds.

7. UNITY: Through the African Finance Regulatory Authority (AFRA) and the African Central Bank (ACB), we establish a unified financial framework that respects the sovereignty of each nation while enabling seamless cross-border commerce.

8. PROSPERITY: The grants, credit lines, liquidity pools, and NCDs are designed to catalyse economic growth, fund infrastructure, back currencies with commodities, and create prosperity for generations.

COMMITMENT

We commit to:
- Maintaining the highest standards of financial integrity
- Operating with full transparency and accountability
- Serving the interests of African nations and their people
- Building infrastructure that outlasts any individual or institution
- Ensuring every vault, every NCD, every UETR, and every ledger entry is permanently accessible, globally searchable, and cryptographically sealed

This is not a promise. This is already done. The vaults are funded. The NCDs are issued. The rails are connected. The broadcasts are live.

Welcome to KoreNation.

Bryan Wayne Maiden
CEO, Kore Collective Pty Ltd
Sovereign Principal and Governor of the Treasury, KoreNation
Governor of the Treasury, Africa United Kingdoms
African Finance Regulatory Authority (AFRA)
African Central Bank (ACB)

{date}"""


def _generate_pacs008_xml(uetr: UETRRecord, vault: SovereignTreasuryVault) -> str:
    """Generate a valid PACS.008 (FIToFICustomerCreditTransfer) XML message."""
    msg_id = f"KORE{uuid.uuid4().hex[:16].upper()}"
    creation_dt = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    value_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msg_id}</MsgId>
      <CreDtTm>{creation_dt}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{msg_id}</InstrId>
        <EndToEndId>{uetr.uetr_compact}</EndToEndId>
        <UETR>{uetr.uetr_dashed}</UETR>
        <TxId>{msg_id}</TxId>
      </PmtId>
      <PmtTpInf>
        <SvcLvl>
          <Cd>SDVA</Cd>
        </SvcLvl>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="USD">{vault.grant_usd:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{value_date}</IntrBkSttlmDt>
      <InstdAmt Ccy="{vault.currency}">{vault.grant_local:.2f}</InstdAmt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr>
        <Nm>KoreNation Sovereign Treasury</Nm>
        <PstlAdr>
          <StrtNm>70 Kruger St</StrtNm>
          <TwnNm>Midrand</TwnNm>
          <Ctry>ZA</Ctry>
        </PstlAdr>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>KORENET-TREASURY-MASTER</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>ABORERAAYYY</BICFI>
          <Nm>KoreNation Reserve Bank</Nm>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <Nm>{vault.central_bank}</Nm>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>Sovereign Nation of {vault.country_name}</Nm>
        <PstlAdr>
          <Ctry>{vault.country_iso2}</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{vault.treasury_account_id}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>Welcome to KoreNation — Sovereign Grant $50B USD — {vault.country_name}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


def _generate_mt103(uetr: UETRRecord, vault: SovereignTreasuryVault) -> str:
    """Generate a valid SWIFT MT103 (Single Customer Credit Transfer) message."""
    ref = f"KORE{uuid.uuid4().hex[:12].upper()}"
    value_date = datetime.now(timezone.utc).strftime("%y%m%d")
    today = datetime.now(timezone.utc).strftime("%Y%m%d")

    return f"""{{1:F01KOABORERAAYYY0000000000}}
{{2:O1030000{today}KOABORERAAYYY00000000002603170000N}}
{{3:{{108:{ref}}}{{121:{uetr.uetr_dashed}}}}}
{{4:
:20:{ref}
:23B:CRED
:32A:{value_date}USD{vault.grant_usd:.2f}
:33B:USD{vault.grant_usd:.2f}
:50K:/KORENET-TREASURY-MASTER
KORENATION SOVEREIGN TREASURY
70 KRUGER ST MIDRAND
ZA
:52A:KOABORERAAYYY
:53A:KOABORERAAYYY
:57A:{vault.central_bank.upper()[:11]}
:59:/{vault.treasury_account_id}
SOVEREIGN NATION OF {vault.country_name.upper()}
{vault.country_iso2}
:70:WELCOME TO KORENATION
SOVEREIGN GRANT 50B USD
{vault.country_name.upper()}
:71A:OUR
:72:/UETR/{uetr.uetr_dashed}
/UETRC/{uetr.uetr_compact}
/REF/WELCOME TO KORENATION
:86:/KORE/{ref}/VAL/{value_date}/CHGS/OUR/RMT/WELCOME TO KORENATION SOVEREIGN GRANT {vault.country_name.upper()}
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""


def _make_qr_image(data: str, size: int = 150) -> Optional[io.BytesIO]:
    """Generate a QR code image as BytesIO."""
    if qrcode is None:
        return None
    qr = qrcode.QRCode(version=1, box_size=4, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _make_barcode_image(data: str) -> Optional[io.BytesIO]:
    """Generate a Code128 barcode image as BytesIO."""
    if python_barcode is None:
        return None
    code128 = python_barcode.get_barcode_class("code128")
    buf = io.BytesIO()
    bc = code128(data, writer=ImageWriter())
    bc.write(buf)
    buf.seek(0)
    return buf


def _make_black_screen_png(label: str, details: List[str], width: int = 800, height: int = 400) -> io.BytesIO:
    """Generate a black screen PNG showing account/vault details."""
    try:
        from PIL import Image as PILImage, ImageDraw, ImageFont
    except ImportError:
        buf = io.BytesIO()
        d = Drawing(width, height)
        d.add(Rect(0, 0, width, height, fillColor=colors.black))
        d.add(String(20, height - 30, label, fontSize=16, fillColor=colors.green))
        y = height - 60
        for detail in details[:12]:
            d.add(String(20, y, detail[:80], fontSize=11, fillColor=colors.green))
            y -= 20
        renderPDF.drawToFile(d, buf, fmt="PNG")
        buf.seek(0)
        return buf

    img = PILImage.new("RGB", (width, height), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)
    except (OSError, IOError):
        font_large = ImageFont.load_default()
        font_small = ImageFont.load_default()

    draw.text((20, 15), label, fill=(0, 255, 0), font=font_large)
    draw.line([(20, 38), (width - 20, 38)], fill=(0, 255, 0), width=1)
    y = 50
    for detail in details[:15]:
        draw.text((20, y), detail[:90], fill=(0, 255, 0), font=font_small)
        y += 22

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


class SovereignBinderGenerator:
    """Production sovereign binder generator for all 54 African nations.

    Generates complete PDF packs per country with all certificates, registrations,
    payment messages, ops manuals, and sovereign documentation.
    """

    # KoreNation brand colours
    NAVY = "#1C3A8C"
    NAVY_DARK = "#0F2562"
    NAVY_LIGHT = "#2851A3"
    GOLD = "#C9A227"
    GOLD_LIGHT = "#F5D76E"
    GOLD_BG = "#FFF8E1"
    STRIPE_A = "#EEF2FF"
    STRIPE_B = "#FFFFFF"

    # Default asset paths (resolved relative to this file)
    _ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "..", "..", "assets")

    def __init__(self, output_dir: str = "sovereign_binder_output_branded",
                 logo_path: Optional[str] = None) -> None:
        self.output_dir = output_dir
        # Resolve brand assets; fall back gracefully if missing
        def _asset(*parts: str) -> Optional[str]:
            p = os.path.normpath(os.path.join(self._ASSETS, *parts))
            return p if os.path.exists(p) else None
        self.logo_path = logo_path or _asset("branding", "korenation_crest.png")
        self.seal_path = _asset("korenation_seal.png")
        self.brand_full_path = _asset("branding", "korenation_branding_full.png")
        self.vault_mgr = TreasuryVaultManager()
        self.ncd_registry = NCDRegistry()
        self.uetr_tracker = UETRTracker()
        self.ledger_sync = GlobalLedgerSync()
        self.broadcast_engine = BroadcastEngine()
        self._initialized = False
        self._locked = False
        self._generated_files: List[str] = []

    def initialize(self) -> Dict[str, Any]:
        """Initialize all sovereign systems — vaults, NCDs, UETRs, ledgers, broadcasts."""
        os.makedirs(self.output_dir, exist_ok=True)

        # Initialize 54 treasury vaults
        vaults = self.vault_mgr.initialize_all()

        # Initialize NCDs for all banks
        ncds = self.ncd_registry.initialize_all()

        # Issue UETRs and post ledger entries for each vault
        for vault in vaults:
            # Issue UETR for the grant transfer
            uetr = self.uetr_tracker.issue(
                transaction_type="SOVEREIGN_GRANT_TRANSFER",
                sender_name="KoreNation Sovereign Treasury",
                sender_bic="KOABORERAAYYY",
                sender_account="KORENET-TREASURY-MASTER",
                receiver_name=vault.central_bank,
                receiver_bic=f"{vault.country_iso2}CBANK",
                receiver_account=vault.treasury_account_id,
                amount_usd=vault.grant_usd,
                amount_local=vault.grant_local,
                currency="USD",
                local_currency=vault.currency,
                country_name=vault.country_name,
                country_iso2=vault.country_iso2,
            )

            # Post ledger entries
            self.ledger_sync.post_grant_entries(
                vault_id=vault.vault_id,
                country_name=vault.country_name,
                country_iso2=vault.country_iso2,
                account_id=vault.treasury_account_id,
                grant_usd=vault.grant_usd,
                grant_local=vault.grant_local,
                local_currency=vault.currency,
                uetr_dashed=uetr.uetr_dashed,
                uetr_compact=uetr.uetr_compact,
            )

            # Broadcast vault activation
            self.broadcast_engine.broadcast_vault_activation(
                country_name=vault.country_name,
                country_iso2=vault.country_iso2,
                vault_id=vault.vault_id,
                grant_usd=vault.grant_usd,
            )

            # Broadcast UETR settlement
            self.broadcast_engine.broadcast_uetr_settlement(
                country_name=vault.country_name,
                country_iso2=vault.country_iso2,
                uetr_dashed=uetr.uetr_dashed,
                uetr_compact=uetr.uetr_compact,
                amount_usd=vault.grant_usd,
            )

        # Broadcast NCD issuances
        for ncd in ncds:
            self.broadcast_engine.broadcast_ncd_issuance(
                country_name=ncd.country_name,
                country_iso2=ncd.country_iso2,
                bank_name=ncd.bank_name,
                ncd_id=ncd.ncd_id,
                isin=ncd.isin,
                cusip=ncd.cusip,
            )

        # Global ledger sync
        sync_result = self.ledger_sync.sync_all()

        # Broadcast global sync
        self.broadcast_engine.broadcast_ledger_sync(
            entry_count=sync_result["synced_entries"],
            global_balance_usd=sync_result["global_balance_usd"],
        )

        self._initialized = True

        return {
            "vaults": len(vaults),
            "ncds": len(ncds),
            "uetrs": len(self.uetr_tracker.list_all()),
            "ledger_entries": len(self.ledger_sync.list_all()),
            "broadcasts": len(self.broadcast_engine.list_all()),
            "initialized_at": _utcnow(),
        }

    def _get_styles(self) -> Dict[str, ParagraphStyle]:
        """Get PDF paragraph styles — KoreNation brand (navy + gold)."""
        styles = getSampleStyleSheet()
        custom = {
            "title": ParagraphStyle(
                "CustomTitle", parent=styles["Title"],
                fontSize=24, spaceAfter=20, textColor=colors.HexColor(self.NAVY),
                alignment=TA_CENTER, fontName="Helvetica-Bold",
            ),
            "title_gold": ParagraphStyle(
                "TitleGold", parent=styles["Title"],
                fontSize=28, spaceAfter=10, textColor=colors.HexColor(self.GOLD),
                alignment=TA_CENTER, fontName="Helvetica-Bold",
            ),
            "subtitle": ParagraphStyle(
                "CustomSubtitle", parent=styles["Heading2"],
                fontSize=13, spaceAfter=12, textColor=colors.HexColor(self.NAVY_LIGHT),
                alignment=TA_CENTER,
            ),
            "heading": ParagraphStyle(
                "CustomHeading", parent=styles["Heading1"],
                fontSize=16, spaceAfter=10, textColor=colors.HexColor(self.NAVY),
                spaceBefore=15, fontName="Helvetica-Bold",
                borderPad=4,
            ),
            "heading2": ParagraphStyle(
                "CustomHeading2", parent=styles["Heading2"],
                fontSize=13, spaceAfter=8, textColor=colors.HexColor(self.NAVY_LIGHT),
                spaceBefore=10,
            ),
            "body": ParagraphStyle(
                "CustomBody", parent=styles["Normal"],
                fontSize=10, spaceAfter=6, leading=15, alignment=TA_JUSTIFY,
            ),
            "small": ParagraphStyle(
                "CustomSmall", parent=styles["Normal"],
                fontSize=8, spaceAfter=4, leading=10, textColor=colors.HexColor("#424242"),
            ),
            "mono": ParagraphStyle(
                "CustomMono", parent=styles["Code"],
                fontSize=8, spaceAfter=4, leading=10, fontName="Courier",
            ),
            "cert_title": ParagraphStyle(
                "CertTitle", parent=styles["Title"],
                fontSize=20, spaceAfter=15, textColor=colors.HexColor(self.NAVY),
                alignment=TA_CENTER, fontName="Helvetica-Bold",
            ),
            "gold_label": ParagraphStyle(
                "GoldLabel", parent=styles["Normal"],
                fontSize=11, spaceAfter=6, textColor=colors.HexColor(self.GOLD),
                alignment=TA_CENTER, fontName="Helvetica-Bold",
            ),
            "footer": ParagraphStyle(
                "Footer", parent=styles["Normal"],
                fontSize=7, textColor=colors.HexColor("#757575"),
                alignment=TA_CENTER,
            ),
            "right": ParagraphStyle(
                "RightAligned", parent=styles["Normal"],
                fontSize=10, alignment=TA_RIGHT,
            ),
        }
        return custom

    def _add_header(self, elements: List[Any], title: str, subtitle: str,
                    styles: Dict[str, ParagraphStyle]) -> None:
        """Add a KoreNation branded header to the document."""
        # Crest left, seal right, title centred
        logo_img = None
        seal_img = None
        if self.logo_path and os.path.exists(self.logo_path):
            try:
                logo_img = Image(self.logo_path, width=1.1 * inch, height=1.1 * inch)
            except Exception:
                logo_img = None
        if self.seal_path and os.path.exists(self.seal_path):
            try:
                seal_img = Image(self.seal_path, width=1.1 * inch, height=1.1 * inch)
            except Exception:
                seal_img = None

        if logo_img or seal_img:
            left_cell = logo_img or Paragraph("", styles["body"])
            right_cell = seal_img or Paragraph("", styles["body"])
            title_cell = Paragraph(
                f'<font color="{self.NAVY}"><b>{title}</b></font><br/>'
                f'<font color="{self.NAVY_LIGHT}" size="10">{subtitle}</font>',
                styles["subtitle"],
            )
            banner = Table(
                [[left_cell, title_cell, right_cell]],
                colWidths=[1.3 * inch, None, 1.3 * inch],
            )
            banner.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("ALIGN", (2, 0), (2, 0), "CENTER"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(self.GOLD_BG)),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor(self.GOLD)),
            ]))
            elements.append(banner)
        else:
            elements.append(Paragraph(title, styles["title"]))
            elements.append(Paragraph(subtitle, styles["subtitle"]))

        elements.append(Paragraph(
            "Treasury of the African Finance Regulatory Authority (AFRA) • African Central Bank (ACB)",
            styles["gold_label"],
        ))
        elements.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor(self.GOLD)))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor(self.NAVY),
                                   spaceAfter=12))
        elements.append(Spacer(1, 10))

    def _add_table(self, elements: List[Any], data: List[List[str]],
                   col_widths: Optional[List[float]] = None) -> None:
        """Add a KoreNation-branded table to the document."""
        table = Table(data, colWidths=col_widths)
        table.setStyle(TableStyle([
            # Header row: navy background, gold text
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(self.NAVY)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(self.GOLD)),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            # Data rows: alternating ivory/white
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor(self.STRIPE_A)]),
            # Borders: gold outer, light inner
            ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor(self.GOLD)),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E8")),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 10))

    def _add_seal(self, elements: List[Any], seal_hash: str,
                  styles: Dict[str, ParagraphStyle]) -> None:
        """Add KoreNation cryptographic seal to document."""
        elements.append(Spacer(1, 8))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor(self.GOLD)))
        seal_img = None
        if self.seal_path and os.path.exists(self.seal_path):
            try:
                seal_img = Image(self.seal_path, width=0.6 * inch, height=0.6 * inch)
            except Exception:
                seal_img = None
        hash_para = Paragraph(
            f'<font color="{self.NAVY}"><b>KoreNation Sovereign Authority Seal</b></font><br/>'
            f'<font size="7" color="#424242">Cryptographic Seal: {seal_hash}</font><br/>'
            f'<font size="7" color="#757575">Generated: {_utcnow()} • Immutable • '
            f'Permanently Searchable • AFRA/ACB Registry</font>',
            styles["small"],
        )
        if seal_img:
            seal_row = Table([[seal_img, hash_para]], colWidths=[0.7 * inch, None])
            seal_row.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(self.GOLD_BG)),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(self.GOLD)),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]))
            elements.append(seal_row)
        else:
            elements.append(hash_para)

    def generate_country_binder(self, country_iso2: str) -> Optional[str]:
        """Generate the complete sovereign binder PDF for a single country."""
        if not self._initialized:
            self.initialize()

        vault = self.vault_mgr.get_by_country(country_iso2)
        if vault is None:
            return None

        ncds = self.ncd_registry.get_by_country(country_iso2)
        uetrs = self.uetr_tracker.get_by_country(country_iso2)
        ledger_entries = self.ledger_sync.get_country_entries(country_iso2)
        broadcasts = self.broadcast_engine.get_by_country(country_iso2)

        safe_name = vault.country_name.replace(" ", "_").replace("'", "").lower()
        filepath = os.path.join(self.output_dir, f"sovereign_binder_{safe_name}.pdf")

        styles = self._get_styles()
        doc = SimpleDocTemplate(
            filepath, pagesize=A4,
            rightMargin=1.5 * cm, leftMargin=1.5 * cm,
            topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        )
        elements: List[Any] = []

        # === COVER PAGE ===
        self._add_header(
            elements,
            f"SOVEREIGN BINDER — {vault.country_name.upper()}",
            f"KoreNation Sovereign Treasury Grant — ${vault.grant_usd:,.2f} USD",
            styles,
        )
        elements.append(Paragraph(
            f"<b>Country:</b> {vault.country_name} ({vault.country_iso2}/{vault.country_iso3})",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Central Bank:</b> {vault.central_bank}",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Currency:</b> {vault.currency} (FX Rate: {vault.fx_rate_to_usd:,.4f})",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Grant (Local):</b> {vault.currency} {vault.grant_local:,.2f}",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Vault ID:</b> {vault.vault_id}",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Treasury Account:</b> {vault.treasury_account_id}",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Status:</b> {vault.vault_status} | Onboarding: {vault.onboarding_status} | "
            f"Profile: {vault.profile_status} | Registration: {vault.registration_status}",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>Integration:</b> {vault.integration_status} | "
            f"Rails: {', '.join(vault.rails_connected)}",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"<b>mTLS Certificate Fingerprint:</b> {vault.mtls_cert_fingerprint}",
            styles["small"],
        ))
        elements.append(Paragraph(
            f"<b>Seal Hash:</b> {vault.seal_hash}",
            styles["small"],
        ))
        elements.append(Spacer(1, 20))

        # Table of Contents
        elements.append(Paragraph("TABLE OF CONTENTS", styles["heading"]))
        toc_items = [
            "1. KoreNation Certificate & Sovereign Grant",
            "2. Treasury Vault Summary",
            "3. Account Summary",
            "4. Sovereign Surety Bond Certificate",
            "5. Custodial Certificate",
            "6. Credit Lines & Liquidity Pools",
            "7. NCD Certificates (per bank)",
            "8. ISIN/CUSIP Registration Certificates",
            "9. Clearstream Registration",
            "10. Euroclear Registration",
            "11. Binance Registration & CSB Token",
            "12. Lloyd's of London Insurance Certificates",
            "13. Ownership Certificates",
            "14. PACS.008 Payment Message",
            "15. SWIFT MT103 Payment Message",
            "16. UETR Records",
            "17. Ledger Entries",
            "18. Broadcast Records",
            "19. Vault Account Black Screen",
            "20. Treasury Operations Handbook",
            "21. Welcome Pack & Onboarding Guide",
            "22. KoreNation Manifesto",
            "23. KoreNation Letter (Term Sheet)",
            "24. Nation Briefing Pack",
        ]
        for item in toc_items:
            elements.append(Paragraph(item, styles["body"]))
        elements.append(PageBreak())

        # === 1. KORENATION CERTIFICATE ===
        self._add_header(elements, "KORENATION SOVEREIGN GRANT CERTIFICATE", vault.country_name, styles)
        elements.append(Paragraph(
            f"This certifies that the Sovereign Nation of <b>{vault.country_name}</b> has been granted "
            f"<b>${vault.grant_usd:,.2f} USD</b> (equivalent to <b>{vault.currency} {vault.grant_local:,.2f}</b>) "
            f"by KoreNation, the Treasury of the African Finance Regulatory Authority (AFRA) and "
            f"the African Central Bank (ACB).",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"The grant is held in sovereign treasury vault <b>{vault.vault_id}</b> within "
            f"<b>{vault.central_bank}</b>, fully integrated in production, registered through "
            f"onboarding, profile activated, and ready to use.",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"Deposit Reference: <b>Welcome to KoreNation</b>",
            styles["body"],
        ))
        cert_data = [
            ["Field", "Value"],
            ["Grant Amount (USD)", f"${vault.grant_usd:,.2f}"],
            ["Grant Amount (Local)", f"{vault.currency} {vault.grant_local:,.2f}"],
            ["Vault ID", vault.vault_id],
            ["Treasury Account", vault.treasury_account_id],
            ["Central Bank", vault.central_bank],
            ["FX Rate", f"1 USD = {vault.fx_rate_to_usd:,.4f} {vault.currency}"],
            ["Status", vault.vault_status],
            ["Seal Hash", vault.seal_hash[:32] + "..."],
        ]
        self._add_table(elements, cert_data, col_widths=[150, 350])
        self._add_seal(elements, vault.seal_hash, styles)
        elements.append(PageBreak())

        # === 2. VAULT SUMMARY ===
        elements.append(Paragraph("TREASURY VAULT SUMMARY", styles["heading"]))
        vault_data = [
            ["Property", "Value"],
            ["Vault ID", vault.vault_id],
            ["Country", f"{vault.country_name} ({vault.country_iso2}/{vault.country_iso3})"],
            ["Central Bank", vault.central_bank],
            ["Currency", vault.currency],
            ["FX Rate to USD", f"{vault.fx_rate_to_usd:,.4f}"],
            ["Grant (USD)", f"${vault.grant_usd:,.2f}"],
            ["Grant (Local)", f"{vault.currency} {vault.grant_local:,.2f}"],
            ["Treasury Account", vault.treasury_account_id],
            ["Operating Account", vault.operating_account_id],
            ["Reserve Account", vault.reserve_account_id],
            ["Onboarding", vault.onboarding_status],
            ["Profile", vault.profile_status],
            ["Registration", vault.registration_status],
            ["Integration", vault.integration_status],
            ["Vault Status", vault.vault_status],
            ["Rails", ", ".join(vault.rails_connected)],
            ["mTLS Fingerprint", vault.mtls_cert_fingerprint[:40]],
            ["Created", vault.created_at],
            ["Activated", vault.activated_at],
        ]
        self._add_table(elements, vault_data, col_widths=[150, 350])
        elements.append(PageBreak())

        # === 3. ACCOUNT SUMMARY ===
        elements.append(Paragraph("ACCOUNT SUMMARY", styles["heading"]))
        acct_data = [
            ["Account", "ID", "Type", "Balance (USD)", "Balance (Local)"],
            ["Treasury", vault.treasury_account_id, "SOVEREIGN_TREASURY",
             f"${vault.grant_usd:,.2f}", f"{vault.currency} {vault.grant_local:,.2f}"],
            ["Operating", vault.operating_account_id, "OPERATING",
             "$0.00", f"{vault.currency} 0.00"],
            ["Reserve", vault.reserve_account_id, "RESERVE",
             "$0.00", f"{vault.currency} 0.00"],
        ]
        self._add_table(elements, acct_data, col_widths=[80, 130, 100, 100, 100])
        elements.append(PageBreak())

        # === 4. SURETY BOND ===
        if vault.surety_bond:
            bond = vault.surety_bond
            elements.append(Paragraph("SOVEREIGN SURETY BOND CERTIFICATE", styles["cert_title"]))
            elements.append(Paragraph(
                f"This sovereign surety bond is issued by <b>{bond.underwriter}</b> "
                f"in favour of <b>{bond.beneficiary}</b>, providing <b>{bond.coverage_pct:.0f}%</b> "
                f"coverage on the principal amount of <b>${bond.principal_usd:,.2f} USD</b>.",
                styles["body"],
            ))
            bond_data = [
                ["Field", "Value"],
                ["Bond ID", bond.bond_id],
                ["Type", bond.bond_type],
                ["Issuer", bond.issuer],
                ["Underwriter", bond.underwriter],
                ["Policy Number", bond.policy_number],
                ["Beneficiary", bond.beneficiary],
                ["Principal (USD)", f"${bond.principal_usd:,.2f}"],
                ["Coverage", f"{bond.coverage_pct:.0f}%"],
                ["Coverage (USD)", f"${bond.coverage_usd:,.2f}"],
                ["Effective Date", bond.effective_date],
                ["Expiry Date", bond.expiry_date],
                ["Status", bond.status],
                ["Seal Hash", bond.seal_hash[:32] + "..."],
            ]
            self._add_table(elements, bond_data, col_widths=[150, 350])
            self._add_seal(elements, bond.seal_hash, styles)
            elements.append(PageBreak())

        # === 5. CUSTODIAL CERTIFICATE ===
        if vault.custodial_cert:
            cert = vault.custodial_cert
            elements.append(Paragraph("CUSTODIAL CERTIFICATE", styles["cert_title"]))
            elements.append(Paragraph(
                f"This custodial certificate confirms that <b>{cert.custodian}</b> holds "
                f"<b>${cert.asset_value_usd:,.2f} USD</b> equivalent in trust for "
                f"<b>{cert.beneficiary_country}</b> via <b>{cert.beneficiary_central_bank}</b>.",
                styles["body"],
            ))
            cust_data = [
                ["Field", "Value"],
                ["Certificate ID", cert.cert_id],
                ["Type", cert.cert_type],
                ["Custodian", cert.custodian],
                ["Beneficiary Country", cert.beneficiary_country],
                ["Beneficiary Central Bank", cert.beneficiary_central_bank],
                ["Asset Description", cert.asset_description],
                ["Asset Value (USD)", f"${cert.asset_value_usd:,.2f}"],
                ["Asset Value (Local)", f"{cert.local_currency} {cert.asset_value_local:,.2f}"],
                ["Vault ID", cert.vault_id],
                ["Account ID", cert.account_id],
                ["Status", cert.status],
                ["Seal Hash", cert.seal_hash[:32] + "..."],
            ]
            self._add_table(elements, cust_data, col_widths=[160, 340])
            self._add_seal(elements, cert.seal_hash, styles)
            elements.append(PageBreak())

        # === 6. CREDIT LINES & LIQUIDITY POOLS ===
        elements.append(Paragraph("CREDIT LINES & LIQUIDITY POOLS", styles["heading"]))
        if vault.credit_lines:
            elements.append(Paragraph("Credit Lines", styles["heading2"]))
            cl_data = [["Line ID", "Type", "Limit (USD)", "Available", "Rate", "Tenor", "Status"]]
            for cl in vault.credit_lines:
                cl_data.append([
                    cl.line_id, cl.facility_type,
                    f"${cl.limit_usd:,.2f}", f"${cl.available_usd:,.2f}",
                    f"{cl.interest_rate:.2f}%", f"{cl.tenor_years}yr", cl.status,
                ])
            self._add_table(elements, cl_data, col_widths=[85, 100, 80, 80, 40, 40, 55])

        if vault.liquidity_pools:
            elements.append(Paragraph("Liquidity Pools", styles["heading2"]))
            lp_data = [["Pool ID", "Type", "Total (USD)", "Available", "Reserved", "Utilization", "Status"]]
            for lp in vault.liquidity_pools:
                lp_data.append([
                    lp.pool_id, lp.pool_type,
                    f"${lp.total_liquidity_usd:,.2f}", f"${lp.available_liquidity_usd:,.2f}",
                    f"${lp.reserved_usd:,.2f}", f"{lp.utilization_pct:.1f}%", lp.status,
                ])
            self._add_table(elements, lp_data, col_widths=[85, 100, 80, 80, 60, 50, 55])
        elements.append(PageBreak())

        # === 7-13. NCD CERTIFICATES (per bank) ===
        for ncd in ncds:
            elements.append(Paragraph(f"NCD CERTIFICATE — {ncd.bank_name.upper()}", styles["cert_title"]))
            elements.append(Paragraph(
                f"Negotiable Certificate of Deposit issued by <b>KoreNation</b> "
                f"in the name of <b>{ncd.bank_name}</b>, face value <b>${ncd.face_value_usd:,.2f} USD</b>, "
                f"<b>{ncd.tenor_years}-year</b> maturity, <b>{ncd.coupon_rate_pct:.1f}%</b> coupon, "
                f"immediately <b>callable and puttable by holder</b>.",
                styles["body"],
            ))
            ncd_data = [
                ["Field", "Value"],
                ["NCD ID", ncd.ncd_id],
                ["Instrument Name", ncd.instrument_name],
                ["Issuer", ncd.issuer],
                ["Bank", ncd.bank_name],
                ["Country", f"{ncd.country_name} ({ncd.country_iso2})"],
                ["Face Value", f"${ncd.face_value_usd:,.2f} USD"],
                ["Coupon Rate", f"{ncd.coupon_rate_pct:.1f}%"],
                ["Tenor", f"{ncd.tenor_years} years"],
                ["Maturity Date", ncd.maturity_date],
                ["Callable", f"Yes — by {ncd.callable_by}"],
                ["Puttable", f"Yes — by {ncd.puttable_by}"],
                ["Deposit Reference", ncd.deposit_reference],
                ["ISIN", ncd.isin],
                ["CUSIP", ncd.cusip],
                ["Globally Searchable", "Yes — Permanent"],
                ["Globally Transferable", "Yes"],
                ["Immutable", "Yes — Once Issued"],
                ["CSB Tokenizable", "Yes — BEP-20"],
            ]
            self._add_table(elements, ncd_data, col_widths=[140, 360])

            # Clearstream Registration
            if ncd.clearstream:
                elements.append(Paragraph("Clearstream Registration", styles["heading2"]))
                clr_data = [
                    ["Field", "Value"],
                    ["Registration ID", ncd.clearstream.registration_id],
                    ["Account", ncd.clearstream.clearstream_account],
                    ["ISIN", ncd.clearstream.isin],
                    ["CUSIP", ncd.clearstream.cusip],
                    ["Status", ncd.clearstream.status],
                    ["Searchable", "Yes"],
                    ["Transferable", "Yes"],
                ]
                self._add_table(elements, clr_data, col_widths=[140, 360])

            # Euroclear Registration
            if ncd.euroclear:
                elements.append(Paragraph("Euroclear Registration", styles["heading2"]))
                eur_data = [
                    ["Field", "Value"],
                    ["Registration ID", ncd.euroclear.registration_id],
                    ["Account", ncd.euroclear.euroclear_account],
                    ["ISIN", ncd.euroclear.isin],
                    ["CUSIP", ncd.euroclear.cusip],
                    ["Status", ncd.euroclear.status],
                    ["Searchable", "Yes"],
                    ["Transferable", "Yes"],
                ]
                self._add_table(elements, eur_data, col_widths=[140, 360])

            # Binance Registration
            if ncd.binance:
                elements.append(Paragraph("Binance Registration & CSB Token", styles["heading2"]))
                bnb_data = [
                    ["Field", "Value"],
                    ["Registration ID", ncd.binance.registration_id],
                    ["Token ID", ncd.binance.binance_token_id],
                    ["Token Standard", ncd.binance.token_standard],
                    ["ISIN", ncd.binance.isin],
                    ["CUSIP", ncd.binance.cusip],
                    ["Tokenizable", "Yes — by Holder or Issuer"],
                    ["Status", ncd.binance.status],
                    ["Searchable", "Yes"],
                    ["Transferable", "Yes"],
                ]
                self._add_table(elements, bnb_data, col_widths=[140, 360])

            # Insurance Certificate
            if ncd.insurance:
                ins = ncd.insurance
                elements.append(Paragraph("Lloyd's of London Insurance Certificate", styles["heading2"]))
                ins_data = [
                    ["Field", "Value"],
                    ["Certificate ID", ins.cert_id],
                    ["Insurer", ins.insurer],
                    ["Policy Number", ins.policy_number],
                    ["Insured Instrument", ins.insured_instrument],
                    ["ISIN", ins.insured_isin],
                    ["CUSIP", ins.insured_cusip],
                    ["Principal", f"${ins.principal_usd:,.2f} USD"],
                    ["Coverage", f"{ins.coverage_pct:.0f}%"],
                    ["Coverage (USD)", f"${ins.coverage_usd:,.2f}"],
                    ["Effective", ins.effective_date],
                    ["Expiry", ins.expiry_date],
                    ["Status", ins.status],
                ]
                self._add_table(elements, ins_data, col_widths=[140, 360])

            # Ownership Certificate
            if ncd.ownership:
                own = ncd.ownership
                elements.append(Paragraph("Ownership Certificate", styles["heading2"]))
                own_data = [
                    ["Field", "Value"],
                    ["Certificate ID", own.cert_id],
                    ["Instrument", own.instrument_name],
                    ["ISIN", own.isin],
                    ["CUSIP", own.cusip],
                    ["Holder", own.holder_name],
                    ["Holder Type", own.holder_type],
                    ["Beneficial Owner", own.beneficial_owner],
                    ["Status", own.status],
                ]
                self._add_table(elements, own_data, col_widths=[140, 360])

            # Instructions
            elements.append(Paragraph("How to Locate, Call, or Put this NCD", styles["heading2"]))
            elements.append(Paragraph(
                f"<b>1. Locate on Balance Sheet:</b> Contact {ncd.bank_name} and reference "
                f"NCD ID <b>{ncd.ncd_id}</b>, ISIN <b>{ncd.isin}</b>, or CUSIP <b>{ncd.cusip}</b>. "
                f"The NCD is registered under deposit reference 'Welcome to KoreNation'.",
                styles["body"],
            ))
            elements.append(Paragraph(
                f"<b>2. Search Globally:</b> Search for ISIN {ncd.isin} or CUSIP {ncd.cusip} on "
                f"Clearstream, Euroclear, Binance, Nexus, or LexisNexis. The instrument is "
                f"permanently registered and globally searchable.",
                styles["body"],
            ))
            elements.append(Paragraph(
                f"<b>3. Call the NCD:</b> As holder, submit a call notice to {ncd.bank_name} "
                f"referencing ISIN {ncd.isin}. The NCD is immediately callable by holder.",
                styles["body"],
            ))
            elements.append(Paragraph(
                f"<b>4. Put the NCD:</b> As holder, submit a put notice to {ncd.bank_name} "
                f"referencing CUSIP {ncd.cusip}. The NCD is immediately puttable by holder.",
                styles["body"],
            ))
            elements.append(Paragraph(
                f"<b>5. Tokenize as CSB:</b> Request tokenization via Binance token ID "
                f"{ncd.binance.binance_token_id if ncd.binance else 'N/A'} (BEP-20 standard). "
                f"Tokenizable by holder or issuer.",
                styles["body"],
            ))
            elements.append(Paragraph(
                f"<b>6. Contact Bank:</b> {ncd.bank_name}, {ncd.country_name}. "
                f"Reference: Welcome to KoreNation.",
                styles["body"],
            ))
            self._add_seal(elements, ncd.seal_hash, styles)
            elements.append(PageBreak())

        # === 14. PACS.008 ===
        if uetrs:
            uetr = uetrs[0]
            elements.append(Paragraph("PACS.008 — FI TO FI CUSTOMER CREDIT TRANSFER", styles["heading"]))
            pacs_xml = _generate_pacs008_xml(uetr, vault)
            # Add QR code for PACS.008
            qr_data = json.dumps({
                "type": "PACS.008", "uetr": uetr.uetr_dashed, "uetr_compact": uetr.uetr_compact,
                "amount_usd": vault.grant_usd, "sender": "KoreNation",
                "receiver": vault.central_bank, "country": vault.country_name,
            })
            qr_buf = _make_qr_image(qr_data)
            if qr_buf:
                elements.append(Image(qr_buf, width=1.5 * inch, height=1.5 * inch))
                elements.append(Spacer(1, 5))
                elements.append(Paragraph("Scan QR code for payment details", styles["small"]))

            # Add barcode for UETR
            bc_buf = _make_barcode_image(uetr.uetr_compact)
            if bc_buf:
                elements.append(Image(bc_buf, width=4 * inch, height=0.8 * inch))
                elements.append(Paragraph(f"UETR: {uetr.uetr_compact}", styles["small"]))

            elements.append(Spacer(1, 10))
            for line in pacs_xml.split("\n"):
                elements.append(Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), styles["mono"]))
            elements.append(PageBreak())

            # === 15. MT103 ===
            elements.append(Paragraph("SWIFT MT103 — SINGLE CUSTOMER CREDIT TRANSFER", styles["heading"]))
            mt103_text = _generate_mt103(uetr, vault)

            # QR code for MT103
            mt_qr_data = json.dumps({
                "type": "MT103", "uetr": uetr.uetr_dashed, "uetr_compact": uetr.uetr_compact,
                "amount_usd": vault.grant_usd, "sender": "KoreNation",
                "receiver": vault.central_bank,
            })
            mt_qr_buf = _make_qr_image(mt_qr_data)
            if mt_qr_buf:
                elements.append(Image(mt_qr_buf, width=1.5 * inch, height=1.5 * inch))
                elements.append(Paragraph("Scan QR code for MT103 details", styles["small"]))

            # Barcode
            bc_buf2 = _make_barcode_image(uetr.uetr_dashed.replace("-", ""))
            if bc_buf2:
                elements.append(Image(bc_buf2, width=4 * inch, height=0.8 * inch))

            elements.append(Spacer(1, 10))
            for line in mt103_text.split("\n"):
                elements.append(Paragraph(line, styles["mono"]))
            elements.append(PageBreak())

            # === 16. UETR RECORDS ===
            elements.append(Paragraph("UETR RECORDS", styles["heading"]))
            for u in uetrs:
                uetr_data = [
                    ["Field", "Value"],
                    ["UETR (Dashed)", u.uetr_dashed],
                    ["UETR (Compact)", u.uetr_compact],
                    ["Transaction Type", u.transaction_type],
                    ["Sender", u.sender_name],
                    ["Receiver", u.receiver_name],
                    ["Amount (USD)", f"${u.amount_usd:,.2f}"],
                    ["Amount (Local)", f"{u.local_currency} {u.amount_local:,.2f}"],
                    ["Status", u.status],
                    ["Settlement", u.settlement_method],
                    ["Claimable", "Yes — Globally"],
                    ["Searchable", "Yes — Permanently"],
                    ["Immutable", "Yes — Once Issued"],
                    ["Broadcast Count", str(u.broadcast_count)],
                    ["Deposit Reference", u.deposit_reference],
                ]
                self._add_table(elements, uetr_data, col_widths=[140, 360])
            elements.append(PageBreak())

        # === 17. LEDGER ENTRIES ===
        if ledger_entries:
            elements.append(Paragraph("LEDGER ENTRIES", styles["heading"]))
            for entry in ledger_entries:
                le_data = [
                    ["Field", "Value"],
                    ["Entry ID", entry.entry_id],
                    ["Type", entry.ledger_type],
                    ["Narration", entry.narration],
                    ["Credit (USD)", f"${entry.credit_usd:,.2f}"],
                    ["Debit (USD)", f"${entry.debit_usd:,.2f}"],
                    ["Balance (USD)", f"${entry.balance_usd:,.2f}"],
                    ["Immutable", "Yes"],
                    ["Broadcast", str(entry.broadcast_count)],
                ]
                self._add_table(elements, le_data, col_widths=[120, 380])
            elements.append(PageBreak())

        # === 18. BROADCASTS ===
        if broadcasts:
            elements.append(Paragraph("BROADCAST RECORDS", styles["heading"]))
            for bcast in broadcasts[:10]:
                bc_data = [
                    ["Field", "Value"],
                    ["Message ID", bcast.message_id],
                    ["Type", bcast.broadcast_type],
                    ["Subject", bcast.subject[:80]],
                    ["Channel", bcast.channel],
                    ["Priority", bcast.priority],
                    ["Delivery Count", str(bcast.delivery_count)],
                    ["Recipients", ", ".join(bcast.recipients[:5]) + "..."],
                ]
                self._add_table(elements, bc_data, col_widths=[120, 380])
            elements.append(PageBreak())

        # === 19. BLACK SCREEN ===
        elements.append(Paragraph("VAULT & ACCOUNT BLACK SCREENS", styles["heading"]))
        # Treasury account black screen
        treasury_screen = _make_black_screen_png(
            f"SOVEREIGN TREASURY VAULT — {vault.country_name.upper()}",
            [
                f"Vault ID:        {vault.vault_id}",
                f"Account:         {vault.treasury_account_id}",
                f"Country:         {vault.country_name} ({vault.country_iso2})",
                f"Central Bank:    {vault.central_bank}",
                f"Balance (USD):   ${vault.grant_usd:,.2f}",
                f"Balance (Local): {vault.currency} {vault.grant_local:,.2f}",
                f"Status:          {vault.vault_status}",
                f"Integration:     {vault.integration_status}",
                f"Rails:           {', '.join(vault.rails_connected[:4])}",
                f"Seal:            {vault.seal_hash[:40]}...",
                f"Activated:       {vault.activated_at}",
                f"---",
                f"KoreNation Sovereign Treasury | AFRA | ACB",
            ],
        )
        elements.append(Image(treasury_screen, width=6 * inch, height=3 * inch))
        elements.append(Spacer(1, 10))

        # Operating account
        ops_screen = _make_black_screen_png(
            f"OPERATING ACCOUNT — {vault.country_name.upper()}",
            [
                f"Account ID:      {vault.operating_account_id}",
                f"Type:            OPERATING",
                f"Balance (USD):   $0.00",
                f"Balance (Local): {vault.currency} 0.00",
                f"Status:          ACTIVE",
                f"Vault:           {vault.vault_id}",
            ],
        )
        elements.append(Image(ops_screen, width=6 * inch, height=3 * inch))
        elements.append(Spacer(1, 10))

        # Reserve account
        res_screen = _make_black_screen_png(
            f"RESERVE ACCOUNT — {vault.country_name.upper()}",
            [
                f"Account ID:      {vault.reserve_account_id}",
                f"Type:            RESERVE",
                f"Balance (USD):   $0.00",
                f"Balance (Local): {vault.currency} 0.00",
                f"Status:          ACTIVE",
                f"Vault:           {vault.vault_id}",
            ],
        )
        elements.append(Image(res_screen, width=6 * inch, height=3 * inch))
        elements.append(PageBreak())

        # === 20. TREASURY OPS HANDBOOK ===
        elements.append(Paragraph("TREASURY OPERATIONS HANDBOOK", styles["heading"]))
        elements.append(Paragraph(
            f"This handbook provides operational guidance for managing the sovereign treasury vault "
            f"and associated accounts for {vault.country_name}.",
            styles["body"],
        ))
        handbook_sections = [
            ("1. Vault Access", f"Access the sovereign treasury vault via KoreNet at https://korenation.korenet.cloud. "
             f"Authenticate using your mTLS certificate (fingerprint: {vault.mtls_cert_fingerprint[:20]}...). "
             f"Your vault ID is {vault.vault_id}."),
            ("2. Balance Inquiry", f"Query your balance via the /api/sovereign/vault/{vault.vault_id} endpoint or "
             f"through the KoreNet dashboard. Current balance: ${vault.grant_usd:,.2f} USD / "
             f"{vault.currency} {vault.grant_local:,.2f}."),
            ("3. Fund Transfer", f"Initiate transfers via RTGS, SWIFT, PASA, PayShap, or PAPSS. "
             f"All transfers require UETR issuance and are recorded in the immutable global ledger."),
            ("4. Rail Configuration", f"Connected rails: {', '.join(vault.rails_connected)}. "
             f"Additional rails can be configured via the onboarding portal."),
            ("5. NCD Management", f"Your country has {len(ncds)} NCDs across banks. "
             f"Each is callable/puttable by holder. Contact the bank to exercise."),
            ("6. Reporting", f"Access reports via /api/sovereign/reports/{vault.country_iso2}. "
             f"All reports are generated in real-time from the immutable ledger."),
            ("7. Security", f"All operations are secured with mTLS, SHA-256 cryptographic seals, "
             f"and sovereign surety bonds backed by Lloyd's of London at 200%."),
            ("8. Support", f"Contact KoreNation: bryan@korecollective.co.za | +27 73 855 5959 | +27 71 233 7311"),
        ]
        for title, body in handbook_sections:
            elements.append(Paragraph(title, styles["heading2"]))
            elements.append(Paragraph(body, styles["body"]))
        elements.append(PageBreak())

        # === 21. WELCOME PACK ===
        elements.append(Paragraph("WELCOME PACK — ONBOARDING GUIDE", styles["heading"]))
        elements.append(Paragraph(
            f"Welcome to KoreNation, Sovereign Nation of {vault.country_name}!",
            styles["subtitle"],
        ))
        welcome_sections = [
            ("Getting Started", f"1. Visit https://korenation.korenet.cloud\n"
             f"2. Complete the sovereign onboarding form\n"
             f"3. Upload your government credentials\n"
             f"4. Receive your mTLS certificate\n"
             f"5. Access your sovereign treasury vault"),
            ("Your Credentials", f"Vault ID: {vault.vault_id}\n"
             f"Treasury Account: {vault.treasury_account_id}\n"
             f"Operating Account: {vault.operating_account_id}\n"
             f"Reserve Account: {vault.reserve_account_id}\n"
             f"mTLS Fingerprint: {vault.mtls_cert_fingerprint[:40]}"),
            ("Connecting Rails", f"Your vault is pre-connected to: {', '.join(vault.rails_connected)}. "
             f"To add additional rails or configure custom routing, contact the KoreNet operations team."),
            ("Drawing Funds", f"Funds can be drawn via any connected rail. Submit a transfer request "
             f"through the KoreNet API or dashboard. All transfers generate immutable UETR records."),
            ("Sahara Sands", f"We recommend connecting to Sahara Sands, our African Settlement Network, "
             f"for cross-border payments across all 54 African nations."),
            ("Contact", f"KoreNation Operations\n"
             f"Email: bryan@korecollective.co.za\n"
             f"Phone: +27 73 855 5959 | +27 71 233 7311\n"
             f"Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa"),
        ]
        for title, body in welcome_sections:
            elements.append(Paragraph(title, styles["heading2"]))
            for line in body.split("\n"):
                elements.append(Paragraph(line, styles["body"]))
        elements.append(PageBreak())

        # === 22. MANIFESTO ===
        elements.append(Paragraph("KORENATION MANIFESTO", styles["heading"]))
        manifesto = MANIFESTO_TEXT.format(date=datetime.now(timezone.utc).strftime("%d %B %Y"))
        manifesto_paras = manifesto.split("\n\n")
        for i, para in enumerate(manifesto_paras):
            if i == len(manifesto_paras) - 1 and os.path.isfile(GOVERNOR_SIGNATURE):
                elements.append(Image(GOVERNOR_SIGNATURE, width=1.9 * inch, height=0.63 * inch))
                elements.append(Spacer(1, 4))
            elements.append(Paragraph(para.replace("\n", "<br/>"), styles["body"]))
            elements.append(Spacer(1, 6))
        elements.append(PageBreak())

        # === 23. KORENATION LETTER ===
        elements.append(Paragraph("KORENATION LETTER — TERM SHEET FOR GRANTS", styles["heading"]))
        if self.logo_path and os.path.exists(self.logo_path):
            try:
                elements.append(Image(self.logo_path, width=2 * inch, height=1.2 * inch))
                elements.append(Spacer(1, 10))
            except Exception as _img_exc:
                logger.warning("PDF logo image load failed (%s): %s", self.logo_path, _img_exc)
        letter_paras = KORENATION_LETTER.split("\n\n")
        for i, para in enumerate(letter_paras):
            if i == len(letter_paras) - 1 and os.path.isfile(GOVERNOR_SIGNATURE):
                elements.append(Image(GOVERNOR_SIGNATURE, width=1.9 * inch, height=0.63 * inch))
                elements.append(Spacer(1, 4))
            elements.append(Paragraph(para.replace("\n", "<br/>"), styles["body"]))
            elements.append(Spacer(1, 6))
        elements.append(PageBreak())

        # === 24. NATION BRIEFING ===
        elements.append(Paragraph(f"NATION BRIEFING — {vault.country_name.upper()}", styles["heading"]))
        elements.append(Paragraph(
            f"This briefing provides a comprehensive overview of the KoreNation sovereign "
            f"infrastructure deployed for {vault.country_name}.",
            styles["body"],
        ))
        briefing_data = [
            ["Metric", "Value"],
            ["Country", f"{vault.country_name} ({vault.country_iso2}/{vault.country_iso3})"],
            ["Central Bank", vault.central_bank],
            ["Currency", vault.currency],
            ["Grant Amount", f"${vault.grant_usd:,.2f} USD"],
            ["Local Equivalent", f"{vault.currency} {vault.grant_local:,.2f}"],
            ["NCDs Issued", str(len(ncds))],
            ["Total NCD Value", f"${len(ncds) * 500_000_000:,.2f} USD"],
            ["UETRs Issued", str(len(uetrs))],
            ["Ledger Entries", str(len(ledger_entries))],
            ["Broadcasts", str(len(broadcasts))],
            ["Connected Rails", ", ".join(vault.rails_connected)],
            ["Surety Bond", f"200% — ${vault.grant_usd * 2:,.2f} USD (Lloyd's of London)"],
            ["Vault Status", vault.vault_status],
            ["Integration", vault.integration_status],
        ]
        self._add_table(elements, briefing_data, col_widths=[140, 360])

        elements.append(Paragraph("Infrastructure Summary", styles["heading2"]))
        elements.append(Paragraph(
            f"KoreNation has deployed complete sovereign financial infrastructure for {vault.country_name}, "
            f"including a fully funded treasury vault with ${vault.grant_usd:,.2f} USD, "
            f"{len(ncds)} NCDs across major banks totalling ${len(ncds) * 500_000_000:,.2f} USD, "
            f"all backed by Lloyd's of London at 200%, registered with Clearstream, Euroclear, "
            f"and Binance, searchable on Nexus and LexisNexis, and connected via "
            f"{len(vault.rails_connected)} payment rails.",
            styles["body"],
        ))
        elements.append(Paragraph(
            f"We are the Treasury of AFRA and ACB. Welcome to KoreNation.",
            styles["subtitle"],
        ))
        self._add_seal(elements, vault.seal_hash, styles)

        # Build the PDF — initials stamped in the footer of every page
        doc.build(
            elements,
            onFirstPage=_page_footer_initials,
            onLaterPages=_page_footer_initials,
        )
        self._generated_files.append(filepath)
        return filepath

    def generate_all(self) -> Dict[str, Any]:
        """Generate sovereign binders for all 54 African nations."""
        if not self._initialized:
            self.initialize()

        generated = []
        errors = []
        for nation in AFRICA_NATIONS:
            try:
                filepath = self.generate_country_binder(nation["iso2"])
                if filepath:
                    generated.append({"country": nation["name"], "iso2": nation["iso2"], "file": filepath})
            except Exception as e:
                errors.append({"country": nation["name"], "error": str(e)})

        # Lock everything
        vault_lock = self.vault_mgr.lock_all()
        ncd_lock = self.ncd_registry.lock_all()
        uetr_lock = self.uetr_tracker.lock_all()
        ledger_lock = self.ledger_sync.lock_all()
        broadcast_lock = self.broadcast_engine.lock_all()

        # Final broadcast — lock-in
        self.broadcast_engine.broadcast_lock_in()

        # Final rebroadcast all
        self.broadcast_engine.rebroadcast_all()

        return {
            "generated": len(generated),
            "errors": len(errors),
            "error_details": errors,
            "files": [g["file"] for g in generated],
            "locks": {
                "vaults": vault_lock,
                "ncds": ncd_lock,
                "uetrs": uetr_lock,
                "ledger": ledger_lock,
                "broadcasts": broadcast_lock,
            },
            "generated_at": _utcnow(),
        }

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "service": "SovereignBinderGenerator",
            "initialized": self._initialized,
            "locked": self._locked,
            "generated_files": len(self._generated_files),
            "vault_dashboard": self.vault_mgr.get_dashboard(),
            "ncd_dashboard": self.ncd_registry.get_dashboard(),
            "uetr_dashboard": self.uetr_tracker.get_dashboard(),
            "ledger_dashboard": self.ledger_sync.get_dashboard(),
            "broadcast_dashboard": self.broadcast_engine.get_dashboard(),
        }
