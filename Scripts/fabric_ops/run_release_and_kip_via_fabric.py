import json
import uuid
import subprocess
from pathlib import Path

ART = Path.home() / "artifacts" / "wf_truist_1m"
REL = ART / "release_workflow.json"
RES = ART / "resync_results.json"
REC = ART / "reconciliation.json"


def grpc_call_json(service: str, method: str, payload: dict):
    body = json.dumps(payload, separators=(",", ":"), sort_keys=False)
    data_file = ART / f"{method}_payload.json"
    data_file.write_text(body)
    headers = [
        "-H",
        "content-type: application/grpc+json",
        "-H",
        "x-sentinel-trace: hummingbird:5,ledger:deep",
        "-H",
        f"idempotency-key: {str(uuid.uuid4())}",
    ]
    endpoints = [
        ("fabric.korenet.cloud:443", []),
        ("4.236.240.87:80", ["-plaintext"]),
    ]
    last = None
    for endpoint, opts in endpoints:
        cmd = [
            "grpcurl",
            "-vv",
            *opts,
            "-d",
            f"@{data_file}",
            *headers,
            endpoint,
            f"{service}.{method}",
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except Exception as e:
            last = {
                "endpoint": endpoint,
                "method": f"{service}.{method}",
                "error": str(e),
            }
            continue
        out = {
            "endpoint": endpoint,
            "method": f"{service}.{method}",
            "rc": res.returncode,
            "stdout": res.stdout,
            "stderr": res.stderr,
        }
        if res.returncode == 0:
            return out
        last = out
    return last or {}


def main():
    ART.mkdir(parents=True, exist_ok=True)
    rel = grpc_call_json(
        "fabric.release.v1.Release",
        "ExecuteVaultReleaseWorkflow",
        {"preserveEscrows": True},
    )
    REL.write_text(json.dumps(rel, indent=2))
    rs = grpc_call_json(
        "fabric.kip.v1.Resync", "ExecuteKipResync", {"detectAndComplete": True}
    )
    RES.write_text(json.dumps(rs, indent=2))
    rec = grpc_call_json(
        "fabric.reconcile.v1.Ledgers", "ReconcileAndBroadcast", {"scope": "global"}
    )
    REC.write_text(json.dumps(rec, indent=2))
    print(str(REL))
    print(str(RES))
    print(str(REC))


if __name__ == "__main__":
    main()
