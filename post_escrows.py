import hashlib, hmac, json, os, re, time, urllib.request, base64
from decimal import Decimal

BASE = "http://localhost:8080"
KEY = os.environ["LICK_HMAC_KEY"]
if len(KEY) % 4 == 0 and re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", KEY):
    KEY_B = base64.b64decode(KEY)
else:
    KEY_B = KEY.encode()

def dec_str(v):
    return format(Decimal(str(v)).normalize(), "f")

def sig_payload(r):
    return "|".join([
        str(r.get("accountId") or ""), dec_str(r.get("amount")),
        str(r.get("currency") or ""), str(r.get("postingType") or ""),
        str(r.get("valueDate") or ""), str(r.get("reference") or ""),
        str(r.get("authorizedBy") or ""), str(r.get("counterpartyAccount") or ""),
        str(r.get("counterpartyName") or ""), str(r.get("remittanceInfo") or ""),
        str(r.get("bookingInstructionId") or ""), str(r.get("uetr") or ""),
    ])

POSTINGS = [
    # (connector, beneficiaryAccount, amount, currency, name, escrowId, uetr)
    ("sarb",         "PA000925",                 10000000000, "ZAR", "Joint Economic Business", "0xdb46fb0f43a1d66abaab0acfa47e9bdefb4809f2", "878f560f-8eba-4222-ba6f-b541587469b8"),
    ("abn-amro",     "48725690123401",           1000000000,  "EUR", "ABN AMRO nostro mirror",  "0x5f7f9aa1bd3a9147382c8afeeb0f7ade43e74086", "0ef5b356-4ce4-49ee-8387-49848f7f0163"),
    ("abn-amro",     "DE44503240003000031952",   1000000000,  "EUR", "RDS Worldwide Machinery B.V.", "0x907ee44693c072c7dcd6ac2da0b7e98bdd64ff70", "a1a0874d-79c6-4051-8fbe-f169f2d98975"),
    ("capitec",      "1053638477",               9500000,     "ZAR", "Cyrus Technology (Pty) Ltd", "0xabe023e6d7e683980066790bc9eca071d42b8fec", "eee62523-7952-4a0e-bd93-8836a213bf5c"),
    ("fnb",          "63193784006",              7777777.77,  "ZAR", "Kore Chain (Pty) Ltd",    "0x3261fefbd27093e1c55bdeb3fbffe81501c1a6f6", "c3f8cdc9-c8a7-48a2-ac50-dbd3a1a0351b"),
    ("fnb",          "63193784006",              7777777.77,  "ZAR", "Kore Chain (Pty) Ltd",    "0xc77e04740aac8e259e0f027cc234c9946a8edc4d", "437d71e0-4449-4187-9be8-29e94dd235dd"),
    ("abn-amro",     "NL37ABNA0125412649",       50000,       "EUR", "Erica Swart",             "0xb62c4853a40abbd397f9a4e1d626277dfdc0d08e", "259d72d1-39c2-4a98-b316-2d68238a05fc"),
    ("abn-amro",     "NL71ABNA0136213278",       50000,       "EUR", "Kate Maiden",             "0xa668c2d83907cd04b65e76e4415264d48fa6e2a0", "52b70090-2995-4d8a-bc55-7369ef56fa7a"),
    ("abn-amro",     "48725690123401",           50000,       "EUR", "ABN AMRO nostro mirror",  "0x863129f1268ad84833253099034d36dd43fca2da", "1b30177b-ba6c-45fb-8d00-ef60b0415926"),
    ("abn-amro",     "48725690123401",           50000,       "EUR", "ABN AMRO nostro mirror",  "0xf36cc39c1bc2f584d4079698703c3729e9078ffc", "bfd4fa6e-0358-4537-bff8-9e7f0bd9e9af"),
    ("standardbank", "10277185279",              10,          "ZAR", "Bryan Wayne Maiden",      "0xb9885163c07fb71ff1164f2ca9b602ad5862a9f8", "dce85ad5-af9c-4936-a8df-25c87b8c4fb9"),
]

for conn, acct, amount, ccy, name, eid, uetr in POSTINGS:
    ref = f"ESC-SETTLE-{eid}"
    r = {
        "accountId": "ESCROW-HOLD",
        "amount": amount,
        "currency": ccy,
        "postingType": "CREDIT",
        "valueDate": "2026-12-16",
        "reference": ref,
        "authorizedBy": "bryan@korenet.cloud",
        "counterpartyAccount": acct,
        "counterpartyName": name,
        "remittanceInfo": f"Escrow dual-signed release {eid} — {name}",
        "bookingInstructionId": ref,
        "uetr": uetr,
    }
    ts = int(time.time())
    r["lickTimestamp"] = ts
    r["lickSignature"] = hmac.new(KEY_B, f"{sig_payload(r)}\n{ts}".encode(), hashlib.sha256).hexdigest()
    req = urllib.request.Request(
        f"{BASE}/api/v1/connectors/{conn}/posting/execute",
        data=json.dumps(r).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        body = json.loads(resp.read())
        print(conn, acct, ccy, amount, "->", resp.status,
              body.get("transactionId"), "bal:", body.get("balanceAfter"))
    except Exception as e:
        detail = e.read().decode()[:200] if hasattr(e, "read") else ""
        print(conn, acct, ccy, amount, "-> ERR", e, detail)
