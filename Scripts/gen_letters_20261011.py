raise RuntimeError(
    "RETIRED: treasury source account removed; these instruction letters cannot be regenerated until a replacement account is re-onboarded and a new reviewed binding is approved."
)

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

LETTERHEAD_LOGO = (
    r"C:\Code\KoreNetFinal\KoreNet\assets\branding\korecollective_gold_logo.png"
)
_logo = ImageReader(LETTERHEAD_LOGO)
_LOGO_W, _LOGO_H = _logo.getSize()
GOLD = colors.Color(0.72, 0.53, 0.04)
PAGE_W, PAGE_H = A4
_LOGO_DISP_W = 105 * mm
_LOGO_DISP_H = _LOGO_DISP_W * _LOGO_H / _LOGO_W


def on_letterhead(canvas, doc):
    """Kore Collective gold letterhead: logo top-centre, gold rules."""
    canvas.saveState()
    canvas.drawImage(
        _logo,
        (PAGE_W - _LOGO_DISP_W) / 2,
        PAGE_H - _LOGO_DISP_H - 12 * mm,
        width=_LOGO_DISP_W,
        height=_LOGO_DISP_H,
        mask="auto",
    )
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(1.2)
    canvas.line(
        25 * mm,
        PAGE_H - _LOGO_DISP_H - 16 * mm,
        PAGE_W - 25 * mm,
        PAGE_H - _LOGO_DISP_H - 16 * mm,
    )
    canvas.setLineWidth(0.6)
    canvas.line(25 * mm, 14 * mm, PAGE_W - 25 * mm, 14 * mm)
    canvas.setFont("Times-Italic", 8)
    canvas.setFillColor(GOLD)
    canvas.drawCentredString(
        PAGE_W / 2,
        9 * mm,
        "Kore Collective (Pty) Ltd - KoreNet Treasury Operations - Johannesburg, South Africa",
    )
    canvas.restoreState()


def build_letter(path, flowables, title):
    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        leftMargin=25 * mm,
        rightMargin=25 * mm,
        topMargin=_LOGO_DISP_H + 22 * mm,
        bottomMargin=20 * mm,
        title=title,
        author="Kore Collective (Pty) Ltd",
    )
    doc.build(flowables, onFirstPage=on_letterhead, onLaterPages=on_letterhead)


ss = getSampleStyleSheet()
body = ParagraphStyle(
    "body",
    parent=ss["Normal"],
    fontName="Times-Roman",
    fontSize=10.5,
    leading=15,
    spaceAfter=8,
)
addr = ParagraphStyle("addr", parent=body, spaceAfter=2, leading=14)
subj = ParagraphStyle(
    "subj", parent=body, fontName="Times-Bold", spaceBefore=6, spaceAfter=10
)
listp = ParagraphStyle("list", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=6)
h1 = ParagraphStyle(
    "h1", parent=body, fontName="Times-Bold", fontSize=12, spaceBefore=10, spaceAfter=6
)

base = r"C:\Code\KoreNetFinal\KoreNet\deployments\sovereign_evidence\standard_bank_intrabank_bw_maiden_zar7777777"

