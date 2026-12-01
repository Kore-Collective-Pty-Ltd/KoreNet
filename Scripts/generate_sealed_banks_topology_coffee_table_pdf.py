#!/usr/bin/env python3

# -*- coding: utf-8 -*-

"""Coffee-table institutional PDF: sealed bank corridor topology atlas.



Loads all sovereign-sealed primary corridors, resolves host accounts via sovereign

stack (optional --live-stack), enriches unified balances from evidence/API, renders

per-bank topology diagrams, and compiles a marketing-grade PDF.



Output:

  deployments/sovereign_evidence/sealed_banks_topology_atlas_<ts>/

    sealed_banks_topology_atlas.pdf

    per_bank/*.png

    atlas_manifest.json



Document generation only - no payment execution.

"""

from __future__ import annotations



import argparse
import importlib.util
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple



REPO = Path(__file__).resolve().parents[1]

EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence"
CERT_ROOT = EVIDENCE_ROOT / "integration_certificates"

sys.path.insert(0, str(REPO))

sys.path.insert(0, str(REPO / "Scripts"))



from reportlab.lib import colors

from reportlab.lib.enums import TA_CENTER, TA_LEFT

from reportlab.lib.pagesizes import A4, landscape

from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

from reportlab.lib.units import inch

from reportlab.platypus import (

    Image as RLImage,

    PageBreak,

    Paragraph,

    SimpleDocTemplate,

    Spacer,

    Table,

    TableStyle,

    BaseDocTemplate,

    PageTemplate,

    Frame,

    NextPageTemplate,

)



from korenet_infrastructure.sovereign.corridor_topology_diagram import (  # noqa: E402

    _find_balance_evidence,

    _fmt_money,

    load_corridor_spec_from_sealed_corridor,

    render_corridor_topology_png,

    topology_block_with_balances,

)

from korenet_infrastructure.sovereign.global_topology_atlas import (  # noqa: E402
    CONTINENT_LABELS,
    CONTINENT_ORDER,
    DEFAULT_ATLAS_DIR,
    render_full_atlas,
)
from korenet_infrastructure.sovereign.sealed_bank_registry import (  # noqa: E402
    _slug_from_edge,
    corridor_activation_rows,
    primary_corridors,
    vault_id_for,
)

from korenet_infrastructure.sovereign.sovereign_corridor_config import CorridorRecord  # noqa: E402



NAVY = colors.HexColor("#0B1F3A")

GOLD = colors.HexColor("#C5A572")

SLATE = colors.HexColor("#475569")

MIST = colors.HexColor("#E8EDF4")

VERSION = "7.7.7"

_CERT_PDF_RENDERER: Any = None


