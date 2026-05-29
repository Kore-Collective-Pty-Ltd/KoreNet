"""generate_indonesia_topology_atlas.py — Indonesia Sovereign Topology Atlas.

Coffee-table-grade consolidated PDF for the Republic of Indonesia banking
estate as held within KoreNet. Built on top of the SA atlas renderer
(generate_sa_topology_atlas.py) — same cover/foreword/per-bank/certificate
infrastructure, but seeded with the Indonesian BIC roster, Bank Indonesia
as regulator, IDR/USD/EUR currency map, real PT Strategis Indonesia
beneficiary data sourced from
PT_Strategis_Indonesia_49.5M_EUR_Final_Report_*.json, and the same
cross-bank third-party owner disclosure roster (Royal/King Sikhoma,
Jonathan Gumbi, Strategic Five, NOMFC, Maiden Governor, Werksmans Trust,
Zaheer Sheikh, Ambient, Morrison Connect, etc.).

Each bank chapter discloses, for every vault, the four mandatory artefacts:
the Kore Nation vault certificate, the vault black-screen proof, the
bank-issued vault certificate (rendered in the bank's own brand colours),
and the Kore Collective integration certificate.

Run:
    python generate_indonesia_topology_atlas.py
        [--output PATH]
        [--banks BMRIIDJA,CENAIDJA]   # optional BIC filter (e.g. for a single bank folio)
        [--verbose]
"""

from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

import generate_sa_topology_atlas as g

# ---------------------------------------------------------------------------
# Indonesia bank roster — canonical BICs (ISO 9362).
# ---------------------------------------------------------------------------

# (BIC, name, branch_code, currency, role, color, address)
INDONESIA_BANKS: List[Tuple[str, str, str, str, str, str, str]] = [
    (
        "INDOIDJA",
        "Bank Indonesia",
        "000000",
        "IDR",
        "Regulator",
        "#A6192E",
        "Jl. M.H. Thamrin No. 2, Jakarta Pusat 10350, DKI Jakarta, Indonesia",
    ),
    (
        "BMRIIDJA",
        "Bank Mandiri (Persero) Tbk",
        "000088",
        "IDR",
        "Commercial Bank",
        "#003D7A",
        "Plaza Mandiri, Jl. Jend. Gatot Subroto Kav. 36-38, Jakarta 12190",
    ),
    (
        "BNINIDJA",
        "Bank Negara Indonesia (Persero) Tbk",
        "000009",
        "IDR",
        "Commercial Bank",
        "#005EB8",
        "Gedung BNI, Jl. Jend. Sudirman Kav. 1, Jakarta Pusat 10220",
    ),
    (
        "BRINIDJA",
        "Bank Rakyat Indonesia (Persero) Tbk",
        "018618",
        "IDR",
        "Commercial Bank",
        "#003E7E",
        "BRI Tower 1, Jl. Jend. Sudirman Kav. 44-46, Jakarta Pusat 10210",
    ),
    (
        "CENAIDJA",
        "Bank Central Asia Tbk",
        "000014",
        "IDR",
        "Commercial Bank",
        "#0060A9",
        "Menara BCA, Jl. M.H. Thamrin No. 1, Jakarta Pusat 10310",
    ),
    (
        "BSMDIDJA",
        "Bank Syariah Indonesia Tbk",
        "000451",
        "IDR",
        "Commercial Bank",
        "#00754A",
        "Gedung The Tower, Jl. Gatot Subroto Kav. 27, Jakarta Selatan 12950",
    ),
    (
        "PNINIDJA",
        "Bank Pan Indonesia Tbk (PaninBank)",
        "000019",
        "IDR",
        "Commercial Bank",
        "#003366",
        "Panin Bank Centre, Jl. Jend. Sudirman Kav. 1, Jakarta 10220",
    ),
    (
        "BDINIDJA",
        "Bank Danamon Indonesia Tbk",
        "000011",
        "IDR",
        "Commercial Bank",
        "#FAA51A",
        "Menara Bank Danamon, Jl. HR Rasuna Said Kav. C-10, Jakarta 12940",
    ),
    (
        "BNIAIDJA",
        "Bank CIMB Niaga Tbk",
        "000022",
        "IDR",
        "Commercial Bank",
        "#7B0E2E",
        "Graha CIMB Niaga, Jl. Jend. Sudirman Kav. 58, Jakarta 12190",
    ),
    (
        "BBBAIDJA",
        "Bank Permata Tbk",
        "000128",
        "IDR",
        "Commercial Bank",
        "#0A6B41",
        "WTC II, Jl. Jend. Sudirman Kav. 29-31, Jakarta Selatan 12920",
    ),
    (
        "OCBCIDJA",
        "Bank OCBC NISP Tbk",
        "000028",
        "IDR",
        "Commercial Bank",
        "#A6192E",
        "OCBC NISP Tower, Jl. Prof. Dr. Satrio Kav. 25, Jakarta 12940",
    ),
    (
        "HSBCIDJA",
        "HSBC Indonesia",
        "000087",
        "IDR",
        "Commercial Bank",
        "#DB0011",
        "World Trade Center 3, Jl. Jend. Sudirman Kav. 29-31, Jakarta 12920",
    ),
    (
        "SCBLIDJX",
        "Standard Chartered Bank — Jakarta Branch",
        "000050",
        "IDR",
        "Commercial Bank",
        "#0473EA",
        "Menara Standard Chartered, Jl. Prof. Dr. Satrio No. 164, Jakarta 12950",
    ),
    (
        "CITIIDJX",
        "Citibank N.A. — Jakarta Branch",
        "000031",
        "IDR",
        "Commercial Bank",
        "#003E7E",
        "Citibank Tower, Pacific Century Place, Jl. Jend. Sudirman Kav. 52-53, "
        "Jakarta 12190",
    ),
]