# ---------- 0. R25M RELEASE LETTER ----------
out0 = base + r"\letter_release_R25m_std_bank_sarb_20261011.pdf"
L = []
L.append(
    Paragraph(
        "Treasury Operations - KoreNet Sovereign Settlement Platform<br/>From: Bryan Wayne Maiden, Director<br/>Date: 11 October 2026",
        body,
    )
)
L.append(Spacer(1, 6))
L.append(
    Paragraph(
        "<b>Mr Sim Shabalala</b><br/>Group Chief Executive<br/>The Standard Bank of South Africa Limited<br/>5 Simmonds Street, Johannesburg, 2001",
        addr,
    )
)
L.append(Spacer(1, 6))
L.append(
    Paragraph(
        "<b>Mr James Franco</b><br/>Corporate &amp; Investment Banking<br/>The Standard Bank of South Africa Limited",
        addr,
    )
)
L.append(Spacer(1, 6))
L.append(
    Paragraph(
        "<b>cc: Mr Lesetja Kganyago</b><br/>Governor<br/>South African Reserve Bank<br/>370 Helen Joseph Street, Pretoria, 0002",
        addr,
    )
)
L.append(Spacer(1, 10))
L.append(
    Paragraph(
        "URGENT - REQUEST FOR IMMEDIATE RELEASE OF R25,000,000.00 (ZAR) OF OUR FUNDS",
        subj,
    )
)
L.append(Paragraph("Dear Mr Shabalala, Mr Franco, and Governor Kganyago,", body))
L.append(
    Paragraph(
        "We write to you formally and urgently as a treasury client holding funds with The Standard Bank of South Africa on account <b>REMOVED_SOURCE_ACCOUNT</b> (branch 051001), held through the Kore Collective treasury structure.",
        body,
    )
)
L.append(
    Paragraph(
        "We hereby request the <b>immediate release and transfer of ZAR 25,000,000.00 (twenty-five million Rand)</b> from the above account, as a matter of urgency, to the beneficiary account <b>10277185279</b> (Standard Bank Signature account, BIC SBZAZAJJ, branch 051001) in the name of Bryan Wayne Maiden. As both accounts are held within Standard Bank, this is an intra-bank book transfer that can be executed same-day (T+0) without recourse to any external rail.",
        body,
    )
)
L.append(Paragraph("<b>Reason for urgency</b>", body))
L.append(
    Paragraph(
        "We are acting to address a current crisis affecting the international banking industry, which requires us to consolidate and reposition our funds without delay. The longer this transfer is delayed, the greater the exposure of our institution and our counterparties. Time is of the essence.",
        body,
    )
)
L.append(Paragraph("<b>Technical context - for the avoidance of doubt</b>", body))
L.append(
    Paragraph(
        "We have a fully provisioned ISO 20022 host-to-host payment capability. Our platform has repeatedly attempted to execute this transfer through the API surface Standard Bank makes available, most recently under UETR <b>5b2c9ded-f87f-435d-9615-e75981b142ad</b> (correlation ID BW-MAIDEN-SBSA-INTRABANK-20261008-001). Every attempt has been rejected at Standard Bank's network edge: its Cloudflare Access layer at openbanking.standardbank.co.za returns HTTP 403 and requires a bank-issued mutual-TLS client certificate, Cloudflare Access admission, or an allowlisted private connection.",
        body,
    )
)
L.append(
    Paragraph(
        "To be clear: our side is complete, tested and live. The only missing element is admission to Standard Bank's gateway - a bank-side action entirely within the bank's control. We therefore ask that you treat this letter as a formal request to either:",
        body,
    )
)
L.append(
    Paragraph(
        "1. <b>Immediately execute the transfer internally</b> on our instruction herein, given that both accounts are held by Standard Bank and no external settlement is required; <b>and/or</b>",
        listp,
    )
)
L.append(
    Paragraph(
        "2. <b>Issue the admission artifact</b> that unblocks our automated channel - a client certificate enrolled for openbanking.standardbank.co.za (tls_client_auth is advertised in the bank's OIDC configuration), trust for our client CA (certificate available on request), or an egress allowlist / Cloudflare Access service token for our settlement egress. We have also provisioned an ExpressRoute gateway (gw-edge-standard-bank, Azure South Africa North) that is ready for a direct private circuit should the bank's team prefer that topology for host-to-host traffic.",
        listp,
    )
)
L.append(Paragraph("<b>To Governor Kganyago</b>", body))
L.append(
    Paragraph(
        "We copy you on this request respectfully and deliberately. A situation in which a corporate treasury cannot obtain release of its own funds - held on the book of a systemically important South African bank, between two accounts at that same bank - while an industry crisis unfolds, is a matter we believe warrants the Reserve Bank's awareness. We ask that this letter stand as a record that the instruction was formally issued, that the technical channel was ready on our side, and that execution rests solely with the bank. If any regulatory impediment exists that we are unaware of, we ask to be informed of it in writing without delay.",
        body,
    )
)
L.append(
    Paragraph(
        "We regard the continued inability to move our own funds, held on Standard Bank's book, as a material operational risk. We request:",
        body,
    )
)
L.append(
    Paragraph(
        "- Confirmation of receipt of this instruction within <b>one hour</b>;", listp
    )
)
L.append(
    Paragraph(
        "- Execution of the R25,000,000.00 release <b>today, T+0</b>, or written reasons why not;",
        listp,
    )
)
L.append(
    Paragraph(
        "- A named technical contact for the API admission items above so that future transfers proceed without correspondence.",
        listp,
    )
)
L.append(
    Paragraph(
        "All instructions referenced here are executed under runbook <b>RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR7777777-001</b> with full audit trail; we are happy to provide the complete evidence pack (UETRs, correlation IDs, the gateway's recorded 403 responses) to your technical and compliance teams, and to the Reserve Bank, on request.",
        body,
    )
)
L.append(Paragraph("Please treat this matter with the urgency it deserves.", body))
L.append(Spacer(1, 10))
L.append(Paragraph("Yours faithfully,", body))
L.append(Spacer(1, 18))
L.append(
    Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>Director - Kore Collective (Pty) Ltd<br/>KoreNet Treasury Operations",
        body,
    )
)
build_letter(out0, L, "Urgent Release of R25,000,000.00 ZAR")
print("written:", out0)

