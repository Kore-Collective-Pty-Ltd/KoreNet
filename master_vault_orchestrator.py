#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Master Vault Synchronization Orchestrator
Coordinates all phases of global vault synchronization with parallel execution
NO MOCKS OR SIMULATIONS - Production mode only
"""

import os
import sys
import json
import asyncio
import subprocess
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

class MasterVaultOrchestrator:
    """Master orchestrator for global vault synchronization"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.execution_results: Dict[str, Any] = {}
        self.phases = [
            {
                "name": "Phase 1: Vault Inventory",
                "script": "global_vault_inventory_db.py",
                "description": "Fetch authoritative vault inventory from PostgreSQL database",
                "required": True,
            },
            {
                "name": "Phase 2: Vault Reconciliation",
                "script": "vault_reconciliation.py",
                "description": "Enable missing services (STP, escrow, ledger sync, nostro)",
                "required": True,
            },
            {
                "name": "Phase 3: Escrow Smart Contract Deployment",
                "script": "escrow_smart_contract_deployment.py",
                "description": "Deploy escrow smart contracts with real blockchain transactions",
                "required": True,
            },
            {
                "name": "Phase 4: ULL Broadcast and Ledger Sync",
                "script": "ull_broadcast_orchestration.py",
                "description": "Broadcast compliance status to ULL and sync ledgers",
                "required": True,
            },
            {
                "name": "Phase 5: AlphaOmega Mirror Sync",
                "script": "alphaomega_mirror_sync.py",
                "description": "Initialize AlphaOmega (Omega777) v7.7.7 mirror synchronization",
                "required": False,  # Feature-flagged
            },
            {
                "name": "Phase 6: Vault Oracle Layer (Etherscan)",
                "script": "vault_oracle_publish.py",
                "description": "Build + publish per-vault value/liquidity oracle reports to VaultReserveOracle on Ethereum (Etherscan-visible); enables proof-of-funds and Master Sovereign Global Audit",
                "required": False,  # On-chain publish gated by VAULT_ORACLE_PUBLISH + VAULT_ORACLE_ADDRESS
            },
        ]

    async def execute_phase(self, phase: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single phase"""
        phase_name = phase["name"]
        script = phase["script"]

        print(f"\n{'='*80}")
        print(f"🚀 {phase_name}")
        print(f"{'='*80}")
        print(f"Description: {phase['description']}")
        print(f"Script: {script}")
        print(f"Required: {phase['required']}")

        result = {
            "phase": phase_name,
            "script": script,
            "start_time": datetime.now(timezone.utc).isoformat(),
            "end_time": None,
            "duration_seconds": None,
            "status": "pending",
            "return_code": None,
            "stdout": None,
            "stderr": None,
        }

        start_time = datetime.now(timezone.utc)

        try:
            process = subprocess.Popen(
                [sys.executable, script],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=os.getcwd(),
            )

            stdout, stderr = process.communicate(
                timeout=600
            )  # 10 minute timeout per phase

            result["return_code"] = process.returncode
            result["stdout"] = stdout
            result["stderr"] = stderr

            if process.returncode == 0:
                result["status"] = "completed"
                print(f"\n✅ {phase_name} completed successfully")
            else:
                result["status"] = "failed"
                print(f"\n❌ {phase_name} failed with return code {process.returncode}")
                if stderr:
                    print(f"Error output: {stderr[:500]}")

        except subprocess.TimeoutExpired:
            result["status"] = "timeout"
            result["stderr"] = "Phase execution timed out after 10 minutes"
            print(f"\n⏱️  {phase_name} timed out")
        except Exception as e:
            result["status"] = "error"
            result["stderr"] = str(e)
            print(f"\n❌ {phase_name} error: {e}")

        end_time = datetime.now(timezone.utc)
        result["end_time"] = end_time.isoformat()
        result["duration_seconds"] = (end_time - start_time).total_seconds()

        return result

    async def execute_all_phases(self) -> Dict[str, Any]:
        """Execute all phases sequentially"""
        print("=" * 80)
        print("🎯 KORENET MASTER VAULT SYNCHRONIZATION ORCHESTRATOR")
        print("=" * 80)
        print(f"Timestamp: {self.timestamp.isoformat()}")
        print(f"Production Mode: {PRODUCTION_MODE}")
        print(f"Allow Mocks: {ALLOW_MOCKS}")
        print(f"Total Phases: {len(self.phases)}")

        results = []

        for phase in self.phases:
            result = await self.execute_phase(phase)
            results.append(result)

            if phase["required"] and result["status"] != "completed":
                print(f"\n⚠️  Required phase failed: {phase['name']}")
                print("   Stopping orchestration")
                break

        self.execution_results = {
            "timestamp": self.timestamp.isoformat(),
            "production_mode": PRODUCTION_MODE,
            "allow_mocks": ALLOW_MOCKS,
            "total_phases": len(self.phases),
            "executed_phases": len(results),
            "phases": results,
        }

        return self.execution_results

    def generate_orchestration_report(self) -> Dict[str, Any]:
        """Generate comprehensive orchestration report"""
        completed = sum(
            1 for r in self.execution_results["phases"] if r["status"] == "completed"
        )
        failed = sum(
            1 for r in self.execution_results["phases"] if r["status"] == "failed"
        )
        errors = sum(
            1 for r in self.execution_results["phases"] if r["status"] == "error"
        )
        timeouts = sum(
            1 for r in self.execution_results["phases"] if r["status"] == "timeout"
        )

        total_duration = sum(
            r.get("duration_seconds", 0) for r in self.execution_results["phases"]
        )

        report = {
            **self.execution_results,
            "summary": {
                "completed": completed,
                "failed": failed,
                "errors": errors,
                "timeouts": timeouts,
                "total_duration_seconds": total_duration,
                "total_duration_minutes": round(total_duration / 60, 2),
            },
        }

        return report

    def save_orchestration_report(self, output_dir: str = "artifacts/orchestration"):
        """Save orchestration report to files"""
        os.makedirs(output_dir, exist_ok=True)

        report = self.generate_orchestration_report()

        json_path = f"{output_dir}/orchestration_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n✅ Saved orchestration report: {json_path}")

        txt_path = (
            f"{output_dir}/orchestration_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        )
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write("KORENET MASTER VAULT SYNCHRONIZATION ORCHESTRATION REPORT\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Timestamp: {report['timestamp']}\n")
            f.write(f"Production Mode: {report['production_mode']}\n")
            f.write(f"Allow Mocks: {report['allow_mocks']}\n\n")

            f.write("SUMMARY\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Phases: {report['total_phases']}\n")
            f.write(f"Executed Phases: {report['executed_phases']}\n")
            f.write(f"Completed: {report['summary']['completed']}\n")
            f.write(f"Failed: {report['summary']['failed']}\n")
            f.write(f"Errors: {report['summary']['errors']}\n")
            f.write(f"Timeouts: {report['summary']['timeouts']}\n")
            f.write(
                f"Total Duration: {report['summary']['total_duration_minutes']} minutes\n\n"
            )

            f.write("PHASE DETAILS\n")
            f.write("-" * 80 + "\n")
            for phase_result in report["phases"]:
                f.write(f"\n{phase_result['phase']}\n")
                f.write(f"Script: {phase_result['script']}\n")
                f.write(f"Status: {phase_result['status']}\n")
                f.write(f"Return Code: {phase_result.get('return_code', 'N/A')}\n")
                f.write(
                    f"Duration: {phase_result.get('duration_seconds', 0):.2f} seconds\n"
                )

                if phase_result.get("stderr"):
                    f.write(f"Errors:\n{phase_result['stderr'][:500]}\n")

        print(f"✅ Saved orchestration summary: {txt_path}")

        print("\n" + "=" * 80)
        print("📊 ORCHESTRATION SUMMARY")
        print("=" * 80)
        print(f"Total Phases: {report['total_phases']}")
        print(f"Executed: {report['executed_phases']}")
        print(f"Completed: {report['summary']['completed']}")
        print(f"Failed: {report['summary']['failed']}")
        print(f"Errors: {report['summary']['errors']}")
        print(f"Timeouts: {report['summary']['timeouts']}")
        print(f"Total Duration: {report['summary']['total_duration_minutes']} minutes")
        print("=" * 80)

async def main():
    """Main orchestration workflow"""
    orchestrator = MasterVaultOrchestrator()

    await orchestrator.execute_all_phases()

    orchestrator.save_orchestration_report()

    summary = orchestrator.generate_orchestration_report()["summary"]
    if summary["failed"] > 0 or summary["errors"] > 0:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
