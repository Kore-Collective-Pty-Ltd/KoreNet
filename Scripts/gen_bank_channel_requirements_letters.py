"""Generate per-bank payment-channel requirements letters on Kore Collective letterhead.

One letter per South African banking rail in SA_BANK_REGISTRY plus the South
African Reserve Bank (SARB). Each letter states exactly what KoreNet needs from
that institution to move payments from internal ledger records onto the real
bank rail: scoped payment-initiation credentials, account/reporting scopes,
confirmation callbacks, and channel/enrolment material. SARB gets the SAMOS
RTGS participation requirements instead.

Advisory drafting only: these letters authorize nothing and must be reviewed
and signed off by the owner before dispatch.
"""

import os
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER_IMG = os.path.join(ROOT, "assets", "letterhead", "header_with_logo.png")
FOOTER_IMG = os.path.join(ROOT, "assets", "letterhead", "footer_with_logo.png")
SIGNATURE_IMG = os.path.join(ROOT, "assets", "signatures", "bw_maiden_signature.png")

NOW = datetime.now(timezone.utc)
TS = NOW.strftime("%Y%m%d_%H%M%S")

# What we need from each institution, tailored to the rail retest findings
# (Scripts/probe_bank_credentials_readonly.py + live connector probes).
BANKS = [
    {
        "code": "SBZAZAJJ",
        "name": "Standard Bank of South Africa",
        "bic": "SBZAZAJJ",
        "edge_host": "standardbank.edge.korenet.cloud",
        "finding": (
            "Our OAuth client-credentials call to your open-banking token "
            "endpoint (openbanking.standardbank.co.za/as/token.oauth2) is "
            "rejected at your edge with a Cloudflare block (error 1010) before "
            "authentication is even evaluated."
        ),
        "needs": [
            "Whitelist our egress IPs / remove the bot-management block on "
            "openbanking.standardbank.co.za/as/token.oauth2 for server-to-server "
            "client-credentials traffic, or provide your approved server-side "
            "token endpoint.",
            "Confirm the correct OAuth2 token endpoint and grant type for "
            "corporate payment initiation (client_credentials vs private_key_jwt).",
            "Issue/confirm client_id and client_secret with payment-initiation "
            "scope (payments.initiate, payments.status, accounts, transactions) "
            "for the KoreNet integration profile.",
            "Payment-status and inward-credit callbacks (pacs.002 / pain.002 / "
            "camt.054 equivalents or your webhook channel) keyed by UETR.",
            "Sandbox or certification window for SAMOS RTGS and RTC payment "
            "types before production enablement.",
        ],
    },
    {
        "code": "CABLZAJJ",
        "name": "Capitec Bank",
        "bic": "CABLZAJJ",
        "edge_host": "capitec.edge.korenet.cloud",
        "finding": (
            "The configured API hostname api.capitecbank.co.za does not resolve "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
            "(NXDOMAIN) — the endpoint in our connector configuration is not a "
            "live Capitec host."
        ),
        "needs": [
            "The correct production base URL and OAuth2 token endpoint for "
            "Capitec Business / open-banking APIs.",
            "OAuth2 client credentials (client_id, client_secret) with account "
            "information, transaction and payment-initiation scopes.",
            "API key or mTLS material if your channel requires it.",
            "Payment-status callbacks and/or statement pull specification "
            "(camt.053/MT940 or JSON equivalent) for nostro reconciliation.",
            "Certification contact and sandbox access for RTC/SAMOS testing.",
        ],
    },
    {
        "code": "FIRNZAJJ",
        "name": "FirstRand Bank / FNB",
        "bic": "FIRNZAJJ",
        "edge_host": "fnb.edge.korenet.cloud",
        "finding": (
            "The token endpoint api.p.fnb.co.za/apigateway/oauth2/token/v2 "
            "resolves but resets the connection for our client-credentials "
            "call; the credentials staged on our side are placeholders, not "
            "issued material."
        ),
        "needs": [
            "Issued OAuth2 client credentials for the FNB enterprise/API "
            "gateway product covering payment initiation and account reporting "
            "(replacing our placeholder values).",
            "Confirmation of required headers (x-api-key, mTLS client cert, or "
            "IP allowlisting) for server-to-server calls.",
            "Real-time payment rails exposure: PayShap and RTC/SAMOS "
            "initiation endpoints with per-transaction limits and cutoff times.",
            "Inbound credit notification channel (callback, camt.054/MT910 "
            "feed or statement webhook) keyed by UETR/end-to-end id.",
            "Beneficiary validation endpoint or scheme for domestic ZAR "
            "creditors (e.g. Kore Chain account 63193784006, branch 201209).",
        ],
    },
    {
        "code": "ABSAZAJJ",
        "name": "Absa Bank",
        "bic": "ABSAZAJJ",
        "edge_host": "absa.edge.korenet.cloud",
        "finding": (
            "api.absa.africa resolves, but the OAuth2 token call is reset "
            "mid-handshake; the staged credentials are placeholders awaiting "
            "your issuance."
        ),
        "needs": [
            "Issued OAuth2 client credentials via the Absa API marketplace / "
            "enterprise channel with payments initiation and balance/statement "
            "scopes.",
            "API key issuance and confirmation of any mTLS or IP-allowlist "
            "requirement for production traffic.",
            "SAMOS RTGS and RTC payment endpoints, limits and same-day cutoffs.",
            "Payment status and inward-credit callbacks keyed by UETR.",
            "Sandbox credentials and a certification contact for integration "
            "testing.",
        ],
    },
    {
        "code": "NEDSZAJJ",
        "name": "Nedbank",
        "bic": "NEDSZAJJ",
        "edge_host": "nedbank.edge.korenet.cloud",
        "finding": (
            "api.nedbank.co.za resolves, but /oauth2/token returns 404 — the "
            "documented token path differs; staged credentials are placeholders."
        ),
        "needs": [
            "The correct OAuth2 token endpoint and API base path for Nedbank "
            "APIs (our /oauth2/token probe returns 404).",
            "Issued client credentials with account, transaction and "
            "payment-initiation scopes.",
            "API key / mTLS / IP allowlisting requirements for production.",
            "RTGS (SAMOS) and RTC payment initiation endpoints with limits and "
            "cutoffs.",
            "Payment-status callbacks and statement feed (camt.053/MT940 or "
            "API equivalent) for nostro reconciliation.",
        ],
    },
    {
        "code": "IVESZAJJ",
        "name": "Investec Bank",
        "bic": "IVESZAJJ",
        "edge_host": "investec.edge.korenet.cloud",
        "finding": (
            "Our OAuth client-credentials handshake to "
            "openapi.investec.com/identity/v2/oauth2/token succeeds and a token "
            "is issued, but every /za/pb/v1 API call (accounts, paymultiple) "
            "returns 401 — the x-api-key we hold is not entitled. The "
            "Programmable Banking API also appears scoped to profile accounts; "
            "confirmation is needed that nostro account 50023258486 is served "
            "by this API or by a corporate channel."
        ),
        "needs": [
            "A valid, entitled x-api-key paired to our client_id for the "
            "Investec Open API (za/pb/v1) — current key returns 401 on all "
            "endpoints.",
            "Written confirmation whether account 50023258486 (Investec Nostro) "
            "is accessible via the Programmable Banking API paymultiple "
            "endpoint, or whether payments must route via your corporate "
            "host-to-host / API channel — and if so, its endpoint, security "
            "model (mTLS/EBICS/SFTP+PGP) and credential issuance process.",
            "Beneficiary management: confirmation that paymultiple accepts "
            "ad-hoc beneficiaryList entries (account, branchCode, amount, "
            "myReference/theirReference) without pre-registration, or the "
            "beneficiary-onboarding procedure.",
            "Payment-status and balance/transaction reporting endpoints plus "
            "any callback/webhook facility for payment outcomes.",
            "Transaction limits, SAMOS/RTC routing behaviour for R-millions "
            "ZAR domestic payments, and value-date/cutoff rules.",
        ],
    },
    {
        "code": "CBZAZAJJ",
        "name": "TymeBank",
        "bic": "CBZAZAJJ",
        "edge_host": "tymebank.edge.korenet.cloud",
        "finding": (
            "The configured API hostname api.tymebank.co.za does not resolve "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
            "(NXDOMAIN); no live API endpoint is reachable for credential "
            "testing."
        ),
        "needs": [
            "The correct production API base URL and OAuth2 token endpoint for "
            "TymeBank business/banking APIs.",
            "Issued OAuth2 client credentials with account information, "
            "transaction and payment-initiation scopes.",
            "Real-time rail access (PayShap/RTC) and/or SAMOS RTGS "
            "participation details via your settlement arrangement.",
            "Payment-status callbacks and statement feed for nostro " "reconciliation.",
            "Sandbox access and a technical onboarding contact.",
        ],
    },
    {
        "code": "ZERMZAJJ",
        "name": "Bank Zero",
        "bic": "ZERMZAJJ",
        "edge_host": "bank-zero.edge.korenet.cloud",
        "finding": (
            "The configured API hostname api.bankzero.co.za does not resolve "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
            "(NXDOMAIN); no live API endpoint is reachable for credential "
            "testing."
        ),
        "needs": [
            "The correct production API base URL and OAuth2 token endpoint for "
            "Bank Zero business banking.",
            "Issued OAuth2 client credentials with account, transaction and "
            "payment-initiation scopes.",
            "Real-time payment capability (Bank Zero's real-time rail) and "
            "settlement/nostro arrangement details.",
            "Payment-status callbacks and statement feed for reconciliation.",
            "Sandbox access and technical onboarding contact.",
        ],
    },
    {
        "code": "SANLZAJJ",
        "name": "Stanlib Asset Management",
        "bic": "SANLZAJJ",
        "edge_host": "stanlib.edge.korenet.cloud",
        "finding": (
            "Stanlib is an asset manager rather than a transactional bank; "
            "no payment rail endpoint exists in our connector registry. "
            "Confirmation is needed whether a banking/payment channel applies "
            "at all, or whether settlement is via its custodian banks."
        ),
        "needs": [
            "Confirmation of the correct channel for payment instructions to "
            "Stanlib mandates (direct, or via your custodian/settlement bank).",
            "If a channel exists: endpoint, security model and credential "
            "issuance process; otherwise the custodian bank details to route "
            "through.",
            "Mandate/settlement account details for ZAR fund movements in "
            "both directions.",
        ],
    },
    {
        "code": "SARBZAJP",
        "name": "South African Reserve Bank",
        "bic": "SARBZAJP",
        "edge_host": "sarb.edge.korenet.cloud",
        "finding": (
            "All domestic ZAR settlement ultimately terminates in SAMOS, but "
            "KoreNet holds no direct SAMOS participant or settlement-bank "
            "arrangement on record. RTGS-grade payments currently have no "
            "authoritative central-bank leg."
        ),
        "needs": [
            "Confirmation of the correct access route to SAMOS for a "
            "non-bank technology platform: participation via a SARB-approved "
            "settlement bank, or a licensed settlement agent /Participation "
            "Type arrangement.",
            "The SAMOS RTGS functional and message specifications applicable "
            "to our participation type (SAMOS formats, cut-off times, "
            "liquidity-saving mechanisms, queue management).",
            "Intraday liquidity / settlement funding arrangement requirements "
            "for RTGS origination and receipt.",
            "RTGS transaction reporting, reconciliation and audit evidence "
            "specifications (SAMOS statements, pacs.002-style status advice).",
            "The regulatory category under which Kore Collective Pty Ltd may "
            "legally intermediate or observe SAMOS-settled flows, and any "
            "settlement-finality certification SARB requires.",
        ],
    },
]


def styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontSize=15),
        "section": ParagraphStyle(
            "s",
            parent=ss["Heading2"],
            fontSize=10.5,
            spaceBefore=8,
            spaceAfter=4,
            textColor=colors.HexColor("#1a1a1a"),
        ),
    }


def build(bank, out_root):
    country = "ZA" if bank["code"] != "SARBZAJP" else "ZA"
    region = "AFRICA/South Africa (ZA)"
    if bank["code"] == "SARBZAJP":
        folder = "South African Reserve Bank (SARBZAJP)"
    else:
        folder = {
            "SBZAZAJJ": "Standard Bank Of South Africa (SBZAZAJJ)",
            "CABLZAJJ": "Capitec Bank (CABLZAJJ)",
            "FIRNZAJJ": "FirstRand Bank FNB (FIRNZAJJ)",
            "ABSAZAJJ": "Absa Bank (ABSAZAJJ)",
            "NEDSZAJJ": "Nedbank (NEDSZAJJ)",
            "IVESZAJJ": "Investec Bank Limited (INVESTEC)",
            "CBZAZAJJ": "TymeBank (CBZAZAJJ)",
            "ZERMZAJJ": "Bank Zero (ZERMZAJJ)",
            "SANLZAJJ": "Stanlib Asset Management (SANLZAJJ)",
        }.get(bank["code"], bank["name"])
    out_dir = os.path.join(out_root, region, folder, "letters")
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(
        out_dir,
        f"{bank['code']}_Payment_Channel_Requirements_{TS}.pdf",
    )
    st = styles()
    body = ParagraphStyle(
        "LBody",
        parent=getSampleStyleSheet()["Normal"],
        fontSize=9.5,
        leading=13,
        spaceAfter=6,
    )
    item = ParagraphStyle("LItem", parent=body, leftIndent=14, firstLineIndent=-14)
    story = []

    if os.path.isfile(HEADER_IMG):
        iw = 500
        story.append(Image(HEADER_IMG, width=iw, height=iw * 120 / 1869.0))
        story.append(Spacer(1, 10))
    else:
        story.append(Paragraph("<b>KORE COLLECTIVE (PTY) LTD</b>", st["title"]))

    story.append(Paragraph(f"<b>{NOW.strftime('%d %B %Y')}</b>", body))
    recipient_team = (
        "Payments / Settlement / API onboarding team"
        if bank["code"] != "SARBZAJP"
        else "National Payment System / SAMOS settlement team"
    )
    story.append(
        Paragraph(
            f"{bank['name']}<br/>{recipient_team}<br/>" f"SWIFT: {bank['bic']}", body
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"<b>Subject: Payment-initiation channel enablement and credential "
            f"issuance for KoreNet bank rails - {bank['name']} ({bank['bic']})</b>",
            body,
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Dear {bank['name']} team,", body))
    story.append(
        Paragraph(
            "Kore Collective Pty Ltd operates the KoreNet settlement platform, which "
            "orchestrates ZAR payments on behalf of institutional clients across "
            "South African banking rails. For payments to leave our ledger and "
            "settle on the real bank rail - visible to you as an instructed payment "
            "and spendable by the beneficiary - we require a live, authenticated "
            "payment-initiation channel with your institution. Our retest of every "
            "South African rail shows that no direct bank credential currently "
            "authenticates end-to-end; this letter specifies exactly what is needed "
            "to close that gap for your institution.",
            body,
        )
    )
    story.append(
        Paragraph(
            f"Reference coordinates: BIC <b>{bank['bic']}</b>; KoreNet edge "
            f"<b>{bank['edge_host']}</b>.",
            body,
        )
    )
    story.append(Paragraph(f"<b>Current finding</b>", st["section"]))
    story.append(Paragraph(bank["finding"], body))

    story.append(Paragraph("<b>What we need from you</b>", st["section"]))
    for i, txt in enumerate(bank["needs"], 1):
        story.append(Paragraph(f"{i}. {txt}", item))

    story.append(Paragraph("<b>What KoreNet provides in return</b>", st["section"]))
    story.append(
        Paragraph(
            "All credentials are held in Azure Key Vault under workload-identity "
            "control and never appear in code or email. Payment instructions carry "
            "a KoreNet UETR, idempotency key and full remittance detail; we poll and "
            "reconcile status against your confirmations, and our ledger only marks "
            "a payment settled on your bank-originated evidence (status advice, "
            "camt.054/MT910-class confirmation or RTGS settlement record) - never on "
            "our own instruction record.",
            body,
        )
    )

    story.append(Paragraph("<b>Acceptance boundary</b>", st["section"]))
    story.append(
        Paragraph(
            "This letter is a requirements request only. It authorizes no account "
            "access, credential use or value movement. Issuance of credentials "
            "through your approved secure channel constitutes the enablement step; "
            "KoreNet will complete mutual authentication and certification testing "
            "before any production payment is instructed.",
            body,
        )
    )

    story.append(Spacer(1, 10))
    story.append(Paragraph("Kind regards,", body))
    story.append(Spacer(1, 8))
    if os.path.isfile(SIGNATURE_IMG):
        story.append(Image(SIGNATURE_IMG, width=90, height=90 * 74 / 224))
    story.append(
        Paragraph(
            "<b>Bryan Maiden</b><br/>Director - Kore Collective Pty Ltd<br/>"
            "KoreNet Treasury Operations<br/>bryan@korenet.cloud",
            body,
        )
    )

    if os.path.isfile(FOOTER_IMG):
        story.append(Spacer(1, 14))
        iw = 500
        story.append(Image(FOOTER_IMG, width=iw, height=iw * 80 / 1869.0))

    doc = SimpleDocTemplate(
        fp,
        pagesize=(595.2756, 841.8898),
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    doc.build(story)
    print(f"  -> {bank['code']}: {os.path.basename(fp)}")
    return fp


def main():
    out_root = os.path.join(ROOT, "bank_edge_docs_all")
    written = [build(b, out_root) for b in BANKS]
    print(f"\n{len(written)} payment-channel requirement letters written.")


if __name__ == "__main__":
    main()