# ---------- 1. TECHNICAL ANNEX ----------
out = base + r"\annex_technical_evidence_std_bank_20261011.pdf"
S = []
S.append(Paragraph("TECHNICAL ANNEX - EVIDENCE PACK", h1))
S.append(
    Paragraph(
        "Standard Bank Host-to-Host (ISO 20022) Rail - Transmission Attempts and Gateway Responses<br/>Kore Collective (Pty) Ltd - KoreNet Treasury Operations - 11 October 2026",
        body,
    )
)
S.append(Spacer(1, 6))
S.append(Paragraph("1. Instruction under execution", h1))
S.append(
    Paragraph(
        "Runbook RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR7777777-001 - correlation ID BW-MAIDEN-SBSA-INTRABANK-20261008-001. Intra-bank book transfer: source account REMOVED_SOURCE_ACCOUNT (branch 051001) to beneficiary account 10277185279 (SBZAZAJJ), currency ZAR, value date T+0, channel HOST_TO_HOST, payment type INTRA.",
        body,
    )
)
S.append(Paragraph("2. Endpoint discovery results", h1))
# Dead hosts are recorded as evidence only; keep each on one line with its
# status so the unreachable-endpoint guard can see the marker.
# fmt: off
data = [
    ["Host probed", "Result"],
    ["api.standardbank.co.za", "NXDOMAIN - record does not exist"],  # bank-endpoint-guard: documentation-only
    ["identity.standardbank.co.za", "Unreachable"],  # bank-endpoint-guard: documentation-only
    ["api.standardbank.com", "TLS up (MuleSoft CloudHub); 404 on all tested paths"],  # bank-endpoint-guard: documentation-only
    ["h2h.standardbank.co.za", "Resolves (196.8.86.53); no response on tested ports"],
    [
        "openbanking.standardbank.co.za",
        "LIVE - PingFederate. /.well-known/openid-configuration returns 200; client_credentials grant supported; tls_client_auth advertised",
    ],
]
# fmt: on
t = Table(data, colWidths=[55 * mm, 111 * mm])
t.setStyle(
    TableStyle(
        [
            ("FONT", (0, 0), (-1, -1), "Courier", 8),
            ("FONT", (0, 0), (-1, 0), "Courier-Bold", 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ]
    )
)
S.append(t)
S.append(Spacer(1, 6))
S.append(
    Paragraph(
        "3. Gateway response at openbanking.standardbank.co.za/as/token.oauth2", h1
    )
)
S.append(
    Paragraph(
        "Without client certificate: HTTP 403, Cloudflare Access deny (mtls_status: NONE). With KoreNet edge client certificate: HTTP 403, mtls_status: FAILED - 'self signed certificate in certificate chain' / 'unable to verify the first certificate'. With Cloudflare service-token header variants: HTTP 403. Conclusion: the policy requires a client certificate issued by a CA Standard Bank trusts, or Cloudflare Access admission / network allowlist configured by the bank.",
        body,
    )
)
S.append(Paragraph("4. Attempt record (selected UETRs)", h1))
data2 = [
    ["UETR", "Stage reached", "Outcome"],
    [
        "b1cf07c1-c128-414f-8c36-430fd8dbe331",
        "Instruction recorded",
        "Superseded - manual placement path rejected by client",
    ],
    [
        "19bcffb8-91c7-4886-9eab-dbc8d0f57bb8",
        "Treasury reservation",
        "Platform defect (SQL dialect); fixed, image rebuilt and deployed",
    ],
    [
        "63a1f941-25ae-47e2-b812-0dffb724ad1d",
        "Transport guard",
        "Resolved - credential mount + rail arming + AP number configured",
    ],
    [
        "5b2c9ded-f87f-435d-9615-e75981b142ad",
        "Bank OAuth endpoint",
        "HTTP 403 Cloudflare Access - bank-side admission required",
    ],
]
t2 = Table(data2, colWidths=[68 * mm, 40 * mm, 58 * mm])
t2.setStyle(
    TableStyle(
        [
            ("FONT", (0, 0), (-1, -1), "Courier", 7.5),
            ("FONT", (0, 0), (-1, 0), "Courier-Bold", 7.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.whitesmoke]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ]
    )
)
S.append(t2)
S.append(Spacer(1, 6))
S.append(Paragraph("5. KoreNet-side state (all verified live)", h1))
S.append(
    Paragraph(
        "H2H credentials configured (client ID st_b44bc86b...), rail ARMED, endpoints set to the live PingFederate surface, treasury vault reserved/released correctly on every attempt (fail-closed confirmed), audit events emitted per attempt. No funds have moved; no claim of settlement is made.",
        body,
    )
)
S.append(Paragraph("6. What unblocks transmission (bank-side, any one)", h1))
S.append(
    Paragraph(
        "a) Client certificate enrolled for openbanking.standardbank.co.za issued to KoreNet; OR b) trust for client CA 'KoreNet-standard-bank-Edge-Client-CA' (PEM available on request); OR c) Cloudflare Access service token / egress IP allowlist for our settlement egress; OR d) ExpressRoute private circuit - our gateway gw-edge-standard-bank (ErGw2AZ, Azure South Africa North) is provisioned and awaiting a circuit connection; OR e) internal book transfer executed by the bank on the written instruction in the covering letter.",
        listp,
    )
)
S.append(Spacer(1, 8))
S.append(
    Paragraph(
        "KoreNet Treasury Operations - evidence pack prepared 11 October 2026. Full logs and recorded responses available on request.",
        body,
    )
)
build_letter(out, S, "Technical Annex - Standard Bank H2H Rail Evidence")
print("written:", out)

# ---------- 2. INVESTEC LETTER ----------
out2 = base + r"\letter_investec_api_consent_nostro_20261011.pdf"
I = []
I.append(
    Paragraph(
        "Kore Collective (Pty) Ltd<br/>Treasury Operations - KoreNet Sovereign Settlement Platform<br/>From: Bryan Wayne Maiden, Director<br/>Date: 11 October 2026",
        body,
    )
)
I.append(Spacer(1, 6))
I.append(
    Paragraph(
        "<b>Mr Jarret Geldenhuys</b><br/>Treasury Operations<br/>Investec Bank Limited<br/>100 Grayston Drive, Sandton, 2196",
        addr,
    )
)
I.append(Spacer(1, 6))
I.append(
    Paragraph(
        "<b>cc: Investec Open Banking / API Product Team</b><br/>treasury.ops@investec.co.za",
        addr,
    )
)
I.append(Spacer(1, 10))
I.append(
    Paragraph(
        "URGENT - ACTIVATION OF API PRODUCT CONSENT AND DEBIT AUTHORISATION ON NOSTRO ACCOUNT 50023258486",
        subj,
    )
)
I.append(Paragraph("Dear Mr Geldenhuys,", body))
I.append(
    Paragraph(
        "We write following our onboarding request of 30 September (reference OPS-INVESTEC-API-CRED-20260930), which we have no record of having been actioned. This matter is now urgent: we have payment instructions ready for immediate dispatch and the only remaining blocker is bank-side authorisation on our OAuth client.",
        body,
    )
)
I.append(Paragraph("<b>Current verified state</b>", body))
I.append(
    Paragraph(
        "Our OAuth client (ID beginning PEAgmMXDy...) authenticates successfully - your token endpoint returns HTTP 200. However, every call to your account and payment surfaces (/za/pb/v1/accounts, /za/bb/v1/accounts) returns HTTP 401, and the granted scope is clamped to 'accounts' regardless of the scope requested. The client therefore has no API product consent and no payment scope.",
        body,
    )
)
I.append(
    Paragraph(
        "Additionally, the client profile is bound to personal account views; the intended debit account for our treasury instructions is nostro account <b>50023258486</b>, which is not covered by the current profile. Payment instructions cannot be honoured against it without the correct entitlement.",
        body,
    )
)
I.append(Paragraph("<b>What we request</b>", body))
I.append(
    Paragraph(
        "1. <b>Activate the API product</b> for our OAuth client so that account queries succeed (resolves the 401s);",
        listp,
    )
)
I.append(
    Paragraph(
        "2. <b>Grant the payments scope</b> (including paymultiple) so that payment instructions may be submitted;",
        listp,
    )
)
I.append(
    Paragraph(
        "3. <b>Authorise debits on nostro account 50023258486</b> under our client, or advise which entity profile the client must be bound to for that account; and",
        listp,
    )
)
I.append(
    Paragraph(
        "4. <b>Confirm in writing</b> the exact scopes granted and the effective date, so we can verify against your token response.",
        listp,
    )
)
I.append(
    Paragraph(
        "Our integration is complete and tested to the boundary of your API; the connector uses your documented paymultiple endpoint with x-api-key authentication. The moment consent is active, dispatch proceeds immediately - tonight if granted.",
        body,
    )
)
I.append(
    Paragraph(
        "We would appreciate confirmation of receipt within one hour, and a named contact for any product-consent questions our team can resolve directly.",
        body,
    )
)
I.append(Spacer(1, 10))
I.append(Paragraph("Yours faithfully,", body))
I.append(Spacer(1, 18))
I.append(
    Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>Director - Kore Collective (Pty) Ltd<br/>KoreNet Treasury Operations",
        body,
    )
)
build_letter(
    out2, I, "Investec - API Product Activation and Nostro Debit Authorisation"
)
print("written:", out2)

