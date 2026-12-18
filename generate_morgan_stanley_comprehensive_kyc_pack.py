#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Morgan Stanley (MSNYUS33) - Comprehensive KYC Pack Generator

Derives parties, entities, and KYC articles solely from repository configuration.
Does not invent balances, credit lines, LEI, or bank-certified confirmations.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

REPO_ROOT = Path(__file__).resolve().parent

KYC_DOCUMENT_ARTICLES = [
    "origin_of_funds",
    "proof_of_reserves",
    "proof_of_funds",
    "passport",
    "cipc_document",
    "instruction_to_post",
    "mandate_acb_afra",
    "reclassification_of_funds",
]

PACK_ARTICLES = [
    {"id": "I", "key": "party_profile", "title": "Party Profile and Registry References"},
    {"id": "II", "key": "counterparty_bank", "title": "Counterparty Bank Profile (MSNYUS33)"},
    {"id": "III", "key": "account_schedule", "title": "Account and KoreId Entity Schedule"},
    {"id": "IV", "key": "vault_schedule", "title": "Vault, Custodian and SSI Entity Schedule"},
    {"id": "V", "key": "liquidity_corridor", "title": "Liquidity Pool and Sovereign Corridor"},
    {"id": "VI", "key": "treasury_pairing", "title": "Treasury Signature Pairing and Hub Routes"},
    {"id": "VII", "key": "compliance", "title": "Compliance, Sanctions and Regulatory Framework"},
    {"id": "VIII", "key": "signatories", "title": "Signatory, Mandate and Bank Officer Schedule"},
    {"id": "IX", "key": "onboarding_gates", "title": "Onboarding Gates and Evidence Index"},
    {"id": "X", "key": "kyc_documents", "title": "KYC Document Articles (Pack Standard)"},
    {"id": "XI", "key": "data_gaps", "title": "Data Gaps and Independent Verification Requirements"},
]

ENTITY_KORE_COLLECTIVE = {
    "party_id": "PARTY-KC",
    "legal_name": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "jurisdiction": "South Africa",
    "role": "Primary operating entity / corridor account holder",
    "source_files": [
        "config/accounts/morgan-stanley.yaml",
        "KoreNet.API/appsettings.json",
        "config/banks/morgan-stanley.yaml",
    ],
}

ENTITY_NEM = {
    "party_id": "PARTY-NEM",
    "legal_name": "Nature Environmental Management and Solutions",
    "entity_code": "NEM",
    "registration": "U74900PN2009PTC134309",
    "jurisdiction": "IN (per appsettings account record)",
    "role": "Corporate treasury party",
    "source_files": [
        "config/vaults/morgan-stanley-treasury-vault-pairing.yaml",
        "KoreNet.API/appsettings.json",
    ],
}

ENTITY_BRYAN = {
    "party_id": "PARTY-BWM",
    "legal_name": "Bryan Wayne Maiden",
    "role": "Personal treasury / signatory",
    "source_files": [
        "config/vaults/morgan-stanley-treasury-vault-pairing.yaml",
        "config/coreledger/morgan-stanley-treasury-pairing.yaml",
        "KoreNet.API/appsettings.json",
    ],
}

ENTITY_MS_BANK = {
    "party_id": "PARTY-MS",
    "legal_name": "Morgan Stanley Bank, N.A.",
    "swift": "MSNYUS33",
    "bank_code": "MS",
    "regulator": "OCC",
    "role": "US correspondent / custody bank",
    "source_files": [
        "config/banks/morgan-stanley.yaml",
        "config/accounts/morgan-stanley.yaml",
    ],
}

ENTITY_KORE_SOCIETY = {
    "party_id": "PARTY-KS-DAO",
    "legal_name": "Kore Society Sovereign DAO Cooperative",
    "role": "Governance / four-signatory quorum (authorisers)",
    "source_files": ["config/vaults/morgan-stanley-treasury-vault-pairing.yaml"],
}

