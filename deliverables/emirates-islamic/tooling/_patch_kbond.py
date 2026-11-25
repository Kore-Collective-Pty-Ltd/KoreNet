#!/usr/bin/env python3
from pathlib import Path

p = Path(__file__).parent / "build_pack.py"
s = p.read_text(encoding="utf-8")

# 1. New document entry after 15_RELEASE_VALIDATION
anchor = '    ("15_RELEASE_VALIDATION", "Release Validation", "Local artefact checks only", []),\n]'
new_doc = '''    ("15_RELEASE_VALIDATION", "Release Validation", "Local artefact checks only", []),
    ("16_KBOND_FOUNDING_SERIES", "KoreBond Founding Series", "DRAFT — chain issuance pending governed execution", [
        section("KoreBond instrument",
                "KoreBond is the platform's multi-series ERC-1155 bond instrument deployed on KoreChain (chain 7777) at contract 0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25. Each series carries ISIN, issuer, currency, principal, couponBps and tenor, settles in KUSDv2 (M1 settlement token, 6 decimals), and reports into the monetary layers: NCD and large-time-deposit series into M3 (KBOND-M3), treasury-bill, commercial-paper, negotiable-instrument and eligible-bond series into M4 (KBOND-M4)."),
        section("Proposed founding series — Emirates Islamic Bank",
                "Series id KBOND-EIB-FOUNDING-2026, issuer Emirates Islamic Bank PJSC, instrument class NEGOTIABLE_INSTRUMENT (M4 layer), denominated currency AED, proposed face 1,000,000 units at 1 KUSDv2 principal per unit, coupon 0.00%, tenor to 2099-12-31 UTC, receiver 0x97eae5eab9c8c364672a239f5ca5d45616c4d943 (platform issuer treasury). The ISIN field in kbond/kbond_series_source.json is PROVISIONAL — the bank's own ISIN replaces it before execution. The face value is a proposal by the onboarding sponsor and MUST be confirmed or amended by the owner before the governed runbook executes."),
        section("Issuance path — gated",
                "Chain issuance executes ONLY through the governed path: Scripts/korebond_issue_series.py issue --bond-address 0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25 --source kbond/kbond_series_source.json, run under runbook RB-KORECHAIN-KOREBOND-SERIES authority on the executor. Transactions are signed by the korechain-korebond-issuer P-256K HSM key inside Azure Key Vault korenet-genesis-hsm — the private key never leaves the vault. This pack contains no signing material and asserts no issued series: the certificate JSON in kbond/ is DRAFT_PENDING_CHAIN_ISSUANCE."),
        section("Evidence",
                "On execution the driver emits a hash-addressed evidence document under deployments/sovereign_evidence/stage10 carrying the SeriesIssued transaction hash, block and series id. That receipt is the only proof of issuance — this letter is not."),
    ]),
]'''
assert anchor in s, "doc anchor"
s = s.replace(anchor, new_doc, 1)

# 2. KBOND constants before RAILS_PROD
anchor2 = 'RAILS_PROD = """'
kbond_block = '''KOREBOND = {
    "contract": "0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25", "chainId": 7777,
    "settlementToken": "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9",
    "issuerAddress": "0x97eae5eab9c8c364672a239f5ca5d45616c4d943",
    "issuerKeyRef": "keyvault://korenet-genesis-hsm/keys/korechain-korebond-issuer (P-256K, in-vault sign)",
    "driver": "Scripts/korebond_issue_series.py",
    "runbook": "RB-KORECHAIN-KOREBOND-SERIES",
}
KBOND_SERIES = [{
    "bond_id": "KBOND-EIB-FOUNDING-2026",
    "isin": "PROVISIONAL-AE-EIB-FND-001",
    "issuer": "Emirates Islamic Bank PJSC",
    "instrument_class": "NEGOTIABLE_INSTRUMENT",
    "face_value": 1000000,
    "currency": "AED",
    "coupon_rate_pct": 0.0,
    "tenor_to": "2099-12-31T00:00:00Z",
    "status": "DRAFT_PENDING_CHAIN_ISSUANCE",
    "note": "Founding-member KoreBond series. Face value is a sponsor proposal; ISIN is provisional and replaced by the bank's ISIN before the governed runbook executes.",
}]


RAILS_PROD = """'''
assert anchor2 in s, "rails anchor"
s = s.replace(anchor2, kbond_block, 1)

# 3. kbond folder + files in build()
old_folders = 'for folder in ("documents", "templates", "rails", "tenant", "onboarding",\n                   "credentials", "scripts", "tooling"):'
new_folders = 'for folder in ("documents", "templates", "rails", "tenant", "onboarding",\n                   "credentials", "scripts", "tooling", "kbond"):'
assert old_folders in s, "folders anchor"
s = s.replace(old_folders, new_folders)

anchor3 = "    # ---- rails + tenant payloads"
kbond_write = '''    # ---- KoreBond founding series (DRAFT — no chain issuance asserted)
    write_json(OUT / "kbond" / "kbond_series_source.json", KBOND_SERIES)
    write_json(OUT / "kbond" / "kbond_certificate.json", {
        "document": "KoreBond founding series certificate (DRAFT)",
        "status": "DRAFT_PENDING_CHAIN_ISSUANCE",
        "tenant": {"applicationId": APP_ID, "slug": SLUG, "institution": BANK,
                   "koreId": KOREIDS[SLUG]["koreId"]},
        "instrument": {**KOREBOND, "series": KBOND_SERIES},
        "execution": "Scripts/korebond_issue_series.py issue --bond-address <KOREBOND> --source kbond/kbond_series_source.json --execute (governed runbook only)",
        "disclaimer": "This certificate asserts no issued series. On-chain SeriesIssued evidence under deployments/sovereign_evidence/stage10 is the only proof of issuance."})

    # ---- rails + tenant payloads'''
assert anchor3 in s, "write anchor"
s = s.replace(anchor3, kbond_write, 1)
p.write_text(s, encoding="utf-8")

v = Path(__file__).parent / "verify_release.py"
vs = v.read_text(encoding="utf-8")
assert "== 16" in vs
vs = vs.replace("== 16", "== 17")
v.write_text(vs, encoding="utf-8")
print("patched")