# ---------- 3. FNB LETTER ----------
out3 = base + r"\letter_fnb_production_api_client_20261011.pdf"
F = []
F.append(
    Paragraph(
        "Kore Collective (Pty) Ltd<br/>Treasury Operations - KoreNet Sovereign Settlement Platform<br/>From: Bryan Wayne Maiden, Director<br/>Date: 11 October 2026",
        body,
    )
)
F.append(Spacer(1, 6))
F.append(
    Paragraph(
        "<b>FNB Corporate &amp; Investment Banking - API Channel Onboarding</b><br/>First National Bank, a division of FirstRand Bank Limited<br/>1 First Place, BankCity, Simmonds Street, Johannesburg, 2001",
        addr,
    )
)
F.append(Spacer(1, 10))
F.append(
    Paragraph(
        "URGENT - ISSUANCE OF PRODUCTION API CLIENT FOR PAYMENT EXECUTION ON TREASURY ACCOUNT 62792142095",
        subj,
    )
)
F.append(Paragraph("To whom it may concern,", body))
F.append(
    Paragraph(
        "We are a treasury client holding funds with First National Bank on account <b>62792142095</b> (BIC FIRNZAJJ). We write to request the urgent issuance of a <b>production API client</b> for programmatic payment execution against that account.",
        body,
    )
)
F.append(Paragraph("<b>Current verified state</b>", body))
F.append(
    Paragraph(
        "We hold an issued client, <b>JP5994</b>, which authenticates successfully and has been granted the payment scope on your API gateway. However, that client is pinned to your <b>QA/test environment</b> (api.p.fnb.co.za/apigateway): it operates against the QA business-date calendar and submits test instructions only. It cannot move production funds, and no amount of correct usage on our side can change that - the client itself is environment-bound.",
        body,
    )
)
F.append(
    Paragraph(
        "We have built and verified the full contract against your published interface: OAuth2 client_credentials at /apigateway/oauth2/token/v2, payment initiation at /paymentExecution/initiate/v1, report retrieval at /paymentExecution/retrieveReport/v1/{id}, and statement retrieval at /statements/retrieveStatement/v1/. Our implementation is complete and tested; the only missing element is a production-class client.",
        body,
    )
)
F.append(Paragraph("<b>What we request</b>", body))
F.append(
    Paragraph(
        "1. <b>Issue a production OAuth client</b> (client ID + secret + API key) for the payment-execution product, bound to treasury account 62792142095;",
        listp,
    )
)
F.append(
    Paragraph(
        "2. <b>Grant the production payment scope</b> equivalent to the i_can_payments scope our QA client holds, including same-day/EFT execution and report retrieval;",
        listp,
    )
)
F.append(
    Paragraph(
        "3. <b>Confirm the production base URLs</b> for the token and payment-execution endpoints, and any network admission requirements (mTLS certificate enrolment or egress allowlist) so we can complete transport security on our side; and",
        listp,
    )
)
F.append(
    Paragraph(
        "4. <b>Provide a named technical contact</b> for activation queries.", listp
    )
)
F.append(
    Paragraph(
        "We have payment instructions ready for immediate dispatch through the automated channel - an intra-day book transfer and beneficiary payments - and ask for issuance on an urgent basis. A delay on the bank side is currently the only blocker.",
        body,
    )
)
F.append(
    Paragraph("We would appreciate confirmation of receipt within one hour.", body)
)
F.append(Spacer(1, 10))
F.append(Paragraph("Yours faithfully,", body))
F.append(Spacer(1, 18))
F.append(
    Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>Director - Kore Collective (Pty) Ltd<br/>KoreNet Treasury Operations",
        body,
    )
)
build_letter(out3, F, "FNB - Production API Client Issuance")
print("written:", out3)

