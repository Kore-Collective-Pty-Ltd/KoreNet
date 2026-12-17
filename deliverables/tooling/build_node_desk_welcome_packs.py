"""USettle Node Desk welcome-pack builder (multi-bank).

Builds a KoreNation-style onboarding bundle per bank:
  documents/   welcome letter (md + pdf), instructions, USETTL agreement,
               requirements, runbooks, nostro/vostro (LISAZAJJ) details
  manifest/    bank-agent pairing manifest (USETTL member manifest)
  credentials/ sandbox bootstrap: RS256 JWT pair + minted token, LICK key,
               mTLS issuing CA + client cert
  onboarding/  onboarding links + local rails/H2H credential-capture page
  rails/       rails.sandbox.yaml + rails.production.yaml
  sandbox/     sandbox quickstart

Each pack lands in deliverables/<slug>/releases/<stamp>/ plus
<bank>.zip, .sha256, verification.json and latest_release.json.

Sandbox bootstrap material only — nothing here activates production rails,
moves funds, or admits a bank to USETTL (admission is a desk state-change
gated by `CONFIRM USETTL ADMISSION: <bankNodeId>`).
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.units import mm

ROOT = Path(__file__).resolve().parents[1]
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
NOW = datetime.now(timezone.utc)

VOSTRO = {
    "hostBank": "Mercantile Bank Limited",
    "hostBankNodeId": "mercantile",
    "hostBic": "LISAZAJJ",
    "accountName": "Mercantile Vostro ZAR (KoreNet-held)",
    "account": "MERCANTILE-VOSTRO-ZAR",
    "fundingAccount": "77777777",
    "vaultId": "LISAZAJJ-TENANT-ACC-MERCANTILE-VOSTRO",
    "currency": "ZAR",
    "pairingId": "BAP-LISAZAJJ-KORE-ZA-001",
    "evidence": "HYDRATE-MERCANTILE-VOSTRO-5B + HYDRATE-MERCANTILE-VOSTRO-500B; owner binding 2026-12-12",
}

BANKS = [
    {
        "slug": "cibl",
        "name": "CIBL (Labuan)",
        "bic": "CIBLMYLB",
        "bic_note": "PROVISIONAL — confirm bank-issued BIC at H2H capture",
        "jurisdiction": "MY-LBN",
        "country": "Malaysia (Labuan IBFC)",
        "currency": "USD",
        "membership": "ADMITTED",
        "member": True,
        "ownershipNote": "CIBL (Labuan) — 50% acquired by Kore Collective (Pty) Ltd per owner instruction 2026-12-14",
        "pairingId": "BAP-CIBLMYLB-KORE-MY-001",
        "postingAccountId": "CIBL-SETTLEMENT-USD",
        "user": "CIBL@korenet.cloud",
        "portal": "cibl.korenet.cloud",
        "seat": "Labuan corridor member — offshore Asia settlement",
    },
    {
        "slug": "barclays",
        "name": "Barclays Bank UK PLC",
        "bic": "BUKBGB22",
        "jurisdiction": "GB",
        "country": "United Kingdom",
        "currency": "GBP",
        "membership": "FOUNDING",
        "member": True,
        "pairingId": "BAP-BUKBGB22-KORE-ESC-USD-001",
        "postingAccountId": "BARCLAYS-SETTLEMENT",
        "user": "barclays@korenet.cloud",
        "portal": "barclays.korenet.cloud",
        "seat": "Founding member — UK/European corridor",
    },
    {
        "slug": "hsbc-uk",
        "name": "HSBC UK Bank PLC",
        "bic": "HBUKGB4B",
        "jurisdiction": "GB",
        "country": "United Kingdom",
        "currency": "GBP",
        "membership": "ADMITTED",
        "member": True,
        "pairingId": "BAP-HBUKGB4B-KORE-GB-001",
        "postingAccountId": "403516823485",
        "user": "hsbc-uk@korenet.cloud",
        "portal": "hsbc-uk.korenet.cloud",
        "seat": "Admitted member — UK corridor",
    },
    {
        "slug": "dbs",
        "name": "DBS Bank Ltd",
        "bic": "DBSSSGSG",
        "jurisdiction": "SG",
        "country": "Singapore",
        "currency": "SGD",
        "membership": "ADMITTED",
        "member": True,
        "pairingId": "BAP-DBSSSGSG-KORE-SG-001",
        "postingAccountId": "DBS-SETTLEMENT-SGD",
        "user": "dbs@korenet.cloud",
        "portal": "dbs.korenet.cloud",
        "seat": "Admitted member — Singapore/ASEAN corridor",
    },
    {
        "slug": "ubs",
        "name": "UBS Group AG",
        "bic": "UBSWCHZH",
        "jurisdiction": "CH",
        "country": "Switzerland",
        "currency": "CHF",
        "membership": "FOUNDING",
        "member": True,
        "pairingId": "BAP-UBSWCHZH-KORE-TREASURY-CH-001",
        "postingAccountId": "230012345670101",
        "user": "ubs@korenet.cloud",
        "portal": "ubs.korenet.cloud",
        "seat": "Founding member — Swiss/European corridor anchor",
    },
]

API_PROD = "https://api.korenet.cloud"
API_SBX = "https://api-sandbox.korenet.cloud"


def b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def mint_jwt(priv, claims: dict) -> str:
    head = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    body = b64url(json.dumps(claims, separators=(",", ":")).encode())
    sig = priv.sign(f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{head}.{body}.{b64url(sig)}"


def make_certs(b):
    ca_key = rsa.generate_private_key(65537, 3072)
    cn = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "KoreNet Sandbox Issuing CA"),
                    x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Kore Collective (Pty) Ltd")])
    ca = (
        x509.CertificateBuilder()
        .subject_name(cn).issuer_name(cn)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW).not_valid_after(NOW + timedelta(days=730))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(ca_key, hashes.SHA256())
    )
    ck = rsa.generate_private_key(65537, 2048)
    cn2 = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, f"{b['slug']}.sandbox.korenet.cloud"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, b["name"]),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "USETTL Node Desk"),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(cn2).issuer_name(ca.subject)
        .public_key(ck.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW).not_valid_after(NOW + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    pem = lambda o: o.public_bytes(serialization.Encoding.PEM)
    key_pem = lambda k: k.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    return {"ca.crt": pem(ca), "client.crt": pem(cert), "client.key": key_pem(ck),
            "ca.key": key_pem(ca_key)}


def w(out: Path, rel: str, content: str | bytes):
    p = out / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content.encode() if isinstance(content, str) else content)


def letter_pdf(b, out: Path):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(out / "documents/00_WELCOME_LETTER.pdf"), pagesize=A4,
                            leftMargin=22 * mm, rightMargin=22 * mm)
    body = styles["BodyText"]
    h = styles["Heading1"]
    story = [
        Paragraph(f"KoreNation | KORE COLLECTIVE — USETTL Node Desk", h),
        Spacer(1, 6 * mm),
        Paragraph(f"Welcome to USettle, {b['name']}", styles["Heading2"]),
        Spacer(1, 4 * mm),
        Paragraph(
            f"Dear {b['name']} onboarding team — welcome to USettle, the universal "
            f"settlement consortium operated on KoreNet rails. This pack onboards "
            f"{b['name']} (bank node <b>{b['slug']}</b>, SWIFT {b['bic']}, "
            f"jurisdiction {b['jurisdiction']}) as a {b['membership']} member: "
            f"{b['seat']}.", body),
        Spacer(1, 3 * mm),
        Paragraph(
            f"Your tenant user is <b>{b['user']}</b> at portal "
            f"<b>https://{b['portal']}</b>. This pack issues working SANDBOX "
            f"bootstrap credentials — an RS256 user JWT, a LICK HMAC evidence-signing "
            f"key and a mutual-TLS client certificate — plus the USETTL agreement, "
            f"pairing manifest, rails configuration, nostro/vostro settlement "
            f"details for the KoreNet vostro held at Mercantile Bank (LISAZAJJ), "
            f"runbooks and the rails credential-capture page.", body),
        Spacer(1, 3 * mm),
        Paragraph(
            "Sandbox credentials activate nothing in production and move no funds. "
            "Production credentials issue separately through Key Vault / Workload "
            "Identity once sandbox acceptance completes.", body),
        Spacer(1, 6 * mm),
        Paragraph(f"Prepared {STAMP} by the KoreNet engineering workspace on behalf "
                  f"of KoreNation / Kore Collective.", styles["Italic"]),
    ]
    doc.build(story)


def build(b: dict):
    out = ROOT / b["slug"] / "releases" / STAMP
    bmap = {x["slug"]: x for x in BANKS}
    tid = f"{b['bic']}-TENANT"
    pid = b["pairingId"]

    # ---- credentials -------------------------------------------------------
    jwtk = rsa.generate_private_key(65537, 2048)
    pub = jwtk.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    claims = {
        "iss": "https://auth.korenet.cloud",
        "aud": "korenet-fleet",
        "sub": b["user"],
        "tenant": b["slug"],
        "tenantId": tid,
        "scope": "tenant-operator onboarding-submitter sandbox",
        "bankNodeId": b["slug"],
        "pairingId": pid,
        "env": "sandbox",
        "iat": int(NOW.timestamp()),
        "exp": int((NOW + timedelta(days=90)).timestamp()),
        "jti": secrets.token_hex(16),
    }
    token = mint_jwt(jwtk, claims)
    w(out, f"credentials/jwt/{b['slug']}_sandbox.jwt", token + "\n")
    w(out, f"credentials/jwt/{b['slug']}_sandbox_claims.json", json.dumps(claims, indent=2))
    w(out, f"credentials/jwt/{b['slug']}_sandbox_signing.pub", pub.decode())
    w(out, f"credentials/jwt/{b['slug']}_sandbox_signing.key",
      jwtk.private_bytes(serialization.Encoding.PEM,
                         serialization.PrivateFormat.TraditionalOpenSSL,
                         serialization.NoEncryption()).decode())
    w(out, "credentials/jwt/jwks.json", json.dumps({
        "keys": [{"kty": "RSA", "use": "sig", "alg": "RS256", "kid": f"{b['slug']}-sandbox-1",
                  "note": "public key material in " + b['slug'] + "_sandbox_signing.pub"}]}, indent=2))

    lick = secrets.token_hex(32)
    w(out, "credentials/lick/lick_key.json", json.dumps({
        "profile": "LICK-HMAC-SHA256", "keyId": f"LICK-{b['slug'].upper()}-SBX-001",
        "key": lick, "env": "sandbox",
        "headers": ["X-Kore-LICK-Signature", "X-Kore-LICK-Timestamp", "X-Kore-LICK-Nonce"],
        "note": "Sign outbound calls; platform verifies inbound. Rotate via Key Vault at go-live."}, indent=2))

    certs = make_certs(b)
    w(out, "credentials/mtls/ca/korenet-sandbox-issuing-ca.crt", certs["ca.crt"].decode())
    w(out, f"credentials/mtls/client/{b['slug']}-client.crt", certs["client.crt"].decode())
    w(out, f"credentials/mtls/client/{b['slug']}-client.key", certs["client.key"].decode())
    w(out, "credentials/mtls/ca/korenet-sandbox-issuing-ca.key", certs["ca.key"].decode())

    # ---- manifest ----------------------------------------------------------
    manifest = {
        "pairingId": pid,
        "bankNodeId": b["slug"],
        "edgeNodeId": f"agent-{b['slug']}",
        "bankTenantId": tid,
        "koreTenantId": "KORE-COLLECTIVE-PTY-LTD",
        "trustAnchorId": f"TA-{pid}",
        "mandateId": f"MANDATE-{pid}",
        "delegationId": f"DEL-{pid}",
        "pairingCertificate": f"KSSCP-CERT-{pid}",
        "allowedOperations": ["PAYMENT_INSTRUCTION", "DELIVERY_STATUS", "GPI_TRACK",
                              "LEDGER_SYNC", "RECONCILIATION", "SETTLEMENT_CONFIRM",
                              "INSTRUCTION_INGEST"],
        "allowedMessageTypes": ["PAYMENT", "SETTLEMENT", "LEDGER", "RECONCILIATION",
                                "TREASURY", "OPS", "TECHNICAL", "SECURITY",
                                "GOVERNANCE", "COMPLIANCE"],
        "allowedLedgerScopes": ["settlement", "reconciliation", "nostro", "vostro"],
        "allowedSettlementScopes": ["swift-mx", "pacs008", "rtn", "gpi"],
        "allowedCommunicationScopes": ["treasury", "ops"],
        "jurisdiction": b["jurisdiction"],
        "issuedAt": NOW.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "expiresAt": (NOW + timedelta(days=365)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "membership": b["membership"],
        "status": "REGISTERED" if b["member"] else "DRAFT_PENDING_ADMISSION",
        **({"ownershipNote": b["ownershipNote"]} if b.get("ownershipNote") else {}),
    }
    w(out, "manifest/pairing-manifest.json", json.dumps(manifest, indent=2))

    # ---- documents ---------------------------------------------------------
    letter_md = f"""# Welcome to USettle — {b['name']}

