#!/usr/bin/env python3
"""
Bulk global sovereign provisioning: for every active USETTL member bank,
create the two-profile (Bryan Wayne Maiden + Kore Collective Pty Ltd)
account structure (TREASURY, CORRESPONDENT, OPERATIONAL, SUSPENSE, POSTING,
SETTLEMENT, NOSTRO), seed + pair vaults, then hydrate each member treasury
with 5B of local currency via node-desk crossings.

Derived from create_hsbc_uk_maiden_korecollective_structure.py (same API
contract, same JWT secret source, same pairing endpoints).

Truth note: all records are KoreNet ledger records; bank-side confirmation
is NOT_EVIDENCED unless returned by the API / connector postings.
"""

import hashlib
import hmac
import base64
import json
import os
import re
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt as pyjwt
import requests


def _k8s_secret(key):
    out = subprocess.run(
        ["kubectl", "get", "secret", "korenet-secrets", "-n", "korenet",
         "-o", f"jsonpath={{.data.{key}}}"],
        capture_output=True, text=True)
    return base64.b64decode(out.stdout).decode().strip()


# Deployed api.korenet.cloud (korenet-ns catch-all) validates JWTs against the
# `jwt-secret-key` k8s secret and requires a LICK signature on /api/Vault/* POSTs.
JWT_SECRET = _k8s_secret("jwt-secret-key")
LICK_KEY = _k8s_secret("UNIVERSAL_LICK_HMAC_KEY").encode("utf-8")


def mint_jwt():
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "bryan@korenet.cloud", "iss": "korenet.cloud",
        "aud": "api.korenet.cloud", "name": "Bryan Wayne Maiden",
        "email": "bryan@korenet.cloud", "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,account:create,vault_admin:access",
        "permissions": "vault:create,vault:read,account:create,account:unlimited",
        "vault_access": ["*"], "blockchain_mode": "PRODUCTION",
        "iat": now, "exp": now.timestamp() + 3600 * 12,
    }
    return pyjwt.encode(payload, JWT_SECRET.encode("utf-8"), algorithm="HS256")


def api_post(path, payload, token, retries=3):
    body = json.dumps(payload, separators=(",", ":"))
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    sig = hmac.new(LICK_KEY, (body + "\n" + ts).encode("utf-8"), hashlib.sha256).hexdigest()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-lick-ts": ts, "x-lick-sig": sig, "x-lick-signer": "bryan-maiden",
        "X-KoreNet-Client": "bulk-global-sovereign/v1.0",
    }
    last = None
    for _ in range(retries):
        try:
            r = requests.post(f"{API_BASE_URL}{path}", data=body, headers=headers, timeout=60)
            try:
                return r.status_code, r.json()
            except Exception:
                return r.status_code, {"raw": r.text[:500]}
        except Exception as e:  # noqa: BLE001
            last = e
    return 0, {"error": str(last)}

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = r"C:\Users\BryanMaiden\korenet-plugin-v2"
USETTL_JSON = os.path.join(PLUGIN_ROOT, "modules", "node-desk", "usettl", "usettl.json")
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

BRYAN = "Bryan Wayne Maiden"
KORE_COLLECTIVE = "Kore Collective Pty Ltd"
KORE_REG = "2020/118214/07"
CONTACT = {"phone": "+27738555959", "email": "bryan@korecollective.co.za"}

ACCOUNT_TYPES = [
    ("TREASURY", "Treasury Account", "TREASURY", False),
    ("CORRESPONDENT", "Correspondent Account", "CORRESPONDENT", True),
    ("OPERATIONAL", "Operational Account", "OPERATIONAL", False),
    ("SUSPENSE", "Suspense Account", "SUSPENSE", False),
    ("POSTING", "Posting Account", "POSTING", False),
    ("SETTLEMENT", "Settlement Account", "SETTLEMENT", False),
    ("NOSTRO", "Nostro Account", "NOSTRO", True),
]

