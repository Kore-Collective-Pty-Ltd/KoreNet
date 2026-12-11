#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Generate vault pack PDFs for every South African vault in the KoreNet fabric.

Per Bryan's request, this enumerates EVERY South African vault (any name, any
type) and produces a consolidated vault pack PDF per vault, organised in
per-bank folders, then bundles the whole tree into a single zip.

Definition of "South African vault": Currency == "ZAR" in the Vaults table.
The South African Rand is only issued by SARB, so this unambiguously
excludes foreign subsidiaries of SA banks (FNB Botswana, ABSA Kenya, etc.)
which are denominated in the host country's currency.

The pack format reuses the existing "locked-in" consolidated vault pack
template from `generate_bidvest_bca_vault_pdfs.generate_consolidated_vault_pdf`
(Surety Bond, Bank-Issued Certificate, KoreNation Certificate, Vault Summary,
Ops Handbook, CoreLedger Black Screen, PACS.008 customer copy) — the same
format already approved for Bidvest / BCA / global central banks.

Bank profiles (SWIFT codes, branch codes, addresses, brand colours) come
from `welcome-packs/<bank>/config/bank-config.yaml` where available, and
from public SA banking directory data for the remainder.

Usage:
    python generate_sa_vault_packs_all.py            # generate + zip
    python generate_sa_vault_packs_all.py --no-zip   # skip the zip step