def _load_cert_pdf_renderer() -> Any:
    global _CERT_PDF_RENDERER
    if _CERT_PDF_RENDERER is not None:
        return _CERT_PDF_RENDERER
    spec = importlib.util.spec_from_file_location(
        "generate_integration_certificate_pdfs",
        REPO / "Scripts" / "generate_integration_certificate_pdfs.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    _CERT_PDF_RENDERER = mod
    return mod


def _bic_country(swift: str) -> str:
    s = (swift or "").upper()
    if len(s) >= 6:
        return s[4:6]
    return "XX"


def _resolve_integration_certificate(
    swift: str,
    *,
    cert_cache_dir: Path,
    include_certificates: bool,
) -> Dict[str, Any]:
    """Locate or materialize integration certificate artifacts for a BIC."""
    swift_u = (swift or "").upper()
    cert_dir = CERT_ROOT / swift_u
    json_path = cert_dir / "integration_certificate.json"
    html_path = cert_dir / "integration_certificate.html"
    pdf_path = cert_dir / "integration_certificate.pdf"
    meta: Dict[str, Any] = {
        "certificateMissing": True,
        "certificateJson": None,
        "certificateHtml": None,
        "certificatePdf": None,
        "certificateId": None,
        "country": _bic_country(swift_u),
    }
    if not include_certificates:
        return meta
    if json_path.is_file():
        meta["certificateJson"] = str(json_path)
        try:
            cert = json.loads(json_path.read_text(encoding="utf-8"))
            meta["country"] = str(cert.get("country") or meta["country"]).upper()
            meta["certificateId"] = cert.get("certificateId")
        except (json.JSONDecodeError, OSError):
            cert = None
    else:
        cert = None
    if html_path.is_file():
        meta["certificateHtml"] = str(html_path)
    if pdf_path.is_file():
        meta["certificateMissing"] = False
        meta["certificatePdf"] = str(pdf_path)
        return meta
    if cert is None:
        return meta
    cert_cache_dir.mkdir(parents=True, exist_ok=True)
    cached_pdf = cert_cache_dir / f"{swift_u}_integration_certificate.pdf"
    if not cached_pdf.is_file():
        try:
            renderer = _load_cert_pdf_renderer()
            renderer.render_integration_certificate_pdf(cert, cached_pdf)
        except Exception:
            return meta
    if cached_pdf.is_file():
        meta["certificateMissing"] = False
        meta["certificatePdf"] = str(cached_pdf)
    return meta


def _filter_corridors_by_country(
    corridors: List[Dict[str, Any]],
    country: str,
    *,
    include_certificates: bool,
    cert_cache_dir: Path,
) -> List[Dict[str, Any]]:
    cc = country.strip().upper()
    if not cc:
        return corridors
    out: List[Dict[str, Any]] = []
    for c in corridors:
        swift = str(c.get("swift", "")).upper()
        cert_meta = _resolve_integration_certificate(
            swift,
            cert_cache_dir=cert_cache_dir,
            include_certificates=include_certificates,
        )
        bank_country = str(cert_meta.get("country") or _bic_country(swift)).upper()
        if bank_country == cc:
            out.append(c)
    return out


def _group_corridors_by_country(
    corridors: List[Dict[str, Any]],
    *,
    include_certificates: bool,
    cert_cache_dir: Path,
) -> Dict[str, List[Dict[str, Any]]]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for c in corridors:
        swift = str(c.get("swift", "")).upper()
        cert_meta = _resolve_integration_certificate(
            swift,
            cert_cache_dir=cert_cache_dir,
            include_certificates=include_certificates,
        )
        cc = str(cert_meta.get("country") or _bic_country(swift)).upper()
        groups.setdefault(cc, []).append(c)
    return dict(sorted(groups.items()))



def _balance_from_api_body(body: Any, account_number: str) -> Optional[float]:

    if not isinstance(body, dict):

        return None



    def walk(obj: Any) -> Optional[float]:

        if isinstance(obj, dict):

            acct = str(

                obj.get("accountNumber")

                or obj.get("account_number")

                or obj.get("account")

                or ""

            )

            if account_number and acct == account_number:

                for k in (

                    "unifiedBalance",

                    "availableBalance",

                    "currentBalance",

                    "balance",

                    "ledgerBalance",

                    "totalCapacity",

                ):

                    v = obj.get(k)

                    if v is not None:

                        try:

                            return float(str(v).replace(",", ""))

                        except ValueError:

                            pass

            for v in obj.values():

                found = walk(v)

                if found is not None:

                    return found

        elif isinstance(obj, list):

            for item in obj:

                found = walk(item)

                if found is not None:

                    return found

        return None



    return walk(body)





def _resolve_via_sovereign_stack(

    record: CorridorRecord,

    *,

    use_live: bool,

    correlation_id: str,

) -> Tuple[str, Optional[float], str]:

    account = record.account_ref

    balance: Optional[float] = None

    source = "config_pairing"



    if not use_live:

        return account, balance, source



    try:

        from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key, tls_verify

        from korenet_infrastructure.sovereign.corridor_account_sync import SovereignCorridorAccountSync



        load_dotenv()

        try_load_production_lick_key()



        api_base = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

        verify = tls_verify()



        class _Client:

            def get(self, path: str, timeout: int = 120) -> Dict[str, Any]:

                import requests



                url = f"{api_base}{path}"

                headers = apply_lick_headers(

                    {

                        "Content-Type": "application/json",

                        "X-Correlation-Id": correlation_id,

                        "X-Sovereign-Stack-Override": "1",

                        "X-KoreNet-Sovereign-Override": "1",

                    },

                    "{}",

                )

                try:

                    resp = requests.get(url, headers=headers, timeout=timeout, verify=verify)

                    body: Any = resp.json() if resp.text.strip() else {}

                    return {"ok": resp.ok, "status_code": resp.status_code, "body": body}

                except Exception as exc:

                    return {"ok": False, "error": str(exc)}



            def post(self, path: str, payload: Dict[str, Any], timeout: int = 120) -> Dict[str, Any]:

                import requests



                url = f"{api_base}{path}"

                raw = json.dumps(payload, separators=(",", ":"))

                headers = apply_lick_headers(

                    {

                        "Content-Type": "application/json",

                        "X-Correlation-Id": correlation_id,

                        "X-Sovereign-Stack-Override": "1",

                    },

                    raw,

                )

                try:

                    resp = requests.post(

                        url, headers=headers, data=raw.encode("utf-8"), timeout=timeout, verify=verify

                    )

                    body: Any = resp.json() if resp.text.strip() else {}

                    return {"ok": resp.ok, "status_code": resp.status_code, "body": body}

                except Exception as exc:

                    return {"ok": False, "error": str(exc)}



        sync = SovereignCorridorAccountSync(REPO, _Client(), correlation_id)

        resolved = sync.resolve_one(record)

        if resolved.account_number:

            account = resolved.account_number

            source = resolved.source

        inst = sync.fetch_institution(record.canonical_swift)

        if inst.get("ok"):

            balance = _balance_from_api_body(inst.get("body"), account)

    except Exception:

        pass



    if balance is None and account:

        balance = _find_balance_evidence(record.canonical_swift, account)

        if balance:

            source = f"{source}+evidence"



    return account, balance, source





def _build_bank_entry(
    corridor: Dict[str, Any],
    *,
    use_live: bool,
    correlation_id: str,
    png_dir: Path,
    cert_cache_dir: Path,
    include_certificates: bool,
) -> Dict[str, Any]:

    record = CorridorRecord(

        swift=str(corridor.get("swift", "")),

        bank=str(corridor.get("bank", "")),

        vault_id=str(corridor.get("vault_id", "")),

        currency=str(corridor.get("currency", "")),

        account_ref=str(corridor.get("account_ref", "")),

        liquidity_pool_id=str(corridor.get("liquidity_pool_id", "")),

        bank_pairing_id=str(corridor.get("bank_pairing_id", "")),

        treasury_account_id=str(corridor.get("treasury_account_id", "")),

    )

    account, balance, acct_source = _resolve_via_sovereign_stack(

        record, use_live=use_live, correlation_id=correlation_id

    )

    slug = _slug_from_edge(str(corridor.get("edge_node_id", "")))

    spec = load_corridor_spec_from_sealed_corridor(

        corridor,

        resolved_account=account,

        resolved_balance=balance,

        fleet_row={

            "key": slug,

            "displayName": corridor.get("bank"),

            "edgeNodeId": corridor.get("edge_node_id"),

            "vaultId": corridor.get("vault_id"),

            "pairingId": corridor.get("bank_pairing_id"),

        },

    )

    safe = f"{slug}_{spec.swift}_{spec.currency}".replace("/", "-")

    png_path = png_dir / f"{safe}_topology.png"

    render_corridor_topology_png(spec, png_path)
    cert_meta = _resolve_integration_certificate(
        spec.swift,
        cert_cache_dir=cert_cache_dir,
        include_certificates=include_certificates,
    )
    return {
        "bank": spec.bank_name,
        "swift": spec.swift,
        "currency": spec.currency,
        "slug": slug,
        "edgeNodeId": spec.edge_node_id,
        "vaultId": spec.vault_id,
        "pairingId": spec.pairing_id,
        "poolId": spec.pool_id,
        "treasuryAccount": spec.treasury_account_number,
        "unifiedTotal": spec.unified_total,
        "poolCapacity": spec.pool_capacity,
        "accountSource": acct_source,
        "topologyPng": str(png_path),
        "topologyBlock": topology_block_with_balances(spec),
        "hubVaultId": corridor.get("hub_vault_id", ""),
        "sovereignSeal": corridor.get("sovereign_seal", True),
        "country": cert_meta.get("country"),
        "certificateId": cert_meta.get("certificateId"),
        "certificateJson": cert_meta.get("certificateJson"),
        "certificateHtml": cert_meta.get("certificateHtml"),
        "certificatePdf": cert_meta.get("certificatePdf"),
        "certificateMissing": cert_meta.get("certificateMissing", True),
    }





def _styles() -> Dict[str, ParagraphStyle]:

    base = getSampleStyleSheet()

    return {

        "cover_title": ParagraphStyle(

            "cover_title",

            parent=base["Title"],

            fontSize=32,

            textColor=colors.white,

            alignment=TA_CENTER,

            spaceAfter=12,

        ),

        "cover_sub": ParagraphStyle(

            "cover_sub",

            parent=base["Normal"],

            fontSize=14,

            textColor=GOLD,

            alignment=TA_CENTER,

            spaceAfter=8,

        ),

        "section": ParagraphStyle(

            "section",

            parent=base["Heading1"],

            fontSize=18,

            textColor=NAVY,

            spaceBefore=6,

            spaceAfter=10,

        ),

        "body": ParagraphStyle(

            "body",

            parent=base["Normal"],

            fontSize=9,

            textColor=colors.HexColor("#CBD5E1"),

            leading=12,

            alignment=TA_CENTER,

        ),

        "small": ParagraphStyle(

            "small",

            parent=base["Normal"],

            fontSize=7,

            textColor=SLATE,

            leading=9,

        ),

    }





def _cover_page(story: List[Any], bank_count: int, corridor_count: int) -> None:

    st = _styles()

    crest = REPO / "assets" / "branding" / "korenation_crest.png"

    if crest.is_file():

        story.append(Spacer(1, 0.6 * inch))

        story.append(RLImage(str(crest), width=1.4 * inch, height=1.4 * inch))

    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("KoreNet Sovereign Corridor Atlas", st["cover_title"]))

    story.append(Paragraph("Sealed Banks - Vaults - Corridors - Unified Balances", st["cover_sub"]))

    story.append(

        Paragraph(

            f"Platform v{VERSION} - {corridor_count} sealed corridors - {bank_count} institutions",

            st["cover_sub"],

        )

    )

    story.append(

        Paragraph(

            datetime.now(timezone.utc).strftime("Generated %d %B %Y - %H:%M UTC"),

            st["cover_sub"],

        )

    )

    story.append(Spacer(1, 0.4 * inch))

    story.append(

        Paragraph(

            "Institutional topology reference - account numbers resolved from sovereign stack, "

            "open-banking institution APIs, CoreLedger, and corridor pairing configuration. "

            "Unified balances reflect sovereign evidence and liquidity pool reconciliation.",

            st["body"],

        )

    )

    story.append(PageBreak())


