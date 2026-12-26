#!/usr/bin/env python3
"""KoreNow white paper — Coffee-Table Edition, A3 PDF.

Full-bleed A3 portrait book: cover, chapter pages in large type, and the four
A3 infographic plates inserted as plates. Content drawn from
KORENOW_WHITEPAPER.md plus KoreISO, agent-mesh ledger sync and edge-to-edge.
"""
from __future__ import annotations

from pathlib import Path

import pymupdf

HERE = Path(__file__).parent
PLATES = HERE / "infographics"
OUT = HERE / "KORENOW_WHITEPAPER_COFFEETABLE_A3.pdf"

W, H = 842, 1191  # A3 portrait in points
M = 64  # outer margin

NAVY = pymupdf.utils.getColor("navy")
INK = (6 / 255, 22 / 255, 51 / 255)
NAVY2 = (18 / 255, 48 / 255, 106 / 255)
GOLD = (200 / 255, 162 / 255, 76 / 255)
GOLD2 = (236 / 255, 203 / 255, 108 / 255)
GOLD3 = (140 / 255, 106 / 255, 29 / 255)
PAPER = (251 / 255, 249 / 255, 242 / 255)
PAPER2 = (247 / 255, 240 / 255, 216 / 255)
WHITE = (1, 1, 1)
RED = (140 / 255, 29 / 255, 29 / 255)

CSS = """
<style>
body { font-family: serif; font-size: 21px; color: #14213d; line-height: 1.6; }
h1 { font-family: sans-serif; font-size: 30px; color: #0a2250; margin: 0 0 14px 0; }
h3 { font-family: sans-serif; font-size: 22px; color: #8c6a1d; margin: 20px 0 8px 0; }
p { margin: 0 0 14px 0; }
li { margin: 0 0 8px 0; }
table { width: 100%; border-collapse: collapse; font-size: 17px; }
th { background: #0a2250; color: #eccb6c; font-family: sans-serif; padding: 8px 10px; text-align: left; }
td { border: 1px solid #c8a24c; padding: 8px 10px; vertical-align: top; }
tr:nth-child(even) td { background: #f7f0d8; }
code { font-family: monospace; font-size: 18px; color: #8c6a1d; }
.q { font-style: italic; color: #0a2250; }
.small { font-size: 16px; color: #555; }
.tag { font-family: sans-serif; font-size: 15px; font-weight: bold; color: #8c6a1d; letter-spacing: 2px; }
</style>
"""


def border(page, dark=False):
    c = GOLD if not dark else GOLD
    page.draw_rect(pymupdf.Rect(10, 10, W - 10, H - 10), color=GOLD, width=2.2)
    page.draw_rect(pymupdf.Rect(18, 18, W - 18, H - 18), color=GOLD3, width=0.7)
    for x, y in [(22, 22), (W - 22, 22), (22, H - 22), (W - 22, H - 22)]:
        page.draw_circle(
            pymupdf.Point(x, y), 3.4, color=None, fill=NAVY2 if not dark else GOLD
        )


def footer(page, label, dark=False):
    col = NAVY2 if not dark else GOLD
    page.insert_text(
        pymupdf.Point(M, H - 40),
        "KoreNet Sovereign Stack — OmegaFinal",
        fontsize=11,
        fontname="tiro",
        color=col,
    )
    tw = pymupdf.get_text_length(label, fontname="tiro", fontsize=11)
    page.insert_text(
        pymupdf.Point(W - M - tw, H - 40),
        label,
        fontsize=11,
        fontname="tiro",
        color=col,
    )


def chapter_band(page, num, title):
    y = 78
    page.insert_text(
        pymupdf.Point(M, y), f"CHAPTER {num}", fontsize=15, fontname="hebo", color=GOLD3
    )
    tw = pymupdf.get_text_length(f"{num:02d}", fontname="tibo", fontsize=15)
    y += 44
    page.insert_text(
        pymupdf.Point(M, y), title, fontsize=40, fontname="tibo", color=NAVY2
    )
    page.draw_line(
        pymupdf.Point(M, y + 18), pymupdf.Point(W - M, y + 18), color=GOLD, width=1.6
    )
    page.draw_line(
        pymupdf.Point(M, y + 24), pymupdf.Point(W - M, y + 24), color=GOLD3, width=0.7
    )
    return y + 58  # text top