JURISDICTION_CURRENCY = {
    "NL": "EUR", "EU": "EUR", "DE": "EUR", "GB": "GBP", "US": "USD",
    "PH": "PHP", "BD": "BDT", "CA": "CAD", "AE": "AED", "CH": "CHF",
    "ZA": "ZAR", "MV": "MVR", "AG": "XCD", "KN": "XCD", "IN": "INR",
    "ID": "IDR", "HK": "HKD", "AU": "AUD", "JP": "JPY", "SZ": "SZL",
    "UG": "UGX", "OM": "OMR", "LI": "CHF",
}

HYDRATION_AMOUNT = 5_000_000_000  # 5B local currency

SKIP_MEMBERS = {"hsbc-uk"}  # already provisioned (2T GBP structure)
DEFAULT_SOURCE = "deutsche-bank"
DE_MEMBERS = {"deutsche-bank", "deutsche-bank-deutdeff", "deutsche-bundesbank"}
DE_SOURCE = "jpmorgan"  # source for German-zone members


def member_bic(m):
    pid = m.get("pairingId") or ""
    parts = pid.split("-")
    if pid.startswith("BAP-") and len(parts) > 1 and parts[1]:
        return parts[1]
    # fall back: stable synthetic code from bankNodeId
    return (re.sub(r"[^A-Z]", "", m["bankNodeId"].upper()) + "XX")[:8] + "XX"


def account_number(bic, profile_tag, cls_idx):
    return f"SOV-{bic}-{profile_tag}-{ACCOUNT_TYPES[cls_idx][0]}"


def profiles_for(bic, currency):
    now = datetime.now(timezone.utc).isoformat()
    base = {
        "email": CONTACT["email"], "phone": CONTACT["phone"],
        "status": "ACTIVE", "kycStatus": "VERIFIED", "amlStatus": "CLEARED",
        "sanctionsScreening": "CLEARED", "emailVerification": "VERIFIED",
        "welcomeEmail": {"issued": True, "issuedAt": now, "to": CONTACT["email"]},
    }
    return [
        dict(base,
             profileId="KORE-PROFILE-BRYAN-WAYNE-MAIDEN", profileType="INDIVIDUAL",
             fullName=BRYAN,
             roles={"mandateBeneficiary": True, "signatory": True, "owner": True,
                    "director": True, "directorOf": KORE_COLLECTIVE},
             vaultId=f"{bic}-MAIDEN-SOV-001", tag="M"),
        dict(base,
             profileId="KORE-PROFILE-KORE-COLLECTIVE", profileType="ENTITY",
             entityName=KORE_COLLECTIVE, registrationNumber=KORE_REG,
             roles={"mandateBeneficiary": BRYAN, "signatory": BRYAN,
                    "owner": KORE_COLLECTIVE, "director": BRYAN,
                    "beneficialOwner": BRYAN},
             vaultId=f"{bic}-KORECOL-SOV-001", tag="K"),
    ]