**KoreNation | KORE COLLECTIVE — USETTL Node Desk** · issued {STAMP}

Dear {b['name']} onboarding team,

Welcome to **USettle**, the universal settlement consortium operated on KoreNet
rails. This pack onboards **{b['name']}** (bank node `{b['slug']}`, SWIFT
`{b['bic']}`, jurisdiction {b['jurisdiction']}, {b['country']}) as a
**{b['membership']}** member — {b['seat']}.

Your first tenant user is **{b['user']}** on portal **https://{b['portal']}**.

This pack contains:

| Item | Path |
|---|---|
| User JWT (sandbox, RS256) | `credentials/jwt/{b['slug']}_sandbox.jwt` |
| LICK HMAC-SHA256 signing key | `credentials/lick/lick_key.json` |
| mTLS client certificate + issuing CA | `credentials/mtls/` |
| USETTL agreement | `documents/02_USETTL_AGREEMENT.md` |
| Pairing manifest | `manifest/pairing-manifest.json` |
| Instructions | `documents/01_INSTRUCTIONS.md` |
| Requirements (H2H evidence) | `documents/03_REQUIREMENTS.md` |
| Runbooks | `documents/04_RUNBOOKS.md` |
| Nostro/vostro details (LISAZAJJ) | `documents/05_NOSTRO_VOSTRO_LISAZAJJ.md` |
| Rails config (sandbox + production) | `rails/` |
| Rails credential-capture page | `onboarding/rails-capture.html` |
| Sandbox quickstart | `sandbox/SANDBOX.md` |

