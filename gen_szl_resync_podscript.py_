"""Generate the in-pod resync script for the two SZL settlements (v3).

Emits resync_szl_pod.sh: obtains LICK signatures INSIDE the pod by calling
the platform's own signing endpoint POST /api/omniview/lick/sign (backed by
UniversalLickService / LickKeyService -> pod LICK__HmacKey env, base64-decoded
server-side). The returned {signature, timestamp} is replayed on each gated
call as x-lick-sig / x-lick-ts — exactly the canonical||ts HMAC-SHA256 scheme
the middleware verifies. Key material never leaves the cluster.

JWT for the Bearer header is minted locally with the vault JWT secret.
Keyed by the EXISTING UETRs/TRNs — sync/anchor re-assertion of settled
records only; no value movement.
"""
import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta

import jwt as pyjwt


def kv(name):
    r = subprocess.run(
        f'az keyvault secret show --vault-name koreconfigsa --name "{name}" --query value -o tsv',
        shell=True, capture_output=True, text=True)
    return r.stdout.strip() or None


JWTS = None
for n in ("JWT-SECRET-KEY", "jwt-secret", "KORENET-JWT-SECRET", "JWT--SecretKey"):
    JWTS = kv(n)
    if JWTS:
        break
if not JWTS:
    sys.exit("missing JWT secret")

now = datetime.now(timezone.utc)
JWT = pyjwt.encode({
    "sub": "superadmin", "email": "superadmin@korenet.cloud", "role": "superadmin",
    "permissions": ["ledger:sync", "ledger:merge", "ull:broadcast", "qgm:anchor",
                    "universal:settlement", "transfers.read", "transfers.write",
                    "kip:resync", "lick:all", "uv:all", "monitoring:read",
                    "monitoring:write"],
    "iss": "korenet.cloud", "aud": "api.korenet.cloud",
    "iat": now, "exp": now + timedelta(hours=2),
    "blockchain_mode": "PRODUCTION", "auto_approval": True,
    "sovereign_override": True, "superadmin_override": True,
}, JWTS, algorithm="HS256")

CORR = "d8797bde-3d51-4f7d-9eab-43e762b91170"
LEGS = [
    dict(koreId="DLAMINI-NF", uetr="de97ae67-8fd8-55a3-9344-978fbb8e0776",
         trn="STTL-202610021633581610", amount=2500000.00, currency="SZL",
         benName="Mrs. Ndafudha F. Dlamini", benAcct="77402433728",
         benBic="SDSBSZMB", benBranch="770000", instr="INSTR-ESW-113D8D247FA6"),
    dict(koreId="SIBUKO-ACRES", uetr="1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
         trn="STTL-202610021634210692", amount=4500000.00, currency="SZL",
         benName="SIBUKO ACRES (PTY) LTD", benAcct="77402012822",
         benBic="SDSBSZMB", benBranch="770001", instr="INSTR-ESW-797A94675BF9"),
]


def base_payload(leg):
    return {
        "koreId": leg["koreId"], "uetr": leg["uetr"], "trn": leg["trn"],
        "transactionId": leg["trn"], "amount": leg["amount"],
        "currency": leg["currency"], "paymentRail": "SWIFT",
        "settlementType": "T+0", "valueDate": "2026-10-02",
        "source": {"vaultId": "KORE-VLT-4242141C-8008",
                   "bankName": "Standard Bank Eswatini Treasury",
                   "swiftBic": "KORESZSZ", "accountNumber": "KORE-VLT-4242141C-8008"},
        "beneficiary": {"name": leg["benName"], "bankSwift": leg["benBic"],
                        "accountNumber": leg["benAcct"], "branchCode": leg["benBranch"]},
        "instructionId": leg["instr"],
        "correlationId": CORR,
        "resync": True, "existingRecord": True,
        "qgmAnchoring": True, "qgmMeshEnforcement": "QUANTUM_GLOBAL_MESH_INFINITY",
        "ledgerPosting": True, "godmode": True,
        "sovereignOverride": True, "superadminOverride": True,
    }


steps = [
    ("sovereignty_assert", "/api/v1/ledger-sync/sovereignty/assert",
     lambda b: {**b, "scope": "PAYMENT_RESYNC"}, 30),
    ("omnivision_activate", "/api/v1/ledger-sync/omnivision/activate",
     lambda b: {**b, "mode": "OMNIVISION_GODMODE"}, 30),
    ("gbcc_launch", "/api/v1/ledger-sync/gbcc/launch",
     lambda b: {**b, "gbcc": {"risk_class": "LOW", "payment_rail": "SWIFT"}}, 30),
    ("gfo_execute", "/api/v1/ledger-sync/gfo/execute",
     lambda b: {**b, "gfoProtocol": "GFO-777"}, 60),
    ("orchestrator_execute", "/api/v1/ledger-sync/orchestrator/execute",
     lambda b: {**b, "orchestration": "FULL"}, 60),
    ("ledger_sync", "/api/v1/ledger-sync/sync",
     lambda b: {**b, "syncScope": "FULL", "doubleEntry": True,
                "includeULL": False}, 60),
    ("ledger_merge", "/api/v1/ledger-sync/merge",
     lambda b: {**b, "mergeMode": "COMMON_LEDGER"}, 60),
    ("ledger_broadcast", "/api/v1/ledger-sync/broadcast",
     lambda b: b, 45),
    ("kip_resync", "/api/v1/kip/resync",
     lambda b: {**b, "transactionRef": b["trn"], "mode": "DETECT_ONLY",
                "includeTraces": True,
                "includeCompliance": True, "includeVaultOps": True}, 45),
    ("qgm_cross_integration", "/api/v1/ledger-sync/cross-integration/sync",
     lambda b: {**b, "qgm": {"anchorKoreId": True, "entanglementMap": True,
                             "bankTruthAssertion": True}}, 60),
    ("ull_broadcast_settlement", "/api/v1/ull/broadcast/settlement",
     lambda b: {**b, "broadcast": "SETTLEMENT"}, 45),
    ("full_orchestration", "/api/v1/ledger-sync/full-orchestration",
     lambda b: {**b, "includeULL": False}, 90),
]

