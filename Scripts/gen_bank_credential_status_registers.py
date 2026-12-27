"""Generate per-bank "Missing Credentials / Bank Actions Required" registers.

One PDF per bank with KoreNet nostro/account presence (config/accounts/*.yaml)
plus SARB. Each register lists the bank's KoreNet account references, rail /
connector status, Key Vault credential inventory status (SET / PLACEHOLDER /
MISSING — values never appear), retest findings where probed, and the concrete
bank-side actions required before payments can genuinely settle.

Advisory drafting only — no secrets, no payment instructions.
"""

import glob
import json
import os
import re
from datetime import datetime, timezone

import yaml
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER_IMG = os.path.join(ROOT, "assets", "letterhead", "header_with_logo.png")
FOOTER_IMG = os.path.join(ROOT, "assets", "letterhead", "footer_with_logo.png")
SIGNATURE_IMG = os.path.join(ROOT, "assets", "signatures", "bw_maiden_signature.png")
ACCOUNTS_DIR = os.path.join(ROOT, "config", "accounts")
KV_STATUS_FILE = os.path.join(os.environ.get("TEMP", "/tmp"), "bankkvstatus.json")

NOW = datetime.now(timezone.utc)
TS = NOW.strftime("%Y%m%d_%H%M%S")

# Bank -> KV secret prefixes that carry its rail credentials.
BANK_KV_PREFIXES = {
    "ABSAZAJJ": ["ABSA-", "SWIFT-ABSA"],
    "CABLZAJJ": ["CAPITEC"],
    "FIRNZAJJ": ["FNB-", "fnb-", "PAYSHAP"],
    "NEDSZAJJ": ["NEDBANK-", "nedbank-"],
    "IVESZAJJ": ["investec-", "INVESTEC"],
    "IVESZAJJXXX": ["investec-", "INVESTEC"],
    "SBZAZAJJ": ["STANDARD-BANK", "STANDARD_BANK", "SWIFT-STANDARD"],
    "CBZAZAJJ": ["TYME-BANK", "TYME_BANK"],
    "ZERMZAJJ": ["BANK-ZERO", "BANK_ZERO"],
    "SANLZAJJ": ["STANLIB"],
    "CITIUS33": ["CITIBANK", "CITI-"],
    "BARCGB22": ["BARCLAYS"],
    "BOFAUS3N": ["BOFA", "BANK-OF-AMERICA"],
    "CHASUS33": ["JPM", "JPMORGAN"],
    "HBUKGB4B": ["HSBC"],
    "DEUTDEFF": ["DEUTSCHE"],
    "DBSSSGSG": ["DBS"],
    "BNPAFRPP": ["BNP"],
    "BSCHESMM": ["SANTANDER"],
    "SOGEFRPP": ["SOCGEN", "SOCIETE"],
    "UNCRITMM": ["UNICREDIT"],
    "UBSWCHZH": ["UBS"],
    "CRESCHZZ": ["CREDIT-SUISSE"],
    "RABONL2U": ["RABO", "RABOBANK"],
    "IRVTUS3N": ["BNY", "MELLON"],
    "GSCMUS33": ["GOLDMAN"],
    "MSNYUS33": ["MORGAN-STANLEY"],
    "WFBIUS6S": ["WELLS"],
    "TRUSUS33": ["TRUIST"],
    "LOYDGB2L": ["LOYD", "LLOYDS"],
    "CTBAAU2S": ["COMMONWEALTH"],
    "ANZBAU3M": ["ANZ"],
    "EBILAEADXXX": ["EMIRATES", "EBIL"],
    "NBOKKWKW": ["NBK"],
    "QNBAQAQA": ["QNB"],
    "MHCBJPJT": ["MIZUHO"],
    "BOTKJPJT": ["MUFG"],
    "ICBKCNBJ": ["ICBC"],
    "BKCHCNBJ": ["BANK-OF-CHINA"],
    "TUBDDEDD": ["HSBC"],
    "TRWIGB2L": ["WISE"],
    "REVOGB21": ["REVOLUT"],
    "ABNANL2A": ["ABN-AMRO", "ABN_AMRO"],
    "ZKBKCHZZ": ["ZURICH", "KANTONAL"],
    "INGBNL2A": ["ING"],
    "ROYCAT2": ["RBC"],
    "TDOMCATTTOR": ["TD-BANK", "TDOM"],
}