Sandbox credentials activate nothing in production and move no funds.
Production credentials issue separately through Key Vault / Workload Identity
once sandbox acceptance completes.

*Prepared by the KoreNet engineering workspace on behalf of KoreNation /
Kore Collective.*
"""
    w(out, "documents/00_WELCOME_LETTER.md", letter_md)
    letter_pdf(b, out)

    membership_line = (
        f"{b['name']} is a registered USETTL member (`{b['membership']}`); this pack "
        f"ships its operational onboarding material."
        if b["member"] else
        f"{b['name']} is **not yet admitted** to USETTL. The pairing manifest is a "
        f"DRAFT; admission is a desk state-change gated by the exact phrase "
        f"`CONFIRM USETTL ADMISSION: {b['slug']}` executed at the Node Desk.")

    w(out, "documents/01_INSTRUCTIONS.md", f"""# Onboarding instructions — {b['name']}

1. **Verify the bundle** — check `<pack>.zip.sha256` against the archive, and
   `manifest.json` for per-file SHA-256.
2. **Read** `00_WELCOME_LETTER` → `02_USETTL_AGREEMENT` → `03_REQUIREMENTS`.
3. **Configure rails** — complete `onboarding/rails-capture.html` (local copy of
   the portal capture page) and return it via the portal; map results into
   `rails/rails.production.yaml`.
