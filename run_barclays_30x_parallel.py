#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Run Barclays 10M GBP Treasury Transfer 30 times with 20 parallel workers.
Each run gets unique UETR, KoreID, timestamps, and generates its own Pay Pack PDF.
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

TOTAL_RUNS = 30
MAX_PARALLEL = 30
SCRIPT = str(
    Path(__file__).resolve().parent
    / "execute_barclays_10m_gbp_inayat_gfo_t0_pay_pack.py"
)
PYTHON = sys.executable

RESULTS_DIR = (
    Path(__file__).resolve().parent
    / f"batch_30x_barclays_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def run_single(run_number: int) -> dict:
    start = time.time()
    log_file = RESULTS_DIR / f"run_{run_number:02d}.log"
    env = os.environ.copy()
    env["RUN_NUMBER"] = str(run_number)

    try:
        result = subprocess.run(
            [PYTHON, SCRIPT],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(Path(SCRIPT).parent),
            env=env,
        )
        elapsed = time.time() - start

        with open(log_file, "w") as f:
            f.write(f"=== RUN {run_number} ===\n")
            f.write(f"Return code: {result.returncode}\n")
            f.write(f"Duration: {elapsed:.1f}s\n\n")
            f.write("=== STDOUT ===\n")
            f.write(result.stdout)
            if result.stderr:
                f.write("\n=== STDERR ===\n")
                f.write(result.stderr)

        pdf_path = ""
        summary_path = ""
        uetr = ""
        kore_id = ""
        status = "COMPLETED" if result.returncode == 0 else "FAILED"

        for line in result.stdout.splitlines():
            if "Pay Pack PDF:" in line:
                pdf_path = line.split("Pay Pack PDF:")[-1].strip()
            elif "Summary JSON:" in line:
                summary_path = line.split("Summary JSON:")[-1].strip()
            elif "UETR:" in line and not uetr:
                uetr = line.split("UETR:")[-1].strip()
            elif "KoreID:" in line and not kore_id:
                kore_id = line.split("KoreID:")[-1].strip()

        return {
            "run": run_number,
            "status": status,
            "return_code": result.returncode,
            "duration": round(elapsed, 1),
            "pdf_path": pdf_path,
            "summary_path": summary_path,
            "uetr": uetr,
            "kore_id": kore_id,
            "log": str(log_file),
        }
    except subprocess.TimeoutExpired:
        elapsed = time.time() - start
        return {
            "run": run_number,
            "status": "TIMEOUT",
            "return_code": -1,
            "duration": round(elapsed, 1),
            "pdf_path": "",
            "summary_path": "",
            "uetr": "",
            "kore_id": "",
            "log": str(log_file),
        }
    except Exception as e:
        elapsed = time.time() - start
        return {
            "run": run_number,
            "status": f"ERROR: {e}",
            "return_code": -1,
            "duration": round(elapsed, 1),
            "pdf_path": "",
            "summary_path": "",
            "uetr": "",
            "kore_id": "",
            "log": str(log_file),
        }


def main():
    print("=" * 80)
    print(
        f"BATCH EXECUTION: {TOTAL_RUNS} Barclays 10M GBP Transfers | {MAX_PARALLEL} parallel"
    )
    print(f"Results dir: {RESULTS_DIR}")
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 80)

    batch_start = time.time()
    results = []
    completed = 0
    failed = 0

    with ProcessPoolExecutor(max_workers=MAX_PARALLEL) as executor:
        futures = {executor.submit(run_single, i + 1): i + 1 for i in range(TOTAL_RUNS)}

        for future in as_completed(futures):
            run_num = futures[future]
            try:
                result = future.result()
                results.append(result)
                if result["status"] == "COMPLETED":
                    completed += 1
                    print(
                        f"  [OK]   Run {run_num:02d} | {result['duration']}s | UETR: {result['uetr'][:16]}..."
                    )
                else:
                    failed += 1
                    print(
                        f"  [FAIL] Run {run_num:02d} | {result['duration']}s | {result['status']}"
                    )
            except Exception as e:
                failed += 1
                print(f"  [ERR]  Run {run_num:02d} | {e}")
                results.append({"run": run_num, "status": f"ERROR: {e}", "duration": 0})

    batch_elapsed = time.time() - batch_start
    results.sort(key=lambda r: r.get("run", 0))

    import json

    summary = {
        "batch_id": f"BATCH-30x-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "total_runs": TOTAL_RUNS,
        "max_parallel": MAX_PARALLEL,
        "completed": completed,
        "failed": failed,
        "total_duration_seconds": round(batch_elapsed, 1),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "runs": results,
    }

    summary_file = RESULTS_DIR / "batch_summary.json"
    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print("\n" + "=" * 80)
    print("BATCH COMPLETE")
    print("=" * 80)
    print(f"Total:     {TOTAL_RUNS}")
    print(f"Completed: {completed}")
    print(f"Failed:    {failed}")
    print(f"Duration:  {batch_elapsed:.1f}s")
    print(f"Summary:   {summary_file}")
    print(f"Results:   {RESULTS_DIR}")
    print("=" * 80)

    pdfs = [r.get("pdf_path", "") for r in results if r.get("pdf_path")]
    if pdfs:
        print(f"\nPDFs generated: {len(pdfs)}")
        for p in pdfs:
            print(f"  {p}")

    return summary


if __name__ == "__main__":
    main()
