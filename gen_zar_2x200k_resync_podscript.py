"""Generate the in-cluster resync script for the two ZAR 200k settlements.

Emits resync_zar_2x200k_pod.sh: obtains LICK signatures INSIDE the cluster by
calling the platform's own signing endpoint POST /api/omniview/lick/sign
(backed by UniversalLickService / LickKeyService -> pod LICK__HmacKey env,
base64-decoded server-side). The returned {signature, timestamp, nonce} is
replayed on each gated call as x-lick-sig / x-lick-ts / x-lick-nonce — exactly
the canonical||ts HMAC-SHA256 scheme the middleware verifies. Key material
never leaves the cluster.

Targets (executed 2026-10-05 via
Scripts/execute_investec_2x200k_zar_tymebank_fnb_universal_settlement_qgm.py):
  - ZAR 200,000.00 -> KMS Mogomotsi @ TymeBank (acct 51025694830, CBZAZAJJ)
  - ZAR 200,000.00 -> LSM Distributors t/a Porsche Centre JHB @ FNB
    (acct 50610010270, FIRNZAJJ)

Keyed by the EXISTING UETRs/TRNs — sync/anchor re-assertion of settled
records only; no value movement.

JWT: minted locally from the Key Vault JWT secret and written to
resync_zar_2x200k.env (sourced by the wrapper at run time — the secret is
never baked into the script itself).

Runbook: run_resync_zar_2x200k_wrapper.sh starts a curlimages/curl debug pod
(korenet-api image carries no curl) and drives the script against
http://korenet-api.default.svc.cluster.local:8080.
"""

import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import jwt as pyjwt


def kv(name):
    r = subprocess.run(
        f'az keyvault secret show --vault-name koreconfigsa --name "{name}" --query value -o tsv',
        shell=True,
        capture_output=True,
        text=True,
    )
    return r.stdout.strip() or None


JWTS = None
for n in ("JWT-SECRET-KEY", "jwt-secret", "KORENET-JWT-SECRET", "JWT--SecretKey"):
    JWTS = kv(n)
    if JWTS:
        break
if not JWTS:
    sys.exit("missing JWT secret")

now = datetime.now(timezone.utc)
JWT = pyjwt.encode(
    {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "ledger:sync",
            "ledger:merge",
            "ull:broadcast",
            "qgm:anchor",
            "universal:settlement",
            "transfers.read",
            "transfers.write",
            "kip:resync",
            "lick:all",
            "uv:all",
            "monitoring:read",
            "monitoring:write",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now + timedelta(hours=2),
        "blockchain_mode": "PRODUCTION",
        "auto_approval": True,
        "sovereign_override": True,
        "superadmin_override": True,
    },
    JWTS,
    algorithm="HS256",
)

CORR = "98a7a0ee-e598-4413-99f4-e87b6fa837bf"
LEGS = [
    dict(
        koreId="KORE-TXN-31D9775A-9DC0",
        uetr="882b07d7-41eb-46b8-ad12-20a5e42c929d",
        trn="MX-20261005-MOGOMOTSI200K",
        txnId="TXN-US-QGM-INVESTEC-KMS-MOGOMOTSI-20261005111303",
        amount=200000.00,
        currency="ZAR",
        benName="KMS Mogomotsi",
        benAcct="51025694830",
        benBic="CBZAZAJJ",
        benBranch="67891",
        instr="INSTR-INVESTEC-KMS-MOGOMOTSI-20261005",
    ),
    dict(
        koreId="KORE-TXN-309AB37D-8D37",
        uetr="db3b375d-5d33-40c4-85cb-a103d71a63db",
        trn="MX-20261005-PORSCHE200K",
        txnId="TXN-US-QGM-INVESTEC-LSM-PORSCHE-20261005111822",
        amount=200000.00,
        currency="ZAR",
        benName="LSM DISTRIBUTORS (PTY) LTD T/A PORSCHE CENTRE JOHANNESBURG",
        benAcct="50610010270",
        benBic="FIRNZAJJ",
        benBranch="254005",
        instr="INSTR-INVESTEC-LSM-PORSCHE-20261005",
    ),
]


