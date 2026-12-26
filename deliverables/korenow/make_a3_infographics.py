#!/usr/bin/env python3
"""KoreNow A3 architecture infographics — SVG + PNG(300dpi) + PDF.

Boards (aligned to KORENOW_WHITEPAPER.md):
  01 Delivery Network topology          (WP §4, §5, §6, §8)
  02 Cheque Lifecycle + evidence stages (WP §3, §16)
  03 Evidence Discipline / fail-closed  (WP §6, §9, §12, §16)
  04 Standard Bank canary + rollout     (WP §13, §14, §15)
"""
from __future__ import annotations

from pathlib import Path

import pymupdf

OUT = Path(__file__).parent / "infographics"
OUT.mkdir(exist_ok=True)

W, H = 1190, 1684  # ~4px/mm @ A3 297x420mm
NAVY, NAVY2, INK = "#0a2250", "#12306a", "#061633"
GOLD, GOLD2, GOLD3 = "#c8a24c", "#eccb6c", "#8c6a1d"
PAPER, PAPER2 = "#fbf9f2", "#f7f0d8"
WHITE, RED, GREEN = "#ffffff", "#8c1d1d", "#1d6a33"

F = "Georgia, 'Times New Roman', serif"
FS = "'Segoe UI', Verdana, Arial, sans-serif"


def defs() -> str:
    return f"""
<defs>
 <linearGradient id="navyFill" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0%" stop-color="{NAVY2}"/><stop offset="100%" stop-color="{INK}"/>
 </linearGradient>
 <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
  <path d="M0 0 L10 5 L0 10 z" fill="{NAVY2}"/>
 </marker>
 <marker id="arrG" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
  <path d="M0 0 L10 5 L0 10 z" fill="{GOLD3}"/>
 </marker>
 <marker id="arrR" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
  <path d="M0 0 L10 5 L0 10 z" fill="{RED}"/>
 </marker>
</defs>"""


def frame(title: str, sub: str, board: str) -> str:
    return f"""
<rect x="0" y="0" width="{W}" height="{H}" fill="{PAPER}"/>
<rect x="16" y="16" width="{W-32}" height="{H-32}" fill="none" stroke="{GOLD}" stroke-width="2.4"/>
<rect x="24" y="24" width="{W-48}" height="{H-48}" fill="none" stroke="{GOLD3}" stroke-width="0.8"/>
<g fill="{NAVY}"><circle cx="28" cy="28" r="4"/><circle cx="{W-28}" cy="28" r="4"/>
 <circle cx="28" cy="{H-28}" r="4"/><circle cx="{W-28}" cy="{H-28}" r="4"/></g>
<text x="{W/2}" y="86" text-anchor="middle" font-family="{F}" font-size="44" font-weight="bold" fill="{NAVY}">{title}</text>
<text x="{W/2}" y="122" text-anchor="middle" font-family="{FS}" font-size="20" letter-spacing="3" fill="{GOLD3}">{sub}</text>
<line x1="180" y1="146" x2="{W-180}" y2="146" stroke="{GOLD}" stroke-width="1.6"/>
<line x1="260" y1="152" x2="{W-260}" y2="152" stroke="{GOLD3}" stroke-width="0.7"/>
<text x="60" y="{H-52}" font-family="{FS}" font-size="15" fill="{NAVY2}">KoreNet Sovereign Stack — OmegaFinal</text>
<text x="{W-60}" y="{H-52}" text-anchor="end" font-family="{FS}" font-size="15" fill="{NAVY2}">KORENOW · {board} · A3</text>
"""


def box(
    x: int,
    y: int,
    w: int,
    h: int,
    title: str,
    lines: list[str],
    fill: str = "url(#navyFill)",
    stroke: str = GOLD,
    tcol: str = GOLD2,
    tsize: int = 19,
    lsize: int = 14.5,
    rx: int = 10,
    tdy: int = 26,
    ldy: int = 21,
    stroke_w: float = 1.4,
) -> str:
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>',
        f'<text x="{x + w/2}" y="{y + tdy}" text-anchor="middle" font-family="{FS}" font-size="{tsize}" font-weight="bold" fill="{tcol}">{title}</text>',
    ]
    for i, ln in enumerate(lines):
        out.append(
            f'<text x="{x + w/2}" y="{y + tdy + 8 + (i + 1) * ldy}" text-anchor="middle" font-family="{FS}" font-size="{lsize}" fill="{WHITE}">{ln}</text>'
        )
    return "".join(out)


