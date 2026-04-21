#!/usr/bin/env python3
"""
KoreNet Master World-Expert Orchestrator
Version: 7.7.7

Unified orchestration system integrating:
- KoreVault ecosystem (korevault, korevault-worker, korevault-service, korevault-master)
- KoreID identity management
- KoreRouter transaction routing
- Cross-module integration
- Enterprise monitoring
- Deployment validation
- Autonomous AI-driven operations

All 6 Levels: Standard → Advanced → Expert → Master → Enterprise → World Expert
"""

import os
import sys
import json
import time
import asyncio
import subprocess
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)


class MasterWorldExpertOrchestrator:
    """Master orchestrator for all KoreNet services"""

    def __init__(self, namespace: str = "korenet-prod"):
        self.namespace = namespace
        self.orchestration_modules = []

        logger.info("🎯 Initializing Master World-Expert Orchestrator")

    def run_kubectl(self, cmd: str) -> Tuple[bool, str, str]:
        """Execute kubectl command"""
        try:
            result = subprocess.run(
                f"kubectl {cmd}", shell=True, capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout, result.stderr
        except Exception as e:
            return False, "", str(e)

    async def run_sub_orchestrator(
        self, script_name: str, script_path: str
    ) -> Dict[str, Any]:
        """Run a sub-orchestrator script"""
        logger.info(f"🔄 Running {script_name}...")

        try:
            env = os.environ.copy()
            env["KORENET_NAMESPACE"] = self.namespace
            env["ORCHESTRATION_LEVEL"] = "WORLD_EXPERT"

            process = await asyncio.create_subprocess_exec(
                "python3",
                script_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            stdout, stderr = await process.communicate()

            return {
                "orchestrator": script_name,
                "success": process.returncode == 0,
                "return_code": process.returncode,
                "output_length": len(stdout.decode()) if stdout else 0,
                "error": (
                    stderr.decode() if stderr and process.returncode != 0 else None
                ),
            }
        except Exception as e:
            return {"orchestrator": script_name, "success": False, "error": str(e)}

    async def orchestrate_all_modules(self) -> Dict[str, Any]:
        """Execute all orchestration modules in parallel"""
        logger.info("🚀 Starting Master World-Expert Orchestration...")

        script_dir = os.path.dirname(os.path.abspath(__file__))

        orchestrators = {
            "korevault_enterprise": os.path.join(
                script_dir, "korevault-enterprise-orchestrator.py"
            ),
            "koreid_router": os.path.join(
                script_dir, "koreid-korerouter-orchestrator.py"
            ),
            "cross_module_integration": os.path.join(
                script_dir, "cross-module-integration-orchestrator.py"
            ),
            "enterprise_monitoring": os.path.join(
                script_dir, "enterprise-monitoring-system.py"
            ),
            "deployment_validator": os.path.join(
                script_dir, "master-deployment-validator.py"
            ),
            "autonomous_system": os.path.join(
                script_dir, "world-expert-autonomous-system.py"
            ),
        }

        tasks = []
        for name, path in orchestrators.items():
            if os.path.exists(path):
                tasks.append(self.run_sub_orchestrator(name, path))
            else:
                logger.warning(f"Orchestrator not found: {path}")

        results = await asyncio.gather(*tasks, return_exceptions=True)

        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "namespace": self.namespace,
            "orchestration_level": "WORLD_EXPERT",
            "modules_executed": len(results),
            "results": {},
        }

        for result in results:
            if isinstance(result, dict):
                report["results"][result["orchestrator"]] = {
                    "status": "success" if result["success"] else "failed",
                    "return_code": result.get("return_code"),
                    "output_size": result.get("output_length", 0),
                    "error": result.get("error"),
                }

        await self._collect_system_status(report)

        return report

    async def _collect_system_status(self, report: Dict[str, Any]):
        """Collect overall system status"""
        logger.info("📊 Collecting system status...")

        system_status = {"deployments": {}, "pods": {}, "services": {}, "ingresses": {}}

        success, stdout, _ = self.run_kubectl(
            f"get deployments -n {self.namespace} -o json"
        )
        if success:
            try:
                data = json.loads(stdout)
                for item in data.get("items", []):
                    name = item["metadata"]["name"]
                    status = item.get("status", {})
                    system_status["deployments"][name] = {
                        "replicas": status.get("replicas", 0),
                        "ready": status.get("readyReplicas", 0),
                        "available": status.get("availableReplicas", 0),
                    }
            except:
                pass

        success, stdout, _ = self.run_kubectl(f"get pods -n {self.namespace} -o json")
        if success:
            try:
                data = json.loads(stdout)
                pod_phases = {"Running": 0, "Pending": 0, "Failed": 0, "Succeeded": 0}
                for item in data.get("items", []):
                    phase = item.get("status", {}).get("phase", "Unknown")
                    pod_phases[phase] = pod_phases.get(phase, 0) + 1
                system_status["pods"] = pod_phases
            except:
                pass

        success, stdout, _ = self.run_kubectl(
            f"get services -n {self.namespace} -o json"
        )
        if success:
            try:
                data = json.loads(stdout)
                system_status["services"]["total"] = len(data.get("items", []))
            except:
                pass

        success, stdout, _ = self.run_kubectl(
            f"get ingresses -n {self.namespace} -o json"
        )
        if success:
            try:
                data = json.loads(stdout)
                system_status["ingresses"]["total"] = len(data.get("items", []))
            except:
                pass

        report["system_status"] = system_status

    def print_master_report(self, report: Dict[str, Any]):
        """Print master orchestration report"""
        print("\n" + "=" * 120)
        print("🎯 KORENET MASTER WORLD-EXPERT ORCHESTRATION REPORT")
        print("=" * 120)
        print(f"Timestamp: {report['timestamp']}")
        print(f"Namespace: {report['namespace']}")
        print(f"Orchestration Level: {report['orchestration_level']}")
        print(f"Modules Executed: {report['modules_executed']}")
        print("=" * 120)

        print("\n🔄 MODULE EXECUTION RESULTS")
        print("-" * 120)
        for module, result in report["results"].items():
            status_emoji = "✅" if result["status"] == "success" else "❌"
            print(
                f"{status_emoji} {module.upper().replace('_', ' ')}: {result['status'].upper()}"
            )
            if result.get("error"):
                print(f"   Error: {result['error']}")
            else:
                print(f"   Output Size: {result.get('output_size', 0)} bytes")

        if "system_status" in report:
            print("\n📊 SYSTEM STATUS OVERVIEW")
            print("-" * 120)

            status = report["system_status"]

            if status.get("deployments"):
                print(f"\nDeployments ({len(status['deployments'])}):")
                for name, info in list(status["deployments"].items())[:10]:
                    health = "✅" if info["ready"] >= info["replicas"] * 0.8 else "⚠️"
                    print(
                        f"   {health} {name}: {info['ready']}/{info['replicas']} ready"
                    )

            if status.get("pods"):
                print(f"\nPods:")
                for phase, count in status["pods"].items():
                    emoji = {
                        "Running": "✅",
                        "Pending": "⏳",
                        "Failed": "❌",
                        "Succeeded": "✔️",
                    }.get(phase, "ℹ️")
                    print(f"   {emoji} {phase}: {count}")

            if status.get("services"):
                print(f"\nServices: {status['services'].get('total', 0)}")

            if status.get("ingresses"):
                print(f"Ingresses: {status['ingresses'].get('total', 0)}")

        print("\n" + "=" * 120)
        print("✨ Master World-Expert Orchestration Complete")
        print("=" * 120 + "\n")


async def main():
    """Main execution"""
    namespace = os.getenv("KORENET_NAMESPACE", "korenet-prod")

    orchestrator = MasterWorldExpertOrchestrator(namespace)

    print("🎯 Starting KoreNet Master World-Expert Orchestration")
    print(f"📍 Namespace: {namespace}")
    print(f"🌍 Level: WORLD EXPERT")
    print()

    report = await orchestrator.orchestrate_all_modules()

    orchestrator.print_master_report(report)

    report_file = f"/tmp/master_world_expert_orchestration_{int(time.time())}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"📄 Master report saved to: {report_file}\n")

    all_success = all(
        r.get("status") == "success" for r in report.get("results", {}).values()
    )

    return 0 if all_success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