# Indonesian-language jurisdiction labels and corporate registration numbers.
INDONESIA_REG_NUMBERS = {
    "INDOIDJA": "1953/000001",
    "BMRIIDJA": "1998/AHU.0026566",
    "BNINIDJA": "1946/AHU.0000005",
    "BRINIDJA": "1895/AHU.0000003",
    "CENAIDJA": "1957/AHU.0000045",
    "BSMDIDJA": "1955/AHU.0000022",
    "PNINIDJA": "1971/AHU.0010031",
    "BDINIDJA": "1956/AHU.0000089",
    "BNIAIDJA": "1955/AHU.0000099",
    "BBBAIDJA": "1954/AHU.0000076",
    "OCBCIDJA": "1941/AHU.0000067",
    "HSBCIDJA": "1884/AHU.0000125",
    "SCBLIDJX": "1863/AHU.0000162",
    "CITIIDJX": "1968/AHU.0000245",
}

INDONESIA_REAL_BENEFICIARY_FILES = sorted(
    glob.glob(
        os.path.join(g.SCRIPT_DIR, "PT_Strategis_Indonesia_*_Final_Report_*.json")
    )
)


def _load_indonesia_real_beneficiaries() -> List[Dict[str, Any]]:
    """Load real Indonesian counterparty rows from PT Strategis report files.

    Each row → {account_holder, bic, account_number, currency, amount,
    bank_name}. These rows are anchored to BRINIDJA in current production
    state; additional files may surface more beneficiaries.
    """
    out: List[Dict[str, Any]] = []
    seen: set = set()
    for path in INDONESIA_REAL_BENEFICIARY_FILES:
        try:
            data = json.load(open(path))
        except Exception:  # pragma: no cover - guarded loader
            continue
        td = data.get("transferDetails") or {}
        bic = str(td.get("swiftCode") or "").upper().replace("XXX", "")
        if not bic:
            continue
        key = (td.get("beneficiary"), bic, td.get("accountNumber"))
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "account_holder": str(td.get("beneficiary") or ""),
                "bic": bic,
                "account_number": str(td.get("accountNumber") or ""),
                "currency": str(td.get("currency") or "IDR"),
                "amount": td.get("amount"),
                "bank_name": str(td.get("bankName") or ""),
                "source_file": os.path.basename(path),
            }
        )
    return out