def _mesh_page_image_bounds(
    *,
    embedded_title: bool = True,
    left_margin: float = 0.4 * inch,
    right_margin: float = 0.4 * inch,
    top_margin: float = 0.25 * inch,
    bottom_margin: float = 0.25 * inch,
) -> Tuple[float, float]:
    """Printable area for a full-page mesh infographic (points)."""
    page_w, page_h = landscape(A4)
    max_w = page_w - left_margin - right_margin
    max_h = page_h - top_margin - bottom_margin
    if not embedded_title:
        max_h -= 0.35 * inch
    return max_w, max(max_h, 2.0 * inch)


def _landscape_image_block(png: Path, *, max_w: float, max_h: float) -> RLImage:
    """Fit PNG into landscape page while preserving aspect ratio."""
    from PIL import Image as PILImage

    with PILImage.open(png) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    return RLImage(str(png), width=iw * ratio, height=ih * ratio)


def _full_bleed_mesh_image(png: Path, *, page_w: float, page_h: float, bleed: float = 0) -> RLImage:
    """Scale mesh PNG to fill the printable frame (A4-matched PNGs fill edge-to-edge)."""
    from PIL import Image as PILImage

    fw, fh = page_w - 2 * bleed, page_h - 2 * bleed
    with PILImage.open(png) as im:
        iw, ih = im.size
    ratio = min(fw / iw, fh / ih)
    return RLImage(str(png), width=iw * ratio, height=ih * ratio)