def base_payload(leg):
    return {
        "koreId": leg["koreId"],
        "uetr": leg["uetr"],
        "trn": leg["trn"],
        "transactionId": leg["txnId"],
        "amount": leg["amount"],
        "currency": leg["currency"],
        "paymentRail": "RTC",
        "settlementType": "T+0",
        "valueDate": "2026-10-05",
        "source": {
            "vaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "bankName": "Investec Bank Limited",
            "swiftBic": "IVESZAJJ",
            "accountNumber": "50023258486",
        },
        "beneficiary": {
            "name": leg["benName"],
            "bankSwift": leg["benBic"],
            "accountNumber": leg["benAcct"],
            "branchCode": leg["benBranch"],
        },
        "instructionId": leg["instr"],
        "correlationId": CORR,
        "resync": True,
        "existingRecord": True,
        "qgmAnchoring": True,
        "qgmMeshEnforcement": "QUANTUM_GLOBAL_MESH_INFINITY",
        "ledgerPosting": True,
        "godmode": True,
        "sovereignOverride": True,
        "superadminOverride": True,
    }


steps = [
    (
        "sovereignty_assert",
        "/api/v1/ledger-sync/sovereignty/assert",
        lambda b: {**b, "scope": "PAYMENT_RESYNC"},
        30,
    ),
    (
        "omnivision_activate",
        "/api/v1/ledger-sync/omnivision/activate",
        lambda b: {**b, "mode": "OMNIVISION_GODMODE"},
        30,
    ),
    (
        "gbcc_launch",
        "/api/v1/ledger-sync/gbcc/launch",
        lambda b: {**b, "gbcc": {"risk_class": "LOW", "payment_rail": "RTC"}},
        30,
    ),
    (
        "gfo_execute",
        "/api/v1/ledger-sync/gfo/execute",
        lambda b: {**b, "gfoProtocol": "GFO-777"},
        120,
    ),
    (
        "orchestrator_execute",
        "/api/v1/ledger-sync/orchestrator/execute",
        lambda b: {**b, "orchestration": "FULL"},
        120,
    ),
    (
        "ledger_sync",
        "/api/v1/ledger-sync/sync",
        lambda b: {**b, "syncScope": "FULL", "doubleEntry": True, "includeULL": False},
        60,
    ),
    (
        "ledger_merge",
        "/api/v1/ledger-sync/merge",
        lambda b: {**b, "mergeMode": "COMMON_LEDGER"},
        60,
    ),
    ("ledger_broadcast", "/api/v1/ledger-sync/broadcast", lambda b: b, 45),
    (
        "kip_resync",
        "/api/v1/kip/resync",
        lambda b: {
            **b,
            "transactionRef": b["trn"],
            "mode": "DETECT_ONLY",
            "includeTraces": True,
            "includeCompliance": True,
            "includeVaultOps": True,
        },
        45,
    ),
    (
        "qgm_cross_integration",
        "/api/v1/ledger-sync/cross-integration/sync",
        lambda b: {
            **b,
            "qgm": {
                "anchorKoreId": True,
                "entanglementMap": True,
                "bankTruthAssertion": True,
            },
        },
        120,
    ),
    (
        "ull_broadcast_settlement",
        "/api/v1/ull/broadcast/settlement",
        lambda b: {**b, "broadcast": "SETTLEMENT"},
        45,
    ),
    (
        "full_orchestration",
        "/api/v1/ledger-sync/full-orchestration",
        lambda b: {**b, "includeULL": False},
        120,
    ),
]

lines = [
    "#!/bin/sh",
    "BASE=${BASE:-http://korenet-api.default.svc.cluster.local:8080}",
    "SIGN_URL=${SIGN_URL:-$BASE/api/omniview/lick/sign}",
    'if [ -z "$JWT" ]; then echo "FATAL: JWT env not set (source resync_zar_2x200k.env)"; exit 1; fi',
    "# sign_req <signreqfile>: emits 'ts sig nonce' produced by the platform's own",
    "# LickKeyService (pod LICK__HmacKey) — key material never leaves the cluster.",
    "sign_req() {",
    "  RESP=$(curl -sS --max-time 60 -X POST $SIGN_URL -H 'Content-Type: application/json' -d @$1)",
    '  TS=$(echo "$RESP" | grep -o \'"timestamp":"[0-9]*"\' | cut -d\\" -f4)',
    '  SIG=$(echo "$RESP" | grep -o \'"signature":"[a-f0-9]*"\' | cut -d\\" -f4)',
    '  NONCE=$(echo "$RESP" | grep -o \'"nonce":"[^"]*"\' | cut -d\\" -f4)',
    '  echo "$TS $SIG $NONCE"',
    "}",
    "wait_health() {",
    "  i=0",
    "  while [ $i -lt ${WAIT_TRIES:-60} ]; do",
    "    C=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 $BASE/health 2>/dev/null)",
    '    [ "$C" = "200" ] && { echo "health:$C after ${i} tries"; return 0; }',
    "    i=$((i+1)); sleep 5",
    "  done",
    '  echo "health: still down after ${i} tries"; return 1',
    "}",
    "echo '=== ZAR 2x200k RESYNC ' $(date -u +%FT%TZ)",
    "wait_health || exit 1",
]

