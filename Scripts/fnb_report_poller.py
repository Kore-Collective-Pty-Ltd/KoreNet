"""Poll FNB retrieveReport for JP5994-* instructionIds; emit RTN evidence on transition.

Reads FNB creds from env (FNB_CLIENT_ID / FNB_CLIENT_SECRET / FNB_AUTH_URL /
FNB_API_BASE). On any non-RJCT terminal status it prints ALERT lines and, if
KORENET_API_BASE is set, POSTs an RTN STATUS_UPDATE/CREDIT_EVIDENCE callback
to /api/settlement/callback/rtn.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

AUTH_URL = os.environ.get(
    "FNB_AUTH_URL", "https://api.p.fnb.co.za/apigateway/oauth2/token/v2"
)
API_BASE = os.environ.get(
    "FNB_API_BASE", "https://api.p.fnb.co.za/apigateway"
).rstrip("/")
CLIENT_ID = os.environ["FNB_CLIENT_ID"]
CLIENT_SECRET = os.environ["FNB_CLIENT_SECRET"]
KORENET_API = os.environ.get("KORENET_API_BASE", "").rstrip("/")
KORENET_API_TOKEN = os.environ.get("KORENET_API_TOKEN", "")
POLL_SECONDS = int(os.environ.get("FNB_POLL_SECONDS", "120"))
STATE_FILE = os.environ.get("FNB_POLL_STATE", "fnb_poll_state.json")

INSTRUCTION_IDS = [
    "JP5994-JP5994-payments-jsonv1-5cbd272d-8865-4a3f-ae15-c57165dabc1b",
    "JP5994-JP5994-payments-jsonv1-3e3c9f3c-33aa-4223-9a24-b6d50cd35a0c",
    "JP5994-JP5994-payments-jsonv1-32dd37c5-664e-46bc-bf8b-ad9f44f4a3d8",
    "JP5994-JP5994-payments-jsonv1-d1a72d4f-4bbb-47f6-92a8-e605eb1d1a11",
    "JP5994-JP5994-payments-jsonv1-82f19525-38df-42a0-b9a1-95ac6a5edae3",
    "JP5994-JP5994-payments-jsonv1-16abea48-93fc-4d19-9653-d165789c9ed0",
    "JP5994-JP5994-payments-jsonv1-6b3118df-f6b6-498b-90bb-9231070323ff",
    "JP5994-JP5994-payments-jsonv1-59c1c303-224c-452b-8fc2-9450ff7c75c6",
    "JP5994-JP5994-payments-jsonv1-fba514c3-f796-4148-873d-c037070c485f",
]
# extra ids may be appended via FNB_POLL_IDS file (one per line)
_ids_file = os.environ.get("FNB_POLL_IDS", "")
if _ids_file and os.path.exists(_ids_file):
    with open(_ids_file) as fh:
        INSTRUCTION_IDS += [l.strip() for l in fh if l.strip().startswith("JP5994")]

_token = {"value": None, "exp": 0}


def _post(url, data, headers=None, timeout=30, form=False):
    if form:
        from urllib.parse import urlencode
        body = urlencode(data).encode()
        ctype = "application/x-www-form-urlencoded"
    else:
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        ctype = "application/json"
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", ctype)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:500]
    except Exception as e:
        return 0, str(e)


def _get(url, token, timeout=30):
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:500]
    except Exception as e:
        return 0, str(e)


def token():
    if _token["value"] and time.time() < _token["exp"] - 60:
        return _token["value"]
    status, body = _post(
        AUTH_URL,
        {
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
        form=True,
    )
    if status != 200:
        print(f"[{time.strftime('%H:%M:%S')}] AUTH FAIL {status}: {body[:200]}", flush=True)
        return None
    tok = json.loads(body)
    _token["value"] = tok["access_token"]
    _token["exp"] = time.time() + int(tok.get("expires_in", 3600))
    return _token["value"]


def load_state():
    try:
        return json.load(open(STATE_FILE))
    except Exception:
        return {}


def save_state(s):
    json.dump(s, open(STATE_FILE, "w"), indent=1)


def rtn_callback(iid, bank_status, body):
    if not KORENET_API:
        return
    cls = "CREDIT_EVIDENCE" if str(bank_status).upper() in (
        "ACSC", "COMPLETED", "SETTLED", "ACCC"
    ) else "STATUS_UPDATE"
    payload = {
        "instructionId": iid,
        "class": cls,
        "bankStatus": bank_status,
        "raw": body,
        "source": "fnb-report-poller",
    }
    hdrs = {"Authorization": f"Bearer {KORENET_API_TOKEN}"} if KORENET_API_TOKEN else {}
    status, resp = _post(f"{KORENET_API}/api/settlement/callback/rtn", payload, headers=hdrs)
    print(f"[{time.strftime('%H:%M:%S')}] RTN {cls} {iid[:40]} -> {status} {resp[:120]}", flush=True)


def main():
    state = load_state()
    print(f"[{time.strftime('%H:%M:%S')}] polling {len(INSTRUCTION_IDS)} instructionIds every {POLL_SECONDS}s", flush=True)
    while True:
        tok = token()
        if not tok:
            time.sleep(POLL_SECONDS)
            continue
        for iid in INSTRUCTION_IDS:
            status, body = _get(f"{API_BASE}/paymentExecution/retrieveReport/v1/{iid}", tok)
            try:
                parsed = json.loads(body) if body else {}
            except Exception:
                parsed = {"raw": body[:200]}
            bank_status = (
                parsed.get("groupStatus")
                or parsed.get("status")
                or parsed.get("transactionStatus")
                or "UNKNOWN"
            )
            if bank_status == "UNKNOWN":
                for pi in parsed.get("originalPaymentInformation", []):
                    if pi.get("paymentInformationStatus"):
                        bank_status = pi["paymentInformationStatus"]
                        break
            prev = state.get(iid)
            if prev != bank_status:
                print(f"[{time.strftime('%H:%M:%S')}] {iid} -> HTTP {status} bankStatus={bank_status} {body[:160]}", flush=True)
                state[iid] = bank_status
                if bank_status not in ("RJCT", "REJECTED", "FAILED", "UNKNOWN"):
                    rtn_callback(iid, bank_status, parsed)
        save_state(state)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