def _centered_mesh_image(png: Path, *, max_w: float, max_h: float) -> Table:
    """Center mesh image in a table cell sized to the frame."""
    img = _full_bleed_mesh_image(png, page_w=max_w, page_h=max_h, bleed=0)
    ih = float(img.drawHeight)
    iw = float(img.drawWidth)
    table = Table([[img]], colWidths=[max_w], rowHeights=[max_h])
    table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return table


def _append_mesh_atlas_pages(
    story: List[Any],
    atlas_dir: Path,
    *,
    embedded_title: bool = True,
    frame_w: Optional[float] = None,
    frame_h: Optional[float] = None,
) -> bool:
    """Insert global + per-continent mesh pages (one full-page infographic per region)."""
    img_w, img_h = frame_w or 0, frame_h or 0
    if not img_w or not img_h:
        img_w, img_h = _mesh_page_image_bounds(embedded_title=embedded_title)
    added = False

    global_png = atlas_dir / "korenet-global-topology-atlas.png"
    if global_png.is_file():
        story.append(_centered_mesh_image(global_png, max_w=img_w, max_h=img_h))
        story.append(PageBreak())
        added = True

    for continent in CONTINENT_ORDER:
        png = atlas_dir / f"korenet-topology-{continent}.png"
        if not png.is_file():
            continue
        story.append(_centered_mesh_image(png, max_w=img_w, max_h=img_h))
        story.append(PageBreak())
        added = True
    return added


def _build_pdf_mesh_bleed(
    out_pdf: Path,
    entries: List[Dict[str, Any]],
    *,
    mesh_atlas_dir: Path,
    on_first: Any,
    mesh_only: bool,
) -> None:
    """Build a PDF where mesh atlas pages are full-bleed (no header stripe)."""
    page_w, page_h = landscape(A4)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    doc = BaseDocTemplate(
        str(out_pdf),
        pagesize=(page_w, page_h),
        title="KoreNet Sealed Banks Topology Atlas",
        author="KoreNet Sovereign Operations",
    )

    # Front-matter frame (uses the standard decorated callbacks).
    front_frame = Frame(
        0.55 * inch,
        0.45 * inch,
        page_w - 1.10 * inch,
        page_h - 0.95 * inch,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
        id="front",
    )

    # Mesh frame: true full-bleed (PNG aspect matches landscape A4).
    bleed = 0
    mesh_frame = Frame(
        bleed,
        bleed,
        page_w - 2 * bleed,
        page_h - 2 * bleed,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
        id="mesh",
    )

    on_first_page, on_later = _pdf_page_callbacks()[0], _pdf_page_callbacks()[1]
    on_mesh = _pdf_page_callbacks_mesh_pages()[1]

    doc.addPageTemplates(
        [
            PageTemplate(id="front_first", frames=[front_frame], onPage=on_first_page),
            PageTemplate(id="front", frames=[front_frame], onPage=on_later),
            PageTemplate(id="mesh", frames=[mesh_frame], onPage=on_mesh),
        ]
    )

    unique_swifts = {e["swift"] for e in entries}
    story: List[Any] = []

    # Start on the first-page decorated template.
    story.append(NextPageTemplate("front_first"))
    _cover_page(story, len(unique_swifts), len(entries))

    # Switch into full-bleed mesh pages.
    story.append(NextPageTemplate("mesh"))
    story.append(PageBreak())
    _append_mesh_atlas_pages(story, mesh_atlas_dir, frame_w=mesh_frame._width, frame_h=mesh_frame._height)  # noqa: SLF001

    # Switch back for summary.
    story.append(NextPageTemplate("front"))
    story.append(PageBreak())
    _summary_table(story, entries)

    if not mesh_only:
        for entry in entries:
            _bank_page(story, entry)

    doc.build(story)