def text_page(doc, num, title, label, html, top=None):
    page = doc.new_page(width=W, height=H)
    page.draw_rect(pymupdf.Rect(0, 0, W, H), fill=PAPER)
    border(page)
    ty = top if top else chapter_band(page, num, title)
    rc = pymupdf.Rect(M + 12, ty, W - M - 12, H - 78)
    left = page.insert_htmlbox(rc, CSS + html)
    footer(page, label)
    return page, left


def plate(doc, name):
    """Insert an A3 infographic PDF as a full-bleed page."""
    src = pymupdf.open(str(PLATES / f"{name}.pdf"))
    page = doc.new_page(width=W, height=H)
    page.show_pdf_page(pymupdf.Rect(0, 0, W, H), src, 0)
    src.close()


def cover(doc):
    p = doc.new_page(width=W, height=H)
    p.draw_rect(pymupdf.Rect(0, 0, W, H), fill=INK)
    # subtle radial glow
    for r, a in [(420, 0.10), (330, 0.12), (240, 0.15)]:
        p.draw_circle(
            pymupdf.Point(W / 2, 470), r, color=None, fill=NAVY2, fill_opacity=a
        )
    border(p, dark=True)
    p.insert_text(
        pymupdf.Point(
            W / 2
            - pymupdf.get_text_length(
                "KORENET SOVEREIGN STACK", fontname="hebo", fontsize=17
            )
            / 2,
            210,
        ),
        "KORENET SOVEREIGN STACK",
        fontsize=17,
        fontname="hebo",
        color=GOLD,
    )
    title = "KORENOW"
    tw = pymupdf.get_text_length(title, fontname="tibo", fontsize=118)
    p.insert_text(
        pymupdf.Point(W / 2 - tw / 2, 430),
        title,
        fontsize=118,
        fontname="tibo",
        color=WHITE,
    )
    sub = "THE DELIVERY NETWORK FOR UNIVERSAL SETTLEMENT"
    tw = pymupdf.get_text_length(sub, fontname="hebo", fontsize=22)
    p.insert_text(
        pymupdf.Point(W / 2 - tw / 2, 492),
        sub,
        fontsize=22,
        fontname="hebo",
        color=GOLD2,
    )
    p.draw_line(
        pymupdf.Point(200, 530), pymupdf.Point(W - 200, 530), color=GOLD, width=1.4
    )
    p.draw_line(
        pymupdf.Point(260, 537), pymupdf.Point(W - 260, 537), color=GOLD3, width=0.7
    )
    feats = [
        "CHEQUES",
        "KOREISO",
        "EDGE-TO-EDGE",
        "AGENT-MESH LEDGER SYNC",
        "EVIDENCE, NOT ASSERTIONS",
    ]
    y = 620
    for f in feats:
        tw = pymupdf.get_text_length(f, fontname="tiro", fontsize=19)
        p.insert_text(
            pymupdf.Point(W / 2 - tw / 2, y),
            f,
            fontsize=19,
            fontname="tiro",
            color=GOLD2,
        )
        y += 40
    # seal
    cy = 950
    p.draw_circle(pymupdf.Point(W / 2, cy), 74, color=GOLD, width=2)
    p.draw_circle(pymupdf.Point(W / 2, cy), 66, color=GOLD3, width=0.8)
    t = "Q.U.E.S.T."
    p.insert_text(
        pymupdf.Point(
            W / 2 - pymupdf.get_text_length(t, fontname="tibo", fontsize=20) / 2, cy - 6
        ),
        t,
        fontsize=20,
        fontname="tibo",
        color=GOLD2,
    )
    t = "OMEGAFINAL"
    p.insert_text(
        pymupdf.Point(
            W / 2 - pymupdf.get_text_length(t, fontname="hebo", fontsize=11) / 2,
            cy + 20,
        ),
        t,
        fontsize=11,
        fontname="hebo",
        color=GOLD,
    )
    t = "COFFEE-TABLE EDITION · A3"
    p.insert_text(
        pymupdf.Point(
            W / 2 - pymupdf.get_text_length(t, fontname="tiro", fontsize=14) / 2, H - 90
        ),
        t,
        fontsize=14,
        fontname="tiro",
        color=GOLD,
    )


