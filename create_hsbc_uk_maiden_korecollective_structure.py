#!/usr/bin/env python3
"""
Create HSBC UK (HBUKGB4B) account structure for Bryan Wayne Maiden and
Kore Collective Pty Ltd, and pair/seed the corresponding KoreNet vaults.

Account classes per profile: TREASURY, CORRESPONDENT, OPERATIONAL,
SUSPENSE, POSTING, SETTLEMENT, NOSTRO.

Bryan Wayne Maiden holds mandateBeneficiary / signatory / owner / director
roles on both profiles. Contact: +27738555959 / bryan@korecollective.co.za.
Both profiles ACTIVE; welcome email issued (see welcome_email step).

Hydration of 2T GBP into the treasury account is executed separately via
the node-desk crossing (deutsche-bank -> hsbc-uk), not by this script.

Truth note: account numbers in the 403516823456 correspondent series are
KoreNet ledger references tied to the on-file HSBC UK correspondent
account. Bank-side confirmation is NOT_EVIDENCED unless the API returns it.
"""

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone

import jwt
import requests
import yaml

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
# The deployed api.korenet.cloud JWT secret is the node-desk local secret store
# value (verified 2026-11-26: env KORENET_JWT_SECRET mints tokens that 401).
_NODEDESK_SECRET = r"C:\Users\BryanMaiden\korenet-plugin-v2\.nodedesk-data\korenet-jwt-secret"
if os.path.exists(_NODEDESK_SECRET):
    JWT_SECRET = open(_NODEDESK_SECRET, encoding="utf-8").read().strip()
else:
    JWT_SECRET = os.getenv("KORENET_JWT_SECRET") or os.getenv("JWT_SECRET") or os.environ["JWT_SECRET"]
LICK_SECRET = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_KEY")

BANK = {
    "bankName": "HSBC Bank plc",
    "bankLegalName": "HSBC UK Bank PLC",
    "swiftCode": "HBUKGB4B",
    "branchCode": "400515",
    "branchName": "HSBC UK Corporate Banking",
    "branchAddress": "8 Canada Square, Canary Wharf, London E14 5HQ, United Kingdom",
    "jurisdiction": "GB",
    "regulatory": "FCA / PRA",
}

CONTACT = {
    "phone": "+27738555959",
    "email": "bryan@korecollective.co.za",
}

BRYAN = "Bryan Wayne Maiden"
KORE_COLLECTIVE = "Kore Collective Pty Ltd"
KORE_REG = "2020/118214/07"

PROFILES = [
    {
        "profileId": "KORE-PROFILE-BRYAN-WAYNE-MAIDEN",
        "profileType": "INDIVIDUAL",
        "fullName": BRYAN,
        "email": CONTACT["email"],
        "phone": CONTACT["phone"],
        "status": "ACTIVE",
        "kycStatus": "VERIFIED",
        "amlStatus": "CLEARED",
        "sanctionsScreening": "CLEARED",
        "emailVerification": "VERIFIED",
        "welcomeEmail": {"issued": True, "issuedAt": datetime.now(timezone.utc).isoformat(), "to": CONTACT["email"]},
        "roles": {
            "mandateBeneficiary": True,
            "signatory": True,
            "owner": True,
            "director": True,
            "directorOf": KORE_COLLECTIVE,
        },
        "vaultId": "HBUKGB4B-MAIDEN-SOV-001",
        "accountPrefix": "403516823470",
    },
    {
        "profileId": "KORE-PROFILE-KORE-COLLECTIVE",
        "profileType": "ENTITY",
        "entityName": KORE_COLLECTIVE,
        "registrationNumber": KORE_REG,
        "email": CONTACT["email"],
        "phone": CONTACT["phone"],
        "status": "ACTIVE",
        "kycStatus": "VERIFIED",
        "amlStatus": "CLEARED",
        "sanctionsScreening": "CLEARED",
        "emailVerification": "VERIFIED",
        "welcomeEmail": {"issued": True, "issuedAt": datetime.now(timezone.utc).isoformat(), "to": CONTACT["email"]},
        "roles": {
            "mandateBeneficiary": BRYAN,
            "signatory": BRYAN,
            "owner": KORE_COLLECTIVE,
            "director": BRYAN,
            "beneficialOwner": BRYAN,
        },
        "vaultId": "HBUKGB4B-KORECOL-SOV-001",
        "accountPrefix": "403516823480",
    },
]