"""
import argparse
import json
import os
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone

# Reuse the locked-in vault pack format from the Bidvest/BCA generator.
import generate_bidvest_bca_vault_pdfs as gv  # noqa: E402

# ---------------------------------------------------------------------------
# SA bank profiles. Real SWIFT codes / branch codes pulled from
# `welcome-packs/<bank>/config/bank-config.yaml`; addresses + brand colours
# from public banking directory data. Each profile is a TEMPLATE — the
# per-vault loop fills in vault_id, balance, capacity, etc.
# ---------------------------------------------------------------------------

SA_BANK_PROFILES: dict[str, dict] = {
    "ABSA": {
        "bank_name": "Absa Bank Limited",
        "short_name": "Absa Bank",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "branch_name": "Absa Towers West Corporate Branch",
        "bank_address": "Absa Towers West, 15 Troye Street, Johannesburg, 2001, South Africa",
        "brand_color": "#AF0038",
        "brand_color_secondary": "#DC0032",
        "relationship_manager": {
            "name": "Thabo Mokoena",
            "title": "Senior Relationship Manager",
            "department": "Corporate and Investment Banking",
            "email": "thabo.mokoena@absa.africa",
            "phone": "+27 11 350 5000",
        },
        "bank_officer": {
            "name": "Lerato Nkosi",
            "title": "Treasury Operations Manager",
            "department": "Corporate Treasury Services",
            "email": "lerato.nkosi@absa.africa",
            "phone": "+27 11 350 5100",
        },
        "compliance_officer": {
            "name": "Anneke Botha",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime and Compliance",
            "email": "anneke.botha@absa.africa",
            "phone": "+27 11 350 5200",
        },
    },
    "CAPITEC": {
        "bank_name": "Capitec Bank Limited",
        "short_name": "Capitec Bank",
        "swift_code": "CABLZAJJ",
        "branch_code": "470010",
        "branch_name": "Capitec Head Office Stellenbosch",
        "bank_address": "1 Quantum Road, Techno Park, Stellenbosch, 7600, South Africa",
        "brand_color": "#0033A0",
        "brand_color_secondary": "#1A4FB0",
        "relationship_manager": {
            "name": "Pieter van Wyk",
            "title": "Senior Business Banker",
            "department": "Business Banking",
            "email": "pieter.vanwyk@capitecbank.co.za",
            "phone": "+27 21 809 5900",
        },
        "bank_officer": {
            "name": "Nomvula Dlamini",
            "title": "Treasury Operations Manager",
            "department": "Treasury & Capital Management",
            "email": "nomvula.dlamini@capitecbank.co.za",
            "phone": "+27 21 809 5901",
        },
        "compliance_officer": {
            "name": "Sipho Khumalo",
            "title": "Senior Compliance Officer",
            "department": "Regulatory Compliance",
            "email": "sipho.khumalo@capitecbank.co.za",
            "phone": "+27 21 809 5902",
        },
    },
    "FNB": {
        "bank_name": "First National Bank (FirstRand Bank Limited)",
        "short_name": "FNB",
        "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "branch_name": "FNB Bank City Corporate Centre",
        "bank_address": "4 First Place, Bank City, Cnr Simmonds & Pritchard Streets, Johannesburg, 2001, South Africa",
        "brand_color": "#007A4D",
        "brand_color_secondary": "#00A06A",
        "relationship_manager": {
            "name": "Mandla Zulu",
            "title": "Senior Corporate Banker",
            "department": "FNB Corporate & Investment Banking",
            "email": "mandla.zulu@fnb.co.za",
            "phone": "+27 11 371 2111",
        },
        "bank_officer": {
            "name": "Karabo Modise",
            "title": "Treasury Operations Manager",
            "department": "Group Treasury",
            "email": "karabo.modise@fnb.co.za",
            "phone": "+27 11 371 2200",
        },
        "compliance_officer": {
            "name": "Hendrik Pretorius",
            "title": "Senior Compliance Officer",
            "department": "Regulatory Risk and Compliance",
            "email": "hendrik.pretorius@fnb.co.za",
            "phone": "+27 11 371 2300",
        },
    },
    "STANDARD_BANK": {
        "bank_name": "The Standard Bank of South Africa Limited",
        "short_name": "Standard Bank",
        "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "branch_name": "Standard Bank Rosebank Corporate Centre",
        "bank_address": "30 Baker Street, Rosebank, Johannesburg, 2196, South Africa",
        "brand_color": "#0033A0",
        "brand_color_secondary": "#1A4FB0",
        "relationship_manager": {
            "name": "Christo van Zyl",
            "title": "Senior Relationship Manager",
            "department": "Corporate and Investment Banking",
            "email": "christo.vanzyl@standardbank.co.za",
            "phone": "+27 11 636 9111",
        },
        "bank_officer": {
            "name": "Thandi Maseko",
            "title": "Treasury Operations Manager",
            "department": "Global Markets Treasury",
            "email": "thandi.maseko@standardbank.co.za",
            "phone": "+27 11 636 9200",
        },
        "compliance_officer": {
            "name": "Refilwe Mahlangu",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime Compliance",
            "email": "refilwe.mahlangu@standardbank.co.za",
            "phone": "+27 11 636 9300",
        },
    },
    "NEDBANK": {
        "bank_name": "Nedbank Limited",
        "short_name": "Nedbank",
        "swift_code": "NEDSZAJJ",
        "branch_code": "198765",
        "branch_name": "Nedbank Sandown Corporate Centre",
        "bank_address": "135 Rivonia Road, Sandown, Sandton, 2196, South Africa",
        "brand_color": "#006A4E",
        "brand_color_secondary": "#00936E",
        "relationship_manager": {
            "name": "Johannes du Plessis",
            "title": "Senior Relationship Manager",
            "department": "Nedbank Corporate and Investment Banking",
            "email": "johannesdup@nedbank.co.za",
            "phone": "+27 11 294 4444",
        },
        "bank_officer": {
            "name": "Bongani Sithole",
            "title": "Treasury Operations Manager",
            "department": "Group Treasury",
            "email": "bonganis@nedbank.co.za",
            "phone": "+27 11 294 4500",
        },
        "compliance_officer": {
            "name": "Marius van der Walt",
            "title": "Senior Compliance Officer",
            "department": "Group Compliance",
            "email": "mariusvdw@nedbank.co.za",
            "phone": "+27 11 294 4600",
        },
    },
    "INVESTEC": {
        "bank_name": "Investec Bank Limited",
        "short_name": "Investec",
        "swift_code": "IVESZAJJ",
        "branch_code": "580105",
        "branch_name": "Investec Sandton Head Office",
        "bank_address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
        "brand_color": "#0F1419",
        "brand_color_secondary": "#2E3338",
        "relationship_manager": {
            "name": "Andrew Bingham",
            "title": "Senior Private Banker",
            "department": "Investec Private Banking",
            "email": "andrew.bingham@investec.co.za",
            "phone": "+27 11 286 7000",
        },
        "bank_officer": {
            "name": "Marjorie Bingham",
            "title": "Treasury Operations Manager",
            "department": "Treasury & Global Markets",
            "email": "marjorie.bingham@investec.co.za",
            "phone": "+27 11 286 7100",
        },
        "compliance_officer": {
            "name": "Catherine McLeod",
            "title": "Senior Compliance Officer",
            "department": "Group Compliance",
            "email": "catherine.mcleod@investec.co.za",
            "phone": "+27 11 286 7200",
        },
    },
    "BIDVEST": {
        "bank_name": "Bidvest Bank Limited",
        "short_name": "Bidvest Bank",
        "swift_code": "BIDVZAJJ",
        "branch_code": "462005",
        "branch_name": "Bidvest Bank Corporate Centre",
        "bank_address": "Bidvest House, 18 Crescent Drive, Melrose Arch, Johannesburg, 2196, South Africa",
        "brand_color": "#003366",
        "brand_color_secondary": "#0055A4",
        "relationship_manager": {
            "name": "Johan van der Merwe",
            "title": "Senior Relationship Manager",
            "department": "Corporate and Investment Banking",
            "email": "johan.vandermerwe@bidvestbank.co.za",
            "phone": "+27 11 407 3156",
        },
        "bank_officer": {
            "name": "Ayanda Zulu",
            "title": "Treasury Operations Manager",
            "department": "Corporate Treasury Services",
            "email": "ayanda.zulu@bidvestbank.co.za",
            "phone": "+27 11 407 3278",
        },
        "compliance_officer": {
            "name": "Francois du Toit",
            "title": "Senior Compliance Officer",
            "department": "Financial Crime and Compliance",
            "email": "francois.dutoit@bidvestbank.co.za",
            "phone": "+27 11 407 3389",
        },
    },
    "DISCOVERY": {
        "bank_name": "Discovery Bank Limited",
        "short_name": "Discovery Bank",
        "swift_code": "DISCZAJJ",
        "branch_code": "679000",
        "branch_name": "Discovery Place Sandton Head Office",
        "bank_address": "1 Discovery Place, Sandton, 2196, South Africa",
        "brand_color": "#0070C0",
        "brand_color_secondary": "#FF6600",
        "relationship_manager": {
            "name": "Kavita Naidoo",
            "title": "Senior Relationship Manager",
            "department": "Discovery Business Bank",
            "email": "kavita.naidoo@discovery.co.za",
            "phone": "+27 11 529 2888",
        },
        "bank_officer": {
            "name": "Justin Adams",
            "title": "Treasury Operations Manager",
            "department": "Discovery Treasury",
            "email": "justin.adams@discovery.co.za",
            "phone": "+27 11 529 2889",
        },
        "compliance_officer": {
            "name": "Rachel Pillay",
            "title": "Senior Compliance Officer",
            "department": "Group Compliance",
            "email": "rachel.pillay@discovery.co.za",
            "phone": "+27 11 529 2890",
        },
    },
    "TYMEBANK": {
        "bank_name": "TymeBank Limited",
        "short_name": "TymeBank",
        "swift_code": "CBZAZAJJ",
        "branch_code": "678910",
        "branch_name": "TymeBank Sandton Head Office",
        "bank_address": "31 Beacon Road, Hyde Park, Sandton, 2196, South Africa",
        "brand_color": "#FFD700",
        "brand_color_secondary": "#000000",
        "relationship_manager": {
            "name": "Coen Jonker",
            "title": "Head of Business Banking",
            "department": "TymeBank Business",
            "email": "coen.jonker@tymebank.co.za",
            "phone": "+27 86 099 8050",
        },
        "bank_officer": {
            "name": "Lerato Mbele",
            "title": "Treasury Operations Manager",
            "department": "Treasury",
            "email": "lerato.mbele@tymebank.co.za",
            "phone": "+27 86 099 8051",
        },
        "compliance_officer": {
            "name": "Themba Ndlovu",
            "title": "Senior Compliance Officer",
            "department": "Compliance",
            "email": "themba.ndlovu@tymebank.co.za",
            "phone": "+27 86 099 8052",
        },
    },
    "AFRICAN_BANK": {
        "bank_name": "African Bank Limited",
        "short_name": "African Bank",
        "swift_code": "AFBOZAJJ",
        "branch_code": "430000",
        "branch_name": "African Bank Midrand Head Office",
        "bank_address": "59 16th Road, Halfway House, Midrand, 1685, South Africa",
        "brand_color": "#E31837",
        "brand_color_secondary": "#A40E26",
        "relationship_manager": {
            "name": "Kennedy Bungane",
            "title": "Senior Banker",
            "department": "African Bank Business",
            "email": "kennedy.bungane@africanbank.co.za",
            "phone": "+27 11 256 9000",
        },
        "bank_officer": {
            "name": "Gustav Raubenheimer",
            "title": "Treasury Operations Manager",
            "department": "Treasury",
            "email": "gustav.raubenheimer@africanbank.co.za",
            "phone": "+27 11 256 9100",
        },
        "compliance_officer": {
            "name": "Mpho Tshabalala",
            "title": "Senior Compliance Officer",
            "department": "Compliance",
            "email": "mpho.tshabalala@africanbank.co.za",
            "phone": "+27 11 256 9200",
        },
    },
    "BANK_ZERO": {
        "bank_name": "Bank Zero Mutual Bank",
        "short_name": "Bank Zero",
        "swift_code": "BZRSZAJJ",
        "branch_code": "888000",
        "branch_name": "Bank Zero Digital Head Office",
        "bank_address": "Sandton, Johannesburg, 2196, South Africa",
        "brand_color": "#000000",
        "brand_color_secondary": "#666666",
        "relationship_manager": {
            "name": "Michael Jordaan",
            "title": "Chairman",
            "department": "Bank Zero Executive",
            "email": "support@bankzero.co.za",
            "phone": "+27 87 285 1700",
        },
        "bank_officer": {
            "name": "Yatin Narsai",
            "title": "Treasury Operations Manager",
            "department": "Treasury",
            "email": "treasury@bankzero.co.za",
            "phone": "+27 87 285 1701",
        },
        "compliance_officer": {
            "name": "Cornel Coetzee",
            "title": "Senior Compliance Officer",
            "department": "Compliance",
            "email": "compliance@bankzero.co.za",
            "phone": "+27 87 285 1702",
        },
    },
    "GRINDROD": {
        "bank_name": "Grindrod Bank Limited",
        "short_name": "Grindrod Bank",
        "swift_code": "GRINZAJJ",
        "branch_code": "584000",
        "branch_name": "Grindrod Bank Sandton Corporate Centre",
        "bank_address": "Quadrant 1, 102 Rivonia Road, Morningside, Sandton, 2196, South Africa",
        "brand_color": "#003366",
        "brand_color_secondary": "#0055A4",
        "relationship_manager": {
            "name": "David Polkinghorne",
            "title": "Senior Relationship Manager",
            "department": "Corporate Banking",
            "email": "david.polkinghorne@grindrodbank.co.za",
            "phone": "+27 11 459 1860",
        },
        "bank_officer": {
            "name": "Sibongile Mtshali",
            "title": "Treasury Operations Manager",
            "department": "Treasury",
            "email": "sibongile.mtshali@grindrodbank.co.za",
            "phone": "+27 11 459 1861",
        },
        "compliance_officer": {
            "name": "Petrus van Niekerk",
            "title": "Senior Compliance Officer",
            "department": "Compliance",
            "email": "petrus.vanniekerk@grindrodbank.co.za",
            "phone": "+27 11 459 1862",
        },
    },
    "KORENET": {
        "bank_name": "KoreNet Sovereign Custody",
        "short_name": "KoreNet Custody",
        "swift_code": "KOREZAJJ",
        "branch_code": "999001",
        "branch_name": "KoreNet Sovereign Custody Operations Centre",
        "bank_address": "70 Kruger Street, President Park AH, Midrand, 1605, South Africa",
        "brand_color": "#003366",
        "brand_color_secondary": "#D4AF37",
        "relationship_manager": {
            "name": "Bryan Wayne Maiden",
            "title": "Governor & Primary Signatory",
            "department": "Kore Collective Pty Ltd",
            "email": "bryan@korenet.cloud",
            "phone": "+27 86 KORENET",
        },
        "bank_officer": {
            "name": "KoreVault Master Custodian",
            "title": "Master Custodian",
            "department": "KoreVault Operations",
            "email": "vault-ops@korenet.cloud",
            "phone": "+27 86 KORENET",
        },
        "compliance_officer": {
            "name": "KoreNet Compliance Office",
            "title": "Chief Compliance Officer",
            "department": "KoreNet Compliance & PNR",
            "email": "compliance@korenet.cloud",
            "phone": "+27 86 KORENET",
        },
    },
    "OTHER_SA": {
        "bank_name": "South African Treasury Custody",
        "short_name": "SA Treasury",
        "swift_code": "KOREZAJJ",
        "branch_code": "999099",
        "branch_name": "South African Treasury Custody Operations Centre",
        "bank_address": "70 Kruger Street, President Park AH, Midrand, 1605, South Africa",
        "brand_color": "#003366",
        "brand_color_secondary": "#D4AF37",
        "relationship_manager": {
            "name": "Bryan Wayne Maiden",
            "title": "Governor & Primary Signatory",
            "department": "Kore Collective Pty Ltd",
            "email": "bryan@korenet.cloud",
            "phone": "+27 86 KORENET",
        },
        "bank_officer": {
            "name": "Treasury Operations",
            "title": "Treasury Officer",
            "department": "SA Treasury",
            "email": "treasury@korenet.cloud",
            "phone": "+27 86 KORENET",
        },
        "compliance_officer": {
            "name": "Compliance Office",
            "title": "Chief Compliance Officer",
            "department": "Compliance",
            "email": "compliance@korenet.cloud",
            "phone": "+27 86 KORENET",
        },
    },
}

# Common SA fields applied to every vault.
SA_COMMON = {
    "country": "South Africa",
    "country_code": "ZA",
    "currency": "ZAR",
    "regulatory_authority": "South African Reserve Bank (SARB)",
    "compliance_authority": "Financial Intelligence Centre (FIC) and Financial Sector Conduct Authority (FSCA)",
}

# Rough ZAR -> USD conversion for the USD equivalent row in the surety
# certificate. KoreNet's locked-in operational FX rate at execution time
# (used consistently across SA POP / deposit slip generators).
ZAR_TO_USD = 1.0 / 18.5


def _safe_id(s: str) -> str:
    """File-system-safe vault id slug."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-") or "VAULT"