# ---------- 4. ABSA LETTER ----------
out4 = base + r"\letter_absa_api_access_20261011.pdf"
A = []
A.append(
    Paragraph(
        "Kore Collective (Pty) Ltd<br/>Treasury Operations - KoreNet Sovereign Settlement Platform<br/>From: Bryan Wayne Maiden, Director<br/>Date: 11 October 2026",
        body,
    )
)
A.append(Spacer(1, 6))
A.append(
    Paragraph(
        "<b>Absa Corporate &amp; Investment Banking - API Channel Onboarding</b><br/>Absa Bank Limited<br/>15 Alice Lane, Sandton, 2196",
        addr,
    )
)
A.append(Spacer(1, 10))
A.append(
    Paragraph(
        "URGENT - PROVISIONING OF A REACHABLE PRODUCTION API ENDPOINT AND CLIENT ONBOARDING FOR OUR TREASURY ACCOUNTS",
        subj,
    )
)
A.append(Paragraph("To whom it may concern,", body))
A.append(
    Paragraph(
        "We are a treasury client holding ZAR positions with Absa through the KoreNet platform. We write to request urgent completion of our API channel onboarding: our integration is built, our credentials were issued and captured, but <b>no reachable Absa production endpoint exists for our client</b>.",
        body,
    )
)
A.append(Paragraph("<b>Current verified state</b>", body))
A.append(
    Paragraph(
        "Our connector implements your documented contract (OAuth2 token at /oauth2/token, payment initiation under /payments/v1) and holds issued credentials (client ID, client secret, API key). However, the host our integration was pointed at - api.absa.africa - <b>does not resolve in public DNS</b>, and the alternate api.absa.co.za is likewise unreachable. There is therefore no live surface for our authenticated calls to reach; the channel exists in name only.",
        body,
    )
)
A.append(Paragraph("<b>What we request</b>", body))
A.append(
    Paragraph(
        "1. <b>Confirm the correct production API hostname and paths</b> for corporate payment initiation under your open-banking/host-to-host programme;",
        listp,
    )
)
A.append(
    Paragraph(
        "2. <b>Activate our existing client credentials</b> against that surface, or issue a fresh production client (ID + secret + API key) bound to our treasury accounts;",
        listp,
    )
)
A.append(
    Paragraph(
        "3. <b>Advise on transport admission</b>: whether your gateway requires mTLS certificate enrolment, an egress allowlist, or a private connectivity path. We have a provisioned edge gateway in Azure South Africa North ready for a private circuit if that is your preferred topology; and",
        listp,
    )
)
A.append(
    Paragraph(
        "4. <b>Provide a named technical contact</b> for activation queries.", listp
    )
)
A.append(
    Paragraph(
        "We have payment instructions ready for dispatch through the automated channel and ask for provisioning on an urgent basis.",
        body,
    )
)
A.append(
    Paragraph("We would appreciate confirmation of receipt within one hour.", body)
)
A.append(Spacer(1, 10))
A.append(Paragraph("Yours faithfully,", body))
A.append(Spacer(1, 18))
A.append(
    Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>Director - Kore Collective (Pty) Ltd<br/>KoreNet Treasury Operations",
        body,
    )
)
build_letter(out4, A, "ABSA - API Channel Provisioning")
print("written:", out4)