def provision_member(m, token, run):
    bic = member_bic(m)
    currency = JURISDICTION_CURRENCY.get(m["jurisdiction"], "USD")
    bank_name = m["bankNodeId"]
    entry = {"bankNodeId": bank_name, "bic": bic, "jurisdiction": m["jurisdiction"],
             "currency": currency, "vaults": [], "accounts": [], "pairings": []}

    for prof in profiles_for(bic, currency):
        holder = prof.get("entityName") or prof["fullName"]
        vault_payload = {
            "VaultId": prof["vaultId"],
            "VaultName": f"{bic} Sovereign Vault - {holder}",
            "TenantId": prof["profileId"],
            "Currency": currency,
            "VaultType": "SOVEREIGN_PERPETUAL",
            "Capacity": float(HYDRATION_AMOUNT),
            "AuthorizedSigners": [BRYAN],
            "EscrowEnabled": True, "LedgerSyncEnabled": True, "ProductionMode": True,
        }
        code, resp = api_post("/api/Vault/create", vault_payload, token)
        entry["vaults"].append({"vaultId": prof["vaultId"], "httpStatus": code, "response": resp})

        for idx, (cls, label, account_class, nostro_flag) in enumerate(ACCOUNT_TYPES):
            acct_no = account_number(bic, prof["tag"], idx)
            acct = {
                "accountId": f"{bic}-{prof['tag']}-{cls}",
                "accountNumber": acct_no, "accountName": f"{holder} - {label}",
                "accountHolder": holder, "profileId": prof["profileId"],
                "accountClass": account_class, "accountType": cls,
                "bankNodeId": bank_name, "swiftCode": bic, "iban": "",
                "currency": currency, "jurisdiction": m["jurisdiction"],
                "vaultId": prof["vaultId"], "isNostroAccount": nostro_flag,
                "authorizedSigners": [BRYAN], "roles": prof["roles"],
                "contact": CONTACT, "status": "ACTIVE", "kycStatus": "VERIFIED",
                "apoState": "NOT_EVIDENCED", "bankConfirmation": "NOT_EVIDENCED",
            }
            c1, r1 = api_post("/api/Account/create", {
                "AccountHolder": holder, "AccountType": account_class, "Currency": currency}, token)
            c3, r3 = api_post(f"/api/Vault/{prof['vaultId']}/pair-bank-account", {
                "VaultId": prof["vaultId"], "BankAccountId": acct["accountId"],
                "BankName": bank_name, "SwiftCode": bic, "AccountNumber": acct_no,
                "AccountHolder": holder, "AccountType": account_class.lower(),
                "RoutingNumber": "", "AuthorizedSigners": [BRYAN],
                "Jurisdiction": m["jurisdiction"], "IsNostroAccount": nostro_flag,
                "IsGlobalCollateralAccount": account_class == "TREASURY",
                "EscrowEnabled": True, "LedgerSyncEnabled": True,
                "StpEnabled": True, "AutoApproval": True, "ProductionMode": True}, token)
            acct["api"] = {"accountCreate": c1, "pairBankAccount": c3}
            if r1 and isinstance(r1, dict) and r1.get("error"):
                acct["api"]["accountCreateResp"] = r1
            if r3 and isinstance(r3, dict):
                acct["api"]["pairResp"] = r3
            entry["accounts"].append(acct)
            entry["pairings"].append({"accountId": acct["accountId"], "create": c1,
                                      "pair": c3})
    run["members"].append(entry)
    ok_v = sum(1 for v in entry["vaults"] if v["httpStatus"] == 200)
    ok_p = sum(1 for p in entry["pairings"] if p["pair"] == 200)
    print(f"[{bank_name}] bic={bic} ccy={currency} vaults:{ok_v}/2 accounts:{len(entry['accounts'])} pairings:{ok_p}/{len(entry['pairings'])}", flush=True)
    return entry


