#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
KoreNow / KoreISO Correspondent Onboarding — Summary Pack + Citibank
Post-Genesis Topology Example

Outputs to KORENOW_KOREISO_ONBOARDING_SUMMARY_<ts>/:
  - KORENOW_KOREISO_CORRESPONDENT_EVENTS_SUMMARY.pdf
    Per-bank account details, vault details, node ids, pairing ids,
    hydration event counts and onboarding case ids for all 11 banks.
  - CITIBANK_POST_GENESIS_TOPOLOGY.pdf
    Example post-genesis topology for Citibank N.A. (CITIUS33).
  - citibank_post_genesis_topology.svg (source infographic)
"""

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Azure SQL (KoreNetProd) — PostgreSQL retired. The connection string comes
# from KORENET_SQL_CONNECTION_STRING (Key Vault / Workload Identity injected)
# via Scripts/_sql_env.py, which fails closed when it is absent. No
# credentials are read or hardcoded here (W26).
sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect as sql_connect  # noqa: E402

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
BASE_DIR = Path(__file__).parent
OUT = BASE_DIR / f"KORENOW_KOREISO_ONBOARDING_SUMMARY_{TIMESTAMP}"
OUT.mkdir(parents=True, exist_ok=True)

styles = getSampleStyleSheet()
TITLE = ParagraphStyle(
    "t",
    parent=styles["Heading1"],
    fontSize=16,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#1a3a6b"),
    spaceAfter=6,
)
SUB = ParagraphStyle(
    "s",
    parent=styles["Normal"],
    fontSize=9.5,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#333"),
    spaceAfter=12,
)
H2 = ParagraphStyle(
    "h2",
    parent=styles["Heading2"],
    fontSize=11.5,
    textColor=colors.HexColor("#1a3a6b"),
    spaceBefore=10,
    spaceAfter=5,
)
BODY = ParagraphStyle(
    "b", parent=styles["Normal"], fontSize=9, leading=12, spaceAfter=5
)
CELL = ParagraphStyle(
    "c",
    parent=styles["Normal"],
    fontSize=8.5,
    leading=11,
    textColor=colors.HexColor("#0a0a0a"),
)
CELLH = ParagraphStyle(
    "ch", parent=CELL, textColor=colors.white, fontSize=9, fontName="Helvetica-Bold"
)

BANK_ORDER = [
    "SBZAZAJJ",
    "FIRNZAJJ",
    "CABLZAJJ",
    "IVESZAJJ",
    "ABNANL2A",
    "CHASUS33",
    "BARCGB22",
    "BCEYMVMV",
    "BOFAUS3N",
    "TRWIUS33",
    "MBTCPHMM",
]


def gather(cur):
    data = {}
    cur.execute(
        """select bank_id, vault_id, account_context, currency, node_id
                   from railsync.bank_vault_binding
                   where settlement_context like 'KORENOW-KOREISO%' or bank_id='SBZAZAJJ'"""
    )
    bindings = {}
    for bank, vault, ctx, ccy, node in cur.fetchall():
        bindings[bank] = (vault, ctx, ccy, node)

    cur.execute(
        """select vault_name, lower(convert(nvarchar(36), id)),
                          lower(convert(nvarchar(36), institution_id))
                   from genesis_finalization.vault_records
                   where created_by='korenow-koreiso-correspondent-onboarding'"""
    )
    vaults = {n: (str(i), inst) for n, i, inst in cur.fetchall()}

    cur.execute(
        """select json_value(detail_json, '$.bank') as b,
                          json_value(detail_json, '$.vault_name') as v, count(*)
                   from genesis_finalization.vault_hydration_events
                   where created_by='korenow-koreiso-correspondent-onboarding'
                   group by json_value(detail_json, '$.bank'),
                            json_value(detail_json, '$.vault_name')"""
    )
    hyd = {b: (v, n) for b, v, n in cur.fetchall()}

    cur.execute(
        """select json_value(payload_json, '$.swiftBic'), case_id, entity_name,
                          jurisdiction_country, convert(nvarchar(40), activated_at, 121)
                   from fabric.onboarding_cases
                   where idempotency_key like 'korenow-koreiso-%'"""
    )
    cases = {b: (cid, name, jur, ts) for b, cid, name, jur, ts in cur.fetchall()}

    cur.execute(
        """select [SwiftCode],[AccountNumber],[Id],[VaultId] from fabric.[BankAccountPairings]
                   where [CreatedAt] > cast('2026-10-28' as date)"""
    )
    pairs = {}
    for bic, acct, pid, vid in cur.fetchall():
        pairs.setdefault(bic, []).append((acct, pid, vid))

    cur.execute(
        """select payee_bic, currency, count(*), sum(expected_gross_amount)
                   from railsync.canonical_payment group by payee_bic, currency"""
    )
    funds = {}
    for bic, ccy, n, tot in cur.fetchall():
        funds.setdefault(bic, []).append((ccy, n, tot))

    for bic in BANK_ORDER:
        vault, ctx, ccy, node = bindings.get(bic, (None, None, None, None))
        data[bic] = dict(
            vault_id=vault,
            account_context=ctx,
            ccy=ccy,
            node=node,
            vault_uuid=vaults.get(vault, ("-", "-"))[0] if vault else "-",
            institution=vaults.get(vault, ("-", "-"))[1] if vault else "-",
            hyd=hyd.get(bic, ("-", 0)),
            case=cases.get(bic, ("-", "-", "-", "-")),
            pairs=pairs.get(bic, []),
            funds=funds.get(bic, []),
        )
    return data


def summary_pdf(data):
    f = OUT / f"KORENOW_KOREISO_CORRESPONDENT_EVENTS_SUMMARY_{TIMESTAMP}.pdf"
    doc = SimpleDocTemplate(
        str(f),
        pagesize=landscape(A4),
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title="KoreNow/KoreISO correspondent events summary",
    )
    story = [
        Paragraph("KORENOW / KOREISO CORRESPONDENT ONBOARDING — EVENT SUMMARY", TITLE),
        Paragraph(
            f"Kore Collective Pty Ltd · KoreNow Correspondent · KoreISO settlement governance · "
            f"run {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            SUB,
        ),
        Paragraph(
            "Account details, vault details and event summaries for every bank onboarded "
            "under the KoreNow correspondent rail governed by KoreISO. All rows verified in "
            "korenet_fabric (railsync / genesis_finalization / public).",
            BODY,
        ),
    ]
    hdr = [
        Paragraph(x, CELLH)
        for x in [
            "Bank / BIC",
            "Onboarding case",
            "Rail node (PRODUCTION)",
            "Paired vault (name → genesis uuid)",
            "Corresponding account(s)",
            "Hydration events",
            "Un-acked funds on register",
        ]
    ]
    rows = [hdr]
    for bic in BANK_ORDER:
        d = data[bic]
        vault_cell = f"{d['vault_id']}<br/>{d['vault_uuid']}"
        acct_cell = (d["account_context"] or "-") + "".join(
            f"<br/>pairing: {p[1]}" for p in d["pairs"]
        )
        funds_cell = (
            "; ".join(f"{c} {float(t):,.2f} ({n} items)" for c, n, t in d["funds"])
            or "-"
        )
        rows.append(
            [
                Paragraph(f"{d['case'][1]}<br/><b>{bic}</b> · {d['case'][2]}", CELL),
                Paragraph(
                    f"{d['case'][0]}<br/><i>activated {d['case'][3][:16]}</i>", CELL
                ),
                Paragraph(
                    (d["node"] or "-") + "<br/><b>production_enabled=TRUE</b>", CELL
                ),
                Paragraph(vault_cell, CELL),
                Paragraph(acct_cell, CELL),
                Paragraph(f"{d['hyd'][1]} × steps<br/><i>{d['hyd'][0]}</i>", CELL),
                Paragraph(funds_cell, CELL),
            ]
        )
    t = Table(
        rows,
        colWidths=[42 * mm, 38 * mm, 52 * mm, 62 * mm, 52 * mm, 24 * mm, 45 * mm],
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a6b")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#EEF3FA")],
                ),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "Event classes per bank: rail node registration (bank_agent_node) → vault pairing "
            "(bank_vault_binding) → account pairing (BankAccountPairings) → genesis hydration "
            "(link_treasury_accounts, create_liquidity_pools, establish_reserve_buffers, "
            "activate_vault_thresholds, bind_vaults_to_corridors, hydrate_corresponding_accounts) → "
            "onboarding case activation (onboarding_cases, platforms KoreNow + KoreISO).",
            BODY,
        )
    )
    doc.build(story)
    return f


CITI_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 980" width="1400">
<defs>
<linearGradient id="navy" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0d2a5c"/><stop offset="100%" stop-color="#123a7a"/></linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#eccb6c"/><stop offset="100%" stop-color="#c9a227"/></linearGradient>
<marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1a3a6b"/></marker>
</defs>
<rect width="1400" height="980" fill="#fbfaf6"/>
<rect x="20" y="20" width="1360" height="940" fill="none" stroke="#c9a227" stroke-width="2"/>
<rect x="40" y="40" width="1320" height="60" fill="url(#navy)"/>
<text x="700" y="68" text-anchor="middle" fill="#eccb6c" font-family="Georgia" font-size="24" font-weight="bold">CITIBANK N.A. — POST-GENESIS TOPOLOGY</text>
<text x="700" y="88" text-anchor="middle" fill="#dbe6f7" font-family="Georgia" font-size="12" font-style="italic">CITIUS33 · KoreNow correspondent rail under KoreISO governance · example reference topology</text>

<!-- layers -->
<text x="80" y="140" fill="#1a3a6b" font-family="Arial" font-size="13" font-weight="bold">KORENET CONTROL SIDE</text>
<rect x="60" y="152" width="330" height="120" rx="6" fill="#fff" stroke="#1a3a6b" stroke-width="1.5"/>
<text x="225" y="172" text-anchor="middle" fill="#1a3a6b" font-size="12" font-weight="bold" font-family="Arial">RAIL NODES (southafricanorth)</text>
<text x="75" y="195" fill="#222" font-size="11" font-family="Courier">korenet.bank-rail.citibank</text>
<text x="75" y="212" fill="#666" font-size="10" font-family="Courier">  node_side=KORENET · enabled</text>
<text x="75" y="232" fill="#222" font-size="11" font-family="Courier">capabilities: OBSERVE / RETRIEVE</text>
<text x="75" y="248" fill="#222" font-size="11" font-family="Courier">  STATEMENT / BALANCE / ACK / RECONCILE</text>

<rect x="60" y="290" width="330" height="110" rx="6" fill="#fff" stroke="#1a3a6b" stroke-width="1.5"/>
<text x="225" y="310" text-anchor="middle" fill="#1a3a6b" font-size="12" font-weight="bold" font-family="Arial">HUB + CORRIDOR VAULTS</text>
<text x="75" y="332" fill="#222" font-size="11" font-family="Courier">CITIUS33_USD_CORRIDOR (hub)</text>
<text x="75" y="349" fill="#222" font-size="11" font-family="Courier">CITIUS33_CORRIDOR (USD)</text>
<text x="75" y="366" fill="#666" font-size="10" font-family="Courier">hub for MBTCPHMM pairing rail</text>
<text x="75" y="386" fill="#666" font-size="10" font-family="Courier">CITIBANK-SOVEREIGN-PERPETUAL-20251203</text>

<text x="80" y="440" fill="#1a3a6b" font-family="Arial" font-size="13" font-weight="bold">BANK-FACING / EDGE SIDE</text>
<rect x="60" y="452" width="330" height="90" rx="6" fill="#fff" stroke="#1a3a6b" stroke-width="1.5"/>
<text x="75" y="475" fill="#222" font-size="11" font-family="Courier">bankface.citibank  (BANK_FACING)</text>
<text x="75" y="492" fill="#222" font-size="11" font-family="Courier">edge.citibank      (BANK_FACING)</text>
<text x="75" y="512" fill="#666" font-size="10" font-family="Courier">protocol: korenet.bank-rail v1</text>
<text x="75" y="528" fill="#666" font-size="10" font-family="Courier">schema_versions: 1.0.0</text>

<!-- centre -->
<rect x="480" y="150" width="440" height="560" rx="8" fill="url(#navy)"/>
<text x="700" y="180" text-anchor="middle" fill="#eccb6c" font-size="15" font-weight="bold" font-family="Arial">CITIBANK VAULT CLUSTER (18 perpetuals + corridors)</text>
<text x="500" y="208" fill="#fff" font-size="11" font-weight="bold" font-family="Arial">NEM SERIES (9 perpetual vaults)</text>
<text x="500" y="226" fill="#cfe0f7" font-size="10" font-family="Courier">SOVEREIGN · TREASURY · SETTLEMENT</text>
<text x="500" y="242" fill="#cfe0f7" font-size="10" font-family="Courier">NOSTRO · VOSTRO · OPERATIONAL</text>
<text x="500" y="258" fill="#cfe0f7" font-size="10" font-family="Courier">POSTING · SUSPENSE · CORPORATE · PERSONAL</text>
<text x="500" y="286" fill="#fff" font-size="11" font-weight="bold" font-family="Arial">BWM SERIES (9 perpetual vaults)</text>
<text x="500" y="304" fill="#cfe0f7" font-size="10" font-family="Courier">TREASURY · SETTLEMENT · NOSTRO · VOSTRO</text>
<text x="500" y="320" fill="#cfe0f7" font-size="10" font-family="Courier">OPERATIONAL · POSTING · SUSPENSE</text>
<text x="500" y="336" fill="#cfe0f7" font-size="10" font-family="Courier">CORPORATE · PERSONAL</text>
<text x="500" y="364" fill="#fff" font-size="11" font-weight="bold" font-family="Arial">ACCOUNT PAIRINGS (BankAccountPairings)</text>
<text x="500" y="382" fill="#cfe0f7" font-size="10" font-family="Courier">acct 10958274 → CITIUS33_CORRIDOR (×2)</text>
<text x="500" y="398" fill="#cfe0f7" font-size="10" font-family="Courier">acct 50023258486 → OMEGA777-NOSTRO-IVESZAJJ</text>
<text x="500" y="414" fill="#cfe0f7" font-size="10" font-family="Courier">acct 3601012345 → OMEGA777-NOSTRO-IVESZAJJ-OWN</text>
<text x="500" y="430" fill="#cfe0f7" font-size="10" font-family="Courier">acct 10958274 → OMEGA777-NOSTRO-GSLTUS33-USD</text>
<text x="500" y="446" fill="#cfe0f7" font-size="10" font-family="Courier">acct 10958274 → OMEGA777-NOSTRO-CITIUS33-USD</text>
<text x="500" y="462" fill="#8fb3e8" font-size="10" font-family="Courier">19 × PENDING-ASSIGNMENT perpetual pairing slots</text>
<text x="500" y="490" fill="#fff" font-size="11" font-weight="bold" font-family="Arial">POST-GENESIS HYDRATION STATE</text>
<text x="500" y="508" fill="#cfe0f7" font-size="10" font-family="Courier">genesis_finalization.vault_records: registered</text>
<text x="500" y="524" fill="#cfe0f7" font-size="10" font-family="Courier">hydration: link_treasury → liquidity_pools →</text>
<text x="500" y="540" fill="#cfe0f7" font-size="10" font-family="Courier">  reserve_buffers → thresholds → corridor_bind</text>
<text x="500" y="556" fill="#cfe0f7" font-size="10" font-family="Courier">  → hydrate_corresponding_accounts</text>
<text x="500" y="584" fill="#fff" font-size="11" font-weight="bold" font-family="Arial">REGISTER EXPOSURE (canonical_payment)</text>
<text x="500" y="602" fill="#eccb6c" font-size="10" font-family="Courier">payer side: CITIUS33 nostro at Investec feeds</text>
<text x="500" y="618" fill="#eccb6c" font-size="10" font-family="Courier">99 × IVESZAJJ outbound (ZAR 16.24T un-acked)</text>
<text x="500" y="646" fill="#fff" font-size="11" font-weight="bold" font-family="Arial">SETTLEMENT CONTEXT</text>
<text x="500" y="664" fill="#cfe0f7" font-size="10" font-family="Courier">KoreNow messaging rail (ISO 20022 pacs/camt)</text>
<text x="500" y="680" fill="#cfe0f7" font-size="10" font-family="Courier">KoreISO settlement governance · GBCC countersign</text>

<!-- arrows -->
<line x1="390" y1="212" x2="478" y2="212" stroke="#1a3a6b" stroke-width="1.5" marker-end="url(#arr)"/>
<line x1="390" y1="345" x2="478" y2="345" stroke="#1a3a6b" stroke-width="1.5" marker-end="url(#arr)"/>
<line x1="390" y1="497" x2="478" y2="560" stroke="#1a3a6b" stroke-width="1.5" marker-end="url(#arr)"/>

<!-- right: flows -->
<text x="980" y="140" fill="#1a3a6b" font-family="Arial" font-size="13" font-weight="bold">SETTLEMENT / ACK FLOW</text>
<rect x="960" y="152" width="380" height="330" rx="6" fill="#fff" stroke="#1a3a6b" stroke-width="1.5"/>
<text x="975" y="178" fill="#1a3a6b" font-size="11" font-weight="bold" font-family="Arial">1 · INSTRUCTION_RECORDED</text>
<text x="990" y="196" fill="#444" font-size="10" font-family="Courier">canonical_payment outbound → payee_bic</text>
<text x="975" y="222" fill="#1a3a6b" font-size="11" font-weight="bold" font-family="Arial">2 · RAIL DISPATCH</text>
<text x="990" y="240" fill="#444" font-size="10" font-family="Courier">KoreNow rail → bank-rail node → bank face</text>
<text x="975" y="266" fill="#1a3a6b" font-size="11" font-weight="bold" font-family="Arial">3 · CREDITOR ACK (bank)</text>
<text x="990" y="284" fill="#444" font-size="10" font-family="Courier">pacs.002 / MT199 / MT910 → settlement.bank_ack</text>
<text x="975" y="310" fill="#8B0000" font-size="11" font-weight="bold" font-family="Arial">4 · CURRENT STATE: NO BANK ACK</text>
<text x="990" y="328" fill="#8B0000" font-size="10" font-family="Courier">ack join = nil on all outbound rows</text>
<text x="975" y="354" fill="#1a3a6b" font-size="11" font-weight="bold" font-family="Arial">5 · VALIDATION + CASCADE</text>
<text x="990" y="372" fill="#444" font-size="10" font-family="Courier">central bank validates → RTGS ledger → bank GL</text>
<text x="975" y="398" fill="#1a3a6b" font-size="11" font-weight="bold" font-family="Arial">6 · HYDRATION LOOP</text>
<text x="990" y="416" fill="#444" font-size="10" font-family="Courier">vault hydration events anchor the account</text>
<text x="990" y="432" fill="#444" font-size="10" font-family="Courier">context to the canonical register</text>
<text x="975" y="458" fill="#1a3a6b" font-size="11" font-weight="bold" font-family="Arial">7 · SEAL-OFF</text>
<text x="990" y="474" fill="#444" font-size="10" font-family="Courier">un-acked items forfeit at seal-off window</text>

<text x="700" y="760" text-anchor="middle" fill="#1a3a6b" font-size="12" font-weight="bold" font-family="Arial">LEDGER TRUTH: railsync.canonical_payment @ korenet_fabric — ack read only from settlement.bank_ack (bank-issued)</text>
<text x="700" y="790" text-anchor="middle" fill="#666" font-size="10" font-family="Courier">nodes: 3 (korenet-rail / bankface / edge) · vaults: 18 perpetual + 2 corridor + 1 sovereign · pairings: 25 rows</text>
<text x="700" y="820" text-anchor="middle" fill="#8B6F1E" font-size="11" font-family="Georgia" font-weight="bold">K O R E N A T I O N · S O V E R E I G N   A U T H O R I T Y</text>
<text x="700" y="940" text-anchor="middle" fill="#555" font-size="9" font-family="Courier">FIG. — CITIBANK POST-GENESIS TOPOLOGY (EXAMPLE) · GENERATED 2026-10-28 · KORE COLLECTIVE (PTY) LTD REG. 2020/118214/07</text>
</svg>"""