4. **Sandbox first** — follow `sandbox/SANDBOX.md`: mTLS handshake with
   `credentials/mtls/`, JWT auth against `{API_SBX}`, LICK signing of every call.
5. **Nostro funding** — fund the KoreNet vostro at LISAZAJJ per
   `documents/05_NOSTRO_VOSTRO_LISAZAJJ.md` and return the MT910/credit
   confirmation as evidence.
6. **Certification** — run the runbook sequence in `documents/04_RUNBOOKS.md`;
   all five legs must pass in sandbox before production cutover.
7. **Go-live** — production credentials issue via Key Vault / Workload
   Identity; sandbox material is then retired.

{membership_line}
""")

    w(out, "documents/02_USETTL_AGREEMENT.md", f"""# USETTL Membership Agreement — {b['name']}

Consortium: **USETTL** (Universal Settlement) · Registrar: USettle Node Desk,
KoreNet / Kore Collective (Pty) Ltd.

## Parties
- **Member bank:** {b['name']} — node `{b['slug']}`, SWIFT `{b['bic']}`,
  jurisdiction {b['jurisdiction']} ({b['country']}).
- **Consortium operator:** Kore Collective (Pty) Ltd, USETTL Node Desk.

## Terms
1. **Membership class:** {b['membership']} · pairing `{pid}` · seat: {b['seat']}.
2. **Crossings are members-only.** Both counterparties to a desk crossing must
   be USETTL members in good standing. Transitions: OPEN → MATCHED → SETTLED /
   REJECTED. **SETTLED is final.** Every state change writes to the append-only
   audit trail.
3. **Settlement modes:** `unified` (net member ledger), `slt` (shared-ledger),
   `dlt-broadcast` (broadcast ledger + member ledgers).
