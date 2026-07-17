#!/usr/bin/env python3
import argparse
import subprocess
import json
import os
from datetime import datetime, timezone


def run(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(p.stderr.strip() or f"Command failed: {cmd}")
    return p.stdout.strip()


def extract_release_code(release_json_path):
    try:
        with open(release_json_path, "r") as rf:
            rel = json.load(rf)
        for item in rel.get("timeline", []):
            res = item.get("result", {})
            for key in (
                "releaseCode",
                "release_id",
                "ReleaseCode",
                "code",
                "finalCode",
                "final_code",
            ):
                val = res.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
                if isinstance(val, (int, float)):
                    return str(val)
        for key in (
            "releaseCode",
            "release_id",
            "ReleaseCode",
            "code",
            "finalCode",
            "final_code",
        ):
            val = rel.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, (int, float)):
                return str(val)
    except Exception:
        pass
    return "N/A"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kore-id", default="")
    ap.add_argument("--vault-id", required=True)
    ap.add_argument("--preserve-escrow", action="store_true")
    ap.add_argument("--api-mode", action="store_true")
    ap.add_argument("--withdrawal-json", default="")
    ap.add_argument("--status-json", default="")
    args = ap.parse_args()

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    mt199_json = f"/tmp/mt199_equity_{ts}.json"
    mt199_pdf = f"/tmp/MT199_Equity_10M_{ts}.pdf"
    release_json = f"/tmp/release_equity_10m_{ts}.json"
    release_pdf = f"/tmp/Release_Notes_Equity_10M_{ts}.pdf"

    cmd_mt199 = f'python3 tools/mt199_nudge_equity_bank.py --kore-id "{args.kore_id}" --out-json "{mt199_json}"'
    run(cmd_mt199)

    cmd_mt199_pdf = f'python3 generate_kore_collective_mt199_pdf.py --input-json "{mt199_json}" --out-pdf "{mt199_pdf}"'
    run(cmd_mt199_pdf)

    pres = "--preserve-escrow" if args.preserve_escrow else ""
    if args.api_mode:
        aj = f'--api-mode --withdrawal-json "{args.withdrawal_json}" --status-json "{args.status_json}"'
    else:
        aj = ""
    cmd_rel = f'python3 execute_release_workflow_for_transfer.py --vault-id "{args.vault_id}" --kore-id "{args.kore_id}" {pres} {aj} --out-json "{release_json}"'
    run(cmd_rel)

    release_code = extract_release_code(release_json)

    cmd_rel_pdf = f'python3 generate_release_notes_pdf.py --release-json "{release_json}" --release-code "{release_code}" --out-pdf "{release_pdf}"'
    run(cmd_rel_pdf)

    summary = {
        "mt199_json": mt199_json,
        "mt199_pdf": mt199_pdf,
        "release_json": release_json,
        "release_pdf": release_pdf,
        "release_code": release_code,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
