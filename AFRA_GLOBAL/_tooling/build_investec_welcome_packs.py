"""Investec-33 client welcome letters + online-banking/API credentials.

One branded PDF per BankAccountPairing row from the corrected 33-account
register (deliverables/vaults/2026-09-28/bank_account_pairings_investec_33.sql),
plus a credentials manifest binding each letter to the real BankConsents
record created in korenet_fabric.

The credentials are KoreNet client-portal one-time credentials for the
online-banking/API access activated on the pairing -- they are NOT Investec
bank credentials and the letters say so. Temporary passwords must be rotated
on first login; the manifest holds SHA-256 fingerprints only.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import string
from pathlib import Path

import build_csrb_disbursement_letters as csrb
import build_investec_jv_binder as inv
from reportlab.lib.colors import HexColor

REPO = inv.REPO
OUT = REPO / "deliverables/vaults/2026-09-28/investec-welcome-packs"
WIDTH, HEIGHT = inv.WIDTH, inv.HEIGHT
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = (
    inv.NAVY,
    inv.GREEN,
    inv.FOREST,
    inv.GOLD,
    inv.INK,
    inv.WHITE,
    inv.PAPER,
)

SQL = REPO / "deliverables/vaults/2026-09-28/bank_account_pairings_investec_33.sql"
FAB = (
    REPO
    / "deliverables/vaults/2026-09-28/investec33_clientfacing_online_api_fabric.sql"
)
CORP = (
    REPO
    / "deliverables/vaults/2026-09-28/kore_collective_corporate_investec_fabric.sql"
)
CORP_ZA = (
    REPO
    / "deliverables/vaults/2026-09-28/kore_collective_corporate_investec_za_fabric.sql"
)
DOC_DATE = "28 SEP 2026"
CORP_HOLDER = "Kore Collective (Pty) Ltd"

NAMES = {
    "alexander-sklar": "Alexander Sklar",
    "bryan-maiden": "Bryan Maiden",
    "christiaan-sklar": "Christiaan Sklar",
    "corne-kotze": "Corne Kotze",
    "corne-tonder": "Corne Tonder",
    "cornelius-hlatswayo": "Cornelius Hlatswayo",
    "david-ford": "David Ford",
    "dr-coangae": "Dr Coangae",
    "elise-tshilumba": "Elise Tshilumba",
    "erica-swart": "Erica Swart",
    "eugene-joubert": "Eugene Joubert",
    "francis-heerden": "Francis van Heerden",
    "francis-van-heerden": "Francis van Heerden",
    "jethro-rombwa": "Jethro Rombwa",
    "jonathan-gumbi": "Jonathan Gumbi",
    "kate-maiden": "Kate Maiden",
    "luke-maiden": "Luke Maiden",
    "lwandisa-majali": "Lwandisa Majali",
    "marjorie-bingham": "Marjorie Bingham",
    "philip-jr": "Philip Jr",
    "philip-smith": "Philip Smith",
    "philip-snr": "Philip Snr",
    "promise-ncube": "Promise Ncube",
    "stephen-senkubuge": "Stephen Senkubuge",
    "thabiso-mokoena": "Thabiso Mokoena",
    "wyatt-milton": "Wyatt Milton",
    "zaheer-sheikh": "Zaheer Sheikh",
    "zelmarie-botha": "Zelmarie Botha",
}
JURIS = {
    "NETHERLANDS": ("EUR", "Netherlands", "NL"),
    "SOUTH_AFRICA": ("ZAR", "South Africa", "ZA"),
    "UNITED_KINGDOM": ("GBP", "United Kingdom", "GB"),
}


def _flds(r: str) -> list[str]:
    return [x.strip().strip("'") for x in re.split(r",(?=(?:[^']*'[^']*')*[^']*$)", r)]


def load_pairings() -> list[dict]:
    """PAIR-* row from each applied script. Rows may appear as VALUES tuples
    or bare SELECT lists; both share the BankAccountPairings column order."""
    out, seen = [], set()
    for path in (SQL, CORP, CORP_ZA):
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            i = line.find("'PAIR-")
            if i < 0 or line.count(",") < 15:
                continue
            f = _flds(line[i:].rstrip(");, \t"))
            if len(f) < 17 or not re.fullmatch(r"PAIR-[0-9A-F]+", f[0]) or f[0] in seen:
                continue
            seen.add(f[0])
            corp = f[1].startswith("VAULT-KORE-TREASURY")
            out.append(
                {
                    "id": f[0],
                    "vault": f[1],
                    "bank": f[2],
                    "bic": f[3],
                    "iban": f[5],
                    "acct": f[6],
                    "signers": f[7],
                    "juris": f[8],
                    "nostro_ref": f[16].replace("::timestamp", ""),
                    "corporate": corp,
                }
            )
    return out


def load_consents() -> dict:
    """account_number -> consent uuid, from all applied fabric scripts."""
    out = {}
    # investec33 consents: VALUES tuples ('<uuid>','<user>','<acct>','<bank>','<bic>')
    for cid, _u, acct in re.findall(
        r"\('([0-9a-f-]{36})','([^']+)','(\d+)','[^']*','[^']*'\)", FAB.read_text()
    ):
        out[acct] = cid
    # corporate consents: rows carrying 'account','<acct>' in the jsonb payload
    for path in (CORP, CORP_ZA):
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            cid = re.search(r"'([0-9a-f-]{36})'", line)
            acct = re.search(r"'account','(\d+)'", line)
            if cid and acct:
                out[acct.group(1)] = cid.group(1)
    return out


def temp_password() -> str:
    alphabet = string.ascii_letters + string.digits
    body = "".join(secrets.choice(alphabet) for _ in range(14))
    return f"{body[:4]}-{body[4:8]}-{body[8:11]}-{body[11:]}"


def signer_names(signers: str) -> list[str]:
    return [
        NAMES.get(s.strip(), s.strip().replace("-", " ").title())
        for s in signers.split(",")
    ]


def build_letter(p: dict, cred: dict) -> Path:
    names = signer_names(p["signers"])
    corporate = p.get("corporate")
    holder = (
        CORP_HOLDER
        if corporate
        else (
            ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]
        )
    )
    slug = "kore-collective" if corporate else names[0].lower().replace(" ", "-")
    path = (
        OUT
        / f"WELCOME-{p['bank'].upper().replace(' ', '-').replace('.', '')}-{p['acct']}-{slug}.pdf"
    )
    ccy, country, iso = JURIS[p["juris"]]
    doc = csrb.LetterBinder(path)
    doc.canvas.setTitle(f"KoreNation | Client welcome - {p['bank']} {p['acct']}")
    doc.canvas.setAuthor("KoreNation / Kore Collective - client onboarding")

    doc.start(
        "Welcome to your\nclient account",
        category="Client onboarding / account activation",
        footer="CONFIDENTIAL / CLIENT CREDENTIALS ENCLOSED / NOT BANK-ISSUED",
    )

    sal = (
        ("To the Directors of " if corporate else "Dear ")
        + holder
        + ("" if corporate else ",")
    )
    top = doc.text(sal, 48, 175, 15, NAVY, "Georgia") + 18

    paras = [
        "Welcome to Kore Collective client banking. This letter confirms that your account "
        f"referenced below is now live on the KoreNation client platform and is provisioned "
        f"as customer-facing with online banking and API access activated.",
        "Your account is held with "
        + p["bank"]
        + " and administered under the Kore Collective "
        "vault pairing programme. The account is registered as a nostro-class client account with "
        "ledger synchronisation, straight-through processing and escrow services enabled.",
    ]
    for para in paras:
        top = doc.text(para, 48, top, 12.5) + 14

    top = doc.text("Account details", 48, top + 6, 15, FOREST, "Arial-Bold") + 6
    rows = [
        ("Field", "Value"),
        ("Bank", p["bank"]),
        ("Account number", p["acct"]),
        ("IBAN", p["iban"] or "n/a (domestic account)"),
        ("SWIFT / BIC", p["bic"]),
        ("Currency", ccy),
        ("Jurisdiction", country),
        ("Authorised signer(s)", ", ".join(names)),
        *([("Account holder", holder)] if corporate else []),
        ("Vault / pairing", f"{p['vault']} / {p['id']}"),
        ("Nostro reference", p["nostro_ref"]),
    ]
    doc.table(rows, [190, 564], top + 4, size=10)

    doc.start(
        "Access and credentials",
        category="Client onboarding / account activation",
        footer="CONFIDENTIAL / CLIENT CREDENTIALS ENCLOSED / NOT BANK-ISSUED",
    )
    top = 175
    top = doc.text("Digital access - activated", 48, top, 15, FOREST, "Arial-Bold") + 6
    top = (
        doc.table(
            [
                ("Service", "Status"),
                ("Online banking", "ACTIVE"),
                ("API access", "ACTIVE"),
                ("Mobile access", "ACTIVE"),
                ("Open banking consent", f"ACTIVE - consent {cred['consent']}"),
                ("Ledger synchronisation", "ENABLED"),
            ],
            [190, 564],
            top + 4,
            size=10,
        )
        + 20
    )

    top = doc.text("Your credentials", 48, top, 15, FOREST, "Arial-Bold") + 6
    top = (
        doc.table(
            [
                ("Item", "Value"),
                ("Portal username", cred["username"]),
                ("Temporary password", cred["password"]),
                ("API client reference", cred["api_client"]),
                ("Consent ID", cred["consent"]),
            ],
            [190, 564],
            top + 4,
            size=10,
        )
        + 18
    )

    top = (
        doc.text(
            "These are KoreNation client-portal credentials, not credentials issued by "
            + p["bank"]
            + ". The temporary password must be changed on first sign-in and is "
            "valid for 14 days from the date of this letter. API access uses the consent ID above "
            "as the client-scoped grant; your client secret is issued separately by the platform "
            "team through the secure channel.",
            48,
            top,
            11.5,
        )
        + 14
    )
    doc.text(
        "Identity verification (KYC) for the linked customer profile is recorded as pending. "
        "Transactional limits apply until verification completes. This letter does not represent "
        "that funds are available or that the bank has issued confirmation; it records platform "
        "activation of the account pairing.",
        48,
        top,
        11.5,
        FOREST,
    )

    doc.canvas.save()
    return path


def main():
    import brand

    brand.register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    pairings = load_pairings()
    consents = load_consents()
    index = [
        "# Investec-33 welcome pack index",
        "",
        "| Pairing | Account | BIC | Holder(s) | PDF |",
        "|---|---|---|---|---|",
    ]
    manifest = []
    for p in pairings:
        first = (
            "kore-collective"
            if p.get("corporate")
            else p["signers"].split(",")[0].strip()
        )
        cred = {
            "username": f"{first}@clients.korenet.co.za",
            "password": temp_password(),
            "api_client": f"kore-cli-{secrets.token_hex(6)}",
            "consent": consents.get(p["acct"], "MISSING"),
        }
        pdf = build_letter(p, cred)
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        manifest.append(
            {
                "pairingId": p["id"],
                "accountNumber": p["acct"],
                "bic": p["bic"],
                "iban": p["iban"],
                "signers": signer_names(p["signers"]),
                "username": cred["username"],
                "apiClient": cred["api_client"],
                "consentId": cred["consent"],
                "tempPasswordSha256": hashlib.sha256(
                    cred["password"].encode()
                ).hexdigest(),
                "pdf": pdf.name,
                "pdfSha256": sha,
            }
        )
        index.append(
            f"| {p['id']} | {p['acct']} | {p['bic']} | {', '.join(signer_names(p['signers']))} | {pdf.name} |"
        )
        print(f"built {pdf.name}")

    (OUT / "CREDENTIALS_MANIFEST.json").write_text(
        json.dumps(
            {
                "generated": DOC_DATE,
                "count": len(manifest),
                "note": "Temporary passwords appear only inside the per-account PDFs; "
                "this manifest stores SHA-256 fingerprints. Rotate on first login.",
                "credentials": manifest,
            },
            indent=2,
        )
    )
    (OUT / "WELCOME_PACK_INDEX.md").write_text("\n".join(index) + "\n")
    print(f"{len(manifest)} letters + manifest -> {OUT}")


if __name__ == "__main__":
    main()
