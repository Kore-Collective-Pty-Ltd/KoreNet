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
CITIBANK_DIR = Path(__file__).resolve().parent
EXEC_EVIDENCE = (
    REPO_ROOT
    / "deployments/sovereign_evidence/payment_execution_GFO36_20260521/pappas_1b"
)
CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521")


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
        m = re.match(r"^export\s+([A-Z0-9_]+)='([^']*)'", line.strip())
        if m:
            env[m.group(1)] = m.group(2)


def main() -> int:
    EXEC_EVIDENCE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + str(CITIBANK_DIR)

    bootstrap = _run(
        [sys.executable, str(CITIBANK_DIR / "bootstrap_pappas_gfo36_env.py")],
        env,
    )
    (EXEC_EVIDENCE / "bootstrap.json").write_text(
        bootstrap.stdout or bootstrap.stderr, encoding="utf-8"
    )
    if bootstrap.returncode != 0:
        print(bootstrap.stderr or bootstrap.stdout, file=sys.stderr)
        return bootstrap.returncode

    fixlick = _run([sys.executable, str(REPO_ROOT / "execute_fixlick_global_coreledger_sync.py")], env)
    (EXEC_EVIDENCE / "fixlick_tail.txt").write_text(
        (fixlick.stdout or "")[-8000:] + (fixlick.stderr or "")[-2000:], encoding="utf-8"
    )

    seed = _run([sys.executable, str(CITIBANK_DIR / "seed_citibank_pacs008_sync_gates.py")], env)
    (EXEC_EVIDENCE / "sync_seed.json").write_text(
        seed.stdout or seed.stderr, encoding="utf-8"
    )
    if seed.returncode != 0:
        print(seed.stderr or seed.stdout, file=sys.stderr)
        return seed.returncode

    env.setdefault("CITIBANK_OPERATOR_APPROVAL_KEYVAULT_NAME", "koreconfigsa")
    approve = _run(
        [
            sys.executable,
            str(CITIBANK_DIR / "approve_citibank_pacs008_1b_elaine_papa.py"),
            "--actor",
            "bryan@korenet.cloud",
            "--approval-scope",
            "CITIBANK_PACS008_USD_1B_ELAINE_PAPA_T0",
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

    execute = _run(
        [sys.executable, str(CITIBANK_DIR / "execute_citibank_pacs008_1b_elaine_papa.py")],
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
