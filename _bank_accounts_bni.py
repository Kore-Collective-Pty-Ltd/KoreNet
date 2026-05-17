"""Bank Negara Indonesia (BNI) account data for statement generation."""

BANK_CONFIG = {
    "bank_name": "Bank Negara Indonesia (Persero) Tbk",
    "bank_legal_name": "PT Bank Negara Indonesia (Persero) Tbk",
    "registration": "1946-07-05",
    "swift_code": "BNINIDJAXXX",
    "branch_code": "000",
    "branch_name": "BNI Corporate Treasury",
    "branch_address": "Jl. Jend. Sudirman Kav. 1, Jakarta Pusat 10220, Indonesia",
    "fsp_number": "N/A",
    "regulatory_body": "Otoritas Jasa Keuangan (OJK) / Bank Indonesia",
    "phone": "+62 21 5728387",
    "fax": "+62 21 5728053",
    "brand_color": "#F47920",
}

BANK_CONTACTS = [
    {
        "contact_id": "BNI-CONTACT-001",
        "name": "Mr. Abu Santosa",
        "title": "Director of Treasury and International Banking",
        "department": "Treasury Operations",
        "username": "treasuryops",
        "email": "corptreasury@bni.co.id",
        "role": "PRIMARY",
        "status": "ACTIVE",
    },
]

TREASURY_ACCOUNTS = []

OPERATIONAL_ACCOUNTS = []

VAULT_ACCOUNTS = []
