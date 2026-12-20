#!/usr/bin/env python3
"""Generate per-bank USETTL member information-requirements and attestation packs.

For every signed USETTL member manifest in the node-desk module, produces a
Word document (and PDF via LibreOffice headless when --pdf is passed) containing:

  1. Member identity and pairing record
  2. Paired accounts / vault positions held for the member
  3. Information KoreNet requires from the bank
  4. Obligations the bank must perform
  5. Attestation A - Infinity Foundation pre-funding
  6. Attestation B - Nostro at our vostro pairing
  7. Attestation C - USETTL pairing
  8. Acknowledgment (ACK) and sign-off block

Sources:
  modules/node-desk/usettl/usettl.json          (member registry, plugin dir)
  modules/node-desk/usettl/members/<id>.json    (signed pairing manifests)
  config/banks/*.yaml                           (legal names / BICs, best effort)

This pack is a requirements and attestation document. It is not a payment
instruction, proof of funds, bank acknowledgement, or authority to move value.
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

REPO = Path(__file__).resolve().parent.parent
USETTL_DIR = Path(r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl")
BANK_PROFILES_DIR = REPO / "config" / "banks"
INSTRUCTIONS_MD = (
    REPO
    / "deliverables"
    / "bank-onboarding"
    / "2026-08-26"
    / "KORENET_BANK_PREFUNDING_AND_BENEFITS_REQUIREMENTS_20260826.md"
)
OUT_ROOT = (
    Path(
        r"C:\Users\BryanMaiden\Kore Collective Pty Ltd"
        r"\KoreNet Docs - Documents\00 - Banks\USETTL\member-packs"
    )
    / date.today().isoformat()
)
TODAY = date.today()
PACK_REF = "KRN-USETTL-MEMBER-PACK-20261216"


def load_members():
    registry = json.loads((USETTL_DIR / "usettl.json").read_text(encoding="utf-8"))
    members = []
    for m in registry["members"]:
        bid = m["bankNodeId"]
        manifest_path = USETTL_DIR / "members" / f"{bid}.json"
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest_path.exists()
            else {}
        )
        members.append({"registry": m, "manifest": manifest})
    return members


def bic_from_pairing(pairing_id: str) -> str:
    parts = (pairing_id or "").split("-")
    if len(parts) >= 2 and 8 <= len(parts[1]) <= 11:
        return parts[1]
    return ""


def load_bank_profiles():
    """Map bankNodeId-ish keys -> profile entry.

    Returns (by_node_key, by_bic) where by_node_key matches filename stem /
    bankCode variants and by_bic matches swiftCode.
    """
    by_node_key = {}
    by_bic = {}
    if not BANK_PROFILES_DIR.exists():
        return by_node_key, by_bic
    for f in BANK_PROFILES_DIR.glob("*.yaml"):
        if f.name.startswith("_"):
            continue
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        entry = {
            "name": data.get("bankName") or "",
            "swift": data.get("swiftCode") or "",
            "file": f.name,
        }
        stem = f.stem.lower().replace("_", "-")
        code = (data.get("bankCode") or "").lower().replace("_", "-")
        for key in {stem, code, stem.replace("-", ""), code.replace("-", "")}:
            if key:
                by_node_key.setdefault(key, entry)
        if entry["swift"]:
            by_bic.setdefault(entry["swift"].lower(), entry)
    return by_node_key, by_bic


def member_keys(bid: str, bic: str):
    return [
        k for k in (bid.lower(), bid.lower().replace("-", ""), (bic or "").lower()) if k
    ]


def resolve_names(members, by_node_key, by_bic):
    """Two-pass name resolution: node-id keys first, BIC fallback second.

    A profile resolved via a node-id key is 'claimed' so a different member
    cannot take the same legal name through a shared BIC (e.g. rmb shares the
    FIRNZAJJ settlement BIC but is not First National Bank).
    """
    resolved = {}
    claimed = set()
    # pass 1: node-id keys only
    for member in members:
        r = member["registry"]
        bid = r["bankNodeId"]
        bic = bic_from_pairing(r.get("pairingId", ""))
        hit = None
        for k in (bid.lower(), bid.lower().replace("-", "")):
            hit = by_node_key.get(k)
            if hit:
                break
        if hit and hit.get("name"):
            resolved[bid] = (hit["name"], bic or hit.get("swift", ""))
            claimed.add(id(hit))
    # pass 2: BIC fallback for the rest
    for member in members:
        r = member["registry"]
        bid = r["bankNodeId"]
        if bid in resolved:
            continue
        bic = bic_from_pairing(r.get("pairingId", ""))
        hit = by_bic.get((bic or "").lower()) if bic else None
        if hit and hit.get("name") and id(hit) not in claimed:
            resolved[bid] = (hit["name"], bic)
            claimed.add(id(hit))
    return resolved


def bank_display(member, resolved):
    r = member["registry"]
    bid = r["bankNodeId"]
    bic = bic_from_pairing(r.get("pairingId", ""))
    if bid in resolved:
        return resolved[bid]
    return bid.replace("-", " ").title(), bic


def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1F, 0x3B, 0x5C)
    return h


def add_para(doc, text, bold=False, italic=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    return p


def add_bullets(doc, items):
    for it in items:
        doc.add_paragraph(it, style="List Bullet")


def add_table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val if val not in (None, "") else "-")
    return t


def member_rows(member, resolved):
    r = member["registry"]
    mf = member["manifest"]
    name, bic = bank_display(member, resolved)
    caps = r.get("capabilities", {})
    return (
        name,
        bic,
        [
            ("Bank node ID", r.get("bankNodeId")),
            ("Legal / display name", name),
            ("BIC", bic or "-"),
            ("Jurisdiction", r.get("jurisdiction")),
            ("USETTL membership", r.get("membership")),
            ("Evidence", r.get("evidence")),
            ("Pairing ID", r.get("pairingId")),
            ("Pairing certificate", mf.get("pairingCertificate")),
            ("Mandate ID", mf.get("mandateId")),
            ("Delegation ID", mf.get("delegationId")),
            ("Trust anchor", mf.get("trustAnchorId")),
            ("Manifest issued", mf.get("issuedAt")),
            ("Manifest expires", mf.get("expiresAt")),
            ("Member node", r.get("memberNodeUrl") or "-"),
            ("Posting contract", r.get("postingContract") or "-"),
            ("Posting endpoint", r.get("postingEndpoint") or "-"),
            ("Posting account", r.get("postingAccountId") or "-"),
            (
                "Capabilities",
                ", ".join(k for k, v in caps.items() if v) or "none",
            ),
        ],
    )


def vault_rows(member):
    r = member["registry"]
    rows = []
    posting_acct = r.get("postingAccountId")
    for acct, v in (r.get("accountVaults") or {}).items():
        own = v.get("ownership") or {}
        rows.append(
            [
                acct,
                v.get("accountName", "-"),
                v.get("accountType") or own.get("accountClass") or "-",
                v.get("bic") or "-",
                v.get("currency") or own.get("assetOwnerBic") or "-",
                v.get("vaultId", "-"),
                v.get("pairedAt", "-"),
            ]
        )
    if posting_acct and not any(posting_acct == row[0] for row in rows):
        rows.append([posting_acct, "posting account", "POSTING", "-", "-", "-", "-"])
    return rows


def nostro_vostro_entries(member):
    r = member["registry"]
    out = []
    for acct, v in (r.get("accountVaults") or {}).items():
        t = (v.get("accountType") or "").upper()
        own = v.get("ownership") or {}
        if (
            "NOSTRO" in t
            or "VOSTRO" in t
            or own.get("accountClass") == "BANK_LEDGER_NOSTRO"
        ):
            out.append(
                (acct, v.get("accountName", ""), t or own.get("accountClass", ""), own)
            )
    return out


def build_document(member, resolved):
    r = member["registry"]
    mf = member["manifest"]
    name, bic, info = member_rows(member, resolved)
    bid = r["bankNodeId"]
    pairing_id = r.get("pairingId", "-")

    doc = Document()
    for section in doc.sections:
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    title = doc.add_heading(f"USETTL Member Pack — {name}", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = sub.add_run(
        "Information requirements, obligations and attestations for USETTL consortium membership"
    )
    run.italic = True

    add_para(
        doc,
        f"Document ref {PACK_REF} | Prepared {TODAY.isoformat()} | "
        "Kore Collective Pty Ltd / KoreNet USETTL Node Desk",
        italic=True,
    )
    add_para(
        doc,
        "This pack states the information KoreNet requires from the bank, the "
        "obligations the bank performs, and the attestations required for "
        "Infinity Foundation pre-funding, nostro-at-our-vostro pairing and USETTL "
        "pairing. It is not a payment instruction, proof of funds, bank "
        "acknowledgement, account-opening approval or authority to move funds.",
        italic=True,
    )

    # 1. Member record
    add_heading(doc, "1. Member identity and pairing record", 1)
    add_table(doc, ["Field", "Value"], info)

    # 2. Paired accounts
    add_heading(doc, "2. Accounts and vault positions paired to this member", 1)
    vrows = vault_rows(member)
    if vrows:
        add_table(
            doc,
            [
                "Account / ref",
                "Account name",
                "Type",
                "BIC",
                "Currency",
                "Vault ID",
                "Paired at",
            ],
            vrows,
        )
    else:
        add_para(doc, "No account vaults are currently paired to this member node.")

    # 3. Information required from the bank
    add_heading(doc, "3. Information KoreNet requires from the bank", 1)
    add_para(
        doc,
        "KoreNet requires the bank to supply or confirm the following through its "
        "approved secure channel. Credentials, private keys and secrets must never "
        "be sent by ordinary email or chat.",
    )
    add_bullets(
        doc,
        [
            "Legal entity confirmation: exact enrolled legal entity, registration details, customer/CIF number, electronic-banking organisation/profile IDs, KYC/FICA questionnaire via the approved secure channel.",
            "Account structure: product names, account numbers, currencies, ownership, segregation and whether each item is a separate account, subaccount or ledger position (primary transactional, operational prefunding, allocations, collections/reconciliation, payroll/bulk, card funding, drawdown facility, FX transactional, treasury liquidity, settlement/sponsorship, escrow/trust where applicable).",
            "For every account: legal owner, beneficial-interest treatment, BIC, branch identifier, currency, mandate, signatories, limits, fees, minimum balance, interest, insolvency and set-off treatment, closure process.",
            "Statement evidence: authenticated MT940 or camt.053 for every in-scope account, plus camt.052/camt.054/MT910 and pain.002/pacs.002 where supported; statement frequency, delivery SLA and sequence-gap handling.",
            "Connectivity: API/SFTP/callback/DR hostnames and ports for UAT and production, bank source IPs/CIDRs, KoreNet egress allowlist references, VPN/private-link/AP/ASN/routing/DNS/WAF/proxy/TLS requirements, timeouts, retries, rate limits and maintenance windows.",
            "Credentials and certificates: OAuth client ID/secret, API keys, token endpoint, scopes, mTLS certificate profile and trust chain, SFTP service identity and host-key fingerprint, PGP keys, callback-signing material; separate UAT and production credentials.",
            "Message contracts: OpenAPI specs, file schemas, implementation guides, test data and certification cases for pain.001/pain.002/pacs.008/pacs.002/camt.052/camt.053/camt.054, MT940/MT942/MT910 and bank-specific formats.",
            "Named contacts: relationship owner, technical owner, security contact, operations contact, incident-escalation contact, UAT approver and production approver.",
            "Commercial and legal: product contract, fee schedule, onboarding reference, transaction and daily limits, approval rules, cut-offs, value-date rules, holiday calendars, compliance holds, governing-law and termination terms.",
            "Nostro/vostro confirmation: confirmation of each paired nostro/vostro account position listed in section 2, including ownership, currency and reconciliation contact.",
        ],
    )

    # 4. Bank obligations
    add_heading(doc, "4. What the bank must do", 1)
    add_bullets(
        doc,
        [
            "Issue bank-originated statement evidence (MT940 or camt.053, plus supplemental camt/MT messages) for all in-scope balances; missing or unreconciled statements keep benefits inactive.",
            "Confirm account opening, mandates and signatories before any settlement activity.",
            "Complete IP allowlisting for KoreNet egress addresses in UAT and production and provide bank-issued allowlist references.",
            "Exchange credentials and certificates only through the bank-approved secure channel; maintain separate UAT and production credential sets.",
            "Participate in UAT and certify non-value test cases before production promotion.",
            "Post to the member ledger on settlement where the postToLedger capability is enabled, and honour readLedger/syncLedger obligations where enabled.",
            "Acknowledge desk crossings and provide status evidence (pacs.002/MT910 or equivalent) for instructions.",
            "Maintain the member agent node endpoint and keep pairing manifest data current; renew before manifest expiry.",
            "Notify KoreNet of incidents, channel suspension, key rotation and material changes to accounts, limits or signatories.",
        ],
    )

    # 5-7. Attestations
    add_heading(doc, "5. Attestation A — Infinity Foundation pre-funding", 1)
    add_para(
        doc,
        "The undersigned bank officer attests that the pre-funding arrangement for "
        "this member, identified under the Infinity Foundation allocation, is "
        "understood as follows: operational funding F remains available for "
        "approved uses; the initial funding transfer is 130% x F (100% operational "
        "plus 15% bank allocation plus 15% Kore allocation); no allocation is "
        "earned, released or represented as available until authenticated "
        "MT940/camt.053 statement evidence is received and reconciled; and no "
        "benefit activates without the statement-evidence activation condition.",
    )
    attestation_signature_block(doc)

    add_heading(doc, "6. Attestation B — Nostro at our vostro pairing", 1)
    nv = nostro_vostro_entries(member)
    if nv:
        add_para(
            doc,
            "The undersigned confirms the nostro/vostro pairing positions listed "
            "below. Where KoreNet holds a nostro position at the bank, the bank "
            "records the offsetting vostro liability; where the bank's nostro "
            "asset is hosted on a KoreNet ledger, the bank confirms the asset "
            "ownership shown. KoreNet acts as settlement orchestrator and "
            "evidence keeper only and claims no economic ownership of bank-ledger "
            "positions.",
        )
        add_table(
            doc,
            ["Account ref", "Account name", "Position type", "Ownership note"],
            [
                [
                    a,
                    n,
                    t,
                    (
                        o.get("assetMeaning")
                        or o.get("liabilityMeaning")
                        or o.get("korenetRole")
                        or "-"
                    ),
                ]
                for a, n, t, o in nv
            ],
        )
    else:
        add_para(
            doc,
            "No nostro/vostro positions are currently registered for this member. "
            "The undersigned acknowledges that any future nostro-at-our-vostro "
            "pairing requires a registered account vault entry, bank-side "
            "confirmation and reconciled statement evidence before use.",
        )
    attestation_signature_block(doc)

    add_heading(doc, "7. Attestation C — USETTL pairing", 1)
    add_para(
        doc,
        f"The undersigned confirms the USETTL pairing record for this member: "
        f"pairing ID {pairing_id}, pairing certificate "
        f"{mf.get('pairingCertificate', '-')}, mandate {mf.get('mandateId', '-')}, "
        f"delegation {mf.get('delegationId', '-')}, trust anchor "
        f"{mf.get('trustAnchorId', '-')}, manifest issued {mf.get('issuedAt', '-')} "
        f"and expiring {mf.get('expiresAt', '-')} (UTC). Membership class: "
        f"{r.get('membership', '-')}. The member consents to desk crossings only "
        "with other USETTL members in good standing and understands that SETTLED "
        "crossings are final and recorded in the append-only audit trail.",
    )
    attestation_signature_block(doc)

    # 8. ACK
    add_heading(doc, "8. Acknowledgment (ACK) and sign-off", 1)
    add_para(
        doc,
        "Receipt and signature below acknowledge review of this pack and the "
        "attestations above. Signature does not itself move value; binding rights "
        "arise only from definitive agreements executed by authorized human "
        "signatories.",
    )
    add_table(
        doc,
        ["Role", "Name", "Title", "Signature", "Date"],
        [
            ["Bank relationship owner", "", "", "", ""],
            ["Bank technical owner", "", "", "", ""],
            ["Bank compliance / MLRO", "", "", "", ""],
            ["KoreNet Node Desk", "", "", "", ""],
        ],
    )

    # Annex — full instructions
    add_markdown_annex(
        doc,
        INSTRUCTIONS_MD,
        "Annex A — Full instructions: bank prefunding and benefits requirements",
    )

    # Footer-ish provenance note
    add_para(
        doc,
        "Provenance: LOCAL_IMPLEMENTATION data from the USETTL member registry "
        "and signed pairing manifests; fabricated=false. Generated by "
        "Scripts/generate_usettl_member_packs.py.",
        italic=True,
    )
    return doc, name


def attestation_signature_block(doc):
    add_table(
        doc,
        ["Bank officer name", "Title", "Signature", "Date (UTC)"],
        [["", "", "", ""]],
    )


def clean_md(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", text)
    return text.strip()


def add_markdown_annex(doc, md_path: Path, annex_title: str):
    """Render a markdown file into the document as a numbered annex."""
    if not md_path.exists():
        add_para(doc, f"[Annex source missing: {md_path.name}]", italic=True)
        return
    add_heading(doc, annex_title, 1)
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    in_table = False
    table_rows = []

    def flush_table():
        nonlocal table_rows, in_table
        if table_rows:
            header = table_rows[0]
            body = [
                r for r in table_rows[1:] if not all(set(c) <= set("-: ") for c in r)
            ]
            if body:
                add_table(doc, header, body)
        table_rows = []
        in_table = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [clean_md(c) for c in stripped.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                i += 1
                continue  # separator row
            table_rows.append(cells)
            in_table = True
            i += 1
            continue
        if in_table:
            flush_table()
        if not stripped:
            i += 1
            continue
        if stripped in ("---", "***", "___"):
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            level = min(len(m.group(1)) + 1, 4)
            add_heading(doc, clean_md(m.group(2)), level)
            i += 1
            continue
        m = re.match(r"^[-*+]\s+(.*)$", stripped)
        if m:
            doc.add_paragraph(clean_md(m.group(1)), style="List Bullet")
            i += 1
            continue
        m = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m:
            doc.add_paragraph(clean_md(m.group(1)), style="List Number")
            i += 1
            continue
        if stripped.startswith(">"):
            p = doc.add_paragraph()
            run = p.add_run(clean_md(stripped.lstrip(">").strip()))
            run.italic = True
            i += 1
            continue
        # merge consecutive plain lines into one paragraph
        buf = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("|", "#", "-", "*", ">"))
                or re.match(r"^\d+[.)]\s", nxt)
                or nxt in ("---", "***", "___")
            ):
                break
            buf.append(nxt)
            i += 1
        doc.add_paragraph(clean_md(" ".join(buf)))
    flush_table()


def safe_filename(name):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")[:80]


SOFFICE_CANDIDATES = [
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
]


def convert_to_pdf(out_root: Path) -> int:
    """Render every generated .docx to PDF via LibreOffice headless."""
    soffice = next((p for p in SOFFICE_CANDIDATES if Path(p).exists()), None)
    if not soffice:
        print("LibreOffice not found; skipping PDF conversion", file=sys.stderr)
        return -1
    pdf_dir = out_root / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    docx_files = sorted(out_root.glob("*/*.docx"))
    if not docx_files:
        print("No .docx files to convert", file=sys.stderr)
        return 0
    # Clear stale PDFs for this run
    for old in pdf_dir.glob("*.pdf"):
        old.unlink()
    cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(pdf_dir)]
    # soffice accepts many files per invocation but is more reliable in batches
    batch = 20
    produced = 0
    for i in range(0, len(docx_files), batch):
        chunk = docx_files[i : i + batch]
        print(
            f"Converting PDFs {i + 1}-{min(i + batch, len(docx_files))}/{len(docx_files)} ..."
        )
        proc = subprocess.run(
            cmd + [str(f) for f in chunk],
            capture_output=True,
            text=True,
            timeout=3600,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        produced += out.count("->")
        if proc.returncode != 0:
            print(out[-2000:], file=sys.stderr)
    count = len(list(pdf_dir.glob("*.pdf")))
    print(f"PDF conversion: {count}/{len(docx_files)} produced -> {pdf_dir}")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pdf",
        action="store_true",
        help="Convert generated .docx files to PDF via LibreOffice headless",
    )
    args = parser.parse_args()

    by_node_key, by_bic = load_bank_profiles()
    members = load_members()
    active = [m for m in members if m["registry"].get("membership") != "REVOKED"]
    revoked = [m for m in members if m["registry"].get("membership") == "REVOKED"]
    resolved = resolve_names(active, by_node_key, by_bic)
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    index_rows = []
    failures = []
    for i, member in enumerate(active, 1):
        bid = member["registry"]["bankNodeId"]
        try:
            doc, name = build_document(member, resolved)
            slug = safe_filename(bid)
            bank_dir = OUT_ROOT / slug
            bank_dir.mkdir(exist_ok=True)
            fname = f"KORENET_USETTL_MEMBER_PACK_{safe_filename(name).upper()}_{TODAY.strftime('%Y%m%d')}"
            docx_path = bank_dir / f"{fname}.docx"
            doc.save(docx_path)
            index_rows.append((bid, name, docx_path.name))
            print(f"[{i}/{len(active)}] {bid} -> {docx_path.name}")
        except Exception as e:  # noqa: BLE001
            failures.append((bid, str(e)))
            print(f"[{i}/{len(active)}] {bid} FAILED: {e}", file=sys.stderr)

    # Index
    idx = OUT_ROOT / "INDEX.md"
    with idx.open("w", encoding="utf-8") as f:
        f.write(f"# USETTL member packs — {TODAY.isoformat()}\n\n")
        f.write(
            f"Generated by `Scripts/generate_usettl_member_packs.py` from the "
            f"signed USETTL member registry ({len(active)} active members; "
            f"{len(revoked)} REVOKED members excluded).\n\n"
        )
        f.write("| bankNodeId | Bank | Document |\n|---|---|---|\n")
        for bid, name, docname in index_rows:
            f.write(f"| {bid} | {name} | `{docname}` |\n")
        if revoked:
            f.write("\n## Excluded — REVOKED members\n\n")
            for m in revoked:
                r = m["registry"]
                f.write(f"- {r['bankNodeId']} ({r.get('pairingId', '-')})\n")
        if failures:
            f.write("\n## Failures\n\n")
            for bid, err in failures:
                f.write(f"- {bid}: {err}\n")
    print(
        f"\nDone: {len(index_rows)} documents, {len(failures)} failures, "
        f"{len(revoked)} revoked excluded -> {OUT_ROOT}"
    )

    if args.pdf and not failures:
        convert_to_pdf(OUT_ROOT)
    elif args.pdf:
        print("Skipping PDF conversion due to document failures", file=sys.stderr)


if __name__ == "__main__":
    main()