def toc(doc):
    p = doc.new_page(width=W, height=H)
    p.draw_rect(pymupdf.Rect(0, 0, W, H), fill=PAPER)
    border(p)
    ty = chapter_band(p, 0, "Contents")
    items = [
        ("I", "The Cheque Model — Universal Settlement", "cheques, not messages"),
        ("II", "The Delivery Network", "edge, agent, rail-events  ·  PLATE 1"),
        (
            "III",
            "The Cheque Lifecycle",
            "eight states, four evidence classes  ·  PLATE 2",
        ),
        ("IV", "Postman & the NOMFC Postboxes", "honest reach for un-onboarded banks"),
        (
            "V",
            "KoreISO — The Sovereign Instruction Schema",
            "ISO-20022-native cheque rendering",
        ),
        (
            "VI",
            "QSM — Edge-to-Edge Signed Delivery",
            "cryptographic acceptance, not nominal",
        ),
        ("VII", "Agent-Mesh Ledger Sync", "the fleet converges on one ledger"),
        ("VIII", "Vale — The Liquidity Bridge", "funding position behind every cheque"),
        ("IX", "Evidence Discipline & RTN", "fail-closed verification  ·  PLATE 3"),
        (
            "X",
            "Canary Corridor & Global Rollout",
            "evidence gates every leg  ·  PLATE 4",
        ),
        ("—", "Closing", "what is actually proven"),
    ]
    y = ty + 30
    for num, t, d in items:
        p.insert_text(
            pymupdf.Point(M + 10, y), num, fontsize=19, fontname="tibo", color=GOLD3
        )
        p.insert_text(
            pymupdf.Point(M + 80, y), t, fontsize=22, fontname="tibo", color=NAVY2
        )
        y += 30
        p.insert_text(
            pymupdf.Point(M + 80, y),
            d,
            fontsize=15,
            fontname="tiro",
            color=(0.4, 0.38, 0.3),
        )
        y += 34
        p.draw_line(
            pymupdf.Point(M + 80, y - 16),
            pymupdf.Point(W - M - 30, y - 16),
            color=GOLD,
            width=0.4,
        )
        y += 16
    footer(p, "KORENOW · COFFEE-TABLE EDITION · A3")