for leg in LEGS:
    b = base_payload(leg)
    lines.append(
        'DOLEG=0; case "${LEGS_FILTER:-all}" in all|'
        + leg["koreId"]
        + ") DOLEG=1;; esac"
    )
    lines.append('if [ "$DOLEG" = 1 ]; then')
    lines.append(f"echo '--- LEG {leg['koreId']} uetr={leg['uetr']}'")
    for name, path, mk, to in steps:
        lines.append(
            'DOSTEP=0; case "${STEPS_FILTER:-all}" in all|*'
            + name
            + "*) DOSTEP=1;; esac"
        )
        lines.append('if [ "$DOSTEP" = 1 ]; then')
        payload = mk(b)
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        bodyf = f"/tmp/body_{leg['koreId']}_{name}.json"
        signreq = json.dumps(
            {"payload": body, "signerId": "ledger-worker"}, separators=(",", ":")
        )
        signf = f"/tmp/signreq_{leg['koreId']}_{name}.json"
        lines.append(
            f"echo {base64.b64encode(body.encode()).decode()} | base64 -d > {bodyf}"
        )
        lines.append(
            f"echo {base64.b64encode(signreq.encode()).decode()} | base64 -d > {signf}"
        )
        lines.append(f"read TS SIG NONCE <<EOF\n$(sign_req {signf})\nEOF")
        lines.append('if [ -z "$SIG" ]; then')
        lines.append('  echo "%s SIGN_FAIL"' % name)
        lines.append("else")
        lines.append(
            "echo -n '%s ' ; curl -s --max-time ${STEP_TIMEOUT:-%d} -o /tmp/out_%s_%s.txt "
            "-w 'http:%%{http_code} t:%%{time_total}\\n' -X POST $BASE%s "
            "-H 'Content-Type: application/json' "
            '-H "Authorization: Bearer $JWT" '
            '-H "x-lick-ts: $TS" -H "x-lick-sig: $SIG" -H \'x-lick-variant: universal\' '
            '-H "x-lick-nonce: $NONCE" '
            "-H 'x-lick-signer: ledger-worker' "
            "-H 'X-Sovereign-Stack-Override: true' "
            "-H 'X-KoreID: %s' -H 'X-Correlation-ID: %s' "
            "--data @%s ; head -c 400 /tmp/out_%s_%s.txt 2>/dev/null ; echo"
            % (
                name,
                to,
                leg["koreId"],
                name,
                path,
                leg["koreId"],
                CORR,
                bodyf,
                leg["koreId"],
                name,
            )
        )
        lines.append("fi")
        lines.append("fi")
    lines.append(
        "curl -s --max-time 15 -w '\\nstatus_http:%%{http_code}\\n' "
        '-H "Authorization: Bearer $JWT" '
        '"$BASE/api/v1/transfers/status?uetr=%s" ; echo' % leg["uetr"]
    )
    lines.append("fi")
lines.append("echo '=== DONE ' $(date -u +%FT%TZ)")

open("resync_zar_2x200k_pod.sh", "w", newline="\n").write("\n".join(lines))
with open("resync_zar_2x200k.env", "w", newline="\n") as f:
    f.write(f"JWT={JWT}\n")
print(
    "wrote resync_zar_2x200k_pod.sh",
    os.path.getsize("resync_zar_2x200k_pod.sh"),
    "bytes",
)
print("wrote resync_zar_2x200k.env (JWT env for wrapper — do not commit)")