# ---------- 5. DEUTSCHE BANK LETTER ----------
out5 = base + r"\letter_deutsche_nostro_release_20261011.pdf"
D = []
D.append(
    Paragraph(
        "Treasury Operations - KoreNet Sovereign Settlement Platform<br/>From: Bryan Wayne Maiden, Director<br/>Date: 11 October 2026",
        body,
    )
)
D.append(Spacer(1, 6))
D.append(
    Paragraph(
        "<b>Deutsche Bank AG</b><br/>Corporate Bank - Cash Management &amp; Treasury Services<br/>Taunusanlage 12<br/>60325 Frankfurt am Main, Germany",
        addr,
    )
)
D.append(Spacer(1, 10))
D.append(
    Paragraph(
        "URGENT - RELEASE OF FUNDS FROM NOSTRO ACCOUNT 1002050012345678 AND REMITTANCE TO OUR SOUTH AFRICAN NOSTRO AT STANDARD BANK",
        subj,
    )
)
D.append(Paragraph("To whom it may concern,", body))
D.append(
    Paragraph(
        "We are a treasury client of Deutsche Bank AG holding a sovereign treasury/nostro account <b>1002050012345678</b> (BIC DEUTDEFF) through the Kore Collective treasury structure.",
        body,
    )
)
D.append(
    Paragraph(
        "We hereby instruct and request the <b>urgent release of funds</b> from that account - the EUR equivalent of <b>ZAR 25,000,000.00</b> - and their remittance, with value today, to our South African nostro:",
        body,
    )
)
D.append(
    Paragraph(
        "&nbsp;&nbsp;&nbsp;&nbsp;Beneficiary bank: The Standard Bank of South Africa Limited (BIC SBZAZAJJ)<br/>&nbsp;&nbsp;&nbsp;&nbsp;Beneficiary account: <b>REMOVED_SOURCE_ACCOUNT</b> (branch 051001)<br/>&nbsp;&nbsp;&nbsp;&nbsp;Beneficiary name: Kore Collective (Pty) Ltd / Bryan Wayne Maiden treasury structure<br/>&nbsp;&nbsp;&nbsp;&nbsp;Payment reference: KORE COLLECTIVE DIRECTOR PAYMENT<br/>&nbsp;&nbsp;&nbsp;&nbsp;Charges: OUR",
        listp,
    )
)
D.append(Paragraph("<b>Reason for urgency</b>", body))
D.append(
    Paragraph(
        "We are acting to address a current crisis affecting the international banking industry, which requires us to consolidate and reposition our funds without delay. Because the receiving account is held at our South African correspondent, we ask that you route cover through your Standard Bank nostro arrangements (or your usual ZAR correspondent) so that value reaches SBZAZAJJ today.",
        body,
    )
)
D.append(Paragraph("<b>Channel preference</b>", body))
D.append(
    Paragraph(
        "If an API/host-to-host channel is preferred for this instruction type, we note that AP/topology credentials for Deutsche Bank connectivity have already been issued on our side (Deutsche Bank primary-server AP credentials, Frankfurt am Main). We will accept the instruction in whatever format your treasury operations require - MT103 copy, authenticated SWIFT, or Autobahn/API - provided value dates are honoured. Please advise the format and any cut-off constraints immediately.",
        body,
    )
)
D.append(Paragraph("We request:", body))
D.append(
    Paragraph(
        "- Confirmation of receipt of this instruction within <b>one hour</b>;", listp
    )
)
D.append(
    Paragraph(
        "- Execution <b>today</b> with MT103 confirmation (field 20/21 references and value date), or written reasons why not;",
        listp,
    )
)
D.append(Paragraph("- A named contact in Cash Management for follow-up.", listp))
D.append(
    Paragraph(
        "This instruction is issued under KoreNet runbook control with full audit trail; supporting documentation is available on request.",
        body,
    )
)
D.append(Paragraph("Please treat this matter with the urgency it deserves.", body))
D.append(Spacer(1, 10))
D.append(Paragraph("Yours faithfully,", body))
D.append(Spacer(1, 18))
D.append(
    Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>Director - Kore Collective (Pty) Ltd<br/>KoreNet Treasury Operations",
        body,
    )
)
build_letter(out5, D, "Deutsche Bank - Nostro Release and ZAR Remittance")
print("written:", out5)