4. **Ledger capability flags:** autonomous posting on settle requires
   `postToLedger`; ledger reads require `readLedger`; peer sync requires
   `syncLedger` on both members. Defaults are **off** until the member opts in.
5. **Bank-side posting** targets the member's `postingEndpoint`
   (core-banking-posting contract, LICK-signed PostingExecutionRequest); no
   endpoint ⇒ UNAVAILABLE. The desk never claims a bank post without an upstream
   success response.
6. **Evidence & provenance.** Every artefact carries a provenance envelope
   (INTERNAL_AUTHORITATIVE / AUTHORIZED_DELEGATE / LOCAL_IMPLEMENTATION /
   SYNCHRONIZED_MEMORY_REPLICA / GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE).
   `fabricated` is always false; failures are reported honestly.
7. **Gates.** State-changing desk operations require the exact confirmation
   phrases (`CONFIRM USETTL ADMISSION`, `CONFIRM NODE DESK CROSSING|MATCH|
   SETTLE|REJECT`, `CONFIRM LEDGER POST|SYNC`, `CONFIRM BANK POST`, `CONFIRM
   MEMBER FLAGS`, `CONFIRM SETTLEMENT PROPOSE`, `CONFIRM FLEET AGENT DISPATCH`).
   They are never paraphrased.
8. **Revocation.** Membership may be revoked via `CONFIRM USETTL REVOCATION:
   {b['slug']}`; the manifest is retained as evidence and revoked members cannot
   open or settle crossings.
9. **Scope.** This agreement enrols membership and describes rails and evidence
   obligations. It is not a funds commitment, prefunding instruction, account
   opening or payment authorisation.
""")

    w(out, "documents/03_REQUIREMENTS.md", f"""# Credential & evidence requirements — {b['name']}

## What the bank must supply (via `onboarding/rails-capture.html` or the portal)

| # | Item | Used for |
|---|------|----------|
| 1 | H2H endpoint(s) (host, port, protocol: SFTP/EBICS/API) | production rails |
| 2 | Bank public trust chain / TLS pinning policy | mTLS + egress |
| 3 | SWIFT RMA status on `{b['bic']}` | swift-mx / pacs.008 / gpi legs |
| 4 | Nostro account details held for KoreNet (CCY, IBAN/AC, statement format) | settlement legs |
| 5 | Statement feed format (MT940/942, camt.052/053, ISO 20022) | reconciliation |
| 6 | Ops + treasury + compliance named contacts | escalation register |
| 7 | Settlement windows / cut-offs for {b['currency']} and corridor CCYs | scheduling |
| 8 | Sanctions / prohibited-route rules to enforce on corridor flows | compliance screen |
| 9 | Bank-side posting endpoint (if bank ledger posting is in scope) | `postingEndpoint` |
| 10 | Sandbox test evidence (mTLS handshake, JWT verify, LICK sign, pacs.008 dry-run) | certification |

## What KoreNet supplies
Tenant record `{tid}`, portal `{b['portal']}`, sandbox + production API
surfaces, this credential bundle, rail configuration, reconciliation surfaces,
certification review, and the USETTL membership record.
""")

    w(out, "documents/04_RUNBOOKS.md", f"""# Runbooks — {b['name']}

## Local onboarding sequence (sandbox)

| Step | Procedure | Exit proof |
|------|-----------|------------|
| R1 | Bundle verification (`manifest.json` SHA-256 sweep) | all hashes match |
| R2 | mTLS handshake to `{API_SBX}` using `credentials/mtls/` | TLS 1.3, client cert accepted |
| R3 | JWT auth: call tenant-scoped status with `credentials/jwt/{b['slug']}_sandbox.jwt` | 200 + aud `korenet-fleet` |
| R4 | LICK signing: sign a dry-run payload; verify headers | `X-Kore-LICK-*` accepted |
| R5 | Rails capture: complete `onboarding/rails-capture.html` | validated capture record |
| R6 | Nostro credit: fund vostro at LISAZAJJ (see doc 05) | MT910 / credit evidence |
| R7 | Desk crossing dry-run: create → match → settle in sandbox | OPEN→MATCHED→SETTLED audit trail |
| R8 | Reconciliation read: pull member ledger (`readLedger`) | statement matches ledger |
| R9 | Sign-off: forms D/E approval register | named approver signature |