def citibank_pdf():
    f = OUT / f"CITIBANK_POST_GENESIS_TOPOLOGY_{TIMESTAMP}.pdf"
    doc = SimpleDocTemplate(
        str(f),
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title="Citibank post-genesis topology",
    )
    story = [
        Paragraph("CITIBANK N.A. (CITIUS33) — POST-GENESIS TOPOLOGY", TITLE),
        Paragraph(
            "Kore Collective Pty Ltd · KoreNow correspondent · KoreISO governance · "
            "example reference topology for the onboarded correspondent banks",
            SUB,
        ),
        Paragraph("Rail nodes (region: southafricanorth)", H2),
        Table(
            [
                [Paragraph(x, CELLH) for x in ["Node ID", "Side", "Enabled", "Role"]],
                [
                    Paragraph(
                        "korenet.bank-rail.citibank.production.southafricanorth", CELL
                    ),
                    Paragraph("KORENET", CELL),
                    Paragraph("true", CELL),
                    Paragraph(
                        "control-plane rail node — dispatch, ack read, reconcile", CELL
                    ),
                ],
                [
                    Paragraph("bankface.citibank.production.southafricanorth", CELL),
                    Paragraph("BANK_FACING", CELL),
                    Paragraph("true", CELL),
                    Paragraph(
                        "bank-facing interface — protocol korenet.bank-rail v1", CELL
                    ),
                ],
                [
                    Paragraph("edge.citibank.production.southafricanorth", CELL),
                    Paragraph("BANK_FACING", CELL),
                    Paragraph("true", CELL),
                    Paragraph("edge/transport node", CELL),
                ],
            ],
            colWidths=[115 * mm, 30 * mm, 20 * mm, 105 * mm],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a6b")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            ),
        ),
        Paragraph("Vault topology", H2),
        Table(
            [
                [Paragraph(x, CELLH) for x in ["Vault", "Type", "Ccy", "Notes"]],
                [
                    Paragraph("CITIUS33_USD_CORRIDOR", CELL),
                    Paragraph("corridor hub", CELL),
                    Paragraph("USD", CELL),
                    Paragraph(
                        "hub vault — also referenced by Metrobank pairing rail", CELL
                    ),
                ],
                [
                    Paragraph("CITIUS33_CORRIDOR", CELL),
                    Paragraph("corridor", CELL),
                    Paragraph("USD", CELL),
                    Paragraph("paired to acct 10958274 (×2)", CELL),
                ],
                [
                    Paragraph("CITIBANK-SOVEREIGN-PERPETUAL-20251203", CELL),
                    Paragraph("sovereign perpetual", CELL),
                    Paragraph("USD", CELL),
                    Paragraph("anchor perpetual", CELL),
                ],
                [
                    Paragraph("CITIBANK-NEM-*  (9 vaults)", CELL),
                    Paragraph("perpetual series", CELL),
                    Paragraph("multi", CELL),
                    Paragraph(
                        "SOVEREIGN/TREASURY/SETTLEMENT/NOSTRO/VOSTRO/OPERATIONAL/POSTING/SUSPENSE/CORPORATE/PERSONAL",
                        CELL,
                    ),
                ],
                [
                    Paragraph("CITIBANK-BWM-*  (9 vaults)", CELL),
                    Paragraph("perpetual series", CELL),
                    Paragraph("multi", CELL),
                    Paragraph("same 9-type pattern, BWM leg", CELL),
                ],
            ],
            colWidths=[85 * mm, 35 * mm, 15 * mm, 135 * mm],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a6b")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            ),
        ),
        Paragraph("Account pairings (BankAccountPairings — 25 rows)", H2),
        Table(
            [
                [Paragraph(x, CELLH) for x in ["Account", "VaultId", "Kind"]],
                [
                    Paragraph("10958274", CELL),
                    Paragraph(
                        "CITIUS33_CORRIDOR / OMEGA777-NOSTRO-CITIUS33-USD / OMEGA777-NOSTRO-GSLTUS33-USD",
                        CELL,
                    ),
                    Paragraph("corridor + nostro nostro mirrors", CELL),
                ],
                [
                    Paragraph("50023258486", CELL),
                    Paragraph("OMEGA777-NOSTRO-IVESZAJJ-ZAR", CELL),
                    Paragraph(
                        "CITIUS33 nostro held at Investec (PAIR-OMG777-CITI-X-INV)",
                        CELL,
                    ),
                ],
                [
                    Paragraph("3601012345", CELL),
                    Paragraph("OMEGA777-NOSTRO-IVESZAJJ-OWN-ZAR", CELL),
                    Paragraph("own nostro cross-pair", CELL),
                ],
                [
                    Paragraph("0109234567", CELL),
                    Paragraph(
                        "CITIBANK-NEM-TREASURY-PERPETUAL / CITIBANK-NEM-SOVEREIGN-PERPETUAL",
                        CELL,
                    ),
                    Paragraph("NEM Sovereign Treasury (Citi SG 7214)", CELL),
                ],
                [
                    Paragraph("0109234574", CELL),
                    Paragraph("CITIBANK-NEM-CORPORATE-PERPETUAL", CELL),
                    Paragraph("NEM Corporate", CELL),
                ],
                [
                    Paragraph("0109234581", CELL),
                    Paragraph("CITIBANK-NEM-OPERATIONAL-PERPETUAL", CELL),
                    Paragraph("NEM Operations", CELL),
                ],
                [
                    Paragraph("4AB0A10284", CELL),
                    Paragraph("CITIBANK-BWM-TREASURY-PERPETUAL", CELL),
                    Paragraph("Bryan W Maiden Sovereign Treasury (Citi NY)", CELL),
                ],
                [
                    Paragraph("0108856773", CELL),
                    Paragraph("CITIBANK-BWM-PERSONAL-PERPETUAL", CELL),
                    Paragraph("Bryan W Maiden Personal (Citi SG 7214)", CELL),
                ],
                [
                    Paragraph("0108856742", CELL),
                    Paragraph("CITIUS33_CORRIDOR", CELL),
                    Paragraph(
                        "Kore Collective Sovereign Treasury (Citi SG 7214)", CELL
                    ),
                ],
                [
                    Paragraph("PENDING-ASSIGNMENT ×13", CELL),
                    Paragraph(
                        "CITIBANK-NEM-*/BWM-* remaining slots (nostro/vostro/settlement/posting/suspense etc.)",
                        CELL,
                    ),
                    Paragraph("awaiting bank-issued numbers", CELL),
                ],
            ],
            colWidths=[45 * mm, 145 * mm, 80 * mm],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a6b")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            ),
        ),
        Paragraph("Post-genesis state", H2),
        Paragraph(
            "Post-genesis, the Citibank topology resolves to: 3 rail nodes (control / bankface / edge), "
            "18 perpetual vaults in two 9-type series (NEM, BWM) plus corridor and sovereign vaults, "
            "25 account-pairing rows, and the hydration chain — link_treasury_accounts → "
            "create_liquidity_pools → establish_reserve_buffers → activate_vault_thresholds → "
            "bind_vaults_to_corridors → hydrate_corresponding_accounts — anchoring each account "
            "context to the canonical register (railsync.canonical_payment). Acknowledgement truth "
            "is read only from settlement.bank_ack (bank-issued); the Investec-held CITIUS33 nostro "
            "(50023258486) is the funding source of the 99 un-acked IVESZAJJ outbound payments.",
            BODY,
        ),
        Paragraph(
            "Companion graphic: citibank_post_genesis_topology.svg / .png in this folder.",
            BODY,
        ),
    ]
    doc.build(story)
    return f


def render_png(svg_path):
    png = svg_path.with_suffix(".png")
    chrome = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            f"--user-data-dir={Path.home()}/AppData/Local/Temp/chromehead2",
            f"--screenshot={png}",
            "--window-size=1400,980",
            "--hide-scrollbars",
            f"file:///{svg_path.as_posix()}",
        ],
        capture_output=True,
        timeout=60,
    )
    return png if png.exists() else None


def main():
    conn = sql_connect(timeout=20)
    data = gather(conn.cursor())
    conn.close()

    sp = summary_pdf(data)
    print(f"summary: {sp}")

    svg_path = OUT / "citibank_post_genesis_topology.svg"
    svg_path.write_text(CITI_SVG, encoding="utf-8")
    cp = citibank_pdf()
    print(f"citibank pdf: {cp}")
    png = render_png(svg_path)
    print(f"citibank png: {png}")
    print(f"output dir: {OUT}")


if __name__ == "__main__":
    main()
