import json, os, subprocess, sys, uuid
IDS = [
 "RB-ONBOARD-UGBAUGKA-001","RB-ONBOARD-EQBLUGKA-001","RB-ONBOARD-BAGHGHAC-001",
 "RB-ONBOARD-CBKEKENX-001","RB-ONBOARD-CBNINGLA-001","RB-ONBOARD-CBETETAA-001",
 "RB-ONBOARD-IBKLINBB-001","RB-ONBOARD-RBISINBB-001","RB-ONBOARD-BBLBBDDH-001",
 "RB-ONBOARD-SBPPPKKA-001",
]
for rid in IDS:
    p = f"/tmp/params/{rid}.json"
    if not os.path.exists(p):
        print(f"== {rid} PARAMS_MISSING", flush=True); continue
    env = dict(os.environ)
    env.update({
        "KORENET_CORRELATION_ID": str(uuid.uuid4()),
        "KORENET_RUNBOOK_ID": rid,
        "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {rid}",
        "KORENET_RUNBOOK_PARAMETERS": open(p).read(),
    })
    try:
        r = subprocess.run(["python3", "Scripts/rb_bank_onboard_shadow_001.py"],
                           capture_output=True, text=True, env=env, timeout=1800)
        tail = (r.stdout or "")[-500:] + (r.stderr or "")[-300:]
        rc = r.returncode
    except subprocess.TimeoutExpired:
        tail = "TIMEOUT"; rc = 124
    print(f"== {rid} rc={rc}", flush=True)
    print(tail[-450:], flush=True)
print("RETRY_DONE", flush=True)