def _summary_table(story: List[Any], entries: List[Dict[str, Any]]) -> None:

    st = _styles()

    story.append(Paragraph("Fleet Index - Sealed Corridors", st["section"]))

    data = [

        [

            "Bank",

            "BIC",

            "CCY",

            "Treasury Account",

            "Vault",

            "Unified Total",

        ]

    ]

    for e in entries:

        data.append(

            [

                (e["bank"] or "")[:28],

                e["swift"],

                e["currency"],

                e["treasuryAccount"] or "-",

                (e["vaultId"] or "")[:22],

                _fmt_money(float(e["unifiedTotal"] or 0), e["currency"]),

            ]

        )

    table = Table(data, colWidths=[1.55 * inch, 0.75 * inch, 0.4 * inch, 1.1 * inch, 1.35 * inch, 0.95 * inch])

    table.setStyle(

        TableStyle(

            [

                ("BACKGROUND", (0, 0), (-1, 0), NAVY),

                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),

                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

                ("FONTSIZE", (0, 0), (-1, -1), 7),

                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, MIST]),

                ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),

                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

                ("TOPPADDING", (0, 0), (-1, -1), 4),

                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),

            ]

        )

    )

    story.append(table)

    story.append(PageBreak())





def _bank_page(story: List[Any], entry: Dict[str, Any]) -> None:

    st = _styles()

    story.append(

        Paragraph(

            f"{entry['bank']} <font color='#C5A572'>|</font> {entry['swift']} - {entry['currency']}",

            st["section"],

        )

    )

    meta = [

        ["Edge node", entry["edgeNodeId"] or "-"],

        ["Sovereign vault", entry["vaultId"] or "-"],

        ["Liquidity pool", entry["poolId"] or "-"],

        ["Bank pairing", entry["pairingId"] or "-"],

        ["Hub vault", entry.get("hubVaultId") or "-"],

        ["Treasury account", entry["treasuryAccount"] or "-"],

        ["Account source", entry.get("accountSource") or "-"],

        [

            "Unified total",

            _fmt_money(float(entry["unifiedTotal"] or 0), entry["currency"]),

        ],

        [

            "Pool capacity",

            _fmt_money(float(entry["poolCapacity"] or 0), entry["currency"]),

        ],

    ]

    t = Table(meta, colWidths=[1.35 * inch, 5.8 * inch])

    t.setStyle(

        TableStyle(

            [

                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),

                ("FONTSIZE", (0, 0), (-1, -1), 8),

                ("TEXTCOLOR", (0, 0), (0, -1), NAVY),

                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),

            ]

        )

    )

    story.append(t)

    story.append(Spacer(1, 0.08 * inch))



    accts = (entry.get("topologyBlock") or {}).get("accounts") or []

    if accts:

        adata = [["Role", "Account #", "Account ID", "Unified balance"]]

        for a in accts[:10]:

            adata.append(

                [

                    str(a.get("role") or ""),

                    str(a.get("accountNumber") or ""),

                    str(a.get("accountId") or "")[:28],

                    _fmt_money(float(a.get("unifiedBalance") or 0), entry["currency"]),

                ]

            )

        at = Table(adata, colWidths=[1.1 * inch, 1.2 * inch, 2.2 * inch, 1.0 * inch])

        at.setStyle(

            TableStyle(

                [

                    ("BACKGROUND", (0, 0), (-1, 0), GOLD),

                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),

                    ("FONTSIZE", (0, 0), (-1, -1), 7),

                    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),

                ]

            )

        )

        story.append(at)

        story.append(Spacer(1, 0.1 * inch))



    png = Path(entry["topologyPng"])

    if png.is_file():

        page_w, page_h = landscape(A4)

        img_w = page_w - 1.2 * inch

        img_h = page_h - 2.8 * inch

        story.append(RLImage(str(png), width=img_w, height=img_h))

    if entry.get("certificateMissing"):
        story.append(Spacer(1, 0.12 * inch))
        story.append(
            Paragraph(
                "Sovereign integration certificate: <b>not found</b> in evidence store.",
                st["small"],
            )
        )
    elif entry.get("certificatePdf"):
        story.append(Spacer(1, 0.06 * inch))
        story.append(
            Paragraph(
                f"Integration certificate appended (ID: {entry.get('certificateId') or 'n/a'}).",
                st["small"],
            )
        )

    story.append(PageBreak())





def _pdf_page_callbacks() -> Tuple[Any, Any, Tuple[float, float]]:
    page_w, page_h = landscape(A4)

    def _on_first_page(canvas, doc_obj):  # noqa: ANN001
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, page_w, page_h, fill=1, stroke=0)
        canvas.restoreState()

    def _on_later_pages(canvas, doc_obj):  # noqa: ANN001
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, page_h - 28, page_w, 28, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.55 * inch, page_h - 18, "KoreNet Sovereign Corridor Atlas")
        canvas.drawRightString(page_w - 0.55 * inch, page_h - 18, f"v{VERSION}")
        canvas.restoreState()

    return _on_first_page, _on_later_pages, (page_w, page_h)


def _pdf_page_callbacks_mesh_pages() -> Tuple[Any, Any, Tuple[float, float]]:
    """Mesh infographic pages: no top nav stripe so the diagram can use full frame height."""

    def _clear(canvas, doc_obj) -> None:  # noqa: ANN001
        return

    return _clear, _clear, landscape(A4)