def sect(x: int, y: int, w: int, label: str) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="6" fill="{GOLD}"/>'
        f'<text x="{x + w/2}" y="{y + 21}" text-anchor="middle" font-family="{FS}" font-size="16" '
        f'font-weight="bold" fill="{INK}">{label}</text>'
    )


def para(
    x: int, y: int, w: int, text: str, size: int = 15, col: str = NAVY2, lh: int = 21
) -> str:
    """Crude word-wrap into <text> lines."""
    words, lines, cur = text.split(), [], ""
    maxc = int(w / (size * 0.52))
    for wd in words:
        if len(cur) + len(wd) + 1 > maxc:
            lines.append(cur)
            cur = wd
        else:
            cur = f"{cur} {wd}".strip()
    lines.append(cur)
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" font-family="{FS}" font-size="{size}" fill="{col}">{l}</text>'
        for i, l in enumerate(lines)
    )


def svg(body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="297mm" height="420mm">{defs()}{body}</svg>'
    )


# ── Board 1 · Delivery Network ────────────────────────────────────────────────
def board1() -> str:
    b = [
        frame(
            "KoreNow Delivery Network",
            "UNIVERSAL SETTLEMENT · CHEQUES · TWO PROXIES PER BANK",
            "BOARD 1 OF 4",
        )
    ]
    b.append(
        sect(
            60, 178, W - 120, "TOPOLOGY — HOW A CHEQUE PHYSICALLY REACHES A BANK LEDGER"
        )
    )

    # core
    b.append(
        box(
            345,
            224,
            500,
            96,
            "KORENET CORE · korenet",
            [
                "KoreRouter · KoreOrchestrator · KoreOracle",
                "KoreID · KorePassport · KIP · GAPA/PCEL",
                "Sentinel (60s ACK→POST, 24h SLA) · FinalitySentinel",
            ],
        )
    )
    b.append(
        f'<line x1="595" y1="320" x2="595" y2="356" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        box(
            365,
            358,
            460,
            88,
            "UNIVERSAL SETTLEMENT",
            [
                "books internally · mints the cheque",
                "payments.payment_instructions (PENDING)",
                "dispatches · tracks staged evidence",
            ],
        )
    )

    # three dispatch paths
    b.append(
        f'<line x1="595" y1="446" x2="595" y2="482" stroke="{NAVY2}" stroke-width="2.5"/>'
    )
    b.append(
        f'<path d="M595 482 H200 V508" fill="none" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        f'<path d="M595 482 V508" fill="none" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        f'<path d="M595 482 H990 V508" fill="none" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        box(
            70,
            512,
            260,
            106,
            "rail-events",
            [
                "Service Bus · bankId-scoped",
                "PRIMARY — onboarded banks",
                "agent polls its scope",
            ],
        )
    )
    b.append(
        box(
            465,
            512,
            260,
            106,
            "Postman → kv-nomfc-&lt;bic&gt;",
            [
                "NOMFC Key Vault postbox",
                "FALLBACK — not yet onboarded",
                "emits DELIVERED_TO_POSTBOX only",
            ],
        )
    )
    b.append(
        box(
            860,
            512,
            260,
            106,
            "QSM edge-to-edge",
            [
                "signed e2e envelopes",
                "bank_agent→relay→receiver",
                "→ingestor · 401 if unsigned",
            ],
        )
    )

    # proxies + ledgers
    b.append(
        f'<path d="M200 618 V648" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        f'<path d="M595 618 V648" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        f'<path d="M990 618 V648" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
    )
    b.append(
        box(
            70,
            652,
            260,
            150,
            "EDGE NODE → AGENT NODE",
            [
                "edge = KoreNet's proxy",
                "agent = bank's proxy",
                "agent polls US for bankId",
                "cashes cheque into ledger",
                "returns posting + credit evidence",
            ],
        )
    )
    b.append(
        box(
            465,
            652,
            260,
            150,
            "BANK COLLECTS O-O-B",
            [
                "bank / onboarding team",
                "collects envelope",
                "executes against it",
                "later stages need",
                "bank-issued evidence",
            ],
        )
    )
    b.append(
        box(
            860,
            652,
            260,
            150,
            "PEER AGENT NODE",
            [
                "cryptographic acceptance",
                "signature verified on receipt",
                "delivery confirmation =",
                "signed-evidence transport",
                "(verified: ABSA→SBSA live)",
            ],
        )
    )
    for x, lbl in [(70, "Bank A ledger"), (465, "Bank B ledger"), (860, "Bank ledger")]:
        b.append(
            f'<path d="M{x+130} 802 V838" stroke="{NAVY2}" stroke-width="2.5" marker-end="url(#arr)"/>'
        )
        b.append(
            box(
                x,
                842,
                260,
                62,
                lbl,
                ["posting acceptance + beneficiary credit"],
                tsize=17,
                lsize=13.5,
            )
        )

    # vale band
    b.append(sect(60, 936, W - 120, "VALE — THE LIQUIDITY BRIDGE"))
    b.append(
        box(
            60,
            976,
            W - 120,
            64,
            "",
            [
                "VALE-LIQUIDITY umbrella rail · 15 SA supernodes + edge terminals · supplements Infinity + Omega vaults",
                "moves funding position so every cheque the network writes can be honoured · verifiable via RTN",
            ],
            fill="#f7f0d8",
            stroke=GOLD3,
            tsize=0,
            lsize=15,
            tdy=10,
        )
    )
    # fix text colour on light box: overlay texts in navy
    b[-1] = b[-1].replace(f'fill="{WHITE}"', f'fill="{NAVY2}"')

    # responsibilities table
    b.append(sect(60, 1074, W - 120, "RESPONSIBILITIES — WHO IS WHOSE AMBASSADOR"))
    rows = [
        ("COMPONENT", "SIDE", "RESPONSIBILITIES", True),
        (
            "Agent node",
            "Bank",
            "polls US for its bankId scope · presents cheques to the bank ledger · returns posting + credit evidence · honours the owner kill-switch",
            False,
        ),
        (
            "Edge node",
            "KoreNet",
            "terminates KoreNet routing · stamps correlationId + LICK signature · exposes the polling surface · ingests inbound evidence",
            False,
        ),
        (
            "Service Bus",
            "Between",
            "durable scoped transport · decouples dispatch from collection · carries rail-events and evidence returns",
            False,
        ),
    ]
    y = 1120
    for c1, c2, c3, hdr in rows:
        fillc = NAVY if hdr else (PAPER2 if not hdr else "")
        col = GOLD2 if hdr else NAVY2
        hgt = 30 if hdr else 56
        b.append(
            f'<rect x="60" y="{y}" width="{W-120}" height="{hgt}" fill="{fillc}" stroke="{GOLD3}" stroke-width="0.8"/>'
        )
        b.append(
            f'<text x="86" y="{y+21 if hdr else y+22}" font-family="{FS}" font-size="{15 if hdr else 14.5}" font-weight="{"bold" if hdr else "bold"}" fill="{col}">{c1}</text>'
        )
        b.append(
            f'<text x="300" y="{y+21 if hdr else y+22}" font-family="{FS}" font-size="{15 if hdr else 14.5}" fill="{col}">{c2}</text>'
        )
        if hdr:
            b.append(
                f'<text x="392" y="{y+21}" font-family="{FS}" font-size="14" fill="{col}">{c3}</text>'
            )
        else:
            b.append(para(392, y + 20, 730, c3, size=12.5, col=col, lh=16))
        y += hgt
    b.append(sect(60, 1322, W - 120, "WHY PROXY-PER-BANK"))
    b.append(
        para(
            80,
            1362,
            W - 160,
            "A single shared gateway would force every bank into one security and semantics envelope. The per-bank agent node lets each bank keep its own posting surface, its own polling cadence and its own evidence format — while KoreNet sees a uniform cheque-and-evidence contract. The agent is the bank's ambassador inside the network; the edge is KoreNet's ambassador to the bank.",
            size=16.5,
            lh=26,
        )
    )
    b.append(
        f'<rect x="60" y="1492" width="{W-120}" height="64" rx="10" fill="{INK}" stroke="{GOLD}" stroke-width="1.6"/>'
    )
    b.append(
        f'<text x="{W/2}" y="1520" text-anchor="middle" font-family="{F}" font-size="19" font-style="italic" fill="{GOLD2}">"How does a settlement instruction physically reach a bank\'s ledger —</text>'
    )
    b.append(
        f'<text x="{W/2}" y="1546" text-anchor="middle" font-family="{F}" font-size="19" font-style="italic" fill="{GOLD2}">and how do we prove, honestly, how far it got?"</text>'
    )
    return svg("".join(b))


