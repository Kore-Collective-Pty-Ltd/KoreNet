#!/usr/bin/env python3
"""Generate a mechanics explainer PDF: how KoreNet vault records acquired JP Morgan attributes.

Scope is deliberately MECHANICAL. This document describes control flow in code that is
present in this repository. It makes no assertion about funds, balances, custody, or any
relationship with JPMorgan Chase Bank, N.A. It is an internal engineering/forensic
explainer, not a proof-of-funds, proof-of-reserves, account confirmation, or any other
bank-issued artifact.
"""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = REPO_ROOT / "deliverables" / "vault-mechanics"

INK = colors.HexColor("#12233a")
RULE = colors.HexColor("#b9c4d2")
CODE_BG = colors.HexColor("#f2f4f7")


def _git_head() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return out.stdout.strip() or "unavailable"
    except Exception:
        return "unavailable"


def _styles() -> dict:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "T", parent=base["Title"], fontSize=19, leading=23,
            textColor=INK, alignment=TA_CENTER, spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "S", parent=base["Normal"], fontSize=10.5, leading=14,
            textColor=colors.HexColor("#4a5a6b"), alignment=TA_CENTER, spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "H1", parent=base["Heading1"], fontSize=13, leading=16,
            textColor=INK, spaceBefore=14, spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "H2", parent=base["Heading2"], fontSize=11, leading=14,
            textColor=INK, spaceBefore=10, spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "B", parent=base["Normal"], fontSize=9.8, leading=14, spaceAfter=7,
        ),
        "bullet": ParagraphStyle(
            "BU", parent=base["Normal"], fontSize=9.8, leading=14,
            leftIndent=12, bulletIndent=3, spaceAfter=4,
        ),
        "code": ParagraphStyle(
            "C", parent=base["Code"], fontSize=8.3, leading=11.5,
            textColor=colors.HexColor("#1f2d3d"), backColor=CODE_BG,
            borderPadding=6, leftIndent=4, rightIndent=4, spaceAfter=8,
        ),
        "cell": ParagraphStyle("CE", parent=base["Normal"], fontSize=8.2, leading=11),
        "cellh": ParagraphStyle(
            "CH", parent=base["Normal"], fontSize=8.2, leading=11,
            textColor=colors.white, fontName="Helvetica-Bold",
        ),
        "note": ParagraphStyle(
            "N", parent=base["Normal"], fontSize=9, leading=13,
            textColor=colors.HexColor("#5a3a10"),
            backColor=colors.HexColor("#fdf4e3"), borderPadding=8, spaceAfter=10,
        ),
    }


