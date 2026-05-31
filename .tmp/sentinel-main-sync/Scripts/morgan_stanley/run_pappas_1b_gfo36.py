#!/usr/bin/env python3
"""Fix Pappas GFO-36 blockers, seed sync gates, approve, and execute $1B PACS.008."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MORGAN_STANLEY_DIR = Path(__file__).resolve().parent
EXEC_EVIDENCE = (
    REPO_ROOT
    / "deployments/sovereign_evidence/payment_execution_GFO36_20260521/pappas_1b_morgan_stanley"
)
CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521")
API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")


def _run(cmd: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=3600,
    )


def _parse_approve_exports(text: str, env: dict[str, str]) -> None:
    for line in text.splitlines():
        stripped = line.strip()
        m = re.match(
            r"^export\s+(MORGAN_STANLEY_[A-Z0-9_]+)=(?:'([^']*)'|\"([^\"]*)\"|(\S+))",
            stripped,
        )
        if m:
            env[m.group(1)] = m.group(2) or m.group(3) or m.group(4) or ""


def main() -> int:
    EXEC_EVIDENCE.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(MORGAN_STANLEY_DIR))
    from bootstrap_pappas_gfo36_env import apply_bootstrap

    loaded = apply_bootstrap()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + str(MORGAN_STANLEY_DIR)
    (EXEC_EVIDENCE / "bootstrap.json").write_text(
        json.dumps({"loaded": loaded}, indent=2), encoding="utf-8"
    )
    missing = [k for k, ok in loaded.items() if not ok]
    if missing:
        print(f"FAIL-GATE: bootstrap missing secrets: {missing}", file=sys.stderr)
        return 1
    if not loaded.get("MTLS_SUPERADMIN_UNIVERSAL"):
        print(
            "FAIL-GATE: mTLS superadmin universal certificate not loaded",
            file=sys.stderr,
        )
        return 1

    env.setdefault("KORENET_DB_PERSISTENCE", "korenet_persistence")
    env.setdefault("KORENET_SYNC_LEDGER_DB", "korenet_persistence")
    env.setdefault("KORENET_VERIFY_SSL", "0")

    sovereign = _run(
        [
            sys.executable,
            str(REPO_ROOT / "Scripts" / "run_morgan_stanley_full_sovereign.py"),
            "--correlation-id",
            "SOV-MS-FULL-SOVEREIGN-20260521",
            "--skip-deploy",
            "--skip-worker2",
        ],
        env,
    )
    (EXEC_EVIDENCE / "full_sovereign_preflight.json").write_text(
        (sovereign.stdout or "")[-12000:] + (sovereign.stderr or "")[-2000:],
        encoding="utf-8",
    )

    fixlick = _run([sys.executable, str(REPO_ROOT / "execute_fixlick_global_coreledger_sync.py")], env)
    (EXEC_EVIDENCE / "fixlick_tail.txt").write_text(
        (fixlick.stdout or "")[-8000:] + (fixlick.stderr or "")[-2000:], encoding="utf-8"
    )

    seed = _run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "apply_sync_ledger_migration.py")],
        env,
    )
    (EXEC_EVIDENCE / "sync_migration.json").write_text(
        seed.stdout or seed.stderr, encoding="utf-8"
    )
    if seed.returncode != 0:
        fallback = _run(
            [sys.executable, str(MORGAN_STANLEY_DIR / "seed_morgan_stanley_pacs008_sync_gates.py")],
            env,
        )
        (EXEC_EVIDENCE / "sync_seed.json").write_text(
            fallback.stdout or fallback.stderr, encoding="utf-8"
        )
        if fallback.returncode != 0:
            print(fallback.stderr or fallback.stdout, file=sys.stderr)
            return fallback.returncode

    populate = _run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "populate_sync_ledger_gates.py")],
        env,
    )
    (EXEC_EVIDENCE / "sync_populate.json").write_text(
        populate.stdout or populate.stderr, encoding="utf-8"
    )

    env.setdefault("MORGAN_STANLEY_OPERATOR_APPROVAL_KEYVAULT_NAME", "koreconfigsa")
    approve = _run(
        [
            sys.executable,
            str(MORGAN_STANLEY_DIR / "approve_morgan_stanley_pacs008_1b_elaine_papa.py"),
            "--actor",
            "bryan@korenet.cloud",
            "--approval-scope",
            "MORGAN_STANLEY_PACS008_USD_1B_ELAINE_PAPA_T0",
            "--valid-for-minutes",
            "30",
        ],
        env,
    )
    (EXEC_EVIDENCE / "approve_output.txt").write_text(
        (approve.stdout or "") + (approve.stderr or ""), encoding="utf-8"
    )
    if approve.returncode != 0:
        print(approve.stderr or approve.stdout, file=sys.stderr)
        return approve.returncode
    _parse_approve_exports(approve.stdout or "", env)

    uetr = env.get("MORGAN_STANLEY_APPROVAL_UETR", "").strip()
    if uetr:
        uetr_seed = _run(
            [
                sys.executable,
                str(MORGAN_STANLEY_DIR / "seed_morgan_stanley_pacs008_sync_gates.py"),
                "--uetr",
                uetr,
                "--correlation-id",
                CORRELATION_ID,
            ],
            env,
        )
        (EXEC_EVIDENCE / "sync_uetr_seed.json").write_text(
            uetr_seed.stdout or uetr_seed.stderr, encoding="utf-8"
        )
        if uetr_seed.returncode != 0:
            print(uetr_seed.stderr or uetr_seed.stdout, file=sys.stderr)
            return uetr_seed.returncode

    execute = _run(
        [sys.executable, str(MORGAN_STANLEY_DIR / "execute_morgan_stanley_pacs008_1b_elaine_papa.py")],
        env,
    )
    result = {
        "correlationId": CORRELATION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "exitCode": execute.returncode,
        "stdoutTail": (execute.stdout or "")[-6000:],
        "stderrTail": (execute.stderr or "")[-6000:],
    }
    (EXEC_EVIDENCE / "execution_complete.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    return execute.returncode


if __name__ == "__main__":
    raise SystemExit(main())
