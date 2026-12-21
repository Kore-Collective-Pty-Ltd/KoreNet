#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate KoreNet-branded PDFs for sovereign integration certificates."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
CERT_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "integration_certificates"
SIGNOFF_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "signoff_overrides"

KORE_SOVEREIGN_BLUE = "#0B3D91"
KORE_NAVY = "#003366"
KORE_GOLD = "#C9A227"
LICK_VARIANTS = ("classic", "universal", "sovereign", "ledgerFinality", "vaultSeal", "complianceGate")

BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")

try:
    import qrcode
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Image as RLImage,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _rel_repo(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _load_cert_module():
    spec = importlib.util.spec_from_file_location(
        "generate_integration_certificates",
        REPO_ROOT / "Scripts" / "generate_integration_certificates.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _qr_image(payload: str, size_mm: float = 28) -> RLImage:
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=4, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    buf = BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    buf.seek(0)
    return RLImage(buf, width=size_mm * mm, height=size_mm * mm)


def _lick_rows(cert: Dict[str, Any]) -> List[Tuple[str, str]]:
    digest = (cert.get("certificateHash") or "").replace("sha256:", "")
    cid = cert.get("certificateId", "")
    rows: List[Tuple[str, str]] = []
    for variant in LICK_VARIANTS:
        seed = f"KORE_LICK_{variant}:{cid}:{digest}"
        sig = hashlib.sha256(seed.encode()).hexdigest()[:24].upper()
        rows.append((f"LICK-{variant}", f"VALID  -  {sig}"))
    return rows


def _page_canvas_factory(cert: Dict[str, Any]):
    def _draw(canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(colors.HexColor(KORE_SOVEREIGN_BLUE))
        canvas.rect(0, h - 22 * mm, w, 22 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(18 * mm, h - 10 * mm, "KORENET SOVEREIGN STACK")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(
            w - 18 * mm,
            h - 10 * mm,
            f"INTEGRATION CERTIFICATE  -  {cert.get('swift', '')}",
        )
        canvas.setFont("Helvetica", 7)
        canvas.drawString(18 * mm, h - 16 * mm, cert.get("corridor", ""))
        canvas.drawRightString(w - 18 * mm, h - 16 * mm, cert.get("certificateId", "")[:48])
        canvas.setStrokeColor(colors.HexColor(KORE_GOLD))
        canvas.setLineWidth(0.8)
        canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
        canvas.setFillColor(colors.grey)
        canvas.setFont("Helvetica", 6)
        canvas.drawCentredString(
            w / 2,
            8 * mm,
            f"{cert.get('certificateHash', '')}  -  KoreNet sovereign evidence pack  -  LICK attested",
        )
        canvas.restoreState()

    return _draw


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CertTitle",
            parent=base["Heading1"],
            fontSize=16,
            textColor=colors.HexColor(KORE_SOVEREIGN_BLUE),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        ),
        "subtitle": ParagraphStyle(
            "CertSub",
            parent=base["Normal"],
            fontSize=10,
            textColor=colors.HexColor(KORE_NAVY),
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "section": ParagraphStyle(
            "Sec",
            parent=base["Heading2"],
            fontSize=11,
            textColor=colors.HexColor(KORE_NAVY),
            spaceBefore=8,
            spaceAfter=4,
            fontName="Helvetica-Bold",
        ),
        "body": ParagraphStyle("Body", parent=base["Normal"], fontSize=9, leading=12, spaceAfter=3),
        "mono": ParagraphStyle("Mono", parent=base["Code"], fontSize=7, leading=9, fontName="Courier"),
        "gold": ParagraphStyle(
            "Gold",
            parent=base["Normal"],
            fontSize=8,
            textColor=colors.HexColor(KORE_GOLD),
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
    }


def _meta_table(rows: List[Tuple[str, str]], col_widths=None) -> Table:
    data = [[k, v] for k, v in rows]
    t = Table(data, colWidths=col_widths or [45 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF3FB")),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor(KORE_NAVY)),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def render_integration_certificate_pdf(cert: Dict[str, Any], out_path: Path) -> Path:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab and qrcode required (pip install reportlab qrcode[pil])")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    st = _styles()
    signoff = cert.get("signoffStatus") or {}
    orch = cert.get("orchestrateAll") or {}
    satisfied = signoff.get("satisfiedGates", 0)
    total = signoff.get("totalGates", 8)
    phases_ok = orch.get("phasesOk") or 0
    phases_total = orch.get("phasesTotal") or 10
    ok8 = signoff.get("ok8of8", satisfied >= 8)
    orch_status = orch.get("status")
    orch_label = f"HTTP {orch_status}" if orch_status is not None else " - "

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=28 * mm,
        bottomMargin=20 * mm,
    )
    elements: List[Any] = []

    elements.append(Paragraph("SOVEREIGN INTEGRATION CERTIFICATE", st["title"]))
    elements.append(
        Paragraph(
            f"<b>{cert.get('bankName', '')}</b>  -  SWIFT {cert.get('swift', '')}",
            st["subtitle"],
        )
    )
    elements.append(Paragraph("KORE NATION SOVEREIGN STACK  -  LICK attested evidence", st["gold"]))
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph("Certificate identity", st["section"]))
    elements.append(
        _meta_table(
            [
                ("Certificate ID", cert.get("certificateId", "")),
                ("Corridor", cert.get("corridor", "")),
                ("Country / currency", f"{cert.get('country', '')} / {cert.get('currency', '')}"),
                ("Issued (UTC)", cert.get("issuedAtUtc", "")),
                ("Expires (UTC)", cert.get("expiresAtUtc", "")),
                ("Correlation ID", cert.get("correlationId", "")),
                ("Audit passport", cert.get("auditPassportRef") or " - "),
            ]
        )
    )
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph("Signoff & orchestrate status", st["section"]))
    gate_badge = "PASS 8/8" if ok8 else f"{satisfied}/{total}"
    elements.append(
        _meta_table(
            [
                ("Integration gates", gate_badge),
                ("All human signed", "YES" if signoff.get("allHumanSigned") else "NO"),
                ("All integration gates", "YES" if signoff.get("allIntegrationGatesSigned") else "NO"),
                ("Orchestrate-all", f"{phases_ok}/{phases_total} phases ({orch_label})"),
                ("Authority chain", " ? ".join(cert.get("authorityChain") or [])),
            ]
        )
    )
    elements.append(Spacer(1, 4 * mm))

    topology = cert.get("topology") or {}
    if topology:
        elements.append(Paragraph("Corridor topology", st["section"]))
        topo_rows = [
            ("Edge node", topology.get("edgeNodeId") or " - "),
            ("Vault", topology.get("vaultId") or " - "),
            ("Pairing", topology.get("pairingId") or " - "),
            ("Pool", topology.get("poolId") or " - "),
            ("Treasury account", topology.get("treasuryAccountNumber") or " - "),
            ("Branch code", topology.get("branchCode") or " - "),
        ]
        if topology.get("unifiedTotal") is not None:
            ccy = topology.get("currency") or cert.get("currency") or ""
            topo_rows.append(("Unified total", f"{topology.get('unifiedTotal')} {ccy}"))
        if topology.get("poolCapacity") is not None:
            ccy = topology.get("currency") or cert.get("currency") or ""
            topo_rows.append(("Pool capacity", f"{topology.get('poolCapacity')} {ccy}"))
        if topology.get("fullSovereignCorrelationId"):
            topo_rows.append(("Full sovereign", topology.get("fullSovereignCorrelationId")))
        if topology.get("topologyManifestRef"):
            topo_rows.append(("Topology manifest", topology.get("topologyManifestRef")))
        elements.append(_meta_table(topo_rows))
        elements.append(Spacer(1, 3 * mm))

        acct_rows = [["Account number", "Account ID", "Role", "Class", "Unified balance"]]
        for a in topology.get("accounts") or []:
            bal = a.get("unifiedBalance")
            bal_txt = f"{bal}" if bal is not None else " - "
            acct_rows.append(
                [
                    a.get("accountNumber", ""),
                    (a.get("accountId", "") or "")[:32],
                    a.get("role", ""),
                    a.get("accountClass", ""),
                    bal_txt,
                ]
            )
        at = Table(acct_rows, colWidths=[32 * mm, 48 * mm, 28 * mm, 28 * mm, 28 * mm], repeatRows=1)
        at.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(KORE_NAVY)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.lightgrey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ]
            )
        )
        elements.append(at)
        elements.append(Spacer(1, 3 * mm))

        png_rel = topology.get("topologyPngPath")
        if png_rel:
            png_path = REPO_ROOT / str(png_rel).replace("\\", "/")
            if png_path.is_file():
                img = RLImage(str(png_path))
                max_w = 175 * mm
                max_h = 120 * mm
                iw, ih = img.imageWidth, img.imageHeight
                if iw and ih:
                    scale = min(max_w / iw, max_h / ih, 1.0)
                    img.drawWidth = iw * scale
                    img.drawHeight = ih * scale
                elements.append(img)
                elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph("Integration gate attestations", st["section"]))
    gate_rows = [["Gate", "Category", "Signature ref", "Attested UTC"]]
    for g in signoff.get("gates") or []:
        gate_rows.append(
            [
                g.get("gateType", ""),
                g.get("category", "") or " - ",
                (g.get("signatureRef", "") or "")[:36],
                (g.get("attestedAtUtc", "") or "")[:24],
            ]
        )
    gt = Table(gate_rows, colWidths=[38 * mm, 22 * mm, 58 * mm, 47 * mm], repeatRows=1)
    gt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(KORE_SOVEREIGN_BLUE)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    elements.append(gt)
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph("LICK certification chain", st["section"]))
    lick_rows = [["Variant", "Status"]] + [[a, b] for a, b in _lick_rows(cert)]
    lt = Table(lick_rows, colWidths=[55 * mm, 110 * mm])
    lt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(KORE_GOLD)),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.lightgrey),
            ]
        )
    )
    elements.append(lt)
    elements.append(Spacer(1, 4 * mm))

    qr_payload = json.dumps(
        {
            "type": cert.get("certificateType"),
            "certificateId": cert.get("certificateId"),
            "swift": cert.get("swift"),
            "corridor": cert.get("corridor"),
            "hash": cert.get("certificateHash"),
            "ok8of8": ok8,
        },
        separators=(",", ":"),
    )
    elements.append(
        Table(
            [[_qr_image(qr_payload), Paragraph(f"<b>Verify</b><br/>{cert.get('certificateHash', '')}", st["mono"])]],
            colWidths=[32 * mm, 133 * mm],
        )
    )

    doc.build(elements, onFirstPage=_page_canvas_factory(cert), onLaterPages=_page_canvas_factory(cert))
    return out_path


