import json, hmac, hashlib
from datetime import datetime, timezone

DEPLOY_RUN_ID = "NOSTRO-DEPLOY-20260505130350-3CB5B024"
ts_unix = 1777985913  # from pod log x-lick-ts

# Use actual datetime.now() with microseconds to match exact format used by deploy script
# We can't know exact microseconds, so test with a typical value
from datetime import timedelta
deploy_ts = "2026-05-05T15:03:50.591853+00:00"  # approximate, from run start time

# BOA_USD_NOSTRO payload as built by _register_account (using actual nostro_settlement_routing.py data)
payload = {
    "accountKey": "BOA_USD_NOSTRO",
    "accountCategory": "INTERNATIONAL_NOSTRO",
    "vaultId": "BOA-SOVEREIGN-PERPETUAL-20251203",
    "accountNumber": "BOA-SPV-50B-USD-001",
    "accountHolder": "Kore Collective Pty Ltd",
    "accountType": "Sovereign Treasury Account",
    "bankName": "Bank of America, N.A.",
    "swiftCode": "BOFAUS3N",
    "currency": "USD",
    "balance": 50_000_000_000.00,
    "creditLine": 150_000_000_000.00,
    "status": "ACTIVE",
    "useFor": ["USD_INTERNATIONAL", "USD_FEDWIRE", "USD_ACH"],
    "priority": 2,
    "sarb_licensed": False,
    "registration": "OCC-Charter-13044",
    "deployRunId": DEPLOY_RUN_ID,
    "deployTimestamp": deploy_ts,
}

raw = json.dumps(payload, separators=(",", ":"), sort_keys=False)
print(f"deployTimestamp: {deploy_ts!r}")
print(f"raw len: {len(raw)}")
print(f"raw (end): ...{raw[-120:]}")

canonical_no_escape = raw
canonical_with_escape = (raw
    .replace("+", "\\u002B")
    .replace("<", "\\u003C")
    .replace(">", "\\u003E")
    .replace("&", "\\u0026")
    .replace("'", "\\u0027")
)

print(f"\nWith +escape len: {len(canonical_with_escape)}")
print(f"No +escape len:   {len(canonical_no_escape)}")

key_bytes = b"KoreNet-HMAC-Master-Key-2024-Production-Universal"
msg_no = f"{canonical_no_escape}\n{ts_unix}".encode("utf-8")
msg_with = f"{canonical_with_escape}\n{ts_unix}".encode("utf-8")
sig_no = hmac.new(key_bytes, msg_no, hashlib.sha256).hexdigest()
sig_with = hmac.new(key_bytes, msg_with, hashlib.sha256).hexdigest()

print(f"\nSig WITHOUT escaping: {sig_no}")
print(f"Sig WITH escaping:    {sig_with}")
print()
print("Pod log shows raw body length 617 for BOA_USD_NOSTRO")
print("Get client sig from pod logs to compare...")