# ── Board 2 · Cheque Lifecycle ────────────────────────────────────────────────
def board2() -> str:
    b = [
        frame(
            "The Cheque Lifecycle",
            "STAGED STATES · FOUR EVIDENCE CLASSES · NOTHING INFERRED",
            "BOARD 2 OF 4",
        )
    ]
    b.append(sect(60, 178, W - 120, "STATE MODEL — payments.payment_instructions"))

    states = [
        ("PENDING", "instruction minted\nUS books internally"),
        ("DELIVERY_PENDING", "dispatch selected\nrail-events / postbox"),
        ("DISPATCHED", "handed to bank-facing\ntransport"),
        ("DELIVERED", "transport evidence\nagent / postbox write"),
        ("BANK_POSTED", "bank posting\nacceptance evidence"),
        ("BENEFICIARY_CREDITED", "beneficiary credit\nevidence"),
        ("FUNDS_AVAILABLE", "availability\nconfirmed"),
        ("FINAL", "KIP finality\nrecorded"),
    ]
    x, y, bw, gap = 60, 230, 245, 22
    for i, (s, d) in enumerate(states):
        col = i % 2
        row = i // 2
        bx = x + col * (bw + gap)
        by = y + row * 118
        fill = NAVY
        if s == "FINAL":
            fill = GOLD
        b.append(
            box(
                bx,
                by,
                bw,
                96,
                s,
                d.split("\n"),
                fill=fill,
                tcol=(INK if s == "FINAL" else GOLD2),
                tsize=15.5,
                lsize=13,
            )
        )
        if col == 0:
            b.append(
                f'<line x1="{bx+bw}" y1="{by+48}" x2="{bx+bw+gap}" y2="{by+48}" stroke="{NAVY2}" stroke-width="2.4" marker-end="url(#arr)"/>'
            )
        else:
            # arrow down-left to next row
            b.append(
                f'<path d="M{bx+bw} {by+48} H{bx+bw+14} V{by+118+48} H{x+bw+gap}" fill="none" stroke="{NAVY2}" stroke-width="2.4" marker-end="url(#arr)"/>'
            )
    # exception path
    b.append(
        f'<rect x="690" y="230" width="440" height="96" rx="10" fill="{RED}" fill-opacity="0.08" stroke="{RED}" stroke-width="1.4" stroke-dasharray="6,4"/>'
    )
    b.append(
        f'<text x="910" y="262" text-anchor="middle" font-family="{FS}" font-size="17" font-weight="bold" fill="{RED}">EXCEPTION</text>'
    )
    b.append(
        f'<text x="910" y="286" text-anchor="middle" font-family="{FS}" font-size="13.5" fill="{RED}">SLA breach · transport refusal · posting rejected</text>'
    )
    b.append(
        f'<text x="910" y="306" text-anchor="middle" font-family="{FS}" font-size="13.5" fill="{RED}">→ governed retry back to PENDING (correlationId preserved)</text>'
    )

    b.append(
        sect(60, 760, W - 120, "THE FOUR EVIDENCE STAGES — KEPT SEPARATE ON PURPOSE")
    )
    stages = [
        (
            "1 · DELIVERY",
            "instruction reached a bank-facing surface — agent pickup, postbox deposit, QSM receipt",
            "transport evidence",
        ),
        (
            "2 · BANK POSTING ACCEPTANCE",
            "the bank's ledger accepted the posting — the proxy's cashing act returned success",
            "posting evidence",
        ),
        (
            "3 · BENEFICIARY CREDIT",
            "the beneficiary account reflects the credit",
            "credit evidence",
        ),
        (
            "4 · FUNDS AVAILABILITY",
            "credited funds are spendable by the beneficiary",
            "availability evidence",
        ),
    ]
    yy = 806
    for t, d, e in stages:
        b.append(
            f'<rect x="60" y="{yy}" width="{W-120}" height="72" rx="8" fill="{PAPER2}" stroke="{GOLD3}" stroke-width="1"/>'
        )
        b.append(
            f'<text x="84" y="{yy+30}" font-family="{FS}" font-size="16.5" font-weight="bold" fill="{NAVY}">{t}</text>'
        )
        b.append(
            f'<text x="84" y="{yy+56}" font-family="{FS}" font-size="14" fill="{NAVY2}">{d}</text>'
        )
        b.append(
            f'<rect x="{W-310}" y="{yy+16}" width="226" height="40" rx="20" fill="{GOLD}"/>'
        )
        b.append(
            f'<text x="{W-197}" y="{yy+41}" text-anchor="middle" font-family="{FS}" font-size="14" font-weight="bold" fill="{INK}">{e}</text>'
        )
        yy += 84
    b.append(
        f'<rect x="60" y="{yy+6}" width="{W-120}" height="58" rx="10" fill="{INK}" stroke="{GOLD}" stroke-width="1.6"/>'
    )
    b.append(
        f'<text x="{W/2}" y="{yy+32}" text-anchor="middle" font-family="{F}" font-size="18" font-style="italic" fill="{GOLD2}">DELIVERED never implies BANK_POSTED. Internal state never claims credit.</text>'
    )
    b.append(
        f'<text x="{W/2}" y="{yy+56}" text-anchor="middle" font-family="{F}" font-size="18" font-style="italic" fill="{GOLD2}">Each transition requires evidence of its own class — RTN can verify any claim.</text>'
    )
    yy += 88

    b.append(sect(60, yy, W - 120, "DISPATCH PATHS AT DELIVERY_PENDING"))
    paths = [
        (
            "rail-events",
            "PRIMARY",
            "bankId-scoped Service Bus events; the bank's agent picks up the instruction while polling its scope",
        ),
        (
            "Postman postbox",
            "FALLBACK",
            "envelope written to kv-nomfc-&lt;bic&gt; for banks not yet onboarded; emits DELIVERED_TO_POSTBOX only",
        ),
        (
            "QSM edge-to-edge",
            "PEER",
            "signed envelope, agent→relay→receiver→ingestor; acceptance is cryptographic, not nominal",
        ),
    ]
    xx = 60
    for t, tag, d in paths:
        b.append(box(xx, yy + 44, 340, 150, f"{t} · {tag}", [], tsize=16))
        b.append(para(xx + 16, yy + 84, 308, d, size=13.5, lh=19))
        xx += 365
    yy += 218
    b.append(sect(60, yy, W - 120, "THE CHEQUE MODEL — INSTRUCTIONS, NOT MESSAGES"))
    b.append(
        f'<rect x="60" y="{yy+44}" width="{W-120}" height="120" rx="10" fill="{PAPER2}" stroke="{GOLD3}" stroke-width="1"/>'
    )
    b.append(
        para(
            80,
            yy + 76,
            W - 160,
            "An instruction in payments.payment_instructions is a cheque: a durable instrument the bank acts on, not a fire-and-forget message. Polling, not pushing — the bank's agent pulls from its bankId scope; KoreNet never pushes into bank infrastructure. The two proxies keep the boundary clean: the edge is KoreNet's ambassador to the bank, the agent is the bank's ambassador inside the network.",
            size=16.5,
            lh=26,
        )
    )
    return svg("".join(b))