ONBOARDING_GATES = [
    "bank_operations",
    "bank_signatories",
    "regulatory_sarb",
    "korenet_treasury_process_ack",
    "admin_approval",
    "ceo_cfo_quorum",
    "four_signatory",
    "bank_officers_2ofn",
]


def _load_yaml(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    return yaml.safe_load(text) or {}


def _load_ms_accounts_from_appsettings() -> List[Dict[str, Any]]:
    appsettings = REPO_ROOT / "KoreNet.API" / "appsettings.json"
    if not appsettings.exists():
        return []
    with appsettings.open(encoding="utf-8") as f:
        data = json.load(f)
    accounts = data.get("CoreLedger", {}).get("Accounts", [])
    return [a for a in accounts if a.get("SwiftCode") == "MSNYUS33"]


def _corridor_slice() -> Optional[Dict[str, Any]]:
    path = REPO_ROOT / "config" / "vaults" / "sovereign-activated-corridor-vault-pairing.yaml"
    if not path.exists():
        return None
    doc = _load_yaml(path)
    for c in doc.get("corridors", []) or []:
        if c.get("swift") == "MSNYUS33":
            return c
    return None


def _list_board_signoff_refs() -> List[str]:
    root = REPO_ROOT / "deployments" / "sovereign_evidence" / "full_bank_onboarding" / "board_signoffs"
    if not root.exists():
        return []
    return sorted(p.name for p in root.glob("morgan-stanley-*.json"))


def build_topology() -> Dict[str, Any]:
    bank_cfg = _load_yaml(REPO_ROOT / "config" / "banks" / "morgan-stanley.yaml")
    accounts_cfg = _load_yaml(REPO_ROOT / "config" / "accounts" / "morgan-stanley.yaml")
    vault_cfg = _load_yaml(REPO_ROOT / "config" / "vaults" / "morgan-stanley-treasury-vault-pairing.yaml")
    pairing_cfg = _load_yaml(REPO_ROOT / "config" / "coreledger" / "morgan-stanley-treasury-pairing.yaml")
    api_accounts = _load_ms_accounts_from_appsettings()
    corridor = _corridor_slice()

    accounts_yaml = accounts_cfg.get("accounts", [])
    vaults = vault_cfg.get("vaults", [])
    hub_routes = vault_cfg.get("hubToCorridors", [])

    kc_account_ids: set = set()
    nem_account_ids = {"SOV-NEM-MSNYUS33-CORPORATE"}
    bryan_account_ids = {"SOV-BRYAN-MAIDEN-MSNYUS33-PERSONAL"}
    ms_infra_ids: set = set()

    for acc in api_accounts:
        aid = acc.get("AccountId", "")
        holder = (acc.get("AccountHolder") or "").lower()
        if "nem" in holder or aid in nem_account_ids:
            nem_account_ids.add(aid)
        elif "bryan" in holder or "maiden" in holder:
            bryan_account_ids.add(aid)
        elif "morgan stanley" in holder and "kore" not in holder:
            ms_infra_ids.add(aid)
        else:
            kc_account_ids.add(aid)

    for acc in accounts_yaml:
        aid = acc.get("accountId", "")
        if aid in nem_account_ids or "NEM" in aid:
            nem_account_ids.add(aid)
        elif aid in bryan_account_ids or "BRYAN" in aid:
            bryan_account_ids.add(aid)
        elif acc.get("accountClass") in ("SUSPENSE", "QUEUE", "POSTING", "CORRESPONDING"):
            ms_infra_ids.add(aid)
        else:
            kc_account_ids.add(aid)

    def account_rows(ids: set) -> List[Dict[str, str]]:
        rows: List[Dict[str, str]] = []
        for acc in accounts_yaml:
            if acc.get("accountId") in ids:
                rows.append(
                    {
                        "accountId": acc.get("accountId", ""),
                        "accountName": acc.get("accountName", ""),
                        "accountClass": acc.get("accountClass", acc.get("accountType", "")),
                        "koreId": acc.get("koreId", ""),
                        "glCode": acc.get("glCode", ""),
                        "currency": acc.get("currency", ""),
                    }
                )
        for acc in api_accounts:
            if acc.get("AccountId") in ids:
                rows.append(
                    {
                        "accountId": acc.get("AccountId", ""),
                        "accountName": acc.get("AccountHolder", ""),
                        "accountClass": acc.get("AccountType", ""),
                        "koreId": "",
                        "glCode": "",
                        "currency": acc.get("Currency", ""),
                        "accountNumber": acc.get("AccountNumber", ""),
                        "custodian": acc.get("Custodian", ""),
                    }
                )
        return rows

    def vault_rows(party_vault_ids: set) -> List[Dict[str, str]]:
        out: List[Dict[str, str]] = []
        for v in vaults:
            if v.get("vault_id") in party_vault_ids:
                out.append(
                    {
                        "vault_id": v.get("vault_id", ""),
                        "role": v.get("role", ""),
                        "entity": v.get("entity", v.get("bank_name", "")),
                        "ssi_ref": v.get("ssi_ref", ""),
                        "treasury_account_id": v.get("treasury_account_id", ""),
                        "account_ref": v.get("account_ref", ""),
                        "liquidity_pool_id": v.get("liquidity_pool_id", ""),
                    }
                )
        return out

    parties = {
        "PARTY-MS": {
            **ENTITY_MS_BANK,
            "articles": ["I", "II", "V", "VII", "VIII", "IX", "XI"],
            "entities": {
                "bank_profile": {
                    "swiftCode": bank_cfg.get("swiftCode"),
                    "jurisdiction": bank_cfg.get("jurisdiction", {}),
                    "ledgerModel": bank_cfg.get("ledgerModel", {}),
                    "paymentRails": bank_cfg.get("paymentRails", []),
                    "integration": bank_cfg.get("integration", {}),
                },
                "liquidity_pool": corridor.get("liquidity_pool_id") if corridor else "POOL-MSNYUS33",
                "corridor": {
                    "corridorId": vault_cfg.get("corridorId"),
                    "pairingId": vault_cfg.get("pairingId"),
                },
                "bank_officer": vault_cfg.get("bankOfficer", {}),
                "infrastructure_accounts": account_rows(ms_infra_ids),
            },
        },
        "PARTY-KC": {
            **ENTITY_KORE_COLLECTIVE,
            "articles": ["I", "III", "IV", "VI", "VII", "VIII", "IX", "X", "XI"],
            "entities": {
                "accounts": account_rows(kc_account_ids),
                "vaults": vault_rows({"MSNYUS33_CORRIDOR"}),
                "treasury_pairing": pairing_cfg,
                "onboarding": bank_cfg.get("onboarding", {}),
                "compliance": accounts_cfg.get("complianceStatus", {}),
            },
        },
        "PARTY-NEM": {
            **ENTITY_NEM,
            "articles": ["I", "III", "IV", "VI", "VII", "X", "XI"],
            "entities": {
                "accounts": account_rows(nem_account_ids),
                "vaults": vault_rows({"VAULT-NEM-MSNYUS33-TREASURY"}),
                "hub_route": next(
                    (r for r in hub_routes if r.get("from_vault_id") == "VAULT-NEM-MSNYUS33-TREASURY"),
                    {},
                ),
            },
        },
        "PARTY-BWM": {
            **ENTITY_BRYAN,
            "articles": ["I", "III", "IV", "VI", "VIII", "X", "XI"],
            "entities": {
                "accounts": account_rows(bryan_account_ids),
                "vaults": vault_rows({"VAULT-BRYAN-MAIDEN-MSNYUS33-PERSONAL"}),
                "hub_route": next(
                    (
                        r
                        for r in hub_routes
                        if r.get("from_vault_id") == "VAULT-BRYAN-MAIDEN-MSNYUS33-PERSONAL"
                    ),
                    {},
                ),
                "signatory_role": pairing_cfg.get("signatoryName"),
                "signature_account": pairing_cfg.get("signatureAccountId"),
            },
        },
        "PARTY-KS-DAO": {
            **ENTITY_KORE_SOCIETY,
            "articles": ["VIII", "IX"],
            "entities": {"authorisers": vault_cfg.get("authorisers", {})},
        },
    }

    bank_cfg_path = REPO_ROOT / "config" / "banks" / "morgan-stanley.yaml"
    bank_cfg = _load_yaml(bank_cfg_path) if bank_cfg_path.exists() else {}
    acct_cfg_path = REPO_ROOT / "config" / "accounts" / "_bank_accounts_morgan_stanley.yaml"
    acct_cfg = _load_yaml(acct_cfg_path) if acct_cfg_path.exists() else {}

    gaps = [
        "FDIC certificate number not in repo evidence (identifiers.fdicCertificateNumber null in config/banks/morgan-stanley.yaml).",
        "NEM corporate registry documents (MCA filings) not present under docs/kyc_pack for MS corridor.",
        "Per-party KYC document PDFs (Article X) not yet generated as standalone files; see kyc_document_articles in manifest.",
        "Lloyd's 200% wrap standalone PDF not materialized; instrument packs reference Lloyds in dry-run metadata only.",
        "Account balances and booked positions omitted by design (config-only topology).",
        "Runtime deployment_config:sov-morgan-stanley must be loaded into config store (repo file exists under deployments/sovereign_configs/).",
    ]
    if not acct_cfg:
        gaps.insert(0, "config/accounts/_bank_accounts_morgan_stanley.yaml missing or empty.")
    if not bank_cfg.get("identifiers", {}).get("lei"):
        gaps.insert(0, "LEI not declared in config/banks/morgan-stanley.yaml.")

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "swift": "MSNYUS33",
        "corridor_id": vault_cfg.get("corridorId"),
        "pairing_id": vault_cfg.get("pairingId"),
        "pack_articles": PACK_ARTICLES,
        "kyc_document_articles": KYC_DOCUMENT_ARTICLES,
        "onboarding_gates": ONBOARDING_GATES,
        "board_signoff_evidence": _list_board_signoff_refs(),
        "parties": parties,
        "data_gaps": gaps,
        "hub_routes": hub_routes,
        "corridor_activation": corridor,
    }


