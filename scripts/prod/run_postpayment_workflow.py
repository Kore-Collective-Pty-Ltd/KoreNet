#!/usr/bin/env python3
import os
import sys
import json
import shutil
import subprocess
from pathlib import Path


def getenv(name, default=""):
    v = os.getenv(name)
    return v if v is not None and v != "" else default


def run(cmd, cwd=None, timeout=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(p: Path, obj):
    p.write_text(json.dumps(obj, indent=2))


def main():
    if len(sys.argv) < 3:
        print(
            "usage: run_postpayment_workflow.py <UETR> <KORE_ID> [--skip-release] [--skip-fabric] [--vault-id <VAULT_ID>]",
            file=sys.stderr,
        )
        sys.exit(2)

    uetr = sys.argv[1]
    kore_id = sys.argv[2]
    skip_release = "--skip-release" in sys.argv
    skip_fabric = "--skip-fabric" in sys.argv
    forced_vault_id = ""
    if "--vault-id" in sys.argv:
        try:
            forced_vault_id = sys.argv[sys.argv.index("--vault-id") + 1]
        except Exception:
            forced_vault_id = ""

    token = getenv("KORENET_PROD_TOKEN") or getenv("JWT_BEARER")
    if not token:
        print("missing KORENET_PROD_TOKEN or JWT_BEARER", file=sys.stderr)
        sys.exit(2)

    repo_root = Path(__file__).resolve().parents[2]
    out_root = repo_root / "docs" / "artifacts" / uetr
    ensure_dir(out_root)

    pid = ""
    vault_id = forced_vault_id or ""

    rc, out, err = run(
        [
            sys.executable,
            str(repo_root / "tools" / "resolve_transfer_and_vault.py"),
            "--uetr",
            uetr,
        ]
    )
    resolver_result = {"rc": rc}
    if rc == 0:
        try:
            j = json.loads(out)
        except Exception:
            j = {"raw": out, "err": err}
        resolver_result["data"] = j
        transfer = j.get("transfer") or {}
        for k in ("pid", "PID", "Pid"):
            if isinstance(transfer, dict) and k in transfer and transfer[k]:
                pid = str(transfer[k])
                break
        if not pid:
            for k in ("transferId", "TransferId", "id", "Id"):
                if isinstance(transfer, dict) and k in transfer and transfer[k]:
                    pid = str(transfer[k])
                    break
        vid_val = j.get("vaultId")
        if not vault_id and vid_val:
            vault_id = str(vid_val)
    else:
        resolver_result["stderr"] = err

    write_json(out_root / "resolver.json", resolver_result)

    if not pid:
        print("could not resolve PID", file=sys.stderr)
        sys.exit(3)

    ppr_dir_name = f"postpaymentreport_{uetr}_{pid}"
    rc, out, err = run(
        [
            sys.executable,
            str(repo_root / "scripts" / "prod" / "postpaymentreport.py"),
            "--uetr",
            uetr,
            "--pid",
            pid,
            "--force-complete",
        ]
    )
    ppr_result = {"rc": rc}
    if rc == 0:
        ppr_path = out.strip().splitlines()[-1] if out.strip() else ""
        ppr_result["path"] = ppr_path
        if ppr_path and Path(ppr_path).exists():
            dst = out_root / ppr_dir_name
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(ppr_path, dst)
    else:
        ppr_result["stderr"] = err
    write_json(out_root / "postpaymentreport_exec.json", ppr_result)

    rel_result = {}
    if not skip_release:
        if not vault_id:
            rel_result["skipped"] = True
            rel_result["reason"] = "missing_vault_id"
        else:
            rel_out = out_root / "release_workflow.json"
            cmd = [
                sys.executable,
                str(repo_root / "execute_release_workflow_for_transfer.py"),
                "--vault-id",
                vault_id,
                "--kore-id",
                kore_id,
                "--preserve-escrow",
                "--out-json",
                str(rel_out),
            ]
            rc, out, err = run(cmd, timeout=600)
            rel_result = {"rc": rc, "stdout": out[-1000:], "stderr": err[-1000:]}

    write_json(out_root / "release_exec.json", rel_result)

    fabric_result = {}
    if not skip_fabric:
        rc, out, err = run(
            [
                sys.executable,
                str(
                    repo_root
                    / "scripts"
                    / "fabric_ops"
                    / "run_release_and_kip_via_fabric.py"
                ),
            ],
            timeout=900,
        )
        fabric_result = {
            "rc": rc,
            "stdout_tail": out[-2000:],
            "stderr_tail": err[-2000:],
        }
        art_dir = Path.home() / "artifacts" / "wf_truist_1m"
        if art_dir.exists():
            for name in (
                "release_workflow.json",
                "resync_results.json",
                "reconciliation.json",
            ):
                src = art_dir / name
                if src.exists():
                    shutil.copy2(src, out_root / f"fabric_{name}")
    write_json(out_root / "fabric_exec.json", fabric_result)

    summary = {
        "uetr": uetr,
        "kore_id": kore_id,
        "pid": pid,
        "vault_id": vault_id,
        "artifacts_dir": str(out_root),
        "postpayment_dir": ppr_dir_name,
    }
    write_json(out_root / "summary.json", summary)
    print(str(out_root))


if __name__ == "__main__":
    main()