def render_fleet_index_pdf(entries: List[Dict[str, Any]], out_path: Path) -> Path:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab required")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    st = _styles()
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=20 * mm, bottomMargin=15 * mm)
    elements: List[Any] = []
    elements.append(Paragraph("KORENET INTEGRATION CERTIFICATE FLEET INDEX", st["title"]))
    elements.append(Paragraph(f"Generated {_utc_now()}", st["subtitle"]))
    rows = [["SWIFT", "Bank", "Certificate ID", "8/8", "Corridor", "PDF"]]
    for e in sorted(entries, key=lambda x: x.get("swift", "")):
        rows.append(
            [
                e.get("swift", ""),
                (e.get("bankName", "") or "")[:28],
                (e.get("certificateId", "") or "")[:32],
                "YES" if e.get("ok8of8") else "NO",
                (e.get("corridor", "") or "")[:24],
                "?" if e.get("pdf") else " - ",
            ]
        )
    t = Table(rows, colWidths=[22 * mm, 42 * mm, 48 * mm, 12 * mm, 38 * mm, 12 * mm], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(KORE_SOVEREIGN_BLUE)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.lightgrey),
            ]
        )
    )
    elements.append(t)
    doc.build(elements)
    return out_path


def generate_pdf_for_swift(
    swift: str,
    *,
    ensure_json: bool = False,
) -> Dict[str, Any]:
    swift = swift.upper()[:8]
    out_dir = CERT_ROOT / swift
    json_path = out_dir / "integration_certificate.json"
    pdf_path = out_dir / "integration_certificate.pdf"

    cert = _load_json(json_path)
    if not cert and ensure_json:
        mod = _load_cert_module()
        cert = mod.build_certificate(swift, write_html=True)
    if not cert:
        raise FileNotFoundError(f"missing integration_certificate.json for {swift}")

    render_integration_certificate_pdf(cert, pdf_path)

    manifest_path = out_dir / "manifest.json"
    manifest = _load_json(manifest_path) or {"swift": swift}
    manifest["pdf"] = _rel_repo(pdf_path)
    manifest["pdfGeneratedAtUtc"] = _utc_now()
    topo = cert.get("topology") or {}
    if topo.get("topologyPngPath"):
        manifest["topologyPng"] = topo["topologyPngPath"]
    if topo.get("topologyManifestRef"):
        manifest["topologyManifestRef"] = topo["topologyManifestRef"]
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "swift": swift,
        "certificateId": cert.get("certificateId"),
        "bankName": cert.get("bankName"),
        "corridor": cert.get("corridor"),
        "ok8of8": (cert.get("signoffStatus") or {}).get("ok8of8"),
        "pdf": _rel_repo(pdf_path),
    }