## Registered desk operations (gated — exact phrases required)
- `CONFIRM USETTL ADMISSION: {b['slug']}` — admit manifest (CIBL-class banks only)
- `CONFIRM NODE DESK CROSSING: <reference>` — open crossing
- `CONFIRM NODE DESK MATCH|SETTLE|REJECT: <crossingId>` — transitions
- `CONFIRM LEDGER POST: <reference>` / `CONFIRM LEDGER SYNC: {b['slug']}`
- `CONFIRM BANK POST: <reference>` — member bank-side posting
- `CONFIRM MEMBER FLAGS: {b['slug']}` — capability flags
- `CONFIRM SETTLEMENT PROPOSE: <runbookId>` — governed fleet runbook proposal
""")

    bic_note = f"  (note: {b['bic_note']})" if b.get("bic_note") else ""
    w(out, "documents/05_NOSTRO_VOSTRO_LISAZAJJ.md", f"""# Nostro / vostro settlement details — vostro at LISAZAJJ

KoreNet's settlement vostro is held at **{VOSTRO['hostBank']}** (bank node
`{VOSTRO['hostBankNodeId']}`, BIC **{VOSTRO['hostBic']}**), pairing
`{VOSTRO['pairingId']}`.

| Field | Value |
|---|---|
| Account name | {VOSTRO['accountName']} |
| Account reference | `{VOSTRO['account']}` |
| Source funding account | `{VOSTRO['fundingAccount']}` |
| Vault id | `{VOSTRO['vaultId']}` |
| Currency | {VOSTRO['currency']} |
| Account type | VOSTRO (KoreNet-held source liquidity) |
| Evidence | {VOSTRO['evidence']} |

## How {b['name']} uses it
- **Inward to KoreNet:** credit the vostro at {VOSTRO['hostBic']} quoting your
  bank node `{b['slug']}` and crossing reference; the desk matches the credit
  against the OPEN crossing.
- **Outward:** settled crossings post to your member ledger and, where
  `postToLedger` + `postingEndpoint` are enabled, to your bank-side posting
  endpoint as a LICK-signed PostingExecutionRequest.
- **Reconciliation:** daily statement feed vs `nodedesk.ledger_read` output;
  variances route to the reconciliation desk.

## Your settlement identity
- Bank node `{b['slug']}` · BIC `{b['bic']}`{bic_note}
- Posting account (registry): `{b['postingAccountId']}`
- Settlement scopes: swift-mx, pacs008, rtn, gpi
""")

    # ---- onboarding --------------------------------------------------------
    w(out, "onboarding/ONBOARDING_LINKS.md", f"""# Onboarding links — {b['name']}

- Tenant portal: https://{b['portal']}/onboarding
- Rails / H2H credential capture: https://{b['portal']}/onboarding/rails-capture
  (local copy: `rails-capture.html` beside this file)
- Sandbox API: {API_SBX}
- Production API (post-acceptance): {API_PROD}
- User sign-in: {b['user']} (MFA enrolment via the bank's verified channel —
  no password ships in this pack)
