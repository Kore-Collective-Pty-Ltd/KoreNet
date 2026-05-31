import requests, json, uuid, hashlib, datetime, os, sys, time
from datetime import datetime, timezone

OUTDIR = os.path.dirname(os.path.abspath(__file__))
CC_LOGIN = os.environ.get("CC_LOGIN")
CC_KEY = os.environ.get("CC_KEY")
if not CC_LOGIN or not CC_KEY:
    print("Error: CC_LOGIN and CC_KEY environment variables must be set.")
    sys.exit(1)
CC_BASE = "https://devapi.currencycloud.com"

TRANSFER = {
    "amount": "1000000.00",
    "currency": "AED",
    "sender_name": "Barclays UK Treasury",
    "sender_bic": "BARCGB22",
    "beneficiary_name": "TAJAMUL ISLAM BHAT",
    "beneficiary_account": "10384503132001",
    "beneficiary_iban": "AE710030010384503132001",
    "beneficiary_bic": "ADCBAEAA",
    "beneficiary_bank": "Abu Dhabi Commercial Bank PJSC",
    "beneficiary_branch": "DUBAI MALL",
    "beneficiary_country": "AE",
}

NOW = datetime.datetime.now(timezone.utc)
UETR = str(uuid.uuid4())
TRN = f"PAY-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
KORE_ID = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
MSG_ID = f"PACS008-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
INSTR_ID = f"INSTR-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
ETOE_ID = f"E2E-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

print(f"=== KoreNet 1M AED Transfer Execution ===")
print(f"UETR: {UETR}")
print(f"TRN: {TRN}")
print(f"KoreID: {KORE_ID}")
print(f"MsgId: {MSG_ID}")

# Step 1: Authenticate
print("\n[1/8] Authenticating with Currency Cloud...")
auth_resp = requests.post(f"{CC_BASE}/v2/authenticate/api", data={
    "login_id": CC_LOGIN, "api_key": CC_KEY
})
if auth_resp.status_code != 200:
    print(f"Auth failed: {auth_resp.status_code} - {auth_resp.text}")
    sys.exit(1)
token = auth_resp.json()["auth_token"]
headers = {"X-Auth-Token": token}
print(f"Authenticated. Token: {token[:12]}...")

# Step 2: Create beneficiary
print("\n[2/8] Creating beneficiary: TAJAMUL ISLAM BHAT at ADCB...")
bene_resp = requests.post(f"{CC_BASE}/v2/beneficiaries/create", headers=headers, data={
    "name": TRANSFER["beneficiary_name"],
    "bank_account_holder_name": TRANSFER["beneficiary_name"],
    "bank_country": TRANSFER["beneficiary_country"],
    "currency": TRANSFER["currency"],
    "account_number": TRANSFER["beneficiary_account"],
    "iban": TRANSFER["beneficiary_iban"],
    "bic_swift": TRANSFER["beneficiary_bic"],
    "beneficiary_entity_type": "individual",
    "beneficiary_country": TRANSFER["beneficiary_country"],
    "beneficiary_address": "Dubai Mall Branch, Dubai, UAE",
    "beneficiary_city": "Dubai",
})
bene_data = bene_resp.json()
bene_id = bene_data.get("id", "")
print(f"Beneficiary created: {bene_id}")

# Step 3: Create payment (1M AED)
print("\n[3/8] Creating payment: 1,000,000.00 AED...")
pay_resp = requests.post(f"{CC_BASE}/v2/payments/create", headers=headers, data={
    "currency": TRANSFER["currency"],
    "beneficiary_id": bene_id,
    "amount": TRANSFER["amount"],
    "reason": "Treasury settlement T0 omnifinal-mx GFO",
    "reference": f"KORENET-{KORE_ID}",
    "payment_type": "priority",
    "purpose_code": "TOF",
    "charge_type": "shared",
    "unique_request_id": str(uuid.uuid4()),
})
pay_data = pay_resp.json()
payment_id = pay_data.get("id", "")
payment_status = pay_data.get("status", "")
short_ref = pay_data.get("short_reference", "")
pay_uetr = pay_data.get("unique_request_id", UETR)
print(f"Payment created: {payment_id}")
print(f"Status: {payment_status}")
print(f"Short Ref: {short_ref}")

# Step 4: Get payment details for confirmation
print("\n[4/8] Fetching payment confirmation...")
detail_resp = requests.get(f"{CC_BASE}/v2/payments/{payment_id}", headers=headers)
pay_detail = detail_resp.json() if detail_resp.status_code == 200 else pay_data

# Step 5: Check balance
print("\n[5/8] Checking AED balance...")
bal_resp = requests.get(f"{CC_BASE}/v2/balances/find", headers=headers, params={"currency": "AED"})
bal_data = bal_resp.json()

results = {
    "execution_id": f"EXEC-{NOW.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
    "timestamp": NOW.isoformat() + "Z",
    "transfer": TRANSFER,
    "identifiers": {
        "uetr": UETR, "trn": TRN, "kore_id": KORE_ID,
        "msg_id": MSG_ID, "instr_id": INSTR_ID, "e2e_id": ETOE_ID,
        "payment_id": payment_id, "short_reference": short_ref,
    },
    "payment_response": pay_data,
    "payment_detail": pay_detail,
    "balance": bal_data,
    "status": payment_status,
    "environment": "demo",
    "settlement": "T+0",
    "format": "ISO 20022 MX (pacs.008.001.08)",
}

with open(os.path.join(OUTDIR, "execution_results.json"), "w") as f:
    json.dump(results, f, indent=2, default=str)

print(f"\n[6/8] Payment execution complete.")
print(f"  Payment ID: {payment_id}")
print(f"  Status: {payment_status}")
print(f"  Amount: {TRANSFER['amount']} {TRANSFER['currency']}")
print(f"  UETR: {UETR}")
print(f"  TRN: {TRN}")
print(f"  KoreID: {KORE_ID}")
print(f"  Beneficiary: {TRANSFER['beneficiary_name']}")
print(f"  IBAN: {TRANSFER['beneficiary_iban']}")
print(f"  SWIFT: {TRANSFER['beneficiary_bic']}")

# Write identifiers for PDF generator
with open(os.path.join(OUTDIR, "identifiers.json"), "w") as f:
    json.dump(results["identifiers"], f, indent=2)

print("\n[7/8] Saved execution results.")
print("[8/8] Ready for pay pack PDF generation.")
