#!/usr/bin/env python3
import os
import json
import subprocess
import sys
import time
from pathlib import Path

FABRIC_HOST = os.getenv("FABRIC_HOST", "fabric.korenet.cloud:443")
FABRIC_TOKEN = os.getenv("FABRIC_TOKEN")
if not FABRIC_TOKEN:
    print("FABRIC_TOKEN is required", file=sys.stderr)
    sys.exit(1)

VAULT_ID = os.getenv("VAULT_ID")
AMOUNT = os.getenv("AMOUNT")
CURRENCY = os.getenv("CURRENCY", "ZAR")
PURPOSE = os.getenv("PURPOSE", "loan")

BEN_NAME = os.getenv("BEN_NAME", "Bryan Wayne Maiden")
BEN_ADDR1 = os.getenv("BEN_ADDR1", "169 Trichardts Road")
BEN_ADDR2 = os.getenv("BEN_ADDR2", "Parkrand")
BEN_CITY = os.getenv("BEN_CITY", "Boksburg")
BEN_POSTAL = os.getenv("BEN_POSTAL", "1459")
BEN_COUNTRY = os.getenv("BEN_COUNTRY", "ZA")

BANK_NAME = os.getenv("BANK_NAME", "Capitec Bank")
BANK_SWIFT = os.getenv("BANK_SWIFT", "CABLZAJJ")
BANK_ACCOUNT = os.getenv("BANK_ACCOUNT", os.getenv("CAPITEC_ACCOUNT", "1560706447"))

RAIL = os.getenv("RAIL", "VALE_WISE")
UETR = os.getenv("UETR", "AUTO")

OUT_DIR = Path(os.getenv("OUT_DIR", "/home/ubuntu/mt103_artifacts"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
ts = time.strftime("%Y%m%d_%H%M%S")
resp_path = OUT_DIR / f"capitec_mt103_fabric_{ts}.json"
trace_path = OUT_DIR / f"sentinel_trace_{ts}.log"

if not VAULT_ID or not AMOUNT:
    print("VAULT_ID and AMOUNT are required", file=sys.stderr)
    sys.exit(1)

try:
    amt_float = float(AMOUNT)
except:
    print("AMOUNT must be numeric", file=sys.stderr)
    sys.exit(1)

payload = {
    "vaultId": VAULT_ID,
    "amount": amt_float,
    "currency": CURRENCY,
    "purpose": PURPOSE,
    "beneficiary": {
        "name": BEN_NAME,
        "addressLine1": BEN_ADDR1,
        "addressLine2": BEN_ADDR2,
        "city": BEN_CITY,
        "postalCode": BEN_POSTAL,
        "country": BEN_COUNTRY,
    },
    "bank": {"name": BANK_NAME, "swift": BANK_SWIFT, "accountNumber": BANK_ACCOUNT},
    "rail": RAIL,
    "options": {
        "requireMt103": True,
        "requirePdf": True,
        "requireMultisig": True,
        "classifyDomesticInternational": True,
    },
}

payload_json = json.dumps(payload, separators=(",", ":"))

env = os.environ.copy()
common_args = [
    "grpcurl",
    "-authority",
    FABRIC_HOST.split(":")[0],
    "-cacert",
    "/etc/ssl/certs/ca-certificates.crt",
    "-H",
    f"Authorization: Bearer {FABRIC_TOKEN}",
]

try:
    sentinel_args = common_args + [
        "-d",
        json.dumps(
            {
                "uetr": UETR,
                "tags": ["wise", "vale", "zar", "capitec", "vault-sync"],
                "levels": ["hummingbird:3", "ledger:deep"],
            },
            separators=(",", ":"),
        ),
        "sentinel.korenet.cloud:443",
        "sentinel.traces.v1.Tracer/Monitor",
    ]
    with open(trace_path, "wb") as tf:
        p = subprocess.Popen(
            sentinel_args, stdout=tf, stderr=subprocess.STDOUT, env=env
        )
except Exception as e:
    p = None

cmd = common_args + [
    "-d",
    payload_json,
    FABRIC_HOST,
    "payments.v1.TransferService/Create",
]

try:
    out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, env=env, timeout=120)
    resp = out.decode()
except subprocess.CalledProcessError as e:
    print(e.output.decode(), file=sys.stderr)
    sys.exit(2)
except subprocess.TimeoutExpired:
    print("gRPC call timed out", file=sys.stderr)
    sys.exit(3)

with open(resp_path, "w") as f:
    f.write(resp)

uetr = ""
kore_id = ""
field70 = ""
pdf_url = ""
try:
    data = json.loads(resp)
    uetr = data.get("uetr") or data.get("Uetr") or ""
    kore_id = data.get("koreId") or data.get("KoreId") or ""
    mt103 = data.get("mt103") or data.get("Mt103") or {}
    field70 = mt103.get("field70") or mt103.get("Field70") or ""
    pdf_url = data.get("pdfUrl") or data.get("PdfUrl") or ""
except:
    pass

result = {
    "response_path": str(resp_path),
    "sentinel_trace_path": str(trace_path),
    "uetr": uetr,
    "koreId": kore_id,
    "field70": field70,
    "pdfUrl": pdf_url,
}
print(json.dumps(result, indent=2, ensure_ascii=False))