def _build_summary_only_entries(
    corridors: List[Dict[str, Any]],
    *,
    use_live: bool,
    correlation_id: str,
) -> List[Dict[str, Any]]:
    """Fleet index rows with live balances - no per-bank topology PNG render."""
    entries: List[Dict[str, Any]] = []
    for corridor in corridors:
        record = CorridorRecord(
            swift=str(corridor.get("swift", "")),
            bank=str(corridor.get("bank", "")),
            vault_id=str(corridor.get("vault_id", "")),
            currency=str(corridor.get("currency", "")),
            account_ref=str(corridor.get("account_ref", "")),
            liquidity_pool_id=str(corridor.get("liquidity_pool_id", "")),
            bank_pairing_id=str(corridor.get("bank_pairing_id", "")),
            treasury_account_id=str(corridor.get("treasury_account_id", "")),
        )
        account, balance, source = _resolve_via_sovereign_stack(
            record, use_live=use_live, correlation_id=correlation_id
        )
        if balance is None and account:
            balance = _find_balance_evidence(record.canonical_swift, account)
            if balance:
                source = f"{source}+evidence"
        unified = float(balance or 0)
        entries.append(
            {
                "bank": record.bank,
                "swift": record.canonical_swift,
                "currency": record.currency,
                "treasuryAccount": account,
                "vaultId": record.vault_id,
                "unifiedTotal": unified,
                "accountSource": source,
            }
        )
    return entries


def _build_pdf(
    out_pdf: Path,
    entries: List[Dict[str, Any]],
    *,
    include_certificates: bool = False,
    mesh_atlas_dir: Optional[Path] = None,
    mesh_only: bool = False,
) -> None:
    unique_swifts = {e["swift"] for e in entries}
    on_first, on_later, _ = _pdf_page_callbacks()
    on_mesh = _pdf_page_callbacks_mesh_pages()[0]

    margin_l = 0.35 * inch if mesh_only else 0.55 * inch
    margin_r = 0.35 * inch if mesh_only else 0.55 * inch
    margin_t = 0.18 * inch if mesh_only else 0.5 * inch
    margin_b = 0.18 * inch if mesh_only else 0.45 * inch

    if include_certificates and not mesh_only:
        from pypdf import PdfReader, PdfWriter

        writer = PdfWriter()
        front_buf = BytesIO()
        front_doc = SimpleDocTemplate(
            front_buf,
            pagesize=landscape(A4),
            leftMargin=0.55 * inch,
            rightMargin=0.55 * inch,
            topMargin=0.5 * inch,
            bottomMargin=0.45 * inch,
            title="KoreNet Sealed Banks Topology Atlas",
            author="KoreNet Sovereign Operations",
        )
        front_story: List[Any] = []
        _cover_page(front_story, len(unique_swifts), len(entries))
        _summary_table(front_story, entries)
        front_doc.build(front_story, onFirstPage=on_first, onLaterPages=on_later)
        front_buf.seek(0)
        writer.append(PdfReader(front_buf))

        for entry in entries:
            bank_buf = BytesIO()
            bank_doc = SimpleDocTemplate(
                bank_buf,
                pagesize=landscape(A4),
                leftMargin=0.55 * inch,
                rightMargin=0.55 * inch,
                topMargin=0.5 * inch,
                bottomMargin=0.45 * inch,
            )
            bank_story: List[Any] = []
            _bank_page(bank_story, entry)
            bank_doc.build(bank_story, onFirstPage=on_later, onLaterPages=on_later)
            bank_buf.seek(0)
            writer.append(PdfReader(bank_buf))
            cert_pdf = entry.get("certificatePdf")
            if cert_pdf and Path(str(cert_pdf)).is_file():
                writer.append(PdfReader(str(cert_pdf)))

        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        with out_pdf.open("wb") as fh:
            writer.write(fh)
        return

    if mesh_atlas_dir and mesh_only:
        _build_pdf_mesh_bleed(out_pdf, entries, mesh_atlas_dir=mesh_atlas_dir, on_first=on_first, mesh_only=True)
        return

    if mesh_atlas_dir:
        # If mesh pages are included, build with a template switch so mesh pages do not
        # receive the header stripe callback (which would overlap the infographic header).
        _build_pdf_mesh_bleed(out_pdf, entries, mesh_atlas_dir=mesh_atlas_dir, on_first=on_first, mesh_only=False)
        return

    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=landscape(A4),
        leftMargin=margin_l,
        rightMargin=margin_r,
        topMargin=margin_t,
        bottomMargin=margin_b,
        title="KoreNet Sealed Banks Topology Atlas",
        author="KoreNet Sovereign Operations",
    )
    story: List[Any] = []
    _cover_page(story, len(unique_swifts), len(entries))
    _summary_table(story, entries)
    if not mesh_only:
        for entry in entries:
            _bank_page(story, entry)
    doc.build(story, onFirstPage=on_first, onLaterPages=on_later)