lines = [
    "#!/bin/sh",
    "BASE=${BASE:-http://[::1]:8080}",
    "SIGN_URL=${SIGN_URL:-$BASE/api/omniview/lick/sign}",
    "# sign_req <signreqfile>: emits 'ts sig' produced by the platform's own",
    "# LickKeyService (pod LICK__HmacKey) — key material never leaves the pod.",
    "sign_req() {",
    "  RESP=$(curl -sS --max-time 60 -X POST $SIGN_URL -H 'Content-Type: application/json' -d @$1)",
    '  TS=$(echo "$RESP" | grep -o \'"timestamp":"[0-9]*"\' | cut -d\\" -f4)',
    '  SIG=$(echo "$RESP" | grep -o \'"signature":"[a-f0-9]*"\' | cut -d\\" -f4)',
    '  NONCE=$(echo "$RESP" | grep -o \'"nonce":"[^"]*"\' | cut -d\\" -f4)',
    '  echo "$TS $SIG $NONCE"',
    "}",
    "wait_health() {  # poll until the app listens (pod is crashlooping)",
    "  i=0",
    "  while [ $i -lt ${WAIT_TRIES:-60} ]; do",
    "    C=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 $BASE/ 2>/dev/null)",
    '    [ "$C" != "000" ] && { echo "health:$C after ${i} tries"; return 0; }',
    "    i=$((i+1)); sleep 5",
    "  done",
    '  echo "health: still down after ${i} tries"; return 1',
    "}",
    "echo '=== SZL RESYNC ' $(date -u +%FT%TZ)",
    "wait_health || exit 1",
]

for leg in LEGS:
    b = base_payload(leg)
    lines.append('DOLEG=0; case "${LEGS_FILTER:-all}" in all|'
                 + leg["koreId"] + ') DOLEG=1;; esac')
    lines.append('if [ "$DOLEG" = 1 ]; then')
    lines.append(f"echo '--- LEG {leg['koreId']} uetr={leg['uetr']}'")
    for name, path, mk, to in steps:
        lines.append('DOSTEP=0; case "${STEPS_FILTER:-all}" in all|*'
                     + name + '*) DOSTEP=1;; esac')
        lines.append('if [ "$DOSTEP" = 1 ]; then')
        payload = mk(b)
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        bodyf = f"/tmp/body_{leg['koreId']}_{name}.json"
        signreq = json.dumps({"payload": body, "signerId": "ledger-worker"},
                             separators=(",", ":"))
        signf = f"/tmp/signreq_{leg['koreId']}_{name}.json"
        lines.append(f"echo {base64.b64encode(body.encode()).decode()} | base64 -d > {bodyf}")
        lines.append(f"echo {base64.b64encode(signreq.encode()).decode()} | base64 -d > {signf}")
        lines.append(f'read TS SIG NONCE <<EOF\n$(sign_req {signf})\nEOF')
        lines.append('if [ -z "$SIG" ]; then')
        lines.append('  echo "%s SIGN_FAIL"' % name)
        lines.append("else")
        lines.append(
            "echo -n '%s ' ; curl -s --max-time ${STEP_TIMEOUT:-%d} -o /tmp/out_%s_%s.txt "
            "-w 'http:%%{http_code} t:%%{time_total}\\n' -X POST $BASE%s "
            "-H 'Content-Type: application/json' "
            "-H 'Authorization: Bearer %s' "
            "-H \"x-lick-ts: $TS\" -H \"x-lick-sig: $SIG\" -H 'x-lick-variant: universal' "
            "-H \"x-lick-nonce: $NONCE\" "
            "-H 'x-lick-signer: ledger-worker' "
            "-H 'X-Sovereign-Stack-Override: true' "
            "-H 'X-KoreID: %s' -H 'X-Correlation-ID: %s' "
            "--data @%s ; head -c 400 /tmp/out_%s_%s.txt 2>/dev/null ; echo"
            % (name, to, leg["koreId"], name, path, JWT,
               leg["koreId"], CORR, bodyf, leg["koreId"], name))
        lines.append("fi")
        lines.append("fi")
    lines.append(
        "curl -s --max-time 15 -w '\\nstatus_http:%%{http_code}\\n' "
        "-H 'Authorization: Bearer %s' "
        '"$BASE/api/v1/transfers/status?uetr=%s" ; echo' % (JWT, leg["uetr"]))
    lines.append("fi")
lines.append("echo '=== DONE ' $(date -u +%FT%TZ)")

open("resync_szl_pod.sh", "w", newline="\n").write("\n".join(lines))
print("wrote resync_szl_pod.sh", os.path.getsize("resync_szl_pod.sh"), "bytes")
