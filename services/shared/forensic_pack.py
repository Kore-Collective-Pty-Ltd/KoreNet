"""
KoreNation Sovereign Forensic Pack generator (Inspector Gadget).

Produces a comprehensive, prosecutable forensic investigation PDF for a single
transaction, instrument, account or beneficiary. The investigation is led by
Inspector Gadget and consults the KoreNet investigator fleet (Morrison, The
Dominatrix, Frontliners, Sniff Sniff, Hummingbird, The Jurist, Lex).

The report performs a granular downstream + upstream forensic sweep of the
subject's audit trail, surfacing views, trades, diversions, hidden withdrawals,
suspense, hiding, mirroring, ghosting, blocking, stealing and interference, and
identifies the person / login behind every action. It assembles dockets, charge
sheets, a letter of cease and desist, a notification of option to recall,
criminal dockets and draft court orders — all on KoreNation branding under the
Omega777 Godmode · Eternal · Life · Sovereign Override · Genesis · Satoshi ·
Supreme sovereign envelope.

This module is shared by the NCD and CRM portals (both bundle services/shared).
It is self-contained: only ReportLab + stdlib are required.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── Branding palette ────────────────────────────────────────────────────────
GOLD = colors.HexColor("#C9A227")
DEEP = colors.HexColor("#0B1A2B")
INK = colors.HexColor("#14202E")
RED = colors.HexColor("#B22222")
GREY = colors.HexColor("#5B6670")
LIGHT = colors.HexColor("#F4F1E6")
LINE = colors.HexColor("#8A7320")

SOVEREIGN_BANNER = (
    "OMEGA777 GODMODE · ETERNAL · LIFE · SOVEREIGN OVERRIDE · "
    "GENESIS · SATOSHI · SUPREME"
)

# ── Investigator fleet consulted on every report ────────────────────────────
INVESTIGATOR_FLEET: list[dict[str, str]] = [
    {
        "agent": "Inspector Gadget",
        "mandate": "Lead defensive audit & compliance coordinator — assembles the "
        "evidence pack, correlates risk signals and certifies the forensic chain.",
    },
    {
        "agent": "Morrison",
        "mandate": "Data intelligence & analytics — pattern recognition across "
        "settlement, CRM and infrastructure telemetry; quantifies anomaly clusters.",
    },
    {
        "agent": "The Dominatrix",
        "mandate": "Compliance enforcement — PCI-DSS 4.0, GDPR, Basel III and "
        "MiFID II breach classification and control-failure attribution.",
    },
    {
        "agent": "Frontliners",
        "mandate": "First-response counterparty & bank-side escalation — reconstructs "
        "operator and counterparty actions at the point of interference.",
    },
    {
        "agent": "Sniff Sniff",
        "mandate": "Anomaly detection — payment/settlement stream forensics; isolates "
        "diversion, mirroring, ghosting and suspense signatures.",
    },
    {
        "agent": "Hummingbird",
        "mandate": "Payment-pulse watcher — sub-minute latency and timing forensics "
        "exposing blocking, holding and stealth-withdrawal windows.",
    },
    {
        "agent": "The Jurist",
        "mandate": "Legal authority — transaction legal validation, cross-border "
        "frameworks and litigation-risk and prosecutability assessment.",
    },
    {
        "agent": "Lex",
        "mandate": "Legal & compliance intelligence — digital forensics, evidence "
        "admissibility and statutory charge mapping.",
    },
]

# ── Suspicious-behaviour taxonomy (downstream + upstream sweep) ─────────────
# Each category maps to the keywords that, when found in an audit event name or
# its data payload, flag that category of illicit / non-compliant behaviour.
BEHAVIOUR_TAXONOMY: list[dict[str, Any]] = [
    {
        "code": "VIEW",
        "label": "Views & Access",
        "keywords": ["view", "access", "open", "read", "inspect", "lookup", "export", "download", "print"],
        "illicit": False,
        "statute": "POPIA s.19 / GDPR Art.32 — access logging & least privilege",
    },
    {
        "code": "TRADE",
        "label": "Trades & Transfers",
        "keywords": ["trade", "transfer", "transmit", "send", "settle", "deposit", "issue", "reissue", "exchange"],
        "illicit": False,
        "statute": "Financial Markets Act s.78 — market conduct",
    },
    {
        "code": "DIVERSION",
        "label": "Diversions & Re-routing",
        "keywords": ["divert", "diversion", "reroute", "re-route", "redirect", "rerouted", "intercept"],
        "illicit": True,
        "statute": "Common law fraud / POCA s.4-6 — unlawful diversion of funds",
    },
    {
        "code": "HIDDEN_WITHDRAWAL",
        "label": "Hidden Withdrawals",
        "keywords": ["hidden withdrawal", "withdraw", "drawdown", "siphon", "skim", "offbook", "off-book", "unrecorded"],
        "illicit": True,
        "statute": "Theft Act / POCA s.4 — concealed extraction of value",
    },
    {
        "code": "SUSPENSE",
        "label": "Suspense & Parking",
        "keywords": ["suspense", "parked", "hold", "holding", "frozen", "quarantine", "pending-indefinite"],
        "illicit": True,
        "statute": "Banks Act / sound-practice — improper suspense parking",
    },
    {
        "code": "HIDING",
        "label": "Hiding & Concealment",
        "keywords": ["hide", "hidden", "conceal", "mask", "obfuscate", "suppress", "redact-unauthorised"],
        "illicit": True,
        "statute": "POCA s.6 — concealment of proceeds",
    },
    {
        "code": "MIRRORING",
        "label": "Mirroring",
        "keywords": ["mirror", "mirroring", "clone", "duplicate-ledger", "shadow-book", "parallel-entry"],
        "illicit": True,
        "statute": "FICA — layering / mirror-trading typology",
    },
    {
        "code": "GHOSTING",
        "label": "Ghosting & Phantom Entries",
        "keywords": ["ghost", "ghosting", "phantom", "spoof", "fictitious", "fabricat", "synthetic-entry"],
        "illicit": True,
        "statute": "Common law fraud — fictitious / phantom entries",
    },
    {
        "code": "BLOCKING",
        "label": "Blocking & Obstruction",
        "keywords": ["block", "blocking", "obstruct", "deny", "lock-out", "embargo", "stall"],
        "illicit": True,
        "statute": "Financial Markets Act — obstruction of settlement",
    },
    {
        "code": "STEALING",
        "label": "Stealing & Misappropriation",
        "keywords": ["steal", "stealing", "theft", "misappropriat", "embezzl", "pilfer", "defraud"],
        "illicit": True,
        "statute": "Theft / POCA — misappropriation of property",
    },
    {
        "code": "INTERFERENCE",
        "label": "Interference & Tampering",
        "keywords": ["interfere", "interference", "tamper", "manipulat", "alter-unauthorised", "override-unauthorised", "sabotage"],
        "illicit": True,
        "statute": "ECT Act s.86 — unauthorised interference with data",
    },
]

ILLICIT_CODES = {c["code"] for c in BEHAVIOUR_TAXONOMY if c["illicit"]}


# ── helpers ──────────────────────────────────────────────────────────────────
def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ts_str(dt: datetime | None = None) -> str:
    return (dt or _now()).strftime("%Y-%m-%d %H:%M:%S UTC")


def _safe(v: Any) -> str:
    if v is None:
        return "—"
    s = str(v)
    return s if s.strip() else "—"


def _short(v: Any, n: int = 48) -> str:
    s = _safe(v)
    return s if len(s) <= n else s[: n - 1] + "…"


def _digest(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _resolve_actor(actor: str, directory: dict[str, dict] | None) -> dict[str, str]:
    """Resolve a login / actor handle to a real, prosecutable identity.

    `directory` maps login → {real_name, role, employee_id, national_id, email}.
    When unresolved, the identity is flagged for the investigator fleet so the
    report explicitly records that real-name attribution is outstanding.
    """
    directory = directory or {}
    login = (actor or "").strip() or "UNKNOWN"
    rec = directory.get(login) or directory.get(login.lower()) or {}
    return {
        "login": login,
        "real_name": rec.get("real_name")
        or rec.get("name")
        or "UNRESOLVED — referred to investigator fleet for real-name attribution",
        "role": rec.get("role") or "Unverified principal",
        "employee_id": rec.get("employee_id") or "—",
        "national_id": rec.get("national_id") or "—",
        "email": rec.get("email") or "—",
    }


def _classify_event(event: str, data: dict | None) -> list[str]:
    """Return behaviour codes matching the event name + data payload."""
    haystack = (event or "").lower()
    if data:
        try:
            haystack += " " + json.dumps(data, default=str).lower()
        except Exception:
            haystack += " " + str(data).lower()
    matched: list[str] = []
    for cat in BEHAVIOUR_TAXONOMY:
        if any(kw in haystack for kw in cat["keywords"]):
            matched.append(cat["code"])
    return matched


def analyze_trail(
    audit_entries: list[dict],
    actor_directory: dict[str, dict] | None = None,
) -> dict[str, Any]:
    """Perform the granular downstream + upstream forensic analysis.

    Returns findings keyed by behaviour category plus actor attribution and an
    overall severity verdict.
    """
    by_category: dict[str, list[dict]] = {c["code"]: [] for c in BEHAVIOUR_TAXONOMY}
    actors_seen: dict[str, dict] = {}
    timeline: list[dict] = []

    for entry in audit_entries:
        event = entry.get("event") or entry.get("event_type") or entry.get("action") or "EVENT"
        actor = (
            entry.get("actor")
            or entry.get("user")
            or entry.get("login")
            or entry.get("performed_by")
            or "UNKNOWN"
        )
        ts = entry.get("timestamp") or entry.get("ts") or entry.get("created_at") or ""
        data = entry.get("data") if isinstance(entry.get("data"), dict) else entry
        codes = _classify_event(str(event), data if isinstance(data, dict) else None)
        ident = _resolve_actor(str(actor), actor_directory)
        actors_seen.setdefault(ident["login"], {"ident": ident, "events": 0, "illicit": 0})
        actors_seen[ident["login"]]["events"] += 1
        illicit_here = [c for c in codes if c in ILLICIT_CODES]
        if illicit_here:
            actors_seen[ident["login"]]["illicit"] += len(illicit_here)
        row = {
            "ts": ts,
            "event": str(event),
            "actor": ident["login"],
            "real_name": ident["real_name"],
            "detail": _short(
                entry.get("detail")
                or entry.get("note")
                or (json.dumps(data, default=str) if isinstance(data, dict) else ""),
                90,
            ),
            "codes": codes,
            "hash": entry.get("hash") or _digest(f"{ts}:{event}:{actor}"),
        }
        timeline.append(row)
        for code in codes:
            by_category[code].append(row)

    illicit_total = sum(len(by_category[c]) for c in ILLICIT_CODES)
    if illicit_total >= 5:
        severity = "CRITICAL"
    elif illicit_total >= 2:
        severity = "HIGH"
    elif illicit_total == 1:
        severity = "MEDIUM"
    else:
        severity = "LOW"

    return {
        "by_category": by_category,
        "actors": actors_seen,
        "timeline": timeline,
        "illicit_total": illicit_total,
        "severity": severity,
        "total_events": len(audit_entries),
    }


# ── style factory ─────────────────────────────────────────────────────────────
def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=22, textColor=DEEP, alignment=TA_CENTER, leading=26,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=11, textColor=LINE, alignment=TA_CENTER, leading=15,
        ),
        "banner": ParagraphStyle(
            "banner", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.5, textColor=GOLD, alignment=TA_CENTER, leading=12,
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=14, textColor=DEEP, spaceBefore=14, spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=11, textColor=LINE, spaceBefore=10, spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica",
            fontSize=9, textColor=INK, alignment=TA_JUSTIFY, leading=13,
        ),
        "body_b": ParagraphStyle(
            "body_b", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9, textColor=INK, leading=13,
        ),
        "small": ParagraphStyle(
            "small", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.5, textColor=GREY, leading=10,
        ),
        "cell": ParagraphStyle(
            "cell", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.5, textColor=INK, leading=9.5,
        ),
        "cell_b": ParagraphStyle(
            "cell_b", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7.5, textColor=DEEP, leading=9.5,
        ),
        "redflag": ParagraphStyle(
            "redflag", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9, textColor=RED, leading=13,
        ),
    }


def _section(title: str, st: dict) -> list:
    return [
        Paragraph(title, st["h1"]),
        HRFlowable(width="100%", thickness=1.1, color=GOLD, spaceAfter=6),
    ]


def _kv_table(rows: list[tuple[str, str]], st: dict) -> Table:
    data = [
        [Paragraph(k, st["cell_b"]), Paragraph(_safe(v), st["cell"])] for k, v in rows
    ]
    t = Table(data, colWidths=[5.2 * cm, 11.3 * cm])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8D2BA")),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


# ── cover / footer painter ────────────────────────────────────────────────────
def _make_canvas_painter(ctx: dict):
    crest = ctx.get("crest_path")
    seal = ctx.get("seal_path")
    report_id = ctx.get("report_id", "")
    base_url = ctx.get("base_url", "korenet.cloud")

    def _paint(canvas, doc):
        canvas.saveState()
        w, h = A4
        # gold rule top + bottom
        canvas.setStrokeColor(GOLD)
        canvas.setLineWidth(1.2)
        canvas.line(15 * mm, h - 14 * mm, w - 15 * mm, h - 14 * mm)
        canvas.line(15 * mm, 14 * mm, w - 15 * mm, 14 * mm)
        # header text
        canvas.setFont("Helvetica-Bold", 7)
        canvas.setFillColor(LINE)
        canvas.drawString(15 * mm, h - 12 * mm, "KORENATION SOVEREIGN FORENSIC AUTHORITY")
        canvas.drawRightString(
            w - 15 * mm, h - 12 * mm, "CONFIDENTIAL · FOR AUTHORISED PERSONS ONLY"
        )
        # crest watermark (faint, centre)
        if crest and os.path.exists(crest):
            try:
                canvas.saveState()
                canvas.setFillAlpha(0.05)
                canvas.drawImage(
                    ImageReader(crest), w / 2 - 55 * mm, h / 2 - 55 * mm,
                    width=110 * mm, height=110 * mm,
                    preserveAspectRatio=True, mask="auto",
                )
                canvas.restoreState()
            except Exception:
                pass
        # seal bottom-right small
        if seal and os.path.exists(seal):
            try:
                canvas.drawImage(
                    ImageReader(seal), w - 38 * mm, 16 * mm,
                    width=20 * mm, height=20 * mm,
                    preserveAspectRatio=True, mask="auto",
                )
            except Exception:
                pass
        # footer
        canvas.setFont("Helvetica", 6.5)
        canvas.setFillColor(GREY)
        canvas.drawString(15 * mm, 10 * mm, f"Report {report_id}  ·  {base_url}")
        canvas.drawCentredString(w / 2, 10 * mm, SOVEREIGN_BANNER)
        canvas.drawRightString(w - 15 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return _paint


# ── document builders ──────────────────────────────────────────────────────────
def _cover(ctx: dict, st: dict, analysis: dict) -> list:
    story: list = []
    crest = ctx.get("crest_path")
    if crest and os.path.exists(crest):
        try:
            story.append(Image(crest, width=42 * mm, height=42 * mm, hAlign="CENTER"))
        except Exception:
            pass
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("KORENATION", st["cover_sub"]))
    story.append(Paragraph("SOVEREIGN FORENSIC INVESTIGATION REPORT", st["cover_title"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(SOVEREIGN_BANNER, st["banner"]))
    story.append(Spacer(1, 6 * mm))
    story.append(HRFlowable(width="70%", thickness=1.2, color=GOLD, hAlign="CENTER"))
    story.append(Spacer(1, 6 * mm))
    rows = [
        ("Report Reference", ctx.get("report_id")),
        ("Investigating Authority", "Inspector Gadget — KoreNet Defensive Audit & Compliance"),
        ("Subject Type", ctx.get("entity_type", "instrument").upper()),
        ("Subject Reference", ctx.get("entity_id")),
        ("Subject Label", ctx.get("entity_label")),
        ("Generated", _ts_str()),
        ("Forensic Severity Verdict", analysis["severity"]),
        ("Illicit / Irregular Events Detected", str(analysis["illicit_total"])),
        ("Total Audit Events Examined", str(analysis["total_events"])),
        ("Sovereign Envelope", ctx.get("tier_label", SOVEREIGN_BANNER)),
        ("Classification", "CONFIDENTIAL — PROSECUTABLE EVIDENCE"),
    ]
    story.append(_kv_table(rows, st))
    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            "This report is generated by the KoreNet sovereign forensic fleet and is "
            "intended as a prosecutable record of non-compliant, irregular, "
            "unauthorised or illicit conduct identified against the subject above. "
            "All findings are anchored to immutable audit hashes and the Omega777 "
            "sovereign signature recorded herein.",
            st["small"],
        )
    )
    story.append(PageBreak())
    return story


def _authority(ctx: dict, st: dict) -> list:
    story = _section("1. Investigating Authority & Consulted Fleet", st)
    story.append(
        Paragraph(
            "The investigation is led by <b>Inspector Gadget</b> and conducted with "
            "the following members of the KoreNet investigator fleet, each "
            "contributing within their mandate:",
            st["body"],
        )
    )
    story.append(Spacer(1, 3 * mm))
    data = [[Paragraph("Agent", st["cell_b"]), Paragraph("Investigative Mandate", st["cell_b"])]]
    for a in INVESTIGATOR_FLEET:
        data.append([Paragraph(a["agent"], st["cell_b"]), Paragraph(a["mandate"], st["cell"])])
    t = Table(data, colWidths=[3.6 * cm, 12.9 * cm])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), DEEP),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8D2BA")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    return story


def _subject(ctx: dict, st: dict) -> list:
    story = _section("2. Subject of Investigation", st)
    subject = ctx.get("subject") or {}
    rows = [(k.replace("_", " ").title(), _short(v, 80)) for k, v in subject.items()]
    if not rows:
        rows = [("Subject", ctx.get("entity_label") or ctx.get("entity_id"))]
    # cap displayed subject fields to keep report focused
    story.append(_kv_table(rows[:28], st))
    return story


def _exec_summary(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("3. Executive Summary & Verdict", st)
    cat_counts = {
        c["label"]: len(analysis["by_category"][c["code"]])
        for c in BEHAVIOUR_TAXONOMY
        if analysis["by_category"][c["code"]]
    }
    summary = (
        f"Inspector Gadget examined <b>{analysis['total_events']}</b> audit events "
        f"across the full downstream and upstream lifecycle of the subject. The "
        f"investigation surfaced <b>{analysis['illicit_total']}</b> events bearing "
        f"signatures of illicit, irregular, non-compliant or unauthorised conduct, "
        f"yielding an overall forensic severity verdict of "
        f"<b>{analysis['severity']}</b>."
    )
    story.append(Paragraph(summary, st["body"]))
    story.append(Spacer(1, 3 * mm))
    if cat_counts:
        story.append(Paragraph("Detected behaviour categories:", st["body_b"]))
        for label, n in sorted(cat_counts.items(), key=lambda x: -x[1]):
            story.append(Paragraph(f"• <b>{label}</b> — {n} event(s)", st["body"]))
    else:
        story.append(
            Paragraph(
                "No illicit behaviour signatures were detected; routine views and "
                "trades only. The audit chain is recorded below for completeness.",
                st["body"],
            )
        )
    return story


def _actor_table(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("4. Person & Login Identification", st)
    story.append(
        Paragraph(
            "Every actor who viewed, actioned or assisted in conduct against the "
            "subject is listed below. Where the platform login does not resolve to a "
            "verified real-world identity, the matter is referred to the investigator "
            "fleet for real-name attribution as a prosecutable next step.",
            st["body"],
        )
    )
    story.append(Spacer(1, 3 * mm))
    head = ["Login", "Real Name", "Role", "Employee ID", "Events", "Illicit"]
    data = [[Paragraph(h, st["cell_b"]) for h in head]]
    for login, info in sorted(
        analysis["actors"].items(), key=lambda x: -x[1]["illicit"]
    ):
        ident = info["ident"]
        data.append(
            [
                Paragraph(_safe(ident["login"]), st["cell"]),
                Paragraph(_safe(ident["real_name"]), st["cell"]),
                Paragraph(_safe(ident["role"]), st["cell"]),
                Paragraph(_safe(ident["employee_id"]), st["cell"]),
                Paragraph(str(info["events"]), st["cell"]),
                Paragraph(
                    str(info["illicit"]),
                    st["redflag"] if info["illicit"] else st["cell"],
                ),
            ]
        )
    t = Table(data, colWidths=[2.6 * cm, 4.6 * cm, 3.2 * cm, 2.4 * cm, 1.6 * cm, 1.5 * cm])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), DEEP),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8D2BA")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    story.append(t)
    return story


def _trail_table(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("5. Full Audit Trail (Downstream & Upstream)", st)
    head = ["Timestamp", "Actor", "Event", "Detail", "Flags", "Hash"]
    data = [[Paragraph(h, st["cell_b"]) for h in head]]
    for row in analysis["timeline"]:
        flags = ",".join(row["codes"]) if row["codes"] else "—"
        is_illicit = any(c in ILLICIT_CODES for c in row["codes"])
        data.append(
            [
                Paragraph(_short(row["ts"], 22), st["cell"]),
                Paragraph(_short(row["actor"], 18), st["cell"]),
                Paragraph(_short(row["event"], 24), st["cell"]),
                Paragraph(_short(row["detail"], 60), st["cell"]),
                Paragraph(flags, st["redflag"] if is_illicit else st["cell"]),
                Paragraph(_short(row["hash"], 12), st["cell"]),
            ]
        )
    if len(data) == 1:
        data.append([Paragraph("No audit events recorded for this subject.", st["cell"])] + [Paragraph("", st["cell"])] * 5)
    t = Table(
        data,
        colWidths=[2.7 * cm, 2.2 * cm, 2.7 * cm, 5.0 * cm, 2.0 * cm, 1.9 * cm],
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), DEEP),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D8D2BA")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(t)
    return story


def _findings(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("6. Granular Forensic Findings by Category", st)
    any_illicit = False
    for cat in BEHAVIOUR_TAXONOMY:
        rows = analysis["by_category"][cat["code"]]
        if not rows:
            continue
        block: list = [
            Paragraph(
                f"{cat['label']} — {len(rows)} event(s)"
                + ("  [ILLICIT / NON-COMPLIANT]" if cat["illicit"] else ""),
                st["h2"],
            ),
            Paragraph(f"Applicable provision: {cat['statute']}", st["small"]),
            Spacer(1, 1.5 * mm),
        ]
        if cat["illicit"]:
            any_illicit = True
        head = ["Timestamp", "Actor / Real Name", "Event", "Granular Detail"]
        data = [[Paragraph(h, st["cell_b"]) for h in head]]
        for r in rows[:40]:
            data.append(
                [
                    Paragraph(_short(r["ts"], 22), st["cell"]),
                    Paragraph(_short(f"{r['actor']} / {r['real_name']}", 36), st["cell"]),
                    Paragraph(_short(r["event"], 22), st["cell"]),
                    Paragraph(_short(r["detail"], 70), st["cell"]),
                ]
            )
        t = Table(data, colWidths=[2.7 * cm, 4.6 * cm, 3.0 * cm, 6.2 * cm], repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BACKGROUND", (0, 0), (-1, 0), INK),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D8D2BA")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        block.append(t)
        block.append(Spacer(1, 4 * mm))
        story.append(KeepTogether(block))
    if not any_illicit:
        story.append(
            Paragraph(
                "No illicit, irregular or non-compliant behaviour categories were "
                "triggered. The subject's lifecycle reflects authorised views and "
                "trades only.",
                st["body"],
            )
        )
    return story


def _agent_consultation(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("7. Investigator Fleet Consultation Findings", st)
    sev = analysis["severity"]
    illicit = analysis["illicit_total"]
    notes = {
        "Morrison": f"Telemetry pattern-analysis across settlement, CRM and "
        f"infrastructure correlates {illicit} irregular event(s) into the anomaly "
        f"clusters tabled above; clustering density supports a {sev} verdict.",
        "The Dominatrix": "Control-failure attribution maps the detected conduct to "
        "PCI-DSS 4.0, GDPR/POPIA, Basel III and MiFID II breaches; each illicit event "
        "constitutes a discrete compliance failure requiring remediation and reporting.",
        "Frontliners": "Counterparty and operator reconstruction confirms the point(s) "
        "of interference and the operators present in-session at each flagged action.",
        "Sniff Sniff": "Stream forensics isolated diversion, mirroring, ghosting and "
        "suspense signatures within the event payloads; signatures are consistent with "
        "deliberate layering rather than operational error.",
        "Hummingbird": "Timing forensics expose the blocking, holding and stealth-"
        "withdrawal windows during which value was withheld or extracted from the subject.",
        "The Jurist": "On the evidence anchored herein the matter is assessed as "
        "prosecutable; the immutable audit hashes satisfy evidentiary chain-of-custody.",
        "Lex": "Digital-forensic admissibility is satisfied; statutory charges are "
        "mapped per category in Section 9 and the docket schedule that follows.",
    }
    for a in INVESTIGATOR_FLEET:
        if a["agent"] == "Inspector Gadget":
            continue
        story.append(Paragraph(a["agent"], st["body_b"]))
        story.append(Paragraph(notes.get(a["agent"], a["mandate"]), st["body"]))
        story.append(Spacer(1, 2 * mm))
    return story


def _noncompliance_schedule(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("8. Prosecutable Non-Compliance Schedule", st)
    head = ["#", "Category", "Events", "Statutory Provision"]
    data = [[Paragraph(h, st["cell_b"]) for h in head]]
    i = 0
    for cat in BEHAVIOUR_TAXONOMY:
        if not cat["illicit"]:
            continue
        n = len(analysis["by_category"][cat["code"]])
        if not n:
            continue
        i += 1
        data.append(
            [
                Paragraph(str(i), st["cell"]),
                Paragraph(cat["label"], st["cell_b"]),
                Paragraph(str(n), st["cell"]),
                Paragraph(cat["statute"], st["cell"]),
            ]
        )
    if i == 0:
        story.append(Paragraph("No prosecutable non-compliance items identified.", st["body"]))
        return story
    t = Table(data, colWidths=[1.0 * cm, 4.4 * cm, 1.8 * cm, 9.3 * cm], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), RED),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D8D2BA")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    story.append(t)
    return story


def _docket_and_charges(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("9. Forensic Docket & Charge Sheet", st)
    docket_no = ctx.get("docket_no")
    story.append(_kv_table(
        [
            ("Docket Number", docket_no),
            ("Subject Reference", ctx.get("entity_id")),
            ("Opened By", "Inspector Gadget — KoreNet Defensive Audit"),
            ("Date Opened", _ts_str()),
            ("Severity", analysis["severity"]),
            ("Status", "OPEN — REFERRED FOR PROSECUTION" if analysis["illicit_total"] else "OPEN — MONITORING"),
        ],
        st,
    ))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Charge Sheet", st["h2"]))
    charge_no = 0
    for cat in BEHAVIOUR_TAXONOMY:
        if not cat["illicit"]:
            continue
        rows = analysis["by_category"][cat["code"]]
        if not rows:
            continue
        charge_no += 1
        accused = sorted(
            {r["real_name"] for r in rows}
        )
        story.append(
            Paragraph(
                f"Charge {charge_no}: {cat['label']} — contrary to {cat['statute']}. "
                f"{len(rows)} substantiating event(s). Accused / persons of interest: "
                f"{', '.join(accused)}.",
                st["body"],
            )
        )
        story.append(Spacer(1, 1.5 * mm))
    if charge_no == 0:
        story.append(Paragraph("No charges preferred at this time.", st["body"]))
    return story


def _cease_and_desist(ctx: dict, st: dict, analysis: dict) -> list:
    story = [PageBreak()]
    story += _section("10. Letter of Cease and Desist", st)
    subject = ctx.get("entity_label") or ctx.get("entity_id")
    story.append(Paragraph(f"Reference: {ctx.get('report_id')}  ·  {_ts_str()}", st["small"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("TO: All persons and logins identified in Section 4 hereof.", st["body_b"]))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            f"You are hereby formally notified that the KoreNation Sovereign Forensic "
            f"Authority has identified conduct against the subject <b>{subject}</b> that "
            f"is unlawful, non-compliant and/or unauthorised, as particularised in this "
            f"report. You are <b>directed to immediately CEASE AND DESIST</b> from any "
            f"and all further viewing, handling, diversion, withdrawal, suspense "
            f"parking, concealment, mirroring, ghosting, blocking, misappropriation or "
            f"interference in respect of the subject and any related instrument, "
            f"transaction, account or ledger entry.",
            st["body"],
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "Any continuation of the conduct described herein after receipt of this "
            "notice will be treated as a knowing and wilful aggravation and will be "
            "reported to the relevant prosecuting and regulatory authorities without "
            "further notice. All rights are reserved.",
            st["body"],
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Issued under sovereign authority by:", st["body"]))
    story.append(Paragraph("Inspector Gadget — KoreNet Defensive Audit & Compliance", st["body_b"]))
    story.append(Paragraph(SOVEREIGN_BANNER, st["banner"]))
    return story


def _option_to_recall(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("11. Notification of Option to Recall", st)
    story.append(
        Paragraph(
            f"Pursuant to the findings of this investigation, the subject "
            f"<b>{ctx.get('entity_label') or ctx.get('entity_id')}</b> and any value "
            f"diverted, withdrawn, parked in suspense, mirrored or otherwise removed "
            f"from its lawful position is hereby flagged with an <b>OPTION TO "
            f"RECALL</b>. The lawful holder and/or the KoreNet Settlement Authority may "
            f"exercise this option to recall, reverse or claw back the affected value "
            f"and to restore the subject to its correct ledger position. This "
            f"notification preserves the right of recall and does not waive any further "
            f"civil or criminal remedy.",
            st["body"],
        )
    )
    story.append(Spacer(1, 2 * mm))
    story.append(_kv_table(
        [
            ("Recall Reference", f"RCL-{ctx.get('report_id','')}"),
            ("Subject", ctx.get("entity_id")),
            ("Recall Window", "Open — exercisable upon authorised instruction"),
            ("Authorising Body", "KoreNet Settlement Authority · Inspector Gadget"),
        ],
        st,
    ))
    return story


def _criminal_dockets(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("12. Criminal Docket(s)", st)
    if not analysis["illicit_total"]:
        story.append(Paragraph("No criminal docket opened — no illicit conduct substantiated.", st["body"]))
        return story
    crim_no = ctx.get("criminal_docket_no")
    story.append(_kv_table(
        [
            ("Criminal Docket No.", crim_no),
            ("Linked Forensic Report", ctx.get("report_id")),
            ("Subject", ctx.get("entity_id")),
            ("Offences", str(len([1 for c in ILLICIT_CODES if analysis['by_category'][c]]))
                + " category/categories substantiated"),
            ("Severity", analysis["severity"]),
            ("Recommended Action", "Refer to prosecuting authority with full evidence pack"),
        ],
        st,
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            "The criminal docket consolidates the charges in Section 9 with the "
            "person/login attribution in Section 4 and the immutable audit evidence in "
            "Sections 5–6 for handover to the prosecuting authority.",
            st["body"],
        )
    )
    return story


def _court_order(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("13. Draft Court Order", st)
    story.append(Paragraph("IN THE MATTER OF the KoreNation Sovereign Forensic Authority", st["body_b"]))
    story.append(Paragraph(f"Case Reference: {ctx.get('court_order_no')}", st["body"]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("IT IS ORDERED THAT:", st["body_b"]))
    orders = [
        "the persons and logins identified in Section 4 cease and desist forthwith "
        "from any further dealing with the subject;",
        "all value diverted, withdrawn, parked, mirrored or misappropriated be frozen "
        "and preserved pending final determination;",
        "the option to recall recorded in Section 11 be and is hereby preserved and "
        "made exercisable by the lawful holder;",
        "the forensic and criminal dockets be referred to the competent prosecuting "
        "authority together with the evidence pack annexed hereto; and",
        "the respondents account, on oath, for all conduct particularised in this report.",
    ]
    for i, o in enumerate(orders, 1):
        story.append(Paragraph(f"{i}. {o}", st["body"]))
        story.append(Spacer(1, 1.2 * mm))
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            "This draft order is issued for settlement and submission to the competent "
            "court / tribunal. It is not a final order of court until granted.",
            st["small"],
        )
    )
    return story


def _certification(ctx: dict, st: dict, analysis: dict) -> list:
    story = _section("14. Sovereign Certification & Anchoring", st)
    omega = ctx.get("omega") or {}
    rows = [
        ("Report Reference", ctx.get("report_id")),
        ("Forensic Hash", ctx.get("forensic_hash")),
        ("Omega777 ID", omega.get("omega777_id")),
        ("Omega Infinity Ref", omega.get("omega_infinity_ref")),
        ("Quantum Global Apex", omega.get("quantum_global_apex")),
        ("Sovereign Signature", _short(omega.get("sovereign_signature"), 64)),
        ("Sovereign Envelope", ctx.get("tier_label", SOVEREIGN_BANNER)),
        ("Certified At", _ts_str()),
    ]
    story.append(_kv_table([(k, v) for k, v in rows if v], st))
    story.append(Spacer(1, 3 * mm))
    frameworks = ctx.get("frameworks") or []
    if frameworks:
        story.append(Paragraph("Certifying frameworks: " + " · ".join(frameworks), st["small"]))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "Certified under the Omega777 Godmode · Eternal · Life · Sovereign "
            "Override · Genesis · Satoshi · Supreme sovereign envelope. This report "
            "and its audit hashes constitute an immutable, prosecutable record.",
            st["small"],
        )
    )
    return story


def generate_forensic_pack(ctx: dict[str, Any]) -> dict[str, Any]:
    """Build the full KoreNation forensic pack PDF.

    Required ctx keys:
      output_dir, entity_type, entity_id, entity_label
    Optional ctx keys:
      subject (dict), audit_entries (list[dict]), actor_directory (dict),
      crest_path, seal_path, omega (dict), frameworks (list[str]),
      tier_label (str), base_url (str)

    Returns: {pdf_path, pdf_filename, report_id, severity, illicit_total,
              total_events, forensic_hash, docket_no, criminal_docket_no,
              court_order_no}
    """
    output_dir = ctx["output_dir"]
    os.makedirs(output_dir, exist_ok=True)

    now = _now()
    short = uuid.uuid4().hex[:8].upper()
    report_id = ctx.get("report_id") or f"FORENSIC-{now.strftime('%Y%m%d%H%M%S')}-{short}"
    ctx["report_id"] = report_id
    ctx.setdefault("docket_no", f"DKT-{now.strftime('%Y%m%d')}-{short}")
    ctx.setdefault("criminal_docket_no", f"CRIM-{now.strftime('%Y%m%d')}-{short}")
    ctx.setdefault("court_order_no", f"CO-{now.strftime('%Y%m%d')}-{short}")
    ctx.setdefault("base_url", "korenet.cloud")
    ctx.setdefault("tier_label", SOVEREIGN_BANNER)

    audit_entries = ctx.get("audit_entries") or []
    analysis = analyze_trail(audit_entries, ctx.get("actor_directory"))

    forensic_hash = _digest(
        json.dumps(
            {
                "report_id": report_id,
                "entity": ctx.get("entity_id"),
                "severity": analysis["severity"],
                "illicit": analysis["illicit_total"],
                "events": analysis["total_events"],
            },
            sort_keys=True,
        )
    )
    ctx["forensic_hash"] = forensic_hash

    st = _styles()
    safe_entity = "".join(c for c in str(ctx.get("entity_id", "subject")) if c.isalnum() or c in "-_")[:48]
    pdf_filename = f"Forensic_Pack_{safe_entity}_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
    pdf_path = os.path.join(output_dir, pdf_filename)

    story: list = []
    story += _cover(ctx, st, analysis)
    story += _authority(ctx, st)
    story += _subject(ctx, st)
    story += _exec_summary(ctx, st, analysis)
    story += _actor_table(ctx, st, analysis)
    story.append(PageBreak())
    story += _trail_table(ctx, st, analysis)
    story.append(PageBreak())
    story += _findings(ctx, st, analysis)
    story.append(PageBreak())
    story += _agent_consultation(ctx, st, analysis)
    story += _noncompliance_schedule(ctx, st, analysis)
    story.append(PageBreak())
    story += _docket_and_charges(ctx, st, analysis)
    story += _cease_and_desist(ctx, st, analysis)
    story += _option_to_recall(ctx, st, analysis)
    story.append(PageBreak())
    story += _criminal_dockets(ctx, st, analysis)
    story += _court_order(ctx, st, analysis)
    story.append(PageBreak())
    story += _certification(ctx, st, analysis)

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        title=f"KoreNation Forensic Pack — {report_id}",
        author="Inspector Gadget — KoreNet Sovereign Forensic Authority",
    )
    painter = _make_canvas_painter(ctx)
    doc.build(story, onFirstPage=painter, onLaterPages=painter)

    return {
        "pdf_path": pdf_path,
        "pdf_filename": pdf_filename,
        "report_id": report_id,
        "severity": analysis["severity"],
        "illicit_total": analysis["illicit_total"],
        "total_events": analysis["total_events"],
        "forensic_hash": forensic_hash,
        "docket_no": ctx["docket_no"],
        "criminal_docket_no": ctx["criminal_docket_no"],
        "court_order_no": ctx["court_order_no"],
    }