def _render_mesh_only_atlas(
    corridors: List[Dict[str, Any]],
    out_dir: Path,
    *,
    correlation_id: str,
    use_live: bool,
    mesh_atlas_dir: Path,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = _build_summary_only_entries(corridors, use_live=use_live, correlation_id=correlation_id)
    out_pdf = out_dir / "sealed_banks_topology_atlas.pdf"
    if entries:
        _build_pdf(out_pdf, entries, mesh_atlas_dir=mesh_atlas_dir, mesh_only=True)
    return {
        "pdf": str(out_pdf) if out_pdf.is_file() else None,
        "ok": out_pdf.is_file(),
        "renderedCount": len(entries),
        "corridorCount": len(corridors),
        "meshOnly": True,
        "meshAtlasDir": str(mesh_atlas_dir),
        "banks": entries,
        "errors": [],
        "certificatesFound": 0,
        "certificatesMissing": 0,
    }





def _render_atlas(
    corridors: List[Dict[str, Any]],
    out_dir: Path,
    *,
    correlation_id: str,
    use_live: bool,
    include_certificates: bool,
    mesh_atlas_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    png_dir = out_dir / "per_bank"
    cert_cache_dir = out_dir / "certificates"
    png_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []
    for corridor in corridors:
        try:
            entries.append(
                _build_bank_entry(
                    corridor,
                    use_live=use_live,
                    correlation_id=correlation_id,
                    png_dir=png_dir,
                    cert_cache_dir=cert_cache_dir,
                    include_certificates=include_certificates,
                )
            )
        except Exception as exc:
            errors.append(
                {
                    "swift": str(corridor.get("swift", "")),
                    "currency": str(corridor.get("currency", "")),
                    "error": str(exc),
                }
            )
    out_pdf = out_dir / "sealed_banks_topology_atlas.pdf"
    if entries:
        _build_pdf(
            out_pdf,
            entries,
            include_certificates=include_certificates,
            mesh_atlas_dir=mesh_atlas_dir,
        )
    certs_found = sum(1 for e in entries if not e.get("certificateMissing"))
    certs_missing = sum(1 for e in entries if e.get("certificateMissing"))
    return {
        "pdf": str(out_pdf) if out_pdf.is_file() else None,
        "ok": out_pdf.is_file(),
        "banks": entries,
        "errors": errors,
        "renderedCount": len(entries),
        "corridorCount": len(corridors),
        "certificatesFound": certs_found,
        "certificatesMissing": certs_missing,
        "meshAtlasDir": str(mesh_atlas_dir) if mesh_atlas_dir else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Sealed banks topology coffee-table PDF")
    parser.add_argument(
        "--live-stack",
        action="store_true",
        help="Resolve accounts/balances via sovereign stack + open-banking APIs (LICK-signed)",
    )
    parser.add_argument("--output-dir", default="", help="Override output directory")
    parser.add_argument("--correlation-id", default="SOV-SEALED-TOPOLOGY-ATLAS")
    parser.add_argument(
        "--swift",
        default="",
        help="Render only this BIC (e.g. ABSAZAJJ) or bank slug (e.g. absa)",
    )
    parser.add_argument(
        "--include-certificates",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Append sovereign integration certificate PDF after each bank topology section",
    )
    parser.add_argument(
        "--country",
        default="",
        help="ISO2 country filter (e.g. ZA). Use with --group-by-country for per-country atlases.",
    )
    parser.add_argument(
        "--group-by-country",
        action="store_true",
        help="Emit one combined atlas PDF per country under <output-dir>/<CC>/",
    )
    parser.add_argument(
        "--include-global-mesh",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Prepend global + per-continent mesh topology PNG pages (default: on)",
    )
    parser.add_argument(
        "--mesh-atlas-dir",
        default="",
        help="Directory with korenet-global-topology-atlas.png (default: topology_atlas under output)",
    )
    parser.add_argument(
        "--skip-mesh-render",
        action="store_true",
        help="Do not regenerate mesh PNGs; use existing --mesh-atlas-dir only",
    )
    parser.add_argument(
        "--mesh-only",
        action="store_true",
        help="PDF = cover + global/continent mesh pages + live fleet index (no per-bank diagrams)",
    )
    parser.add_argument(
        "--coffee-table-mesh",
        action="store_true",
        help="Render mesh PNGs at coffee-table quality with live balances on nodes",
    )
    args = parser.parse_args()

    # One diagram per sealed currency corridor (includes multi-currency YAML expansions).
    primary_by_swift = {str(c.get("swift", "")).upper(): c for c in primary_corridors(sealed_only=True)}
    corridors: List[Dict[str, Any]] = []
    for row in corridor_activation_rows():
        swift_u = row["swift"].upper()
        base = dict(primary_by_swift.get(swift_u, {}))
        ccy = row["currency"].upper()
        base.update(
            {
                "swift": swift_u,
                "bank": row.get("bank") or base.get("bank", swift_u),
                "currency": ccy,
                "account_ref": row["account"],
                "vault_id": vault_id_for(swift_u, ccy),
            }
        )
        corridors.append(base)
    if args.swift:
        needle = args.swift.strip().upper()
        slug_needle = needle.lower().replace("_", "-")
        corridors = [
            c
            for c in corridors
            if str(c.get("swift", "")).upper() == needle
            or _slug_from_edge(str(c.get("edge_node_id", ""))) == slug_needle
            or slug_needle in str(c.get("bank", "")).lower()
        ]
    if not corridors:
        print(json.dumps({"ok": False, "error": "no sealed corridor activation rows"}))
        return 1

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_out = (
        Path(args.output_dir)
        if args.output_dir
        else EVIDENCE_ROOT / f"sealed_banks_topology_atlas_{ts}"
    )
    correlation_id = args.correlation_id or f"SOV-SEALED-TOPOLOGY-{uuid.uuid4().hex[:12].upper()}"
    cert_cache_probe = base_out / "certificates"

    mesh_dir: Optional[Path] = None
    if args.include_global_mesh:
        mesh_dir = Path(args.mesh_atlas_dir) if args.mesh_atlas_dir else base_out / "mesh_atlas"
        if not args.skip_mesh_render:
            render_full_atlas(
                mesh_dir,
                coffee_table_quality=args.coffee_table_mesh,
                use_live=args.live_stack or args.coffee_table_mesh,
                correlation_id=correlation_id,
            )
        elif not (mesh_dir / "korenet-global-topology-atlas.png").is_file():
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": f"mesh atlas missing at {mesh_dir}; run without --skip-mesh-render",
                    }
                )
            )
            return 1

    if args.group_by_country:
        groups = _group_corridors_by_country(
            corridors,
            include_certificates=args.include_certificates,
            cert_cache_dir=cert_cache_probe,
        )
        if args.country:
            cc = args.country.strip().upper()
            groups = {k: v for k, v in groups.items() if k == cc}
        country_runs: Dict[str, Any] = {}
        for cc, group_corridors in groups.items():
            country_dir = base_out / cc
            country_runs[cc] = _render_atlas(
                group_corridors,
                country_dir,
                correlation_id=f"{correlation_id}-{cc}",
                use_live=args.live_stack,
                include_certificates=args.include_certificates,
                mesh_atlas_dir=mesh_dir,
            )
        manifest = {
            "correlationId": correlation_id,
            "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
            "version": VERSION,
            "liveStack": args.live_stack,
            "includeCertificates": args.include_certificates,
            "groupByCountry": True,
            "countryCount": len(country_runs),
            "countries": country_runs,
            "balanceSourceNote": (
                "Balances from sovereign evidence and pairing config unless --live-stack "
                "with KORENET_API_BASE configured (no secrets logged)."
            ),
        }
        (base_out / "atlas_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        ok = all(r.get("ok") for r in country_runs.values()) if country_runs else False
        print(
            json.dumps(
                {
                    "ok": ok,
                    "manifest": str(base_out / "atlas_manifest.json"),
                    "countries": list(country_runs.keys()),
                },
                indent=2,
            )
        )
        return 0 if ok else 1

    if args.country:
        corridors = _filter_corridors_by_country(
            corridors,
            args.country,
            include_certificates=args.include_certificates,
            cert_cache_dir=cert_cache_probe,
        )
        if not corridors:
            print(json.dumps({"ok": False, "error": f"no corridors for country {args.country}"}))
            return 1

    if args.mesh_only:
        if not mesh_dir:
            print(json.dumps({"ok": False, "error": "mesh-only requires --include-global-mesh"}))
            return 1
        result = _render_mesh_only_atlas(
            corridors,
            base_out,
            correlation_id=correlation_id,
            use_live=args.live_stack,
            mesh_atlas_dir=mesh_dir,
        )
    else:
        result = _render_atlas(
            corridors,
            base_out,
            correlation_id=correlation_id,
            use_live=args.live_stack,
            include_certificates=args.include_certificates,
            mesh_atlas_dir=mesh_dir,
        )
    manifest = {
        "correlationId": correlation_id,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "version": VERSION,
        "liveStack": args.live_stack,
        "includeCertificates": args.include_certificates,
        "includeGlobalMesh": args.include_global_mesh,
        "meshOnly": args.mesh_only,
        "coffeeTableMesh": args.coffee_table_mesh,
        "meshAtlasDir": str(mesh_dir) if mesh_dir else None,
        "countryFilter": args.country or None,
        "corridorCount": result["corridorCount"],
        "renderedCount": result["renderedCount"],
        "errorCount": len(result["errors"]),
        "certificatesFound": result["certificatesFound"],
        "certificatesMissing": result["certificatesMissing"],
        "pdf": result["pdf"],
        "banks": result["banks"],
        "errors": result["errors"],
        "balanceSourceNote": (
            "Balances from sovereign evidence and pairing config unless --live-stack "
            "with KORENET_API_BASE configured (no secrets logged)."
        ),
    }
    (base_out / "atlas_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": result["ok"],
                "pdf": result["pdf"],
                "manifest": str(base_out / "atlas_manifest.json"),
                "certificatesFound": result["certificatesFound"],
                "certificatesMissing": result["certificatesMissing"],
            },
            indent=2,
        )
    )
    return 0 if result["ok"] else 1





if __name__ == "__main__":

    sys.exit(main())