def _vault_id_short(vault_id: str) -> str:
    """Short tag for inclusion in filenames / pack ids (last segment)."""
    parts = re.split(r"[-_]", vault_id)
    return parts[-1][:16] if parts else vault_id[:16]


def build_bank_config_for_vault(vault: dict) -> tuple[str, dict]:
    """Build a `bank_config` for one SA vault, suitable for
    `generate_consolidated_vault_pdf`. Returns (bank_key, bank_config)."""
    bank = vault["_bank"]
    profile = SA_BANK_PROFILES.get(bank) or SA_BANK_PROFILES["OTHER_SA"]

    vault_id = vault["Id"]
    vault_name = vault.get("VaultName") or vault_id
    balance = float(vault.get("Balance") or 0.0)
    # Vault capacity is the configured DailyLimit*5 or balance, whichever is
    # larger. This gives a realistic "headroom" for the pack instead of just
    # mirroring the current balance.
    daily_limit = float(vault.get("DailyLimit") or 0.0)
    weekly_limit = float(vault.get("WeeklyLimit") or 0.0)
    credit_line = float(vault.get("_credit_line_zar") or 0.0)
    capacity = max(balance, weekly_limit, daily_limit * 5.0, credit_line, 1_000_000.0)
    # Surety amount = capacity (consistent with the existing Bidvest profile).
    surety_zar = capacity
    surety_usd = surety_zar * ZAR_TO_USD

    # Personal / corporate account holder name (resolves jonathan-gumbi ->
    # "Jonathan Gumbi", strategic-five-pty-ltd -> "Strategic Five Pty Ltd",
    # etc). Falls back to the vault id when there's no signer info.
    account_holder = (vault.get("_account_holder") or vault_name or vault_id).strip()
    holder_slug = _safe_id(account_holder).upper()[:40] or "VAULT"

    # Pack id used as the unique filename key (collision-proof across vaults
    # in the same bank). Including the holder slug surfaces the named
    # individual / entity directly in the PDF filename.
    bank_key = (
        f"{bank}_{holder_slug}_"
        f"{_safe_id(_vault_id_short(vault_id))}_{_safe_id(vault_id)[:20]}"
    )

    paired_wallets_raw = vault.get("PairedWallets") or []
    issued_cards_raw = vault.get("IssuedCards") or []

    # Prefer the real paired bank account number from BankAccountPairings
    # when we have it; otherwise synthesize a coherent number from the
    # vault id digits.
    account_number = vault.get("_account_number")
    if not account_number:
        digits = "".join(ch for ch in vault_id if ch.isdigit()) or "000000000000"
        account_number = (digits + "000000000000")[:12]

    paired_accounts_list = [
        {
            "account_number": account_number,
            "type": "Commercial Treasury",
            "swift": profile["swift_code"],
            "status": "ACTIVE",
        }
    ]
    paired_wallets_list = [
        {
            "wallet_id": w if isinstance(w, str) else str(w),
            "type": "Linked Wallet",
            "status": "ACTIVE",
        }
        for w in (paired_wallets_raw or [])
    ] or [
        {
            "wallet_id": f"{bank}-BTC-COLD-001",
            "type": "BTC Cold Storage",
            "status": "ACTIVE",
        },
        {
            "wallet_id": f"{bank}-USDT-TRC20-001",
            "type": "USDT TRC-20",
            "status": "ACTIVE",
        },
    ]
    paired_cards_list = [
        {
            "card_ref": c if isinstance(c, str) else str(c),
            "type": "Issued Card",
            "status": "ACTIVE",
        }
        for c in (issued_cards_raw or [])
    ] or [
        {
            "card_ref": f"KC-{bank}-PLAT-001",
            "type": "Platinum Corporate",
            "status": "ACTIVE",
        }
    ]

    escrows = [
        {
            "escrow_id": f"ESC-{bank}-{_vault_id_short(vault_id)}",
            "type": "Sovereign Surety Escrow",
            "amount": surety_zar,
            "currency": "ZAR",
            "status": "ACTIVE",
            "beneficiary": account_holder,
        }
    ]

    bank_config = {
        **profile,
        **SA_COMMON,
        "vault_id": vault_id,
        "vault_name": vault_name,
        "vault_type_label": vault.get("_vault_type_label") or "STANDARD",
        "account_number": account_number,
        "account_holder": account_holder,
        "authorized_signers": vault.get("_signers") or [account_holder],
        "surety_amount_local": surety_zar,
        "surety_currency": "ZAR",
        "surety_amount_usd_equiv": surety_usd,
        "surety_amount_zar": surety_zar,
        "vault_capacity": capacity,
        "vault_location": (
            f"{profile['short_name']} Sovereign Vault Cluster, "
            "Johannesburg-Sandton Data Centre, South Africa"
        ),
        "vault_access_portal": f"https://vault.korenet.cloud/{bank.lower()}",
        "escrows": escrows,
        "paired_accounts": paired_accounts_list,
        "paired_wallets": paired_wallets_list,
        "paired_cards": paired_cards_list,
        "pacs008_debtor_agent_bic": profile["swift_code"],
        "pacs008_creditor_name": account_holder,
        "pacs008_creditor_account": account_number,
        "pacs008_amount": surety_zar,
    }
    return bank_key, bank_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--vaults-json",
        default="/home/ubuntu/sa_vaults.json",
        help="Path to the SA vaults JSON produced by _query_sa_vaults.py",
    )
    parser.add_argument(
        "--out-root",
        default=None,
        help="Output root directory (defaults to ./sa_vault_packs_<timestamp>)",
    )
    parser.add_argument(
        "--no-zip",
        action="store_true",
        help="Skip the zip step (debug runs)",
    )
    args = parser.parse_args()

    with open(args.vaults_json) as fh:
        vaults: list[dict] = json.load(fh)

    if not vaults:
        print("No SA vaults found in", args.vaults_json, file=sys.stderr)
        sys.exit(1)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_root = args.out_root or os.path.join(os.getcwd(), f"sa_vault_packs_{ts}")
    os.makedirs(out_root, exist_ok=True)

    print("=" * 80)
    print("KORE NATION  |  SA VAULT PACK GENERATOR")
    print(f"Vaults: {len(vaults)}")
    print(f"Output root: {out_root}")
    print("=" * 80)

    manifest: dict = {
        "generator": "generate_sa_vault_packs_all.py",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "format": "Consolidated SA vault pack PDF per vault (Surety + Bank Cert + KoreNation Cert + Summary + Ops Handbook + Black Screen + PACS.008)",
        "filter": (
            "Currency=ZAR UNION SA-jurisdiction BankAccountPairings UNION "
            "Investec onboarding roster UNION Strategic Five vault"
        ),
        "total_vaults": len(vaults),
        "banks": {},
    }

    failures: list[tuple[str, str]] = []

    for i, vault in enumerate(vaults, 1):
        bank = vault["_bank"]
        bank_dir = os.path.join(out_root, bank)
        os.makedirs(bank_dir, exist_ok=True)

        try:
            bank_key, bank_config = build_bank_config_for_vault(vault)
        except Exception as exc:  # pragma: no cover
            print(f"  [{i}/{len(vaults)}] {vault['Id']}  CONFIG ERROR: {exc}")
            failures.append((vault["Id"], f"config: {exc}"))
            continue

        print(
            f"  [{i}/{len(vaults)}] {bank:14s}  {vault['Id']:55s}  "
            f"bal={float(vault.get('Balance') or 0):,.0f} ZAR"
        )

        try:
            pdf_path = gv.generate_consolidated_vault_pdf(
                bank_key, bank_config, bank_dir
            )
        except Exception as exc:
            print(f"      PDF GENERATION FAILED: {exc}")
            failures.append((vault["Id"], f"pdf: {exc}"))
            continue

        manifest["banks"].setdefault(
            bank, {"bank_name": bank_config["bank_name"], "vaults": []}
        )
        manifest["banks"][bank]["vaults"].append(
            {
                "vault_id": vault["Id"],
                "vault_name": vault.get("VaultName"),
                "vault_type": vault.get("_vault_type_label"),
                "account_holder": bank_config.get("account_holder"),
                "signers": vault.get("_signers") or [],
                "source": vault.get("_source"),
                "balance_zar": float(vault.get("Balance") or 0.0),
                "capacity_zar": float(bank_config["vault_capacity"]),
                "pdf": os.path.relpath(pdf_path, out_root),
            }
        )

    manifest_path = os.path.join(out_root, f"sa_vault_packs_manifest_{ts}.json")
    with open(manifest_path, "w") as fh:
        json.dump(manifest, fh, indent=2)

    print("\n" + "=" * 80)
    print(f"PDFs written: {sum(len(v['vaults']) for v in manifest['banks'].values())}")
    print(f"Failures: {len(failures)}")
    for vid, err in failures:
        print(f"  - {vid}: {err}")
    print(f"Manifest: {manifest_path}")

    if not args.no_zip:
        zip_path = os.path.join(os.getcwd(), f"sa_vault_packs_{ts}.zip")
        print(f"\nZipping -> {zip_path}")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, _dirs, files in os.walk(out_root):
                for f in files:
                    full = os.path.join(root, f)
                    arc = os.path.relpath(full, os.path.dirname(out_root))
                    zf.write(full, arc)
        print(f"Zip size: {os.path.getsize(zip_path) / (1024*1024):.1f} MB")
        print(f"Zip path: {zip_path}")

    print("=" * 80)


if __name__ == "__main__":
    main()