# Retest / probe findings per bank (2026-12-15 live probes).
FINDINGS = {
    "IVESZAJJ": (
        "OAuth client-credentials handshake SUCCEEDS from external networks "
        "(token issued, scope 'accounts'), but every /za/pb/v1 API call returns "
        "401 — the x-api-key on file is unentitled. From the AKS cluster egress "
        "IP 135.237.67.215 the token endpoint itself returns HTTP 403 — the "
        "cluster IP is not allowlisted."
    ),
    "SBZAZAJJ": (
        "OAuth call to openbanking.standardbank.co.za/as/token.oauth2 is "
        "rejected at the bank edge with Cloudflare error 1010 before auth is "
        "evaluated — server-to-server traffic is bot-blocked. "
        "identity.standardbank.co.za and api.standardbank.co.za do not resolve; "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
        "the live host is openbanking.standardbank.co.za."
    ),
    "FIRNZAJJ": (
        "api.p.fnb.co.za resolves but resets the connection on the "
        "client-credentials call; staged FNB-CLIENT-ID/SECRET are placeholder "
        "values, not issued material."
    ),
    "ABSAZAJJ": (
        "api.absa.africa resolves but resets the connection during the OAuth "
        "handshake; staged ABSA credentials are placeholders."
    ),
    "NEDSZAJJ": (
        "api.nedbank.co.za resolves but /oauth2/token returns 404 — the token "
        "path in our configuration is wrong; staged credentials are placeholders."
    ),
    "CABLZAJJ": (
        "api.capitecbank.co.za does not resolve (NXDOMAIN). All CAPITEC-H2H-* "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
        "secrets are REPLACE_ME placeholders; CAPITEC-H2H-API-BASE-URL is "
        "PENDING_BANK_SUPPLIED_ENDPOINT. Per docs/banking-rails/"
        "capitec-settlement-provisioning.md the rail is software-ready but NOT "
        "bank-authorized."
    ),
    "CBZAZAJJ": (
        "api.tymebank.co.za does not resolve (NXDOMAIN); no live API endpoint "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
        "reachable for credential testing."
    ),
    "ZERMZAJJ": (
        "api.bankzero.co.za does not resolve (NXDOMAIN); no live API endpoint "  # NXDOMAIN/unreachable record; bank-endpoint-guard: documentation-only
        "reachable for credential testing."
    ),
    "SANLZAJJ": (
        "Stanlib is an asset manager, not a transactional bank; no payment "
        "rail endpoint exists. Settlement likely runs via custodian banks — "
        "channel confirmation needed."
    ),
    "CITIUS33": (
        "api.citi.com token endpoint returned HTTP 503 during probing; "
        "CITIBANK-API-KEY is set but mTLS superadmin certificate material is "
        "not loaded in the connector."
    ),
}

GENERIC_ACTIONS = [
    "Issue production API credentials for the approved channel "
    "(OAuth2 client_id/client_secret and/or api_key) through your secure "
    "credential channel — never over ordinary email.",
    "Publish the correct production base URL, token endpoint and API "
    "version for payment initiation and account reporting.",
    "Confirm transport security requirements: mTLS client certificate "
    "(QWAC/OBWAC or bank-issued), IP allowlisting of our egress "
    "135.237.67.215, or trusted-topology admission.",
    "Enable payment-initiation scopes on the credential (payments "
    "initiate/status, accounts, transactions) for the KoreNet integration "
    "profile.",
    "Provide payment-status and inward-credit callbacks (pacs.002 / "
    "pain.002 / camt.054 / MT910-class advice or webhook) keyed by UETR "
    "or end-to-end id.",
    "Provide a statement/ledger feed (camt.053 / MT940 or API equivalent) "
    "for nostro reconciliation.",
    "Supply sandbox/certification access and a named technical onboarding "
    "contact before production enablement.",
]