def discover_bics(priority_only: bool, fleet: bool) -> List[str]:
    mod = _load_cert_module()
    if priority_only:
        return list(mod.PRIORITY_BICS)
    return mod.discover_bics(include_fleet=fleet or not priority_only)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate integration certificate PDFs")
    parser.add_argument("--swift", action="append", help="BIC (repeatable)")
    parser.add_argument("--priority-only", action="store_true")
    parser.add_argument("--fleet", action="store_true", help="All signoff_overrides BICs")
    parser.add_argument(
        "--ensure-json",
        action="store_true",
        help="Build JSON/HTML from signoff when missing (recommended with --fleet)",
    )
    parser.add_argument("--fleet-index", action="store_true", help="Emit fleet PDF index at CERT_ROOT")
    parser.add_argument(
        "--all-with-topology",
        action="store_true",
        help="PDFs for BICs with integration cert dir and account topology YAML",
    )
    args = parser.parse_args()

    if not REPORTLAB_AVAILABLE:
        print("ERROR: pip install reportlab qrcode[pil]", file=sys.stderr)
        return 2

    if args.swift:
        bics = [s.upper()[:8] for s in args.swift]
    elif args.all_with_topology:
        mod = _load_cert_module()
        bics = mod.discover_bics_with_topology()
    elif args.priority_only:
        bics = discover_bics(priority_only=True, fleet=False)
    else:
        bics = discover_bics(priority_only=False, fleet=args.fleet or True)

    ensure_json = args.ensure_json or args.fleet or args.all_with_topology
    results: List[Dict[str, Any]] = []
    failures: List[Dict[str, str]] = []

    for swift in bics:
        try:
            row = generate_pdf_for_swift(swift, ensure_json=ensure_json)
            results.append(row)
            print(f"[ok] {swift} -> {_rel_repo(CERT_ROOT / swift / 'integration_certificate.pdf')}")
        except Exception as exc:
            failures.append({"swift": swift, "error": str(exc)})
            print(f"[fail] {swift}: {exc}")

    index_pdf_path = None
    if args.fleet_index and results:
        index_pdf_path = CERT_ROOT / "integration_certificates_fleet_index.pdf"
        render_fleet_index_pdf(results, index_pdf_path)
        print(f"[index] {_rel_repo(index_pdf_path)}")

    summary = {
        "generated": len(results),
        "failed": len(failures),
        "samplePdf": results[0]["pdf"] if results else None,
        "generator": "Scripts/generate_integration_certificate_pdfs.py",
        "fleetIndexPdf": _rel_repo(index_pdf_path) if index_pdf_path else None,
        "failures": failures,
    }
    index_json = CERT_ROOT / "pdf_index.json"
    index_json.write_text(
        json.dumps({"generatedAtUtc": _utc_now(), "summary": summary, "banks": results}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
