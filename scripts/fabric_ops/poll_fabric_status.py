import os
import json
import time
import subprocess
from pathlib import Path

ART = Path.home() / "artifacts" / "wf_truist_1m"
RESP = ART / "transfer_response.json"
STAT = ART / "status_poll.json"


def parse_transfer_id(payload: dict) -> str:
    stdout = payload.get("stdout") or ""
    try:
        s = stdout[stdout.index("{") : stdout.rindex("}") + 1]
        j = json.loads(s)
        for k in ("transfer_id", "transferId", "id", "uetr", "trn"):
            v = j.get(k)
            if v:
                return str(v)
    except Exception:
        pass
    return ""


def poll_status(transfer_id: str):
    svc = "fabric.payments.v1.Payments"
    method = "GetTransferStatus"
    endpoints = [
        ("fabric.korenet.cloud:443", []),
        ("4.236.240.87:80", ["-plaintext"]),
    ]
    snapshots = []
    for _ in range(10):
        for endpoint, opts in endpoints:
            cmd = ["grpcurl", "-vv", *opts, endpoint, f"{svc}.{method}", transfer_id]
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
            except Exception as e:
                snapshots.append(
                    {"endpoint": endpoint, "error": str(e), "ts": int(time.time())}
                )
                continue
            snap = {
                "endpoint": endpoint,
                "rc": res.returncode,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "ts": int(time.time()),
            }
            snapshots.append(snap)
            if res.returncode == 0:
                try:
                    s = res.stdout[res.stdout.index("{") : res.stdout.rindex("}") + 1]
                    j = json.loads(s)
                    st = (j.get("status") or "").lower()
                    if st in ("completed", "settled", "ack", "acknowledged", "success"):
                        return {"final": j, "snapshots": snapshots}
                except Exception:
                    pass
        time.sleep(6)
    return {"final": None, "snapshots": snapshots}


def main():
    ART.mkdir(parents=True, exist_ok=True)
    if not RESP.exists():
        STAT.write_text(json.dumps({"error": "MISSING_TRANSFER_RESPONSE"}, indent=2))
        print("MISSING_TRANSFER_RESPONSE")
        return
    data = json.loads(RESP.read_text())
    tid = parse_transfer_id(data)
    result = (
        poll_status(tid)
        if tid
        else {"final": None, "snapshots": [], "error": "NO_TRANSFER_ID"}
    )
    STAT.write_text(json.dumps({"transferId": tid, **result}, indent=2))
    print(str(STAT))


if __name__ == "__main__":
    main()