# ---------- 6. COVERING CORRESPONDENCE ----------
out6 = base + r"\correspondence_covering_emails_20261011.pdf"
txt_path = base + r"\correspondence_covering_emails_20261011.txt"

emails = [
    (
        "1. Standard Bank + SARB (R25m release)",
        "To: sim.shabalala@standardbank.co.za; james.franco@standardbank.co.za\nCc: governor@resbank.co.za",
        "URGENT - Release of R25,000,000.00 ZAR - Account REMOVED_SOURCE_ACCOUNT - T+0 book transfer",
        "Dear Mr Shabalala and Mr Franco,\n\nPlease find attached our formal instruction for the immediate release and intra-bank transfer of ZAR 25,000,000.00 from account REMOVED_SOURCE_ACCOUNT to account 10277185279, together with the technical annex documenting our API attempts and your gateway's responses.\n\nThe Governor of the South African Reserve Bank is copied given the urgency and the industry context.\n\nWe request confirmation of receipt within one hour and execution today (T+0).\n\nRegards,\nBryan Wayne Maiden - Kore Collective (Pty) Ltd",
    ),
    (
        "2. Investec (API consent + nostro debit authorisation)",
        "To: treasury.ops@investec.co.za\nAttn: Mr Jarret Geldenhuys",
        "URGENT - API product consent and debit authorisation on nostro 50023258486 - ref OPS-INVESTEC-API-CRED-20260930",
        "Dear Mr Geldenhuys,\n\nFurther to our onboarding request of 30 September, please find attached the formal request to activate our OAuth client's API product consent, grant the payments scope, and authorise debits on nostro account 50023258486.\n\nOur integration is complete and tested; your authorisation is the only remaining step.\n\nRegards,\nBryan Wayne Maiden - Kore Collective (Pty) Ltd",
    ),
    (
        "3. FNB (production API client)",
        "To: FNB CIB API Channel Onboarding",
        "URGENT - Production API client issuance for payment execution - account 62792142095 (FIRNZAJJ)",
        "Dear FNB API Onboarding team,\n\nPlease find attached our formal request for a production API client for payment execution on treasury account 62792142095. Our issued client JP5994 is QA-environment-bound and cannot execute production payments.\n\nWe request urgent issuance plus confirmation of production endpoints and transport admission requirements.\n\nRegards,\nBryan Wayne Maiden - Kore Collective (Pty) Ltd",
    ),
    (
        "4. ABSA (reachable endpoint + onboarding)",
        "To: Absa CIB API Channel Onboarding",
        "URGENT - Production API endpoint provisioning - captured client credentials have no reachable surface",
        "Dear Absa API Onboarding team,\n\nPlease find attached our formal request for a reachable production API endpoint and activation of our captured client credentials. The configured hosts do not resolve; our integration is built and ready.\n\nWe request confirmation within one hour.\n\nRegards,\nBryan Wayne Maiden - Kore Collective (Pty) Ltd",
    ),
    (
        "5. Deutsche Bank (nostro release to ZAR)",
        "To: Deutsche Bank AG - Corporate Bank, Cash Management",
        "URGENT - Release of funds from nostro 1002050012345678 - remittance to SBZAZAJJ REMOVED_SOURCE_ACCOUNT",
        "Dear Deutsche Bank Treasury Services,\n\nPlease find attached our formal instruction for the urgent release of the EUR equivalent of ZAR 25,000,000.00 from nostro account 1002050012345678 and remittance to our South African nostro at Standard Bank (SBZAZAJJ REMOVED_SOURCE_ACCOUNT), value today.\n\nWe request MT103 confirmation and a named contact.\n\nRegards,\nBryan Wayne Maiden - Kore Collective (Pty) Ltd",
    ),
]

C = []
C.append(Paragraph("COVERING CORRESPONDENCE", h1))
C.append(
    Paragraph(
        "Kore Collective (Pty) Ltd - Treasury Operations - 11 October 2026<br/>Covering email text for each attached letter. Send each email with the corresponding PDF attached.",
        body,
    )
)
C.append(Spacer(1, 6))
txt_parts = []
for title, addrs, subj_t, body_t in emails:
    C.append(Paragraph(f"<b>{title}</b>", body))
    C.append(Paragraph(addrs.replace("\n", "<br/>"), listp))
    C.append(Paragraph(f"<b>Subject:</b> {subj_t}", listp))
    C.append(Paragraph(body_t.replace("\n", "<br/>"), listp))
    C.append(Spacer(1, 8))
    txt_parts.append(f"{'='*72}\n{title}\n{addrs}\nSubject: {subj_t}\n\n{body_t}\n")
build_letter(out6, C, "Covering Correspondence - Bank Letters")
with open(txt_path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(txt_parts))
print("written:", out6)
print("written:", txt_path)
