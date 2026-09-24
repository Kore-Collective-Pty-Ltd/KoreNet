"""Test LICK: exact LickHmac.cs format (canonical compact JSON + \\n + ts, b64-decoded key, hexdigest)."""
import os, requests, warnings, json, hmac, hashlib, time, uuid, base64
warnings.filterwarnings("ignore")

token = os.environ.get("JWT_BEARER", "")
print(f"TOKEN LEN: {len(token)}")

# Key from Kubernetes secret korenet-secrets.UNIVERSAL_LICK_HMAC_KEY
RAW_KEY_B64 = "A8FspHKr4RYzXv4lTOKJzzMPVzhlT8iIuh0q9ydfhX0="
key_bytes = base64.b64decode(RAW_KEY_B64)

def lick_sig(canonical, ts_str):
    """Exact LickHmac.ComputeHexHmac: canonical + newline + ts, hexdigest."""
    msg = (canonical + "\n" + ts_str).encode("utf-8")
    return hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()

# Payload - match what requests.post(json=payload) sends
payload = {"BankId": "STANDARD-BANK-SA", "Amount": 500000000000.0, "Currency": "ZAR"}

# requests.post(json=payload) sends default json.dumps(payload) with spaces.
# .NET Canonicalize re-serializes without spaces. Simulate:
body_as_sent  = json.dumps(payload)  # matches requests.post default: spaces after , and :
body_compact  = json.dumps(payload, separators=(",", ":"))  # what .NET compact produces
body_sorted   = json.dumps(payload, sort_keys=True, separators=(",", ":"))  # sorted (wrong)

print(f"body_as_sent : {body_as_sent}")
print(f"body_compact : {body_compact}")
print(f"body_sorted  : {body_sorted}")

# Test all three body variants with the correct key and format
for body_label, body_str in [
    ("compact-unsorted", body_compact),
    ("as-sent-spaces",   body_as_sent),
    ("compact-sorted",   body_sorted),
]:
    ts_str = str(int(time.time()))
    nonce = uuid.uuid4().hex
    sig = lick_sig(body_str, ts_str)
    hdrs = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts_str,
        "x-lick-nonce": nonce,
        "x-lick-signer": "bryan-maiden",
    }
    # Test both routes
    for route in ["/api/CoreLedger/deposit", "/api/v1/coreledger/deposit"]:
        try:
            r = requests.post(f"https://api.korenet.cloud{route}",
                              json=payload, headers=hdrs, verify=False, timeout=10)
            print(f"{body_label:22s} {route:35s} {r.status_code} | {r.text[:80]}")
        except Exception as e:
            print(f"{body_label:22s} {route:35s} ERR | {e}")



for label, path, hdrs in [
    ("v1 lick",         "/api/v1/coreledger/deposit", hdrs_with_lick),
    ("CoreLedger lick", "/api/CoreLedger/deposit",    hdrs_with_lick),
    ("CoreLedger bare", "/api/CoreLedger/deposit",    hdrs_bare),
    ("ull broadcast",   "/api/v1/ull/broadcast",      hdrs_with_lick),
]:
    try:
        r = requests.post(f"https://api.korenet.cloud{path}", json=payload, headers=hdrs, verify=False, timeout=8)
        print(f"{label:20s} {r.status_code} | {r.text[:150]}")
    except Exception as e:
        print(f"{label:20s} ERR | {str(e)[:80]}")
