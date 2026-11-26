#!/usr/bin/env python3
import os
import json
import subprocess
import sys
import time
from pathlib import Path

# W8-FABRIC-OPS: durable idempotency + outcome decisions (canonical truth
# model — services/shared/payment_truth.py). Scripts/ and
# Scripts/fabric_ops/ are placed on sys.path so the shared helpers resolve
# regardless of invocation cwd.
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, "fabric_ops"))
from _grpc_guard import (  # noqa: E402
    classify_grpc_attempt,
    deterministic_idem_key,
    get_guard,
    record_leg_decision,
)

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

# --- W8-FABRIC-OPS: stable payment identity + guarded dispatch ---
# Derived ONLY from the env-specified payment spec. The per-run UETR
# (default "AUTO") and artifact timestamps are volatile and are EXCLUDED
# from the dedupe instruction so a rerun of the same instruction dedupes
# instead of double-dispatching.
PAYMENT_ID = (
    f"VALE-WISE:{VAULT_ID}:{amt_float}:{CURRENCY}:"
    f"{BANK_SWIFT}:{BANK_ACCOUNT}:{RAIL}"
)
INSTRUCTION = {
    "payment": PAYMENT_ID,
    "service": "payments.v1.TransferService",
    "method": "Create",
    "payload": payload,
}
DECISION_SCOPE = f"fabric-ops:{PAYMENT_ID}"
DECISION_SERVICE = "execute_fabric_vale_wise"
LEG_CHANNEL = "payments.v1.TransferService.Create"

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
    "-H",
    f"idempotency-key: {deterministic_idem_key(PAYMENT_ID, INSTRUCTION)}",
    "-d",
    payload_json,
    FABRIC_HOST,
    "payments.v1.TransferService/Create",
]

# Durable claim BEFORE the money-moving dispatch. duplicate => already
# acknowledged (do not resubmit); indeterminate => prior outcome unknown
# (reconcile, never auto-resubmit); conflict => instruction mutation.
guard = get_guard()
try:
    claim = guard.claim(PAYMENT_ID, INSTRUCTION, channel=LEG_CHANNEL)
except Exception as exc:
    record_leg_decision(
        scope=DECISION_SCOPE,
        decision="fail_closed",
        rule_id="FABRIC_OPS_IDEMPOTENCY_CONFLICT",
        next_authorised_action=(
            "reconcile the prior claim in the payment-idempotency store "
            "before any resubmission"
        ),
        service=DECISION_SERVICE,
    )
    print(
        f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}", file=sys.stderr
    )
    sys.exit(4)
if claim.status != "proceed":
    record_leg_decision(
        scope=DECISION_SCOPE,
        decision="fail_closed",
        rule_id="FABRIC_OPS_IDEMPOTENT_BLOCK",
        next_authorised_action=(
            "reconcile the prior attempt recorded in the "
            "payment-idempotency store before any resubmission"
        ),
        service=DECISION_SERVICE,
    )
    print(
        f"IDEMPOTENCY_GUARD {claim.status}: {claim.detail or 'prior attempt exists'}",
        file=sys.stderr,
    )
    sys.exit(4)

try:
    out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, env=env, timeout=120)
    resp = out.decode()
except subprocess.CalledProcessError as e:
    blob = e.output.decode(errors="replace") if e.output else ""
    outcome = classify_grpc_attempt(e.returncode, blob, "")
    try:
        guard.finish(PAYMENT_ID, INSTRUCTION, outcome,
                     detail=f"grpcurl rc={e.returncode}")
    except Exception:
        pass
    record_leg_decision(
        scope=DECISION_SCOPE,
        decision="fail_closed",
        rule_id=(
            "FABRIC_OPS_DISPATCH_INDETERMINATE"
            if outcome == "indeterminate"
            else "FABRIC_OPS_ALL_ENDPOINTS_REJECTED"
        ),
        next_authorised_action=(
            "reconcile the fabric transfer outcome before any resubmission"
            if outcome == "indeterminate"
            else "correct the instruction or fabric endpoint configuration, "
            "then retry"
        ),
        service=DECISION_SERVICE,
    )
    print(blob, file=sys.stderr)
    sys.exit(2)
except subprocess.TimeoutExpired:
    # Ambiguous — the RPC may have been processed server-side.
    try:
        guard.finish(PAYMENT_ID, INSTRUCTION, "indeterminate",
                     detail="grpcurl timeout after 120s")
    except Exception:
        pass
    record_leg_decision(
        scope=DECISION_SCOPE,
        decision="fail_closed",
        rule_id="FABRIC_OPS_DISPATCH_INDETERMINATE",
        next_authorised_action=(
            "reconcile the fabric transfer outcome before any resubmission"
        ),
        service=DECISION_SERVICE,
    )
    print("gRPC call timed out", file=sys.stderr)
    sys.exit(3)

try:
    guard.finish(PAYMENT_ID, INSTRUCTION, "acknowledged",
                 detail=f"grpcurl rc=0 @{FABRIC_HOST}")
except Exception:
    pass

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
    # Honest truth label: the fabric Create RPC acknowledged the
    # instruction — that is a TRANSPORT_ACK only, never settlement or
    # beneficiary credit.
    "canonicalEvidenceClass": "transport_ack",
    "paymentId": PAYMENT_ID,
    "truthNote": (
        "transport acknowledgement recorded; rail settlement and "
        "beneficiary credit require separate counterparty evidence"
    ),
}
record_leg_decision(
    scope=DECISION_SCOPE,
    decision="accept_for_purpose",
    rule_id="FABRIC_OPS_GRPC_ACK",
    evidence_ref=(
        f"grpcurl:{LEG_CHANNEL}@{FABRIC_HOST}:{resp_path}"
        + (f" uetr={uetr}" if uetr else "")
    ),
    next_authorised_action=(
        "poll fabric transfer status / MT103 evidence for rail "
        "settlement — transport ack is not settlement"
    ),
    service=DECISION_SERVICE,
)
print(json.dumps(result, indent=2, ensure_ascii=False))