EXTRA_ACTIONS = {
    "IVESZAJJ": [
        "Issue a valid, entitled x-api-key paired to our client_id for the "
        "Investec Open API (za/pb/v1) — the current key returns 401 on all "
        "endpoints.",
        "Allowlist KoreNet cluster egress IP 135.237.67.215 on "
        "openapi.investec.com — the token endpoint currently returns HTTP "
        "403 to our cluster.",
        "Confirm in writing whether nostro account 50023258486 is served by "
        "the Programmable Banking paymultiple endpoint, or whether payments "
        "must route via your corporate host-to-host/API channel — and if so "
        "provide that channel's endpoint, security model and credential "
        "issuance process.",
        "Confirm paymultiple accepts ad-hoc beneficiaryList entries or "
        "provide the beneficiary-onboarding procedure.",
        "Provide transaction limits, SAMOS/RTC routing behaviour for "
        "R-millions ZAR payments, and value-date/cutoff rules.",
    ],
    "SBZAZAJJ": [
        "Remove the Cloudflare/bot-management block (error 1010) on "
        "openbanking.standardbank.co.za/as/token.oauth2 for server-to-server "
        "client-credentials traffic, or provide the approved server-side "
        "token endpoint.",
        "Confirm the correct OAuth2 grant type for corporate payment "
        "initiation and issue client_id/client_secret with payment scopes.",
        "Issue the x-api-key for the SB API gateway and confirm whether "
        "mTLS client certificate or CF-Access service token is required.",
        "Provide SAMOS RTGS / RTC / PayShap endpoint documentation, limits "
        "and cutoffs.",
    ],
    "CABLZAJJ": [
        "Issue production Open Banking / Business API credentials "
        "(client_id, client_secret, api_key) — every CAPITEC-* secret is "
        "currently REPLACE_ME.",
        "Publish the H2H endpoint (API base URL + auth/token URL) in the "
        "onboarding pack and confirm which rail KoreNet is admitted to.",
        "Provide transport security: bank-issued client certificate "
        "(base64 PKCS#12) or trusted-topology admission (KoreNet ASN + "
        "your topology reference).",
        "Enrol and whitelist the debit accounts for outbound payments; "
        "confirm beneficiary rules and PayShap proxy/CoP enrolment if "
        "used.",
    ],
    "SARBZAJP": [
        "Confirm the correct SAMOS access route for a non-bank technology "
        "platform: participation via a SARB-approved settlement bank or a "
        "licensed settlement-agent arrangement.",
        "Provide the SAMOS RTGS functional and message specifications for "
        "our participation type (formats, cut-offs, liquidity-saving "
        "mechanisms, queue management).",
        "Specify intraday liquidity / settlement funding requirements for "
        "RTGS origination and receipt.",
        "Provide RTGS reporting, reconciliation and audit evidence specs "
        "(SAMOS statements, status advice).",
        "Confirm the regulatory category under which Kore Collective Pty "
        "Ltd may intermediate or observe SAMOS-settled flows, and any "
        "settlement-finality certification required.",
    ],
}


def load_banks():
    """Bank code -> {name, bic, accounts[], file} from config/accounts yamls."""
    banks = {}
    for f in sorted(glob.glob(os.path.join(ACCOUNTS_DIR, "*.yaml"))):
        base = os.path.basename(f)
        if base.startswith("_"):
            continue
        try:
            d = yaml.safe_load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        bic = d.get("swiftCode") or d.get("bic") or ""
        name = d.get("bankName") or d.get("name") or base[:-5]
        accts = []
        for a in d.get("accounts") or []:
            if isinstance(a, dict) and a.get("accountNumber"):
                accts.append(
                    f"{a.get('role','')}: {a.get('accountNumber')} "
                    f"({a.get('accountClass','')})".strip()
                )
        for cl in d.get("creditLines") or []:
            if isinstance(cl, dict) and cl.get("accountNumber"):
                accts.append(
                    f"credit line {cl.get('creditLineAmount','')}: "
                    f"{cl.get('accountNumber')}"
                )
        key = bic or base[:-5].upper().replace("-", "_")
        banks[key] = {
            "name": name,
            "bic": bic,
            "file": base,
            "accounts": list(dict.fromkeys(accts))[:12],
        }
    return banks