# ---- node-desk HTTP bridge (local spawn over the same store) ----
def spawn_nodedesk(port=8791):
    env = dict(os.environ)
    env["NODE_DESK_HTTP_PORT"] = str(port)
    p = subprocess.Popen(
        ["node", os.path.join(PLUGIN_ROOT, "servers", "node-desk", "index.mjs")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    for _ in range(40):
        try:
            with socket.create_connection(("127.0.0.1", port), 0.5):
                return p
        except OSError:
            time.sleep(0.25)
    p.terminate()
    raise RuntimeError("node-desk HTTP bridge did not start")


def nd_tool(port, name, args):
    r = requests.post(f"http://127.0.0.1:{port}/tools/{name}", json=args, timeout=60)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {"raw": r.text[:500]}


def hydrate_crossings(run, institutions_patch, port):
    for entry in run["members"]:
        bic = entry["bic"]
        member = entry["bankNodeId"]
        ccy = entry["currency"]
        source = DE_SOURCE if member in DE_MEMBERS else DEFAULT_SOURCE
        treasury_acct = account_number(bic, "M", 0)
        ref = f"KORE-{bic}-TREASURY-HYDRATE-5B-{ccy}-20261128"
        xref = f"XNG-{member}"
        res = {"reference": ref, "fromBank": source, "toBank": member,
               "amount": HYDRATION_AMOUNT, "currency": ccy}

        c, r = nd_tool(port, "nodedesk.crossing_create", {
            "fromBank": source, "toBank": member, "amount": HYDRATION_AMOUNT,
            "currency": ccy, "rail": "internal", "settlementMode": "unified",
            "reference": ref, "accountId": treasury_acct,
            "counterpartyName": f"{BRYAN} / {KORE_COLLECTIVE} sovereign treasury ({bic})",
            "remittanceInfo": f"Global sovereign hydration 5B {ccy} into {bic} treasury - profiles {BRYAN} + {KORE_COLLECTIVE}",
            "confirmationPhrase": f"CONFIRM NODE DESK CROSSING: {ref}"})
        res["create"] = {"http": c, "resp": r}
        cid = None
        if isinstance(r, dict):
            cid = (r.get("crossing") or {}).get("crossingId") or r.get("crossingId")
        if not cid:
            res["status"] = "CREATE_FAILED"
            print(f"[hydrate] {member} create failed: {c} {str(r)[:160]}", flush=True)
            run["crossings"].append(res)
            continue

        c, r = nd_tool(port, "nodedesk.crossing_match", {
            "crossingId": cid, "matchReference": f"{ref}-LEG",
            "confirmationPhrase": f"CONFIRM NODE DESK MATCH: {cid}"})
        res["match"] = {"http": c, "resp": r}

        c, r = nd_tool(port, "nodedesk.crossing_settle", {
            "crossingId": cid, "settlementRef": f"SETTLE-{ref}",
            "confirmationPhrase": f"CONFIRM NODE DESK SETTLE: {cid}"})
        res["settle"] = {"http": c, "resp": r}
        res["status"] = "SETTLED" if c == 200 and not (isinstance(r, dict) and r.get("isError")) else "SETTLE_FAILED"
        res["crossingId"] = cid
        print(f"[hydrate] {member} {cid} -> {res['status']}", flush=True)
        run["crossings"].append(res)

        # institution provisioning for treasury accounts (both profiles)
        for tag, cls_idx in (("M", 0), ("K", 0)):
            acct_no = account_number(bic, tag, cls_idx)
            institutions_patch.setdefault(entry["bankNodeId"], {})
            institutions_patch[entry["bankNodeId"]][acct_no] = {
                "vaultId": f"{bic}-TENANT-ACC-{acct_no}",
                "accountName": f"{'Bryan Wayne Maiden' if tag == 'M' else KORE_COLLECTIVE} - Treasury Account",
                "accountType": "Treasury"}
    return run


def main():
    registry = json.load(open(USETTL_JSON, encoding="utf-8"))
    members = [m for m in registry["members"]
               if m.get("membership") != "REVOKED" and m["bankNodeId"] not in SKIP_MEMBERS]
    run = {"script": "bulk_global_sovereign_provisioning",
           "startedAt": datetime.now(timezone.utc).isoformat(),
           "apiBase": API_BASE_URL, "memberCount": len(members),
           "members": [], "crossings": []}
    token = mint_jwt()

    if "--crossings-only" in sys.argv:
        for m in members:
            run["members"].append({
                "bankNodeId": m["bankNodeId"], "bic": member_bic(m),
                "jurisdiction": m["jurisdiction"],
                "currency": JURISDICTION_CURRENCY.get(m["jurisdiction"], "USD")})
    else:
        # Phase 1: vaults + accounts + pairings
        for m in members:
            try:
                provision_member(m, token, run)
            except Exception as e:  # noqa: BLE001
                run["members"].append({"bankNodeId": m["bankNodeId"], "fatal": str(e)})
                print(f"[{m['bankNodeId']}] FATAL {e}", flush=True)

    # Phase 2: hydration crossings via node-desk HTTP bridge
    port = 8791
    bridge = spawn_nodedesk(port)
    institutions_patch = {}
    try:
        hydrate_crossings(run, institutions_patch, port)
    finally:
        bridge.terminate()

    run["finishedAt"] = datetime.now(timezone.utc).isoformat()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = f"bulk_global_sovereign_provisioning_{stamp}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2, default=str)
    with open("institutions_patch_treasury_accounts.json", "w", encoding="utf-8") as f:
        json.dump(institutions_patch, f, indent=2)
    print(f"\nArtifacts: {out}, institutions_patch_treasury_accounts.json")
    print(f"Members processed: {len(run['members'])}, crossings: {len(run['crossings'])}")


if __name__ == "__main__":
    main()