def _doc_fingerprint(payload: str) -> str:
    key = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
    if key:
        return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return hashlib.sha256(payload.encode()).hexdigest()[:32]


class MorganStanleyKycPdf:
    MS_BLUE = HexColor("#002B5C")
    LIGHT = HexColor("#F5F5F5")

    def __init__(self, topology: Dict[str, Any], output_path: Path):
        self.topology = topology
        self.output_path = output_path
        self.doc_id = f"MS-KYC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.styles = getSampleStyleSheet()
        self._init_styles()

    def _init_styles(self) -> None:
        s = self.styles
        self.h1 = ParagraphStyle(
            "H1", parent=s["Heading1"], fontSize=18, textColor=self.MS_BLUE,
            alignment=TA_CENTER, spaceAfter=12, fontName="Helvetica-Bold",
        )
        self.h2 = ParagraphStyle(
            "H2", parent=s["Heading2"], fontSize=13, textColor=self.MS_BLUE,
            spaceBefore=10, spaceAfter=6, fontName="Helvetica-Bold",
        )
        self.h3 = ParagraphStyle(
            "H3", parent=s["Heading3"], fontSize=10, spaceBefore=6, spaceAfter=4, fontName="Helvetica-Bold",
        )
        self.body = ParagraphStyle("Body", parent=s["Normal"], fontSize=9, leading=13, alignment=TA_JUSTIFY)
        self.small = ParagraphStyle("Small", parent=s["Normal"], fontSize=7, textColor=colors.grey)
        self.mono = ParagraphStyle("Mono", parent=s["Normal"], fontSize=8, fontName="Courier")

    def _table(self, rows: List[List[str]], col_widths: Optional[List[float]] = None) -> Table:
        t = Table(rows, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), self.MS_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, self.LIGHT]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    def _kv_table(self, pairs: List[Tuple[str, str]]) -> Table:
        t = Table([[k, v] for k, v in pairs], colWidths=[5.5 * cm, 11.5 * cm])
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [self.LIGHT, colors.white]),
        ]))
        return t

    def build(self) -> None:
        story: list = []
        fp = _doc_fingerprint(json.dumps(self.topology, sort_keys=True, default=str)[:8000])
        story.append(Paragraph("MORGAN STANLEY (MSNYUS33)", self.h1))
        story.append(Paragraph("Comprehensive KYC and Entity Schedule Pack", self.h1))
        story.append(Spacer(1, 0.3 * cm))
        story.append(self._kv_table([
            ("Document ID", self.doc_id),
            ("Generated (UTC)", self.topology["generated_at"]),
            ("Corridor", str(self.topology.get("corridor_id", ""))),
            ("Vault Pairing", str(self.topology.get("pairing_id", ""))),
            ("Content fingerprint", fp),
            ("Source", "KoreNet repository config/manifests only"),
        ]))
        story.append(Spacer(1, 0.4 * cm))
        story.append(Paragraph(
            "<b>Notice:</b> Kore Collective-authored KYC reference pack. Not a bank-issued confirmation.",
            self.small,
        ))
        story.append(PageBreak())

        story.append(Paragraph("Master Article Index", self.h2))
        art_rows = [["Article", "Key", "Title"]]
        for a in self.topology["pack_articles"]:
            art_rows.append([a["id"], a["key"], a["title"]])
        story.append(self._table(art_rows, [2 * cm, 4 * cm, 11 * cm]))
        story.append(Paragraph("Standard KYC document articles (docs/kyc_pack manifest)", self.h3))
        story.append(Paragraph(", ".join(self.topology["kyc_document_articles"]), self.body))
        story.append(PageBreak())

        for party_key, party in self.topology["parties"].items():
            story.extend(self._party_section(party_key, party))
            story.append(PageBreak())

        story.append(Paragraph("Article XI - Data Gaps and Verification", self.h2))
        for gap in self.topology["data_gaps"]:
            story.append(Paragraph(f"- {gap}", self.body))
        story.append(Paragraph("Onboarding gates", self.h3))
        story.append(Paragraph(", ".join(self.topology["onboarding_gates"]), self.mono))
        story.append(Paragraph("Board sign-off evidence (filenames)", self.h3))
        for ref in self.topology.get("board_signoff_evidence", [])[:20]:
            story.append(Paragraph(ref, self.mono))

        doc = SimpleDocTemplate(
            str(self.output_path), pagesize=A4,
            rightMargin=20 * mm, leftMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
        )
        doc.build(story)

    def _party_section(self, party_key: str, party: Dict[str, Any]) -> list:
        elems: list = []
        elems.append(Paragraph(
            f"{party.get('legal_name', party_key)} - {party.get('party_id', '')}", self.h2,
        ))
        elems.append(Paragraph(
            f"Role: {party.get('role', '')} | Articles: {', '.join(party.get('articles', []))}", self.body,
        ))
        if party.get("registration"):
            elems.append(Paragraph(f"Registration: {party['registration']}", self.body))
        if party.get("swift"):
            elems.append(Paragraph(f"SWIFT: {party['swift']}", self.body))
        elems.append(Paragraph("Source files", self.h3))
        for sf in party.get("source_files", []):
            elems.append(Paragraph(sf, self.mono))

        entities = party.get("entities", {})
        if entities.get("accounts"):
            elems.append(Paragraph("Account entities", self.h3))
            rows = [["accountId", "Name/Class", "koreId", "Currency", "Notes"]]
            for a in entities["accounts"]:
                notes = a.get("accountNumber") or a.get("custodian") or ""
                rows.append([
                    a.get("accountId", ""),
                    f"{a.get('accountName', '')} ({a.get('accountClass', '')})",
                    a.get("koreId", ""),
                    a.get("currency", ""),
                    str(notes),
                ])
            elems.append(self._table(rows))

        if entities.get("vaults"):
            elems.append(Paragraph("Vault entities", self.h3))
            rows = [["vault_id", "role", "ssi_ref", "treasury_account_id", "pool"]]
            for v in entities["vaults"]:
                rows.append([
                    v.get("vault_id", ""), v.get("role", ""), v.get("ssi_ref", ""),
                    v.get("treasury_account_id", ""), v.get("liquidity_pool_id", ""),
                ])
            elems.append(self._table(rows))

        if entities.get("bank_profile"):
            bp = entities["bank_profile"]
            j = bp.get("jurisdiction", {})
            elems.append(Paragraph("Bank profile", self.h3))
            elems.append(self._kv_table([
                ("Country", str(j.get("country", ""))),
                ("Regulator", str(j.get("regulator", ""))),
                ("Compliance frameworks", ", ".join(j.get("complianceFrameworks", []) or [])),
                ("Ledger model", str(bp.get("ledgerModel", {}).get("type", ""))),
            ]))

        if entities.get("treasury_pairing"):
            tp = entities["treasury_pairing"]
            elems.append(Paragraph("CoreLedger treasury pairing", self.h3))
            elems.append(self._kv_table([
                ("pairingId", str(tp.get("pairingId", ""))),
                ("signatoryName", str(tp.get("signatoryName", ""))),
                ("treasuryAccountId", str(tp.get("treasuryAccountId", ""))),
                ("apiStep", str(tp.get("apiStep", ""))),
            ]))

        if entities.get("hub_route"):
            hr = entities["hub_route"]
            elems.append(Paragraph("Hub to corridor route", self.h3))
            elems.append(self._kv_table([
                ("from_vault_id", str(hr.get("from_vault_id", ""))),
                ("to_vault_id", str(hr.get("to_vault_id", ""))),
                ("direction", str(hr.get("direction", ""))),
                ("settlement_mode", str(hr.get("settlement_mode", ""))),
            ]))

        if entities.get("authorisers"):
            elems.append(Paragraph("Authorisers", self.h3))
            for role, name in entities["authorisers"].items():
                val = ", ".join(str(x) for x in name) if isinstance(name, list) else str(name)
                elems.append(Paragraph(f"{role}: {val}", self.body))

        included = [a for a in self.topology["pack_articles"] if a["id"] in party.get("articles", [])]
        elems.append(Paragraph("Articles for this party", self.h3))
        rows = [["Article", "Title"]]
        for a in included:
            rows.append([a["id"], a["title"]])
        elems.append(self._table(rows, [2 * cm, 15 * cm]))
        return elems