def kv_for_bank(bic, status):
    prefixes = BANK_KV_PREFIXES.get(bic) or BANK_KV_PREFIXES.get(bic[:8]) or []
    if not prefixes:
        # fallback: bank code name match
        code = re.sub(r"[^A-Z]", "", bic)
        prefixes = [code[:8]] if code else []
    hits = []
    for name, st in status.items():
        un = name.upper()
        if any(
            un.startswith(p.upper()) or un.upper().find(p.upper()) == 0
            for p in prefixes
        ):
            hits.append((name, st))
    # de-dup
    seen = {}
    for n, s in hits:
        seen[n] = s
    return sorted(seen.items())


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


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build(bank_key, info, kv_hits, out_root):
    bic = info["bic"] or bank_key
    folder = re.sub(r"[^A-Za-z0-9]+", "_", info["name"])[:60]
    out_dir = os.path.join(
        out_root,
        (
            "AFRICA/South Africa (ZA)"
            if bic.endswith("AJJ") or bic == "SARBZAJP"
            else "GLOBAL"
        ),
        folder,
        "credential_status",
    )
    # keep SA banks under the ZA tree like the letters
    if (
        bic.endswith("AJJ")
        or bic == "SARBZAJP"
        or bic[:4]
        in (
            "FIRN",
            "SBZA",
            "ABSA",
            "NEDS",
            "IVES",
            "CABL",
            "CBZA",
            "ZERM",
            "SANL",
        )
    ):
        out_dir = os.path.join(
            out_root, "AFRICA/South Africa (ZA)", folder, "credential_status"
        )
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(out_dir, f"{bic}_Missing_Credentials_Bank_Actions_{TS}.pdf")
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
    story.append(
        Paragraph(
            f"<b>{esc(info['name'])}</b><br/>Credential &amp; bank-actions "
            f"register<br/>SWIFT/BIC: <b>{esc(bic)}</b><br/>"
            f"KoreNet source file: {esc(info['file'])}",
            body,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "<b>Subject: Missing credentials and bank-side actions required "
            "before KoreNet payments can settle on your rail</b>",
            body,
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "This register lists, per institution, the credential material and "
            "bank-side enablement still outstanding before a KoreNet payment can "
            "genuinely leave our ledger and settle on the real bank rail. It is "
            "compiled from the 2026-12-15 live rail retest, Key Vault inventory "
            "(values never reproduced — status only) and connector configuration "
            "review. It authorizes nothing and contains no secrets.",
            body,
        )
    )

    if info["accounts"]:
        story.append(Paragraph("<b>KoreNet accounts on file</b>", st["section"]))
        for a in info["accounts"]:
            story.append(Paragraph(f"- {esc(a)}", item))

    finding = FINDINGS.get(bic) or FINDINGS.get(bic[:8]) or FINDINGS.get(bic[:11])
    if finding:
        story.append(Paragraph("<b>Retest finding (2026-12-15)</b>", st["section"]))
        story.append(Paragraph(esc(finding), body))

    story.append(
        Paragraph("<b>Credential inventory (Key Vault status)</b>", st["section"])
    )
    if kv_hits:
        rows = [["Secret", "Status"]]
        for n, s in kv_hits:
            rows.append([n, s])
        tbl = Table(rows, colWidths=[95 * mm, 35 * mm], hAlign="LEFT")
        tbl.setStyle(
            TableStyle(
                [
                    ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a1a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f4f4f4")],
                    ),
                ]
            )
        )
        story.append(tbl)
        n_set = sum(1 for _, s in kv_hits if s == "SET")
        story.append(
            Paragraph(
                f"{n_set} of {len(kv_hits)} inventoried secrets populated; "
                "PLACEHOLDER/MISSING values are bank-issuance blockers, not "
                "KoreNet configuration gaps.",
                body,
            )
        )
    else:
        story.append(
            Paragraph(
                "No bank-scoped credential secrets found in Key Vault for this "
                "institution — credentials must be requested from the bank.",
                body,
            )
        )

    actions = list(EXTRA_ACTIONS.get(bic) or EXTRA_ACTIONS.get(bic[:8]) or [])
    actions += GENERIC_ACTIONS
    story.append(Paragraph("<b>Bank actions needed</b>", st["section"]))
    for i, txt in enumerate(dict.fromkeys(actions), 1):
        story.append(Paragraph(f"{i}. {esc(txt)}", item))

    story.append(Paragraph("<b>Acceptance boundary</b>", st["section"]))
    story.append(
        Paragraph(
            "This register is an evidence record only. Credential issuance "
            "through the bank's approved secure channel is the enablement step; "
            "KoreNet completes mutual authentication and certification testing "
            "before any production payment is instructed. KoreNet marks a "
            "payment settled only on bank-originated evidence — never on its "
            "own instruction record.",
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
    return fp


def main():
    out_root = os.path.join(ROOT, "bank_edge_docs_all")
    banks = load_banks()
    status = {}
    if os.path.isfile(KV_STATUS_FILE):
        status = json.load(open(KV_STATUS_FILE))
    # add SARB pseudo-bank
    banks["SARBZAJP"] = {
        "name": "South African Reserve Bank",
        "bic": "SARBZAJP",
        "file": "(none — central bank)",
        "accounts": [],
    }
    written = []
    for key, info in banks.items():
        bic = info["bic"] or key
        kv_hits = kv_for_bank(bic, status)
        try:
            written.append(build(key, info, kv_hits, out_root))
        except Exception as e:
            print(f"  !! {key}: {e}")
    print(f"\n{len(written)} credential-status registers written.")


if __name__ == "__main__":
    main()