# ── Board 3 · Evidence Discipline ─────────────────────────────────────────────
def board3() -> str:
    b = [
        frame(
            "Evidence Discipline",
            "FAIL-CLOSED · EVIDENCE ≠ CLAIM · RTN VERIFIES",
            "BOARD 3 OF 4",
        )
    ]
    b.append(sect(60, 178, W - 120, "THE NON-NEGOTIABLE"))

    b.append(
        f'<g font-family="{FS}" font-size="15" fill="{NAVY2}">'
        f'<text x="90" y="240">Dispatch selected</text><text x="90" y="352">Envelope transported</text>'
        f'<text x="90" y="464">Bank posting accepted</text><text x="90" y="576">Beneficiary credited</text>'
        f'<text x="90" y="688">Funds available</text><text x="90" y="800">Finality</text></g>'
    )
    evs = [
        ("internal", "Universal Settlement", "queued for delivery"),
        (
            "transport",
            "rail-events ack / DELIVERED_TO_POSTBOX / QSM signed receipt",
            "delivered to a bank-facing surface",
        ),
        ("posting", "bank agent node", "the bank ledger accepted the posting"),
        (
            "credit",
            "bank agent node / bank-issued evidence",
            "beneficiary account credited",
        ),
        ("availability", "bank-side confirmation", "funds spendable by beneficiary"),
        ("finality", "KIP", "settlement is final"),
    ]
    y = 214
    for i, (cls, em, claim) in enumerate(evs):
        b.append(
            f'<rect x="60" y="{y}" width="{W-120}" height="84" rx="8" fill="{PAPER2 if i%2 else "#ffffff"}" stroke="{GOLD3}" stroke-width="0.9"/>'
        )
        b.append(
            f'<rect x="340" y="{y+22}" width="160" height="40" rx="20" fill="{NAVY}"/>'
        )
        b.append(
            f'<text x="420" y="{y+47}" text-anchor="middle" font-family="{FS}" font-size="15" font-weight="bold" fill="{GOLD2}">{cls}</text>'
        )
        b.append(
            f'<text x="530" y="{y+36}" font-family="{FS}" font-size="13.5" fill="{NAVY2}">emitted by: {em}</text>'
        )
        b.append(
            f'<text x="530" y="{y+62}" font-family="{FS}" font-size="14" font-weight="bold" fill="{NAVY}">may claim: {claim}</text>'
        )
        if i < len(evs) - 1:
            b.append(
                f'<text x="{W-90}" y="{y+104}" text-anchor="middle" font-family="{F}" font-size="30" font-weight="bold" fill="{RED}">≠</text>'
            )
        y += 104
    b.append(
        f'<rect x="60" y="{y+6}" width="{W-120}" height="58" rx="10" fill="{RED}"/>'
    )
    b.append(
        f'<text x="{W/2}" y="{y+30}" text-anchor="middle" font-family="{FS}" font-size="17" font-weight="bold" fill="{WHITE}">No row may be inferred from the row above it. Internal state never generates</text>'
    )
    b.append(
        f'<text x="{W/2}" y="{y+54}" text-anchor="middle" font-family="{FS}" font-size="17" font-weight="bold" fill="{WHITE}">external claims. Postman never claims bank acceptance. Delivered ≠ credited.</text>'
    )
    y += 88

    b.append(sect(60, y, (W - 130) // 2, "HONESTY RULES"))
    b.append(
        sect(60 + (W - 120) // 2 + 10, y, (W - 130) // 2, "RTN — RAIL TERMINATION NODE")
    )
    rules = [
        "Postman emits DELIVERED_TO_POSTBOX — transport only. Never read/accept/credit.",
        "A postbox write proves deposit, not that the bank saw it.",
        "Later-stage claims need bank-issued proof or RTN bridge evidence.",
        "Every action is a LICK-signed, correlationId-tagged auditable event.",
        "Arm ≠ launch · commit = confirmation phrase + PNR preflight · kill-switch supreme.",
    ]
    yy = y + 44
    for r in rules:
        b.append(f'<circle cx="80" cy="{yy-4}" r="4" fill="{GOLD3}"/>')
        b.append(para(96, yy, (W - 140) // 2 - 20, r, size=13.5, lh=18))
        yy += 52
    yy = y + 44
    for r in [
        "Claims verified against independent bridge evidence before acceptance.",
        "GetBridgeStatus (gRPC) exposes verified bridge/corridor state.",
        "Missing, stale or contradictory evidence is reported as absence — never upgraded.",
        "Fail-closed: ambiguous authority halts, never defaults to proceed.",
    ]:
        b.append(
            f'<circle cx="{60 + (W-120)//2 + 30}" cy="{yy-4}" r="4" fill="{GOLD3}"/>'
        )
        b.append(
            para(60 + (W - 120) // 2 + 46, yy, (W - 140) // 2 - 20, r, size=13.5, lh=18)
        )
        yy += 52

    b.append(sect(60, y + 316, W - 120, "MACHINE LAW — THE CONTROL FABRIC"))
    laws = [
        ("Confirmation phrase + PNR preflight", "every commit to financial state"),
        ("Arm ≠ launch", "arming a capability never executes it"),
        ("Owner kill-switch supreme", "halts every path, everywhere, immediately"),
        ("LICK-signed events", "signature · timestamp · nonce on every call"),
        ("correlationId everywhere", "end-to-end correlation on every item"),
        ("Fail-closed", "missing evidence halts; never proceeds by default"),
    ]
    xx, yy = 60, y + 362
    for i, (t, d) in enumerate(laws):
        col = i % 2
        row = i // 2
        b.append(
            box(
                xx + col * ((W - 120) // 2 + 5),
                yy + row * 90,
                (W - 130) // 2,
                80,
                t,
                [d],
                tsize=15.5,
                lsize=13.5,
            )
        )
    b.append(
        f'<rect x="60" y="{y+622}" width="{W-120}" height="58" rx="10" fill="{INK}" stroke="{GOLD}" stroke-width="1.6"/>'
    )
    b.append(
        f'<text x="{W/2}" y="{y+648}" text-anchor="middle" font-family="{F}" font-size="18.5" font-style="italic" fill="{GOLD2}">"The network can tell any observer not just WHERE a payment is —</text>'
    )
    b.append(
        f'<text x="{W/2}" y="{y+672}" text-anchor="middle" font-family="{F}" font-size="18.5" font-style="italic" fill="{GOLD2}">but WHAT IS ACTUALLY PROVEN about it."</text>'
    )
    return svg("".join(b))


# ── Board 4 · Canary & Rollout ────────────────────────────────────────────────
def board4() -> str:
    b = [
        frame(
            "Canary Corridor & Global Rollout",
            "EVIDENCE GATES EVERY LEG · NOTHING IS TRUSTED UNTIL PROVEN",
            "BOARD 4 OF 4",
        )
    ]
    b.append(
        sect(60, 178, W - 120, "THE STANDARD BANK CANARY — THREE LEGS, EACH GATED")
    )

    legs = [
        (
            "LEG 1 — SHADOW",
            "R0 · shadow posting",
            "prove the corridor end-to-end with no real value: mint → dispatch → agent cashing path → evidence return",
        ),
        (
            "LEG 2 — LOW VALUE",
            "small live amount",
            "prove real posting acceptance and real beneficiary-credit evidence at trivial value",
        ),
        (
            "LEG 3 — FULL CANARY",
            "R7,777,777.77 → SBSA 10277185279",
            "prove the corridor at meaningful size into Standard Bank account (SBZAZAJJ)",
        ),
    ]
    x = 60
    for t, amt, d in legs:
        b.append(box(x, 224, 340, 150, t, [amt, ""], tsize=16.5, lsize=14))
        b.append(para(x + 16, 292, 308, d, size=13.5, lh=19))
        if x < 700:
            b.append(
                f'<line x1="{x+340}" y1="299" x2="{x+365}" y2="299" stroke="{GOLD3}" stroke-width="3" marker-end="url(#arrG)"/>'
            )
            b.append(
                f'<text x="{x+352}" y="290" text-anchor="middle" font-family="{FS}" font-size="11" font-weight="bold" fill="{GOLD3}">gate</text>'
            )
        x += 365
    b.append(
        f'<rect x="60" y="400" width="{W-120}" height="58" rx="10" fill="{INK}" stroke="{GOLD}" stroke-width="1.4"/>'
    )
    b.append(
        f'<text x="{W/2}" y="425" text-anchor="middle" font-family="{FS}" font-size="16" font-weight="bold" fill="{GOLD2}">Each leg gates the next — leg n+1 does not arm until leg n\'s evidence chain is complete:</text>'
    )
    b.append(
        f'<text x="{W/2}" y="449" text-anchor="middle" font-family="{FS}" font-size="16" fill="{WHITE}">delivery evidence · posting acceptance · beneficiary credit — verified, not assumed.</text>'
    )

    b.append(
        sect(
            60, 486, W - 120, "GLOBAL ROLLOUT — THE SAME PATTERN PER COUNTRY, PER BANK"
        )
    )
    steps = [
        (
            "1 · Edge + postbox first",
            "kv-nomfc-&lt;bic&gt; gives immediate, honestly-labelled DELIVERED_TO_POSTBOX reach",
        ),
        (
            "2 · Agent node onboarding",
            "bank's proxy begins polling US; rail-events scope opened for its bankId",
        ),
        (
            "3 · Canary",
            "shadow → low value → full-value gated legs before production traffic",
        ),
        (
            "4 · Vale ring extension",
            "liquidity supernodes + edge terminals so the corridor is honourable at size",
        ),
        (
            "5 · Evidence maturity",
            "RTN verification, Sentinel SLA monitoring, KIP finality close the loop",
        ),
    ]
    y = 532
    for t, d in steps:
        b.append(
            f'<rect x="60" y="{y}" width="{W-120}" height="66" rx="8" fill="{PAPER2}" stroke="{GOLD3}" stroke-width="0.9"/>'
        )
        b.append(
            f'<text x="84" y="{y+28}" font-family="{FS}" font-size="16" font-weight="bold" fill="{NAVY}">{t}</text>'
        )
        b.append(
            f'<text x="84" y="{y+52}" font-family="{FS}" font-size="14" fill="{NAVY2}">{d}</text>'
        )
        y += 84

    b.append(sect(60, y + 6, (W - 130) // 2, "BANK FOOTPRINT — SOUTH AFRICA (12 BICs)"))
    b.append(sect(60 + (W - 120) // 2 + 10, y + 6, (W - 130) // 2, "ESWATINI (2 BICs)"))
    sa = "ABSAZAJJ · BIDBZAJJ · CABLZAJJ · CITIUS33 · FIRNZAJJ · IVESZAJJ · ITHLZAJJ · NEDSZAJJ · RMBSZAJJ · SARBZAJP · SBZAZAJJ · TYMEZAJJ"
    b.append(para(76, y + 56, (W - 140) // 2 - 16, sa, size=14.5, lh=26))
    b.append(
        para(
            76,
            y + 172,
            (W - 140) // 2 - 16,
            "Each bank → one agent node (or one NOMFC postbox pending onboarding), one rail-events scope, Vale ring membership.",
            size=13.5,
            lh=20,
        )
    )
    x2 = 60 + (W - 120) // 2 + 26
    b.append(
        para(x2, y + 56, (W - 140) // 2 - 16, "SDSBSZMB · SBSWSZMB", size=14.5, lh=26)
    )
    b.append(
        para(
            x2,
            y + 172,
            (W - 140) // 2 - 16,
            "SARBZAJP is the SARB observer node inside the South-African ring. Eswatini corridors follow the same five-step rollout.",
            size=13.5,
            lh=20,
        )
    )
    y += 236

    b.append(sect(60, y, W - 120, "KOREONE CARD PROGRAM — SAME SPINE, SAME DISCIPLINE"))
    b.append(
        f'<rect x="60" y="{y+40}" width="{W-120}" height="74" rx="10" fill="{PAPER2}" stroke="{GOLD3}" stroke-width="1"/>'
    )
    b.append(
        para(
            80,
            y + 68,
            W - 160,
            "KoreOne rides the same spine: korecard-issuing · korecardgateway · cardprocessor · korevirtualcardmanager · cardtokenvault · liquiditycard. Fund-source loads are Universal Settlement intents — card money moves through the same cheque-and-evidence discipline as any other settlement.",
            size=15,
            lh=23,
        )
    )
    y += 138

    b.append(sect(60, y, W - 120, "REFERENCE IMPLEMENTATION"))
    b.append(
        para(
            80,
            y + 40,
            W - 160,
            "South Africa is the reference implementation: twelve BICs, the SARB observer node, the Vale supernode ring, and the Standard Bank canary corridor. Eswatini follows with two BICs. Each subsequent market reuses the same network, the same cheque model, the same evidence discipline — a corridor is trusted with value only after it has proven itself with bank-side evidence.",
            size=16.5,
            lh=26,
        )
    )
    b.append(
        f'<rect x="60" y="{y+160}" width="{W-120}" height="58" rx="10" fill="{INK}" stroke="{GOLD}" stroke-width="1.6"/>'
    )
    b.append(
        f'<text x="{W/2}" y="{y+186}" text-anchor="middle" font-family="{F}" font-size="18.5" font-style="italic" fill="{GOLD2}">"The canary exists precisely because KoreNow refuses to claim</text>'
    )
    b.append(
        f'<text x="{W/2}" y="{y+212}" text-anchor="middle" font-family="{F}" font-size="18.5" font-style="italic" fill="{GOLD2}">settlement from internal state."</text>'
    )
    return svg("".join(b))


BOARDS = [
    ("A3_01_delivery_network", board1),
    ("A3_02_cheque_lifecycle", board2),
    ("A3_03_evidence_discipline", board3),
    ("A3_04_canary_rollout", board4),
]


def main() -> None:
    for name, fn in BOARDS:
        svg_txt = fn()
        svg_path = OUT / f"{name}.svg"
        svg_path.write_text(svg_txt, encoding="utf-8")

        doc = pymupdf.open(stream=svg_txt.encode(), filetype="svg")
        page = doc[0]
        zoom = 3508 / page.rect.width  # 300 dpi target width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        pix.save(str(OUT / f"{name}.png"))
        (OUT / f"{name}.pdf").write_bytes(doc.convert_to_pdf())
        doc.close()
        print(f"{name}: svg={svg_path.stat().st_size}B png={pix.width}x{pix.height}")
    print("done →", OUT)


if __name__ == "__main__":
    main()