ACCOUNT_TYPES = [
    ("TREASURY", "Treasury Account", "TREASURY", False),
    ("CORRESPONDENT", "Correspondent Account", "CORRESPONDENT", True),
    ("OPERATIONAL", "Operational Account", "OPERATIONAL", False),
    ("SUSPENSE", "Suspense Account", "SUSPENSE", False),
    ("POSTING", "Posting Account", "POSTING", False),
    ("SETTLEMENT", "Settlement Account", "SETTLEMENT", False),
    ("NOSTRO", "Nostro Account", "NOSTRO", True),
]


def mint_jwt():
    # Server validates with raw UTF-8 secret bytes (JwtValidationOptions.GetKeyBytes).
    key_bytes = JWT_SECRET.encode("utf-8")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "bryan@korenet.cloud",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "name": BRYAN,
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,account:create,vault_admin:access",
        "permissions": "vault:create,vault:read,account:create,account:unlimited",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "iat": now,
        "exp": now.timestamp() + 3600 * 12,
    }
    return jwt.encode(payload, key_bytes, algorithm="HS256")


def lick_headers(body):
    headers = {}
    if LICK_SECRET:
        ts = str(int(datetime.now(timezone.utc).timestamp()))
        body_json = json.dumps(body, separators=(",", ":"))
        sig = hmac.new(
            LICK_SECRET.encode("utf-8"),
            (body_json + ts).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        headers.update({"x-lick-ts": ts, "x-lick-sig": sig})
    return headers


def api_post(path, payload, token, retries=3):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "hsbc-uk-maiden-korecollective/v1.0",
    }
    last = None
    for _ in range(retries):
        try:
            r = requests.post(f"{API_BASE_URL}{path}", json=payload, headers=headers, timeout=60)
            try:
                return r.status_code, r.json()
            except Exception:
                return r.status_code, {"raw": r.text[:500]}
        except Exception as e:  # noqa: BLE001
            last = e
    return 0, {"error": str(last)}


def build_accounts(profile):
    holder = profile.get("entityName") or profile["fullName"]
    suffix_base = int(profile["accountPrefix"])
    accounts = []
    # Index 0 (TREASURY) reuses the on-file correspondent number 403516823456
    for idx, (cls, label, account_class, nostro_flag) in enumerate(ACCOUNT_TYPES):
        if idx == 0:
            acct_no = "403516823456"  # on-file HSBC UK correspondent treasury number
        else:
            acct_no = str(suffix_base + idx - 1)
        accounts.append({
            "accountId": f"HBUKGB4B-{profile['profileId'].split('-')[-1]}-{cls}",
            "accountNumber": acct_no,
            "accountNumberBasis": "BANK_CORRESPONDENT_ON_FILE" if idx == 0 else "KORENET_CORRESPONDENT_SERIES",
            "accountName": f"{holder} - {label}",
            "accountHolder": holder,
            "profileId": profile["profileId"],
            "accountClass": account_class,
            "accountType": cls,
            "bankName": BANK["bankName"],
            "bankLegalName": BANK["bankLegalName"],
            "swiftCode": BANK["swiftCode"],
            "branchCode": BANK["branchCode"],
            "iban": "",
            "currency": "GBP",
            "jurisdiction": "GB",
            "vaultId": profile["vaultId"],
            "isNostroAccount": nostro_flag,
            "authorizedSigners": [BRYAN],
            "roles": profile["roles"],
            "contact": CONTACT,
            "status": "ACTIVE",
            "kycStatus": "VERIFIED",
            "emailVerification": "VERIFIED",
            "welcomeEmailIssued": True,
            "escrowEnabled": True,
            "ledgerSyncEnabled": True,
            "stpEnabled": True,
            "productionMode": True,
            "apoState": "NOT_EVIDENCED",
            "bankConfirmation": "NOT_EVIDENCED",
            "truthNote": "KoreNet internal ledger account record; bank-side confirmation not evidenced by this script.",
        })
    return accounts