def main() -> int:
    topology = build_topology()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = REPO_ROOT / f"morgan_stanley_comprehensive_kyc_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"Morgan_Stanley_MSNYUS33_Comprehensive_KYC_{ts}.pdf"
    manifest_path = out_dir / f"morgan_stanley_kyc_manifest_{ts}.json"

    MorganStanleyKycPdf(topology, pdf_path).build()

    party_summary = []
    for pid, party in topology["parties"].items():
        ents = party.get("entities", {})
        entity_names: List[str] = []
        if ents.get("accounts"):
            entity_names.extend(a.get("accountId", "") for a in ents["accounts"])
        if ents.get("vaults"):
            entity_names.extend(v.get("vault_id", "") for v in ents["vaults"])
        if ents.get("liquidity_pool"):
            entity_names.append(str(ents["liquidity_pool"]))
        if ents.get("corridor"):
            entity_names.append(str(ents["corridor"].get("corridorId", "")))
        if ents.get("infrastructure_accounts"):
            entity_names.extend(a.get("accountId", "") for a in ents["infrastructure_accounts"])
        if ents.get("bank_officer", {}).get("referenceId"):
            entity_names.append(str(ents["bank_officer"]["referenceId"]))
        party_summary.append({
            "party": party.get("legal_name"),
            "party_id": pid,
            "entities": sorted(set(x for x in entity_names if x)),
            "articles": party.get("articles", []),
        })

    manifest = {
        "pdf": str(pdf_path.resolve()),
        "party_summary": party_summary,
        "data_gaps": topology["data_gaps"],
        "kyc_document_articles": topology["kyc_document_articles"],
    }
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(json.dumps({"pdf": str(pdf_path.resolve()), "manifest": str(manifest_path.resolve())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
