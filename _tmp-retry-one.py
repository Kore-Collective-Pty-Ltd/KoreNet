import json, os, subprocess, sys, uuid
rid = sys.argv[1]
env = dict(os.environ)
env.update({
    "KORENET_CORRELATION_ID": str(uuid.uuid4()),
    "KORENET_RUNBOOK_ID": rid,
    "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {rid}",
    "KORENET_RUNBOOK_PARAMETERS": open(f"/tmp/params/{rid}.json").read(),
})
r = subprocess.run(["python3", "Scripts/rb_bank_onboard_shadow_001.py"],
                   capture_output=True, text=True, env=env, timeout=1800)
print("RC", r.returncode)
print((r.stdout or "")[-1500:])
print((r.stderr or "")[-800:])