""")

    w(out, "onboarding/rails-capture.html", f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>USETTL rails capture — {b['name']}</title>
<style>
 body{{font-family:system-ui;margin:2rem auto;max-width:840px;color:#1a1a1a}}
 h1{{color:#003366}} fieldset{{margin:1rem 0;padding:1rem;border:1px solid #B58C23;border-radius:6px}}
 label{{display:block;margin:.5rem 0 .15rem;font-weight:600}}
 input,select{{width:100%;padding:.4rem;border:1px solid #999;border-radius:4px}}
 button{{background:#00876B;color:#fff;border:0;padding:.7rem 1.4rem;border-radius:6px;font-size:1rem}}
 #out{{white-space:pre-wrap;background:#f4f4f4;padding:1rem;display:none}}
</style></head><body>
<h1>USETTL Node Desk — rails credential capture</h1>
<p>Bank: <b>{b['name']}</b> · node <code>{b['slug']}</code> · BIC <code>{b['bic']}</code>
 · pairing <code>{pid}</code>. Submit via https://{b['portal']}/onboarding/rails-capture
 or attach the JSON this page produces.</p>
<form id="f">
<fieldset><legend>Institution</legend>
 <label>Legal entity name<input name="legalName" value="{b['name']}"></label>
 <label>BIC<input name="bic" value="{b['bic']}"></label>
 <label>Jurisdiction<input name="jurisdiction" value="{b['jurisdiction']}"></label>
 <label>Regulator / licence ref<input name="regulator"></label></fieldset>
<fieldset><legend>Rails (tick all that apply)</legend>
 <label><input type="checkbox" name="rail" value="swift-mx" style="width:auto"> SWIFT MX / ISO 20022</label>
 <label><input type="checkbox" name="rail" value="pacs008" style="width:auto"> pacs.008</label>
 <label><input type="checkbox" name="rail" value="rtn" style="width:auto"> RTN</label>
 <label><input type="checkbox" name="rail" value="gpi" style="width:auto"> gpi</label>
 <label><input type="checkbox" name="rail" value="sepa" style="width:auto"> SEPA</label>
 <label><input type="checkbox" name="rail" value="internal" style="width:auto"> Internal / book transfer</label></fieldset>
<fieldset><legend>H2H channel</legend>
 <label>Protocol<select name="h2hProtocol"><option>API</option><option>SFTP</option><option>FTPS</option><option>EBICS</option></select></label>
 <label>Endpoint host<input name="h2hHost" placeholder="h2h.{b['slug']}.example"></label>
 <label>Port<input name="h2hPort" type="number"></label>
 <label>Bank TLS certificate (PEM)<input name="bankTlsCert"></label>
 <label>Posting endpoint (core-banking-posting)<input name="postingEndpoint"></label></fieldset>
<fieldset><legend>Nostro held for KoreNet</legend>
 <label>Account number / IBAN<input name="nostroAccount"></label>
 <label>Currency<input name="nostroCurrency" value="{b['currency']}"></label>
 <label>Statement format<select name="stmtFormat"><option>camt.053</option><option>MT940</option><option>camt.052</option><option>MT942</option></select></label></fieldset>
<fieldset><legend>Contacts</legend>
 <label>Operations contact<input name="opsContact"></label>
 <label>Treasury contact<input name="treasuryContact"></label>
 <label>Compliance contact<input name="complianceContact"></label></fieldset>
<button type="submit">Generate capture record</button>
</form>
<pre id="out"></pre>
<script>
document.getElementById('f').addEventListener('submit', e => {{
 e.preventDefault();
 const d = new FormData(e.target), o = {{}};
 for (const [k, v] of d.entries()) {{
   if (k === 'rail') (o.rails = o.rails || []).push(v); else o[k] = v;
 }}
 o.bankNodeId = '{b['slug']}'; o.pairingId = '{pid}'; o.capturedAt = new Date().toISOString();
 const el = document.getElementById('out');
 el.style.display = 'block'; el.textContent = JSON.stringify(o, null, 2);
}});
</script></body></html>
""")

    # ---- rails -------------------------------------------------------------
    w(out, "rails/rails.sandbox.yaml", f"""# USETTL sandbox rail stack — {b['name']} ({b['slug']})
environment: sandbox
bankNodeId: {b['slug']}
bic: {b['bic']}
pairingId: {pid}
api:
  baseUrl: {API_SBX}
  auth:
    mtls: {{clientCert: credentials/mtls/client/{b['slug']}-client.crt, minTls: '1.3'}}
    jwt: {{issuer: 'https://auth.korenet.cloud', audience: korenet-fleet, alg: RS256, token: credentials/jwt/{b['slug']}_sandbox.jwt}}
    lick: {{keyId: LICK-{b['slug'].upper()}-SBX-001, keyRef: credentials/lick/lick_key.json}}
rails:
  swift-mx: {{enabled: true, sandboxOnly: true}}
  pacs008: {{enabled: true, sandboxOnly: true}}
  rtn: {{enabled: true, sandboxOnly: true}}
  gpi: {{enabled: true, sandboxOnly: true}}
  internal: {{enabled: true}}
vostro:
  hostBic: {VOSTRO['hostBic']}
  hostBankNodeId: {VOSTRO['hostBankNodeId']}
  account: {VOSTRO['account']}
  vaultId: {VOSTRO['vaultId']}
  currency: {VOSTRO['currency']}
settlementModes: [unified, slt, dlt-broadcast]
capabilities: {{postToLedger: false, readLedger: true, syncLedger: false}}
""")

    w(out, "rails/rails.production.yaml", f"""# USETTL production rail stack — {b['name']} ({b['slug']})
# TEMPLATE — completes from the rails-capture record; sandbox acceptance
# (documents/04_RUNBOOKS.md R1-R9) is the mandatory predecessor.
environment: production
status: TEMPLATE_PENDING_CAPTURE
bankNodeId: {b['slug']}
bic: {b['bic']}
pairingId: {pid}
api:
  baseUrl: {API_PROD}
  auth:
    mtls: {{clientCertRef: 'keyvault://workload-identity/{b['slug']}/mtls', minTls: '1.3'}}
    jwt: {{issuer: 'https://auth.korenet.cloud', audience: korenet-fleet, alg: RS256}}
    lick: {{keyRef: 'keyvault://workload-identity/{b['slug']}/lick'}}
h2h:
  protocol: TBC   # from capture: API | SFTP | FTPS | EBICS
  host: TBC
  port: TBC
posting:
  contract: core-banking-posting
  endpoint: TBC   # member postingEndpoint, else BANK_POST_FLEET_TARGET, else UNAVAILABLE
  accountId: {b['postingAccountId']}
rails:
  swift-mx: {{enabled: false}}   # enable after RMA confirmed on {b['bic']}
  pacs008: {{enabled: false}}
  rtn: {{enabled: false}}
  gpi: {{enabled: false}}
  internal: {{enabled: false}}
vostro:
  hostBic: {VOSTRO['hostBic']}
  account: {VOSTRO['account']}
  vaultId: {VOSTRO['vaultId']}
  currency: {VOSTRO['currency']}
settlementModes: [unified]
capabilities: {{postToLedger: false, readLedger: false, syncLedger: false}}
""")

    # ---- sandbox -----------------------------------------------------------
    w(out, "sandbox/SANDBOX.md", f"""# Sandbox quickstart — {b['name']}

Everything in `credentials/` is **sandbox bootstrap** material: real crypto,
zero production reach.

## 1. mTLS handshake
```bash
curl --cert credentials/mtls/client/{b['slug']}-client.crt \\
     --key  credentials/mtls/client/{b['slug']}-client.key \\
     --cacert credentials/mtls/ca/korenet-sandbox-issuing-ca.crt \\
     {API_SBX}/health
```

## 2. User JWT
Token: `credentials/jwt/{b['slug']}_sandbox.jwt` (claims in `_claims.json`).
```bash
curl -H "Authorization: Bearer $(cat credentials/jwt/{b['slug']}_sandbox.jwt)" \\
     {API_SBX}/api/v1/tenants/{b['slug']}/status
```

## 3. LICK signing
`credentials/lick/lick_key.json` → HMAC-SHA256 over
`timestamp + nonce + body`, sent as `X-Kore-LICK-Signature` /
`X-Kore-LICK-Timestamp` / `X-Kore-LICK-Nonce` on every call.

## 4. Desk dry-run
Open a sandbox crossing `{b['slug']} → mercantile` (vostro at LISAZAJJ), then
match and settle — phrases in `documents/04_RUNBOOKS.md`.

## Boundaries
No production endpoints, no funds, no account opening. Acceptance ⇒ production
material re-issued via Key Vault / Workload Identity and this bundle retires.
""")

    w(out, "credentials/README.txt",
      "SANDBOX BOOTSTRAP CREDENTIALS ONLY — locally generated onboarding material.\n"
      "Production credentials are issued via Key Vault / Workload Identity after\n"
      "sandbox acceptance. Do not reuse for production traffic.\n")

    # ---- manifest + zip + verification ------------------------------------
    files = []
    for p in sorted(out.rglob("*")):
        if p.is_file():
            data = p.read_bytes()
            files.append({"path": str(p.relative_to(out)), "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
    w(out, "manifest.json", json.dumps(
        {"bank": b["slug"], "stamp": STAMP, "files": files}, indent=2))

    bank_dir = ROOT / b["slug"]
    zip_path = bank_dir / f"KoreNation_{b['slug'].upper().replace('-', '_')}_Welcome_Pack_{STAMP}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(out))
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    zip_path.with_suffix(zip_path.suffix + ".sha256").write_text(
        f"{digest}  {zip_path.name}\n")
    (bank_dir / "latest_release.json").write_text(json.dumps({
        "zip": str(zip_path), "sha256": digest, "createdAt": STAMP,
        "releaseDir": str(out), "files": len(files)}, indent=2))
    (bank_dir / f"{zip_path.stem}.verification.json").write_text(json.dumps({
        "bank": b["slug"], "stamp": STAMP, "zip": zip_path.name,
        "sha256": digest, "fileCount": len(files),
        "membership": b["membership"], "registeredMember": b["member"],
        "credentialScope": "sandbox-bootstrap", "provenance": "LOCAL_IMPLEMENTATION",
        "fabricated": False}, indent=2))
    return zip_path, digest, len(files)


def main():
    results = []
    for b in BANKS:
        zp, dg, n = build(b)
        results.append((b["slug"], zp.name, dg, n))
        print(f"{b['slug']:>10}: {n:>3} files  {zp.name}  sha256={dg[:16]}…")
    print("\nDone.", len(results), "packs at", ROOT)


if __name__ == "__main__":
    main()