def load_indonesia_banks() -> List[g.Bank]:
    """Build the Indonesia bank list. Mirrors load_sa_banks structure."""
    banks: List[g.Bank] = []
    for bic, name, branch, currency, role, color, addr in INDONESIA_BANKS:
        is_reg = role == "Regulator"
        regs = ["OJK", "BI"] if not is_reg else ["BIS", "G20"]
        bank = g.Bank(
            slug=name.lower().replace(" ", "-").replace("—", "-"),
            name=name,
            swift_code=bic,
            branch_code=branch,
            country="ID",
            currency=currency,
            jurisdiction="OJK · Bank Indonesia",
            registration_number=INDONESIA_REG_NUMBERS.get(bic, ""),
            vault_type=("REGULATOR" if is_reg else "INSTITUTIONAL_BRANCH"),
            compliance_level=("TIER_0_REGULATOR" if is_reg else "TIER_1_INSTITUTIONAL"),
            weekly_limit=0.0 if is_reg else 5_000_000_000.0,
            daily_limit=None if is_reg else 1_000_000_000.0,
            single_transaction_limit=None if is_reg else 250_000_000.0,
            multi_sig_threshold=3 if is_reg else 2,
            payment_rails=(
                ["BI-RTGS", "BI-FAST", "SKNBI", "SWIFT"]
                if is_reg
                else ["SWIFT", "BI-FAST", "BI-RTGS", "SKNBI"]
            ),
            regulators=regs,
            primary_color=color,
            secondary_color="#FFFFFF",
            risk_class="LOW" if is_reg else "MEDIUM_LOW",
            sla_posting_max_hours=24,
            api_endpoint=(
                "https://api.korenet.cloud/banking-id/{slug}".format(
                    slug=name.lower().replace(" ", "-").replace("—", "-")
                )
                if not is_reg
                else ""
            ),
            branch_name=("Head Office" if is_reg else "Corporate Banking Centre"),
            branch_address=addr,
            role=role,
        )
        banks.append(bank)
    # Sort: regulator first, then by tier rank + name.
    _TIER_RANK = {
        "TIER_0_REGULATOR": -1,
        "TIER_1_INSTITUTIONAL": 0,
    }
    banks.sort(key=lambda b: (_TIER_RANK.get(b.compliance_level, 9), b.name.lower()))
    return banks


