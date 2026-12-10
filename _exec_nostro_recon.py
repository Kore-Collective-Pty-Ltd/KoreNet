import hmac, hashlib, time, json, urllib.request, urllib.error, base64, os

# W26 credential scrub: LICK keys come ONLY from the environment / Key Vault —
# no literals. Fail closed when none are set.
LICK_KEY_RAW   = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_SECRET")
LICK_KEY_OTHER = os.environ.get("LICK_SECRET_KEY")
KV_UNIVERSAL   = os.environ.get("UNIVERSAL_LICK_HMAC_KEY")

URL = 'https://orchestrator.korenet.cloud/api/v1/nostro-recon-settlement/honour-all'

# Compact-JSON body (no spaces, canonical — matches LickHmac.Canonicalize output)
body_compact = json.dumps(
    {'correctHistorical': True, 'dryRun': False, 'settlementRail': 'Auto'},
    separators=(',', ':')
)
# Default-JSON body (with spaces, as sent originally)
body_default = json.dumps(
    {'correctHistorical': True, 'dryRun': False, 'settlementRail': 'Auto'}
)

def get_key_bytes(secret):
    try:
        return base64.b64decode(secret)
    except Exception:
        return secret.encode()

def sign(key_bytes, body_str, ts_str):
    msg = f'{body_str}\n{ts_str}'
    return hmac.new(key_bytes, msg.encode(), hashlib.sha256).hexdigest()

def try_variant(label, key_bytes, body_str):
    ts = str(int(time.time()))
    sig = sign(key_bytes, body_str, ts)
    print(f'  Trying [{label}] sig={sig[:12]}...')
    req = urllib.request.Request(
        URL,
        data=body_str.encode(),
        headers={
            'Content-Type': 'application/json',
            'x-lick-sig': sig,
            'x-lick-ts': ts,
        },
        method='POST'
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return True, resp.read().decode()
    except urllib.error.HTTPError as e:
        body_err = e.read().decode()
        return False, f'HTTP {e.code}: {body_err}'

keys = {}
if LICK_KEY_RAW:
    keys['raw_utf8'] = LICK_KEY_RAW.encode()
    keys['b64_decoded'] = get_key_bytes(LICK_KEY_RAW)
if LICK_KEY_OTHER:
    keys['other_utf8'] = LICK_KEY_OTHER.encode()
if KV_UNIVERSAL:
    keys['kv_universal'] = KV_UNIVERSAL.encode()
if not keys:
    raise SystemExit(
        "No LICK keys in environment — set KORE_LICK_HMAC_KEY / "
        "UNIVERSAL_LICK_HMAC_KEY / LICK_SECRET_KEY (W26 — no hardcoded fallback)"
    )

print(f'URL: {URL}')
print(f'Trying signing variants...')
print()

found_key = None
found_body = None

for key_name, key_bytes in keys.items():
    for body_name, body_str in [('compact', body_compact), ('default', body_default)]:
        label = f'{key_name}/{body_name}'
        ok, result_str = try_variant(label, key_bytes, body_str)
        if ok:
            print(f'  SUCCESS with [{label}]!')
            found_key = key_bytes
            found_body = body_str
            break
        elif 'signature invalid' not in result_str and 'LICK signature' not in result_str:
            # Got past auth - might be a 404 or 200
            print(f'  AUTH PASSED with [{label}]: {result_str[:80]}')
            found_key = key_bytes
            found_body = body_str
            break
    if found_key:
        break

if not found_key:
    print()
    print('All variants rejected. Check key/algorithm.')
    exit(1)

print()
print('=== Firing full execution with winning variant ===')
ts = str(int(time.time()))
sig = sign(found_key, found_body, ts)
req = urllib.request.Request(
    URL,
    data=found_body.encode(),
    headers={
        'Content-Type': 'application/json',
        'x-lick-sig': sig,
        'x-lick-ts': ts,
    },
    method='POST'
)
try:
    with urllib.request.urlopen(req, timeout=300) as resp:
        raw = resp.read().decode()
        result = json.loads(raw)
        print()
        print('=== NOSTRO RECON SETTLEMENT RUN COMPLETE ===')
        print(f'RunId          : {result.get("runId")}')
        print(f'Status         : {result.get("status")}')
        print(f'Success        : {result.get("success")}')
        print(f'Duration       : {result.get("duration")}')
        print()
        print(f'TotalPayments  : {result.get("totalPaymentsProcessed")}')
        print(f'Reconciled     : {result.get("paymentsReconciled")}')
        print(f'Settled        : {result.get("paymentsSettled")}')
        print(f'Corrected      : {result.get("paymentsCorrected")}')
        print(f'Failed         : {result.get("paymentsFailed")}')
        print(f'Skipped        : {result.get("paymentsSkipped")}')
        print()
        print(f'NostroAccounts : {result.get("nostroAccountsReconciled")}')
        print(f'Matched        : {result.get("nostroMatched")}')
        print(f'Unmatched      : {result.get("nostroUnmatched")}')
        print(f'Exceptions     : {result.get("nostroExceptions")}')
        print()
        print(f'AmountSettled  : {result.get("totalAmountSettled")}')
        print(f'AmountCorrected: {result.get("totalAmountCorrected")}')
        print(f'Currency       : {result.get("primaryCurrency")}')
        print(f'LickSignature  : {result.get("lickSignature")}')
        print()
        errs = result.get('errors', [])
        if errs:
            print(f'Errors ({len(errs)}):')
            for e in errs:
                print(f'  - {e}')
        uv = result.get('unifiedView', [])
        print(f'UnifiedView    : {len(uv)} entries')
        if uv:
            for p in uv[:10]:
                print(f'  [{str(p.get("paymentId",""))[:20]:20s}] {str(p.get("currency","")).ljust(3)} {str(p.get("amount","0")).rjust(14)} | recon={str(p.get("nostroReconStatus","")).ljust(16)} settle={str(p.get("settlementStatus","")).ljust(10)} corrected={p.get("wasCorrected")}')
            if len(uv) > 10:
                print(f'  ... and {len(uv)-10} more')
except urllib.error.HTTPError as e:
    body_err = e.read().decode()
    print(f'HTTP {e.code}: {body_err}')
except Exception as ex:
    print(f'Error: {ex}')