def build():
    doc = pymupdf.open()

    cover(doc)
    toc(doc)

    # ── I · The Cheque Model / Universal Settlement ──
    text_page(
        doc,
        1,
        "The Cheque Model",
        "UNIVERSAL SETTLEMENT",
        """
<h3>Instructions are cheques, not messages</h3>
<p>An instruction in <code>payments.payment_instructions</code> is a <b>cheque</b>: a durable
instrument the bank acts on. It is not a fire-and-forget message, and it is not a claim
that money moved. The row carries the full party, amount, BIC, UETR and correlation
data — the instrument itself, not a notification about it.</p>
<h3>Universal Settlement — the booking &amp; dispatch engine</h3>
<p><b>1 · Books internally</b> — the obligation is recorded in KoreNet's own ledger first.
Internal booking never, by itself, constitutes external settlement.<br/>
<b>2 · Mints the instruction</b> — the cheque row is created <code>PENDING</code>, keyed by
<code>idempotency_key</code>; a replay reuses the same UETR, it never mints a twin.<br/>
<b>3 · Dispatches</b> — <code>DELIVERY_PENDING</code>, then rail-events (bankId-scoped) or the
Postman postbox fallback.<br/>
<b>4 · Tracks staged evidence</b> — delivery, posting acceptance, beneficiary credit and
funds availability are distinct, separately-evidenced stages.<br/>
<b>5 · Drives finality</b> — the PaymentFinalitySentinelWorker walks sentinels over open
instructions and escalates when stages stall.</p>
<h3>Polling, not pushing</h3>
<p>The bank's agent <i>pulls</i> from its bankId scope; KoreNet never pushes into bank
infrastructure. The two proxies keep the boundary clean — the <b>edge</b> is KoreNet's
ambassador to the bank, the <b>agent</b> is the bank's ambassador inside the network.</p>
<p class="q">"A single shared gateway would force every bank into one security and
semantics envelope. The per-bank agent lets each bank keep its own posting surface,
its own polling cadence, its own evidence format."</p>
""",
    )

    # ── II · Delivery Network ──
    plate(doc, "A3_01_delivery_network")
    text_page(
        doc,
        2,
        "The Delivery Network",
        "BANK AGENTS · EDGES · RAIL-EVENTS",
        """
<h3>Three dispatch paths at <code>DELIVERY_PENDING</code></h3>
<p><b>rail-events — primary.</b> BankId-scoped events on the Service Bus fabric. The bank's
agent node, polling for its scope, picks up the instruction.<br/>
<b>Postman postbox — fallback.</b> For banks not yet onboarded, the envelope is written to
the bank's NOMFC postbox <code>kv-nomfc-&lt;bic&gt;</code>.<br/>
<b>QSM — peer-to-peer.</b> Signed edge-to-edge envelopes for direct agent-to-agent
corridors.</p>
<h3>Who is whose ambassador</h3>
<table>
<tr><th>Component</th><th>Side</th><th>Responsibilities</th></tr>
<tr><td><b>Agent node</b></td><td>Bank</td><td>Polls Universal Settlement for its bankId
scope · presents cheques to the bank ledger · returns posting + credit evidence ·
honours the owner kill-switch.</td></tr>
<tr><td><b>Edge node</b></td><td>KoreNet</td><td>Terminates KoreNet routing · stamps
correlationId + LICK signature · exposes the polling surface · ingests inbound
evidence and confirmations.</td></tr>
<tr><td><b>Service Bus</b></td><td>Between</td><td>Durable, scoped transport · decouples
dispatch from collection · carries rail-events and evidence returns.</td></tr>
</table>
<p>Proxy-per-bank is deliberate: every bank keeps its own posting surface, its own
polling cadence and its own evidence format — while KoreNet sees a uniform
cheque-and-evidence contract.</p>
""",
    )

    # ── III · Lifecycle ──
    plate(doc, "A3_02_cheque_lifecycle")
    text_page(
        doc,
        3,
        "The Cheque Lifecycle",
        "STAGED STATES · NOTHING INFERRED",
        """
<p>An instruction moves through states that mirror the cheque's physical journey —
staged so no transition ever claims more than its evidence supports:</p>
<p><code>PENDING → DELIVERY_PENDING → DISPATCHED → DELIVERED → BANK_POSTED →
BENEFICIARY_CREDITED → FUNDS_AVAILABLE → FINAL</code><br/>
<span class="small">EXCEPTION on SLA breach, transport refusal or posting rejection —
governed retry back to PENDING with the correlationId preserved.</span></p>
<h3>The four evidence stages — kept separate on purpose</h3>
<p><b>1 · Delivery</b> — the instruction reached a bank-facing surface. <i>Transport
evidence.</i><br/>
<b>2 · Bank posting acceptance</b> — the bank's ledger accepted the posting; the proxy's
cashing act returned success. <i>Posting evidence.</i><br/>
<b>3 · Beneficiary credit</b> — the beneficiary account reflects the credit. <i>Credit
evidence.</i><br/>
<b>4 · Funds availability</b> — the credited funds are spendable. <i>Availability
evidence.</i></p>
<p class="q">KoreNow never infers a later stage from an earlier one. DELIVERED never
implies BANK_POSTED. Internal state is never used to claim beneficiary credit. Each
transition requires evidence of its own class — and RTN can be asked to verify any
claim against independent bridge evidence at any point.</p>
""",
    )

    # ── IV · Postman ──
    text_page(
        doc,
        4,
        "Postman & the NOMFC Postboxes",
        "HONEST REACH",
        """
<p>Not every bank is on Universal Settlement. For those banks, KoreNow runs the
<b>Postman</b> service against <b>NOMFC Key Vault postboxes</b> — one postbox per bank,
named <code>kv-nomfc-&lt;bic&gt;</code>.</p>
<p>Postman composes a <b>settlement instruction envelope</b> — the cheque rendered as a
deliverable document — and deposits it in the destination bank's postbox. The bank (or
its onboarding team) collects the envelope out-of-band and executes against it.</p>
<h3>Exactly one evidence class: DELIVERED_TO_POSTBOX</h3>
<table>
<tr><th>What it proves</th><th>What it never proves</th></tr>
<tr><td>The envelope was deposited in the bank's postbox.</td>
<td>That the bank read it, accepted it, posted it, or credited anyone.</td></tr>
</table>
<p class="q">Postman never claims bank acceptance. Any later-stage claim for a
postbox-delivered instruction must come from other evidence — bank-issued proof of
payment, statement evidence, or bridge evidence via RTN — never from the postbox
write itself.</p>
<p><b>Rollout role.</b> The postbox is step one of every new-market corridor: immediate,
honestly-labelled reach before agent onboarding begins.</p>
""",
    )

    # ── V · KoreISO ──
    text_page(
        doc,
        5,
        "KoreISO — The Sovereign Instruction Schema",
        "ISO-20022-NATIVE",
        """
<p>The cheque needs a language. <b>KoreISO</b> is KoreNet's ISO-20022-native rendering of
the payment instruction — the schema the agent node translates into whatever the bank's
posting surface speaks, and the schema the evidence returns are expressed in.</p>
<h3>The instruction envelope</h3>
<table>
<tr><th>Field</th><th>Carries</th></tr>
<tr><td><code>UETR</code></td><td>End-to-end tracking reference — minted once, preserved
through every retry and replay. The cheque's serial number.</td></tr>
<tr><td><code>idempotency_key</code></td><td>Replay safety — a re-dispatch resolves the same
instruction, never mints a twin.</td></tr>
<tr><td>Party / amount / BIC</td><td>Debtor, creditor, agent BICs — the cheque's face
value.</td></tr>
<tr><td><code>correlationId</code></td><td>End-to-end correlation across every envelope,
event and evidence item.</td></tr>
<tr><td>LICK signature</td><td><code>X-Kore-LICK-Signature</code> · timestamp · nonce on
every call — the envelope's seal.</td></tr>
</table>
<h3>Message classes on the rail</h3>
<p><b>Value-bearing:</b> pacs.008 / MT103 — issued only at the bank-agent boundary, under
governance, never by the status or postbox paths.<br/>
<b>Non-value status:</b> pacs.028 / MT199 — the confirmation-escalation path; verifies
bank-side visibility without moving funds.<br/>
<b>Evidence returns:</b> pacs.002 / MT910 / camt.054 — bank-origin posting and credit
confirmations; the only classes permitted to advance a stage.</p>
<p class="q">KoreISO keeps the contract honest: the same UETR threads mint → dispatch →
delivery → posting → credit → finality, and no stage may carry an evidence class from a
different stage.</p>
""",
    )

    # ── VI · QSM ──
    text_page(
        doc,
        6,
        "QSM — Edge-to-Edge Signed Delivery",
        "CRYPTOGRAPHIC ACCEPTANCE",
        """
<p><b>QSM</b> (Quantum Satellite Mesh) is the direct agent-to-agent delivery fabric —
used when two KoreNow nodes should exchange a settlement envelope without passing
through a bank-facing poll cycle.</p>
<h3>The corridor: bank_agent → relay → receiver → ingestor</h3>
<p><b>1 ·</b> <code>e2e.py</code> at the sending bank agent builds the envelope and signs
it — Ed25519-style signing carried in <code>X-Kore-E2E-*</code> headers (sender,
timestamp, nonce, signature).<br/>
<b>2 ·</b> <code>qsm-relay</code> resolves the destination peer — in-cluster resolution
first, external fallback — and forwards the envelope.<br/>
<b>3 ·</b> The receiver verifies signature and headers <i>before</i> accepting.<br/>
<b>4 ·</b> <code>inward-confirmation-ingestor</code> ingests the delivery confirmation as
evidence.</p>
<table>
<tr><th>Verified live</th><th>Refused</th></tr>
<tr><td>A signed envelope delivered ABSA → Standard Bank over this corridor.</td>
<td>An unsigned envelope refused with <code>401</code>.</td></tr>
</table>
<p class="q">QSM is a signed-evidence transport: acceptance of an envelope is
cryptographic, not nominal. Where rail-events trusts the fabric scope and Postman
trusts the vault, QSM trusts the signature.</p>
""",
    )

    # ── VII · Agent-Mesh Ledger Sync ──
    text_page(
        doc,
        7,
        "Agent-Mesh Ledger Sync",
        "ONE LEDGER, FIFTEEN WITNESSES",
        """
<p>The instruction is minted once — but the fleet must all see the same truth.
Agent-mesh ledger sync is the convergence fabric that fans each booked obligation out
to every service that must witness it.</p>
<h3>The sync pipeline</h3>
<p><b>ledger-sync</b> — the source ledger fans out to the mesh of fleet services
(15 services per instruction on the reference corridors).<br/>
<b>ledger-merge</b> — reconciliation across the fan-out: matched entries, zero tolerated
variance.<br/>
<b>ledger-broadcast</b> — the converged record is broadcast; no failed broadcasts are
accepted silently.<br/>
<b>kip_resync</b> — KoreNet Integrity Protocol re-asserts the artifact set per UETR:
KIP receipts, fleet sync rows, evidence pointers — idempotent and correlationId-bound.</p>
<h3>What the mesh guarantees</h3>
<table>
<tr><th>Guarantee</th><th>Mechanism</th></tr>
<tr><td>One instruction, one identity</td><td>UETR + idempotency_key; resyncs re-assert,
never duplicate.</td></tr>
<tr><td>Fleet-wide convergence</td><td>Every service's sync row carries the same
correlationId — drift is visible, not silent.</td></tr>
<tr><td>Evidence stays attached</td><td>Each witness row points at the stage evidence;
internal sync never upgrades a stage claim.</td></tr>
<tr><td>Auditable replay</td><td>Backfill is NOT EXISTS-guarded — re-running the mesh
sync is a no-op when state already converged.</td></tr>
</table>
<p class="q">The mesh is how one POSTED row becomes a fleet-wide fact — and how a
disagreeing replica becomes an exception instead of a lie.</p>
""",
    )

    # ── VIII · Vale ──
    text_page(
        doc,
        8,
        "Vale — The Liquidity Bridge",
        "EVERY CHEQUE HONOURABLE",
        """
<p>Where Universal Settlement moves <i>instructions</i>, <b>Vale</b> moves <i>funding
position</i>. The network can always write a cheque; Vale ensures the network can
always <i>honour</i> one.</p>
<p><b>VALE-LIQUIDITY umbrella rail</b> — spans 15 South-African supernodes plus edge
terminals.<br/>
<b>Supplements the Infinity and Omega vaults</b> — bridges liquidity across all nodes so
a cheque can be cashed even when local vault position is thin.<br/>
<b>Evidence-bearing movements</b> — bridge movements are themselves independently
verifiable through RTN; a liquidity claim is verified, not asserted.</p>
<h3>The spine it reports to</h3>
<p>Vale sits beside the platform spine in the <code>korenet</code> namespace — KoreRouter
decides the rail and dispatch path, KoreOrchestrator drives the workflow, KoreOracle
verifies balances before positions are claimed, KoreID + KorePassport bind the acting
identity, KIP records finality, and Sentinel watches the ACK→POST SLA.</p>
""",
    )

    # ── IX · Evidence & RTN ──
    plate(doc, "A3_03_evidence_discipline")
    text_page(
        doc,
        9,
        "Evidence Discipline & RTN",
        "FAIL-CLOSED",
        """
<p>The <b>Rail Termination Node</b> is KoreNet's verification boundary. Its doctrine is
fail-closed: a claim about any rail — delivered, posted, bridged — is verified against
independent bridge evidence before it is accepted. <code>GetBridgeStatus</code> (gRPC)
exposes verified corridor state; if independent evidence is missing, stale or
contradictory, RTN reports the <i>absence</i> — it never upgrades a claim to fill a
gap.</p>
<table>
<tr><th>Stage</th><th>Evidence class</th><th>Emitted by</th><th>May claim</th></tr>
<tr><td>Dispatch selected</td><td>internal</td><td>Universal Settlement</td><td>queued for delivery</td></tr>
<tr><td>Envelope transported</td><td>transport</td><td>rail-events ack / DELIVERED_TO_POSTBOX / QSM signed receipt</td><td>delivered to a bank-facing surface</td></tr>
<tr><td>Bank posting accepted</td><td>posting</td><td>bank agent node</td><td>bank ledger accepted the posting</td></tr>
<tr><td>Beneficiary credited</td><td>credit</td><td>bank agent node / bank-issued evidence</td><td>beneficiary account credited</td></tr>
<tr><td>Funds available</td><td>availability</td><td>bank-side confirmation</td><td>funds spendable by beneficiary</td></tr>
<tr><td>Finality</td><td>finality</td><td>KIP</td><td>settlement is final</td></tr>
</table>
<p class="q">Non-negotiable: no row may be inferred from the row above it. Internal
state never generates external claims. Postman never claims bank acceptance.
Delivered never implies credited.</p>
""",
    )

    # ── X · Canary & Rollout ──
    plate(doc, "A3_04_canary_rollout")
    text_page(
        doc,
        10,
        "Canary Corridor & Global Rollout",
        "EVIDENCE GATES EVERY LEG",
        """
<h3>The Standard Bank canary — three legs</h3>
<table>
<tr><th>Leg</th><th>Amount</th><th>Purpose</th></tr>
<tr><td><b>1 — Shadow</b></td><td>R0 (shadow posting)</td><td>Prove the corridor
end-to-end with no real value: mint → dispatch → agent cashing path → evidence
return.</td></tr>
<tr><td><b>2 — Low value</b></td><td>Small live amount</td><td>Prove real posting
acceptance and real beneficiary-credit evidence at trivial value.</td></tr>
<tr><td><b>3 — Full canary</b></td><td><b>R7,777,777.77</b></td><td>Prove the corridor at
meaningful size into Standard Bank account <b>10277185279</b> (SBZAZAJJ).</td></tr>
</table>
<p>Each leg gates the next — leg <i>n</i>+1 does not arm until leg <i>n</i>'s evidence
chain is complete: delivery evidence, posting acceptance, beneficiary credit —
verified, not assumed.</p>
<h3>The same pattern per market</h3>
<p><b>1 ·</b> Edge + postbox first — honestly-labelled DELIVERED_TO_POSTBOX reach.<br/>
<b>2 ·</b> Agent node onboarding — the bank's proxy polls; rail-events scope opens.<br/>
<b>3 ·</b> Canary — shadow → low value → full-value gated legs.<br/>
<b>4 ·</b> Vale ring extension — the corridor becomes honourable at size.<br/>
<b>5 ·</b> Evidence maturity — RTN, Sentinel SLA monitoring, KIP finality.</p>
<p>South Africa is the reference implementation: twelve BICs, the SARB observer node,
the Vale supernode ring, the Standard Bank canary corridor. Eswatini follows with two
BICs. Each subsequent market reuses the same network, the same cheque model, the same
evidence discipline.</p>
""",
    )

    # ── Closing ──
    p = doc.new_page(width=W, height=H)
    p.draw_rect(pymupdf.Rect(0, 0, W, H), fill=INK)
    for r, a in [(400, 0.10), (300, 0.12), (210, 0.15)]:
        p.draw_circle(
            pymupdf.Point(W / 2, 560), r, color=None, fill=NAVY2, fill_opacity=a
        )
    border(p, dark=True)
    q = [
        "KoreNow is not a messaging layer",
        "with settlement aspirations.",
        "",
        "It is a delivery network built around an instrument — the cheque —",
        "whose honesty is enforced by separation: separate proxies, separate",
        "transports, separate evidence stages, a fail-closed verification",
        "node, and a governance fabric in which arming never means launching",
        "and the owner's kill-switch is supreme.",
        "",
        "The result is a network that can tell any observer — a partner bank,",
        "a regulator, an auditor — not just where a payment is,",
        "but what is actually proven about it.",
        "",
        "In sovereign settlement, that distinction is the whole product.",
    ]
    y = 330
    for line in q:
        if line:
            tw = pymupdf.get_text_length(line, fontname="tiro", fontsize=25)
            p.insert_text(
                pymupdf.Point(W / 2 - tw / 2, y),
                line,
                fontsize=25,
                fontname="tiro",
                color=GOLD2,
            )
        y += 42
    p.draw_line(
        pymupdf.Point(240, y + 30),
        pymupdf.Point(W - 240, y + 30),
        color=GOLD,
        width=1.2,
    )
    t = "KORENOW — Sovereign Settlement Network"
    p.insert_text(
        pymupdf.Point(
            W / 2 - pymupdf.get_text_length(t, fontname="tibo", fontsize=22) / 2, y + 80
        ),
        t,
        fontsize=22,
        fontname="tibo",
        color=WHITE,
    )
    t = "KoreNet Sovereign Stack — OmegaFinal"
    p.insert_text(
        pymupdf.Point(
            W / 2 - pymupdf.get_text_length(t, fontname="tiro", fontsize=14) / 2,
            y + 112,
        ),
        t,
        fontsize=14,
        fontname="tiro",
        color=GOLD,
    )

    doc.save(str(OUT), deflate=True, garbage=3)
    print("saved", OUT, len(doc), "pages")


if __name__ == "__main__":
    build()