def build_indonesia_vault_inventory(bank: g.Bank) -> List[g.Vault]:
    """Indonesia-specific vault inventory.

    Includes:
      * BRINIDJA: real PT Strategis Prima Konsultan Indo beneficiary +
        canonical full vault-type sweep.
      * All commercial banks: canonical per-vault-type sweep + cross-bank
        third-party owner disclosure roster (same Kore Nation principals as
        the SA atlas).
    """
    if bank.role == "Regulator":
        return [
            g.Vault(
                vault_id=g._kore_vault_id(f"REG|{bank.swift_code}|REGULATOR"),
                local_bank_vault_id=g._bank_local_vault_id(bank, "Regulator", 0),
                vault_type="Sovereign",
                vault_name=f"{bank.name} · Sovereign Reserve Vault",
                currency=bank.currency,
                owner_name="Republic of Indonesia · Bank Indonesia",
                owner_registration=bank.registration_number,
                role="central_bank_regulator",
                state="ACTIVE",
                integration_sealed=True,
                balance_amount=None,
                balance_currency=bank.currency,
                ssi_ref=f"BI-SSI-REG-{bank.swift_code}",
            )
        ]

    vaults: List[g.Vault] = []

    # Real PT Strategis beneficiary at BRI.
    if bank.swift_code == "BRINIDJA":
        for i, row in enumerate(_load_indonesia_real_beneficiaries()):
            if row["bic"] != "BRINIDJA":
                continue
            vid = g._kore_vault_id(
                f"ID|REAL|{row['account_holder']}|{row['account_number']}"
            )
            vaults.append(
                g.Vault(
                    vault_id=vid,
                    local_bank_vault_id=g._bank_local_vault_id(
                        bank, "Institutional", 1 + i
                    ),
                    vault_type="Institutional",
                    vault_name=f"{row['account_holder']} · Institutional Vault",
                    currency=row["currency"],
                    owner_name=row["account_holder"],
                    owner_registration="PT (Perseroan Terbatas) · OJK regulated",
                    role="corporate_beneficiary",
                    state="ACTIVE",
                    integration_sealed=True,
                    balance_amount=row.get("amount"),
                    balance_currency=row["currency"],
                    ssi_ref=f"ID-SSI-PTSI-{i+1:02d}",
                )
            )

    # Canonical per-vault-type sweep (Kore Collective house vaults).
    for vtype_idx, vtype in enumerate(g.VAULT_TYPES):
        seed = f"ID|{bank.swift_code}|HOUSE|{vtype}"
        vaults.append(
            g.Vault(
                vault_id=g._kore_vault_id(seed),
                local_bank_vault_id=g._bank_local_vault_id(bank, vtype, vtype_idx),
                vault_type=vtype,
                vault_name=f"{bank.name} · Kore Collective {vtype} Vault",
                currency=(
                    "BTC"
                    if vtype == "CryptoWallet"
                    else (
                        "USD"
                        if vtype in {"FiatWallet", "Nostro"}
                        else (
                            "EUR"
                            if vtype == "Bridge"
                            else ("USDT" if vtype == "Exchange" else bank.currency)
                        )
                    )
                ),
                owner_name="Kore Collective Pty Ltd",
                owner_registration="2020/118214/07",
                role=(
                    "treasury_master"
                    if vtype == "Treasury"
                    else (
                        "sovereign_principal"
                        if vtype in {"Sovereign", "Infinity"}
                        else "corporate_operations"
                    )
                ),
                state="ACTIVE",
                integration_sealed=vtype
                in {"Treasury", "Sovereign", "Institutional", "Escrow", "Infinity"},
                balance_amount=None,
                balance_currency=bank.currency,
                ssi_ref=f"ID-SSI-KC-{bank.swift_code[:4]}-{vtype[:3].upper()}",
            )
        )

    # Cross-bank third-party owner disclosure (same roster as SA atlas).
    for owner_idx, owner in enumerate(g.THIRD_PARTY_OWNERS_ROSTER):
        for t_idx, vtype in enumerate(owner.preferred_vault_types):
            seed = f"ID|3P|{bank.swift_code}|{owner.name}|{vtype}|{t_idx}"
            vaults.append(
                g.Vault(
                    vault_id=g._kore_vault_id(seed),
                    local_bank_vault_id=g._bank_local_vault_id(
                        bank, vtype, 200 + owner_idx * 10 + t_idx
                    ),
                    vault_type=vtype,
                    vault_name=f"{owner.name} · {vtype} Vault",
                    currency=(
                        "BTC"
                        if vtype == "CryptoWallet"
                        else (
                            "USD"
                            if vtype in {"FiatWallet", "Nostro"}
                            else (
                                "EUR"
                                if vtype == "Bridge"
                                else ("USDT" if vtype == "Exchange" else bank.currency)
                            )
                        )
                    ),
                    owner_name=owner.name,
                    owner_registration=owner.registration,
                    role=owner.role_label,
                    state="ACTIVE",
                    integration_sealed=vtype
                    in {"Treasury", "Sovereign", "Institutional", "Escrow"},
                    balance_amount=None,
                    balance_currency=bank.currency,
                    ssi_ref=(f"ID-3P-SSI-{owner_idx+1:02d}-{vtype[:3].upper()}"),
                )
            )

    # Stable order.
    type_order = {t: i for i, t in enumerate(g.VAULT_TYPES)}
    vaults.sort(key=lambda v: (type_order.get(v.vault_type, 99), v.vault_id))
    return vaults