def _table(rows: list[list[str]], widths: list[float], st: dict) -> Table:
    data = [[Paragraph(c, st["cellh"]) for c in rows[0]]]
    data += [[Paragraph(c, st["cell"]) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, RULE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#6b7a8c"))
    canvas.drawString(
        20 * mm, 12 * mm,
        "KoreNet internal engineering analysis — mechanics only. Not a bank confirmation, "
        "proof of funds, or proof of reserves.",
    )
    canvas.drawRightString(190 * mm, 12 * mm, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def build(path: Path) -> Path:
    st = _styles()
    generated = datetime.now(timezone.utc)
    head = _git_head()

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title="How Vault Records Acquired JP Morgan Attributes — Mechanics",
        author="KoreNet Engineering",
    )

    f: list = []
    P = lambda t, s="body": Paragraph(t, st[s])  # noqa: E731
    B = lambda t: Paragraph(t, st["bullet"], bulletText="\u2022")  # noqa: E731

    # ---------------------------------------------------------------- cover
    f.append(P("How Vault Records Acquired JP Morgan Attributes", "title"))
    f.append(P("A mechanical walkthrough of the code path — not a statement about money", "subtitle"))
    f.append(HRFlowable(width="100%", thickness=1, color=RULE, spaceAfter=12))

    f.append(_table(
        [
            ["Field", "Value"],
            ["Document type", "Internal engineering / forensic mechanics explainer"],
            ["Question answered", "By what mechanism did vault records come to carry JP Morgan identifiers?"],
            ["Explicitly out of scope", "Balances, funds, custody, title, entitlement, any assertion of a JPMorgan relationship"],
            ["Evidence base", "Source files in this repository only"],
            ["Repository commit", head],
            ["Generated (UTC)", generated.strftime("%Y-%m-%d %H:%M:%S")],
        ],
        [42 * mm, 128 * mm], st,
    ))

    f.append(Spacer(1, 10))
    f.append(P(
        "<b>Read this first.</b> This document explains what the code does. It does not "
        "explain how money moved, because the code path described here does not move money "
        "and does not contact JPMorgan Chase Bank, N.A. Every JP Morgan attribute on a vault "
        "record in this system was written by KoreNet code, from values held inside KoreNet "
        "code. No inbound bank message, statement, or confirmation participates anywhere in "
        "this path.",
        "note",
    ))

    # ------------------------------------------------------------ 1 summary
    f.append(P("1. The mechanism in one paragraph", "h1"))
    f.append(P(
        "A local Python script holds a dictionary literal in which the bank is "
        "&quot;JP Morgan&quot;, the SWIFT code is CHASUS33 and the ABA routing number is "
        "021000021. The script mints its own vault identifier and its own account number, "
        "then posts them to a KoreNet API endpoint. That endpoint echoes a success response "
        "and returns a freshly generated identifier. The script then calls a local function "
        "named <i>register_jp_morgan_account</i> which builds and returns a dictionary, and a "
        "local function named <i>sync_with_ledgers</i> which marks sixteen subsystems "
        "SYNCHRONIZED. Neither performs input or output of any kind. A separate rail "
        "connector class exists for JPMorgan; its connection step computes a SHA-256 hash of "
        "its own inputs, labels the result an OAuth token, and reports CONNECTED without "
        "opening a socket. The JP Morgan attributes are therefore <b>labels applied locally to "
        "locally created records</b>."
    ))

    # ------------------------------------------------------------ 2 stages
    f.append(P("2. Stage-by-stage walkthrough", "h1"))

    f.append(P("Stage 1 — Identifiers are minted locally", "h2"))
    f.append(P(
        "The vault identifier and the account number are both generated on the machine "
        "running the script. The account number is the literal string <i>JPM</i> concatenated "
        "with a local timestamp. Nothing is requested from, or issued by, a bank."
    ))
    f.append(Paragraph(
        "create_spartan_global_jpmorgan_vault.py&nbsp;L123-136<br/><br/>"
        "vault_id = f\"jpmorgan-spartan-sovereign-perpetual-{sha256(...)[:12]}\"<br/>"
        "account_num = f\"JPM{datetime.now().strftime('%Y%m%d%H%M%S')}\"",
        st["code"],
    ))

    f.append(P("Stage 2 — The bank identity is a dictionary literal", "h2"))
    f.append(P(
        "The bank name, the BIC and the routing number are constants in the source. They are "
        "not looked up, not verified against a directory, and not returned by a counterparty."
    ))
    f.append(Paragraph(
        "create_spartan_global_jpmorgan_vault.py&nbsp;L47-58 and L235-250<br/><br/>"
        "\"bank\": \"JP Morgan\", \"swift_code\": \"CHASUS33\",<br/>"
        "\"routing_number\": \"021000021\", \"status\": \"ACTIVE\"",
        st["code"],
    ))

    f.append(P("Stage 3 — The API write is an echo, not a persistence step", "h2"))
    f.append(P(
        "The script posts to <i>/vault/create</i>. In KoreNet.API the handler for that route is "
        "an expression-bodied method that returns an <i>Ok(...)</i> object literal. It generates "
        "a new GUID-derived vault identifier, hardcodes status ACTIVE, and returns. There is no "
        "database call, no repository, no persistence and no validation of the bank fields in "
        "the request body — the request's bank, SWIFT and account number are not even read."
    ))
    f.append(Paragraph(
        "KoreNet.API/Controllers/KoreVaultDAOController.cs&nbsp;L77-79<br/><br/>"
        "[HttpPost(\"vault/create\")]<br/>"
        "public async Task&lt;IActionResult&gt; CreateDAOVault([FromBody] DAOVaultCreateRequest request)<br/>"
        "&nbsp;&nbsp;=&gt; Ok(new { success = true, vaultId = $\"KVDAO-{Guid.NewGuid()...}\", status = \"ACTIVE\", ... });",
        st["code"],
    ))
    f.append(P(
        "Consequence: a caller cannot distinguish a stored vault from an unstored one, because "
        "the response is identical either way. Records that do exist in the vault tables were "
        "written by other paths, not by this endpoint."
    ))

    f.append(P("Stage 4 — The \"handshake\" is a locally computed hash", "h2"))
    f.append(P(
        "This is the step most often described as a handshake with the bank. "
        "<i>JPMorganConnector</i> extends <i>InternationalConnector</i> and inherits its "
        "<i>connect</i> method. That method concatenates the BIC, the client id, the client "
        "secret and the current hour into a string, takes a SHA-256 digest of it, prefixes the "
        "digest with <i>intl_oauth_</i>, and assigns the result to the OAuth token field. It "
        "then sets the connection state to CONNECTED and returns True."
    ))
    f.append(Paragraph(
        "korenet_infrastructure/banking_rails/international_connector.py&nbsp;L2156-2186<br/><br/>"
        "token_input = f\"intl:{bic}:{client_id}:{client_secret}:{now:%Y%m%d%H}\"<br/>"
        "token_hash = hashlib.sha256(token_input.encode()).hexdigest()<br/>"
        "self._oauth_token = f\"intl_oauth_{token_hash[:48]}\"<br/>"
        "self._connected = True<br/>"
        "self._connectivity_status = \"CONNECTED\"<br/>"
        "return True",
        st["code"],
    ))
    f.append(P(
        "The module defines <i>JPM_AUTH_URL</i> (api.jpmorgan.com/oauth2/token) and "
        "<i>JPM_API_BASE</i>, but <i>connect</i> never calls either. No socket is opened, no "
        "certificate is validated, no credential is presented to a counterparty and no token is "
        "issued by one. The value is derived entirely from inputs the caller already holds, so "
        "it proves nothing about the counterparty — a self-computed hash is not a credential."
    ))

    f.append(P("Stage 5 — Why the fail-closed control never fires", "h2"))
    f.append(P(
        "A genuine production control exists: <i>require_live_oauth_or_raise</i> in "
        "<i>sovereign_override_gate.py</i> raises <i>SovereignOverrideBlocked</i> and publishes "
        "to korenet-vault-errors when a production connection would proceed without live "
        "authentication. It is correct code. It is also unreachable on this path, because it "
        "sits in the <i>except</i> branch of the block above — and hashing a string in memory "
        "does not raise. The try block cannot fail, so the guard cannot trigger, so the rail "
        "reports CONNECTED in production exactly as it does in development."
    ))
    f.append(P(
        "<b>Inference (labelled as such):</b> the control appears to have been written for a "
        "connect implementation that performed real network authentication. Against the current "
        "implementation it is inert. This is a mechanical observation about reachability, not a "
        "claim about intent."
    ))

    f.append(PageBreak())

    f.append(P("Stage 6 — Downstream steps that report success without acting", "h2"))
    f.append(P(
        "Three further functions in the same script produce affirmative output with no I/O:"
    ))
    f.append(B(
        "<i>register_jp_morgan_account</i> (L235) builds a dictionary containing the account "
        "number, bank name, SWIFT, routing number and status ACTIVE, logs &quot;JP Morgan "
        "account registered&quot;, and returns the dictionary. Nothing is sent anywhere."
    ))
    f.append(B(
        "<i>sync_with_ledgers</i> (L201) iterates a list of sixteen subsystem names and writes "
        "status SYNCHRONIZED for each into a local dictionary. No subsystem is contacted."
    ))
    f.append(B(
        "<i>generate_30_day_ledger</i> (L257) emits thirty-one entries, each carrying the "
        "literal field <i>\"verified\": \"JP MORGAN\"</i>. The verification string is a constant "
        "in the loop body."
    ))
    f.append(P(
        "Additionally, <i>create_vault_via_api</i> returns True on a non-2xx response and again "
        "inside its exception handler (L193, L198), logging &quot;Proceeding with documentation "
        "generation&quot;. A total API failure and a total API success produce the same return "
        "value and the same downstream artifacts."
    ))

    # -------------------------------------------------------- 3 flow table
    f.append(P("3. What each step actually performs", "h1"))
    f.append(_table(
        [
            ["Step", "Appears to do", "Actually performs", "External I/O"],
            ["Identifier generation", "Assigns bank-issued identifiers", "sha256 + timestamp string formatting", "None"],
            ["Bank identity", "Records the counterparty", "Reads constants from source", "None"],
            ["POST /vault/create", "Creates and persists a vault", "Returns an object literal with a new GUID", "None (no DB call)"],
            ["connect()", "OAuth handshake with JP Morgan", "sha256 of its own inputs; sets CONNECTED", "None"],
            ["Override gate", "Blocks unauthenticated production use", "Unreachable — sits in an except branch that cannot be entered", "None"],
            ["register_jp_morgan_account()", "Opens/registers an account", "Builds and returns a dict", "None"],
            ["sync_with_ledgers()", "Synchronises 16 subsystems", "Writes SYNCHRONIZED into a dict", "None"],
            ["generate_30_day_ledger()", "Bank-verified 30-day history", "Loop writing a constant verification string", "None"],
        ],
        [30 * mm, 44 * mm, 66 * mm, 30 * mm], st,
    ))

    # ------------------------------------------------------ 4 what it means
    f.append(P("4. What this establishes, and what it does not", "h1"))
    f.append(P("<b>Established by the evidence</b>"))
    f.append(B("JP Morgan attributes on these records originate as constants in KoreNet source files."))
    f.append(B("The identifiers described as bank identifiers are generated locally by KoreNet code."))
    f.append(B("The step described as a handshake performs no network operation."))
    f.append(B("The API endpoint invoked to create the vault does not persist anything."))
    f.append(B("Affirmative statuses (ACTIVE, CONNECTED, SYNCHRONIZED, VERIFIED) are assigned unconditionally, never derived from a response."))

    f.append(Spacer(1, 4))
    f.append(P("<b>Not established, and not claimed anywhere in this document</b>"))
    f.append(B("That any account exists at JPMorgan Chase Bank, N.A."))
    f.append(B("That any funds are held, were transferred, or are available."))
    f.append(B("That any communication with JPMorgan Chase Bank, N.A. occurred."))
    f.append(B("That any balance shown against these records corresponds to money."))

    f.append(Spacer(1, 4))
    f.append(P(
        "The distinction that matters: a bank relationship is evidenced by something the bank "
        "produces — a statement, a SWIFT message, an authenticated API response under the "
        "bank's own credentials. Every artifact on this path was produced by this system. "
        "There is no inbound leg."
    ))

    # ------------------------------------------------------- 5 the question
    f.append(P("5. On the phrase \"came in through and did a handshake\"", "h1"))
    f.append(P(
        "Two mechanisms are commonly meant by that phrase, and the repository supports only "
        "one reading of each."
    ))
    f.append(P(
        "<b>Handshake.</b> The only thing in this path named or functioning as a handshake is "
        "the SHA-256 token construction in Stage 4. It is a handshake with nothing — both "
        "parties to it are this process. It is not a TLS handshake, not an OAuth exchange and "
        "not a bank onboarding."
    ))
    f.append(P(
        "<b>Sovereign office.</b> A repository-wide search for a &quot;sovereign office&quot; "
        "onboarding mechanism returns nine matches, none of which is one: a hardcoded bank-name "
        "string <i>HAMILTON RESERVE SOVEREIGN OFFICE</i> in two Sentinel controllers (a different "
        "institution), a job-title string <i>Sovereign Officer</i> in an onboarding script and a "
        "notarisation script, a department label in a grant-pack generator, and two course "
        "documents. No routing path, no intake process and no counterparty channel of that name "
        "exists in the code. If a sovereign-office process exists outside this repository, "
        "nothing in the codebase records it, and it cannot be evidenced from here."
    ))

    # ------------------------------------------------- 6 why it looks held
    f.append(P("6. Why it looks like the bank holds them", "h1"))
    f.append(P(
        "Section 2 explains how the records were created. It does not explain why the evidence "
        "in hand appears to show JPMorgan holding them. That appearance comes from a second, "
        "separate mechanism: the artifacts themselves are outputs of generators in this "
        "repository."
    ))

    f.append(P("6.1 The documents are produced here", "h2"))
    f.append(P(
        "The repository contains both the JP Morgan artifacts and the scripts that emit them, "
        "side by side:"
    ))
    f.append(_table(
        [
            ["Artifact in repository", "Producer in repository"],
            ["JPMorgan_Bank_Statement_Spartan_Global_*.pdf", "generate_jpm_vault_ledger_statement.py"],
            ["jpmorgan_account_confirmation.pdf", "generate_jpm_account_confirmation_letters.py"],
            ["JPMorgan_Private_Account_Confirmation.json", "generate_jpmorgan_private_account_confirmation.py"],
            ["Chase_Deposit_Confirmation_Slip_*.pdf", "generate_chase_deposit_confirmation_slip.py"],
            ["MT950_Statement_*.pdf / MT950_*.fin", "NCD/treasury pack generator (services/ncd-portal)"],
        ],
        [86 * mm, 84 * mm], st,
    ))
    f.append(P(
        "A document received from a bank does not ship with the script that writes it. The "
        "presence of the generator alongside the output establishes the direction of "
        "production: outbound from this system, not inbound from the bank."
    ))

    f.append(P("6.2 The SWIFT statements are addressed to look inbound", "h2"))
    f.append(P(
        "The MT950 files in the treasury packs open with a header block marking them as "
        "<i>received from</i> CHASUS33. That flag is a character in a string this system wrote."
    ))
    f.append(Paragraph(
        "deliverables/treasury-packs-20260903/JPM-100B-.../MT950_...fin<br/><br/>"
        "{1:F01CHASUS33AXXX0000000000}<br/>"
        "{2:<b>O</b>9500900260903CHASUS33AXXX00000000000000N}",
        st["code"],
    ))
    f.append(P(
        "In FIN, block 2 beginning <i>O</i> denotes an output message — one delivered by the "
        "network to the receiver. Setting that character does not cause the message to have "
        "traversed SWIFT. A genuine inbound MT950 arrives over the SWIFT network against our "
        "own BIC and carries network delivery evidence. These files were written to local disk."
    ))

    f.append(P("6.3 The instrument identifiers were minted locally", "h2"))
    f.append(P(
        "The pack manifests record their own provenance. The JPM-100B manifest carries "
        "<i>\"identifier_resolution_trace\": [\"cusip: set specified CHASUS459 and published "
        "public\", \"cins: missing - issued C5BEE3961\"]</i> — the system recording that it "
        "issued the identifier itself. The ISIN is generated by:"
    ))
    f.append(Paragraph(
        "services/ncd-portal/app.py&nbsp;L1028-1044 — generate_isin()<br/><br/>"
        "nsin = \"\".join([str(uuid.uuid4().int % 10) for _ in range(9)])<br/>"
        "check = _isin_check_digit(cc + nsin)<br/>"
        "candidate = cc + nsin + str(check)",
        st["code"],
    ))
    f.append(P(
        "This produces an identifier that is <i>format-valid</i> — it satisfies the ISO 6166 "
        "check-digit algorithm — and unique <i>within our own table</i>. Neither property means "
        "registered. No National Numbering Agency is contacted. The manifest field "
        "<i>\"anna_registered\": true</i> is read from a local dictionary "
        "(app.py L1368), and sits beside <i>\"isin_immutable\": false</i> and "
        "<i>\"identifiers_locked\": false</i>. The manifest also carries build options such as "
        "<i>pack_template_locked</i>, <i>include_pacs</i> and <i>include_mt103</i>. A bank "
        "statement does not have build flags."
    ))

    f.append(P("6.4 The distinction that resolves the question", "h2"))
    f.append(P(
        "&quot;They have them&quot; and &quot;we hold documents saying they have them&quot; are "
        "different statements, and only the second is supported. Every artifact examined "
        "originates on this side. There is no inbound leg in either mechanism: not in the "
        "record creation path (Section 2), and not in the document production path (this "
        "section)."
    ))

    f.append(P("6.5 What would settle it", "h2"))
    f.append(P(
        "The question is answerable, but not from inside this repository. Each of the following "
        "is verifiable at a source we do not control, which is precisely what gives it value:"
    ))
    f.append(B("A statement retrieved directly from J.P. Morgan ACCESS under the institution's own credentials, by a person logging in."))
    f.append(B("An inbound MT940/MT950 or camt.053 delivered over SWIFT to our BIC, with network delivery evidence."))
    f.append(B("A relationship manager confirming the account on JPMorgan letterhead, verified by calling the bank on a number obtained independently of the document."))
    f.append(B("The ISIN queried at the issuing National Numbering Agency, or the CUSIP at CUSIP Global Services."))
    f.append(P(
        "A single one of these settles the matter in either direction. Until one exists, the "
        "accurate internal position is that the holding is asserted by our own records and "
        "unconfirmed by the institution."
    ))

    # ------------------------------------------- 7 was anything transmitted
    f.append(P("7. Was anything ever transmitted to the bank?", "h1"))
    f.append(P("This is the decisive question, and it is directly measurable."))
    f.append(P(
        "Fifty scripts in this repository are named for JP Morgan or Chase execution. Every "
        "URL literal in all fifty was extracted and grouped by destination host:"
    ))
    f.append(_table(
        [
            ["Destination host", "URL literals", "Whose infrastructure"],
            ["api.korenet.cloud", "65", "Ours"],
            ["*.korenet.cloud (verify, router, sentinel, escrow, omniview, orchestrator, korechain, command, dynamics, bank-api)", "19", "Ours"],
            ["api.ovex.io / www.ovex.io", "9", "Third-party exchange (unrelated to JPM)"],
            ["koreconfigsa.vault.azure.net", "6", "Ours (Key Vault)"],
            ["w3.org / schemas.xmlsoap.org", "9", "XML namespace identifiers, never fetched"],
            ["www.chase.com", "3", "Printed inside generated PDFs as a 'Login URL' row"],
            ["tracker.swift.com / gpi-tracker.swift.com", "3", "Written into a JSON field; never requested"],
            ["access.jpmorgan.com", "1", "Printed inside a generated PDF as a 'Portal URL' row"],
        ],
        [62 * mm, 22 * mm, 86 * mm], st,
    ))
    f.append(P(
        "The four references to JP Morgan, Chase and SWIFT infrastructure were inspected "
        "individually. None is a request. Each is a string placed inside a document this system "
        "generates — a table row reading <i>[\"Portal URL:\", \"https://access.jpmorgan.com\"]</i>, "
        "a <i>gpi_tracker_url</i> field formatted into JSON, a login-page address printed on a "
        "registration pack. No HTTP client is ever pointed at any of them."
    ))
    f.append(P(
        "<b>Finding: no connection to JPMorgan Chase Bank, N.A. is established anywhere in this "
        "repository.</b> The vaults were not transmitted to the bank, rejected by the bank, or "
        "held pending at the bank. The traffic never left our own infrastructure. Records were "
        "written into KoreNet's database and rendered into documents naming JP Morgan; both ends "
        "of every exchange are this system.",
        "note",
    ))

    # --------------------------------------------------------- 8 unknowns
    f.append(P("8. Unknowns requiring separate measurement", "h1"))
    f.append(B("The present row-level state of the vault and linked-account tables was not re-measured for this document; no database figure is asserted here."))
    f.append(B("Whether any of these records were later written to persistent storage by a different code path than the one described."))
    f.append(B("Whether JPMorgan credentials are provisioned in Key Vault. Immaterial to the finding: <i>connect</i> would not use them, because it makes no call."))
    f.append(B("Whether any out-of-repository correspondence with the institution exists. Not evidenced in code and not addressed here."))

    # ------------------------------------------------------ 9 methodology
    f.append(P("9. Methodology", "h1"))
    f.append(P(
        "Static reading of source files at the commit recorded on the cover page. Each finding "
        "cites a file and line range. The host analysis in Section 7 was produced by extracting "
        "every URL literal from the fifty JPM/Chase execution scripts and grouping by host; the "
        "eight non-KoreNet references were then read individually in context. No code was "
        "executed, no endpoint was called and no database was queried while producing this "
        "document. Where a statement is an inference rather than a direct reading, it is "
        "labelled inline."
    ))

    f.append(P("Evidence index", "h2"))
    f.append(_table(
        [
            ["File", "Lines", "What it shows"],
            ["create_spartan_global_jpmorgan_vault.py", "47-58", "Bank, SWIFT and amounts as dictionary literals"],
            ["create_spartan_global_jpmorgan_vault.py", "123-141", "Local minting of vault id, account number, bank id"],
            ["create_spartan_global_jpmorgan_vault.py", "144-198", "POST to /vault/create; returns True on failure and on exception"],
            ["create_spartan_global_jpmorgan_vault.py", "201-233", "sync_with_ledgers marks 16 systems SYNCHRONIZED, no I/O"],
            ["create_spartan_global_jpmorgan_vault.py", "235-256", "register_jp_morgan_account returns a dict, no I/O"],
            ["create_spartan_global_jpmorgan_vault.py", "257-292", "30-day ledger with constant \"verified\": \"JP MORGAN\""],
            ["KoreNet.API/Controllers/KoreVaultDAOController.cs", "77-79", "vault/create returns an object literal; no persistence"],
            ["korenet_infrastructure/banking_rails/jpmorgan_connector.py", "30-84", "BIC/ABA/CHIPS constants; auth URLs defined but unused by connect"],
            ["korenet_infrastructure/banking_rails/international_connector.py", "2156-2186", "connect() computes a sha256 token and returns CONNECTED"],
            ["korenet_infrastructure/banking_rails/sovereign_override_gate.py", "45-70", "Fail-closed guard, reachable only from an except branch that cannot be entered"],
            ["add_sa_and_international_vaults.py", "128-140", "JPMorgan Chase entry with hardcoded reserve/callable figures"],
            ["services/ncd-portal/app.py", "1028-1044", "generate_isin() mints a format-valid ISIN from uuid4 digits"],
            ["services/ncd-portal/app.py", "1368-1369", "anna_registered and identifier_resolution_trace read from local state"],
            ["deliverables/treasury-packs-20260903/JPM-100B-.../MT950_*.fin", "1-2", "FIN block 2 set to O (inbound) on a locally written file"],
            ["deliverables/treasury-packs-20260903/JPM-100B-.../manifest_*.json", "-", "Records 'cins: missing - issued'; carries generator build flags"],
        ],
        [78 * mm, 18 * mm, 74 * mm], st,
    ))

    f.append(Spacer(1, 10))
    f.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceAfter=8))
    f.append(P(
        "<i>Prepared as an internal engineering explanation of system mechanics. This document "
        "is not a bank confirmation, account statement, proof of funds, proof of reserves or "
        "custody attestation, and must not be presented as one or circulated as evidence of a "
        "banking relationship.</i>"
    ))

    doc.build(f, onFirstPage=_footer, onLaterPages=_footer)
    return path


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    out = OUTPUT_DIR / f"jpmorgan-vault-attribute-mechanics-{stamp}.pdf"
    build(out)
    print(f"Written: {out}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