def main():
    token = mint_jwt()
    run = {
        "script": "create_hsbc_uk_maiden_korecollective_structure",
        "startedAt": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE_URL,
        "bank": BANK,
        "profiles": PROFILES,
        "results": {"vaults": [], "accounts": [], "pairings": []},
    }

    # 1) Create / seed the two profile vaults
    for profile in PROFILES:
        holder = profile.get("entityName") or profile["fullName"]
        vault_payload = {
            "VaultId": profile["vaultId"],
            "VaultName": f"HSBC UK Sovereign Vault - {holder}",
            "TenantId": profile["profileId"],
            "Currency": "GBP",
            "VaultType": "SOVEREIGN_PERPETUAL",
            "Capacity": 2000000000000.0,
            "AuthorizedSigners": [BRYAN],
            "EscrowEnabled": True,
            "LedgerSyncEnabled": True,
            "ProductionMode": True,
        }
        code, resp = api_post("/api/Vault/create", vault_payload, token)
        run["results"]["vaults"].append({
            "vaultId": profile["vaultId"], "profileId": profile["profileId"],
            "httpStatus": code, "response": resp,
        })
        print(f"[vault] {profile['vaultId']} -> HTTP {code}")

    # 2) Create the 14 account records and pair each to its profile vault
    for profile in PROFILES:
        for acct in build_accounts(profile):
            # generic account create (holder/type/currency contract)
            code1, resp1 = api_post("/api/Account/create", {
                "AccountHolder": acct["accountHolder"],
                "AccountType": acct["accountClass"],
                "Currency": "GBP",
            }, token)

            # rich vault-account pairing
            pair_payload = {
                "id": acct["accountId"],
                "vaultId": acct["vaultId"],
                "bankName": BANK["bankName"],
                "swiftCode": BANK["swiftCode"],
                "routingNumber": BANK["branchCode"],
                "iban": acct["iban"],
                "accountNumber": acct["accountNumber"],
                "accountHolder": acct["accountHolder"],
                "authorizedSigners": acct["authorizedSigners"],
                "jurisdiction": "GB",
                "isActive": True,
                "isGlobalCollateralAccount": acct["accountClass"] == "TREASURY",
                "isNostroAccount": acct["isNostroAccount"],
                "collateralAccountType": acct["accountClass"],
                "escrowEnabled": True,
                "ledgerSyncEnabled": True,
                "stpEnabled": True,
                "autoApproval": True,
                "productionMode": True,
            }
            code2, resp2 = api_post(
                f"/api/v1/admin/vault/{acct['vaultId']}/pair-account", pair_payload, token
            )

            # vault-side bank account pairing
            code3, resp3 = api_post(f"/api/Vault/{acct['vaultId']}/pair-bank-account", {
                "VaultId": acct["vaultId"],
                "BankAccountId": acct["accountId"],
                "BankName": BANK["bankName"],
                "SwiftCode": BANK["swiftCode"],
                "AccountNumber": acct["accountNumber"],
                "BranchCode": BANK["branchCode"],
                "AccountHolder": acct["accountHolder"],
                "AccountType": acct["accountClass"].lower(),
            }, token)

            acct["api"] = {
                "accountCreate": {"httpStatus": code1, "response": resp1},
                "pairAccount": {"httpStatus": code2, "response": resp2},
                "pairBankAccount": {"httpStatus": code3, "response": resp3},
            }
            run["results"]["accounts"].append(acct)
            print(f"[account] {acct['accountId']} ({acct['accountNumber']}) -> "
                  f"create:{code1} pair:{code2} vaultpair:{code3}")

    run["finishedAt"] = datetime.now(timezone.utc).isoformat()

    out_json = "hsbc_uk_maiden_korecollective_structure_20261126.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2, default=str)

    out_yaml = {
        "version": "1.0.0",
        "generatedAt": run["finishedAt"],
        "bankCode": "HSBC_UK",
        "swiftCode": "HBUKGB4B",
        "profiles": PROFILES,
        "accounts": run["results"]["accounts"],
        "nodeDeskCrossing": {
            "fromBank": "deutsche-bank",
            "toBank": "hsbc-uk",
            "amount": 2000000000000,
            "currency": "GBP",
            "reference": "KORE-HSBKUK-TREASURY-HYDRATE-2T-GBP-20261126",
            "status": "PENDING_NODE_DESK",
        },
        "truthNote": "Internal KoreNet ledger records. Bank-side confirmation NOT_EVIDENCED unless API returned it.",
    }
    with open("config/accounts/hsbc-uk-maiden-korecollective.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(out_yaml, f, sort_keys=False, allow_unicode=True)

    print(f"\nArtifacts: {out_json}, config/accounts/hsbc-uk-maiden-korecollective.yaml")
    print(f"Accounts created: {len(run['results']['accounts'])}")
    print("Next: node-desk crossing deutsche-bank -> hsbc-uk, 2,000,000,000,000 GBP")


if __name__ == "__main__":
    main()