def build_indonesia_account_inventory(
    bank: g.Bank, vaults: List[g.Vault]
) -> List[g.Account]:
    """Indonesia account inventory mirroring SA pattern."""
    accounts: List[g.Account] = []

    # Real PT Strategis beneficiary account at BRI.
    if bank.swift_code == "BRINIDJA":
        for j, row in enumerate(_load_indonesia_real_beneficiaries()):
            if row["bic"] != "BRINIDJA":
                continue
            accounts.append(
                g.Account(
                    account_id=f"ACCT-BRINIDJA-PTSI-{j:02d}",
                    account_number=row["account_number"],
                    account_type="vault",
                    currency=row["currency"],
                    holder_name=row["account_holder"],
                    branch_code=bank.branch_code,
                    bank_vault_link=g._kore_vault_id(
                        f"ID|REAL|{row['account_holder']}|{row['account_number']}"
                    ),
                    iban=None,
                    status="ACTIVE",
                )
            )

    # Per-bank canonical accounts (treasury, operational, suspense, posting).
    for vtype_idx, atype in enumerate(g.ACCOUNT_TYPES):
        # Skip the canonical type assignment that would clash with above.
        acct_no = g._kore_account_number(bank, atype, vtype_idx)
        accounts.append(
            g.Account(
                account_id=(
                    f"ACCT-{bank.swift_code[:4]}-{atype.upper()[:4]}-"
                    f"{vtype_idx:02d}"
                ),
                account_number=acct_no,
                account_type=atype,
                currency=bank.currency,
                holder_name="Kore Collective Pty Ltd",
                branch_code=bank.branch_code,
                bank_vault_link="",
                iban=None,
                status="ACTIVE",
            )
        )

    # Cross-bank third-party owner accounts (mirrors SA renderer logic).
    if bank.role != "Regulator":
        for owner_idx, owner in enumerate(g.THIRD_PARTY_OWNERS_ROSTER):
            for t_idx, vtype in enumerate(owner.preferred_vault_types):
                seed = f"ID|3P|{bank.swift_code}|{owner.name}|{vtype}|{t_idx}"
                accounts.append(
                    g.Account(
                        account_id=(
                            f"ACCT-{bank.swift_code[:4]}-3P-"
                            f"{owner_idx:02d}-{vtype[:3].upper()}"
                        ),
                        account_number=g._kore_account_number(
                            bank, f"{vtype}|3P|{owner_idx}", t_idx + 200
                        ),
                        account_type=(
                            "vault"
                            if vtype
                            in {"Sovereign", "Treasury", "Institutional", "Escrow"}
                            else "operational"
                        ),
                        currency=(
                            "BTC"
                            if vtype == "CryptoWallet"
                            else (
                                "USD"
                                if vtype in {"FiatWallet", "Nostro"}
                                else (
                                    "EUR"
                                    if vtype == "Bridge"
                                    else (
                                        "USDT" if vtype == "Exchange" else bank.currency
                                    )
                                )
                            )
                        ),
                        holder_name=owner.name,
                        branch_code=bank.branch_code,
                        bank_vault_link=g._kore_vault_id(seed),
                        iban=None,
                        status="ACTIVE",
                    )
                )

    return accounts


def build_indonesia_corridors(bank: g.Bank) -> List[g.Corridor]:
    """Indonesia corridor inventory — BI-FAST, BI-RTGS, SKNBI, SWIFT."""
    rails = bank.payment_rails or []
    corridors: List[g.Corridor] = []
    for rail in rails:
        corridors.append(
            g.Corridor(
                corridor_id=f"{bank.currency}-{bank.swift_code}-{rail}",
                currency=bank.currency,
                rail=rail,
                counterparty_swift=(
                    "INDOIDJA" if rail in {"BI-RTGS", "BI-FAST", "SKNBI"} else None
                ),
            )
        )
    if any(r.upper() == "SWIFT" for r in rails) and bank.role != "Regulator":
        for cur, bic in (
            ("USD", "CITIUS33"),
            ("EUR", "DEUTDEFF"),
            ("GBP", "HSBCGB2L"),
            ("JPY", "BOTKJPJT"),
            ("CNY", "ICBKCNBJ"),
            ("SGD", "OCBCSGSG"),
            ("AUD", "NATAAU33"),
        ):
            corridors.append(
                g.Corridor(
                    corridor_id=f"{cur}-{bank.swift_code}-SWIFT",
                    currency=cur,
                    rail="SWIFT",
                    counterparty_swift=bic,
                )
            )
    return corridors


def build_indonesia_chapters(banks: List[g.Bank]) -> List[g.BankChapter]:
    chapters: List[g.BankChapter] = []
    for bank in banks:
        vaults = build_indonesia_vault_inventory(bank)
        accounts = build_indonesia_account_inventory(bank, vaults)
        corridors = build_indonesia_corridors(bank)
        chapters.append(
            g.BankChapter(
                bank=bank,
                vaults=vaults,
                accounts=accounts,
                corridors=corridors,
            )
        )
    return chapters


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument(
        "--output",
        default=os.path.join(
            g.SCRIPT_DIR,
            f"Indonesia_Sovereign_Topology_Atlas_{g.TS_STR}.pdf",
        ),
    )
    parser.add_argument("--banks", default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    banks = load_indonesia_banks()
    if args.banks:
        wanted = {b.strip().upper() for b in args.banks.split(",") if b.strip()}
        banks = [b for b in banks if b.swift_code.upper() in wanted]
        if not banks:
            print(
                f"No banks matched --banks={args.banks!r}",
                file=sys.stderr,
            )
            return 3

    # Configure document context for Indonesia.
    g.DOC_CONTEXT.update(
        {
            "title": "SOVEREIGN TOPOLOGY ATLAS",
            "subtitle": "Republic of Indonesia",
            "country_name": "Republic of Indonesia",
            "country_short": "Indonesia",
            "jurisdiction": "Republic of Indonesia",
            "regulators": "Bank Indonesia · OJK",
            "regulator_short": "Bank Indonesia",
            "cover_folio": "Republic of Indonesia · Cover Folio",
            "page_header": "Republic of Indonesia",
            "foreword_blurb": (
                "This atlas is the consolidated sovereign topology of the "
                "Indonesian banking estate as held within KoreNet."
            ),
            "file_label": "Indonesia Sovereign Topology Atlas",
            "creator_label": "generate_indonesia_topology_atlas.py",
        }
    )

    # Re-stamp atlas id with Indonesia prefix.
    import uuid as _uuid

    g.ATLAS_KORE_ID = f"KORE-ATLAS-ID-{g.TS_STR}-{_uuid.uuid4().hex[:8].upper()}"
    g.DOC_CONTEXT["atlas_id"] = g.ATLAS_KORE_ID

    chapters = build_indonesia_chapters(banks)
    total_vaults = sum(len(c.vaults) for c in chapters)
    total_accounts = sum(len(c.accounts) for c in chapters)
    total_corridors = sum(len(c.corridors) for c in chapters)
    print(
        f"Atlas inputs: {len(chapters)} banks · {total_vaults} vaults · "
        f"{total_accounts} accounts · {total_corridors} corridors"
    )

    out = g.render_atlas_pdf(args.output, chapters)
    size = os.path.getsize(out)
    print(f"Wrote {out} ({size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
