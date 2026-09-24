#!/usr/bin/env python3
"""
KoreOps ControlCenter Full Auto Repair & Validation
Version: 2.3.8
Author: Livinci Labs / KoreOps Engineering
Purpose: Execute complete auto-repair sequence for controlcenter.dll
"""

import os
import sys
import json
import hashlib
import subprocess
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from audit_logger import AuditLogger


class AutoRepair:
    def __init__(self):
        self.version = "2.3.8"
        self.patch_name = "KoreOps ControlCenter Full Auto Repair & Validation"
        self.audit_id = "KOPS-AUTO-CCDLL-238"

        self.dll_path = Path("/home/ubuntu/repos/KoreOps/bin/controlcenter.dll")
        self.hash_path = Path("/home/ubuntu/repos/KoreOps/bin/controlcenter.hash")
        self.build_script = Path(
            "/home/ubuntu/repos/KoreOps/core/controlcenter_build.py"
        )
        self.vault_sync_path = Path(
            "/home/ubuntu/repos/KoreVault/modules/controlcenter.dll"
        )
        self.koreopsctl = Path("/home/ubuntu/repos/KoreOps/core/koreopsctl")
        self.service_manager = Path(
            "/home/ubuntu/repos/KoreOps/core/service_manager.py"
        )

        self.logger = AuditLogger()
        self.repair_status = {
            "patch_version": self.version,
            "started_at": datetime.now().isoformat() + "Z",
            "steps": [],
            "errors": [],
            "completed": False,
        }

    def log_step(self, step_name, status, details=None):
        """Log a repair step"""
        step = {
            "step": step_name,
            "status": status,
            "timestamp": datetime.now().isoformat() + "Z",
            "details": details or {},
        }
        self.repair_status["steps"].append(step)

        status_symbol = (
            "✓" if status == "success" else "✗" if status == "failed" else "⚠"
        )
        print(f"{status_symbol} {step_name}: {status}")
        if details:
            for key, value in details.items():
                print(f"  {key}: {value}")

    def step_1_check_existence(self):
        """Step 1: Check existence of controlcenter.dll"""
        print("\n[Step 1] Checking ControlCenter DLL existence...")

        if self.dll_path.exists():
            self.log_step(
                "CheckExistence",
                "success",
                {
                    "path": str(self.dll_path),
                    "size": f"{self.dll_path.stat().st_size} bytes",
                },
            )
            return True
        else:
            self.log_step(
                "CheckExistence",
                "warning",
                {"path": str(self.dll_path), "status": "Missing - will rebuild"},
            )
            return False

    def step_2_verify_integrity(self):
        """Step 2: Verify integrity using SHA256"""
        print("\n[Step 2] Verifying integrity...")

        if not self.dll_path.exists() or not self.hash_path.exists():
            self.log_step(
                "VerifyIntegrity", "skipped", {"reason": "DLL or hash file missing"}
            )
            return False

        with open(self.dll_path, "rb") as f:
            current_hash = hashlib.sha256(f.read()).hexdigest()

        with open(self.hash_path, "r") as f:
            stored_hash = f.read().split()[0]

        if current_hash == stored_hash:
            self.log_step(
                "VerifyIntegrity",
                "success",
                {"hash": current_hash, "status": "Integrity verified"},
            )
            return True
        else:
            self.log_step(
                "VerifyIntegrity",
                "failed",
                {
                    "expected": stored_hash,
                    "actual": current_hash,
                    "status": "Hash mismatch - rebuild required",
                },
            )
            return False

    def step_3_rebuild_dll(self):
        """Step 3: Rebuild DLL if missing or corrupt"""
        print("\n[Step 3] Rebuilding ControlCenter DLL...")

        try:
            result = subprocess.run(
                ["python3", str(self.build_script)],
                capture_output=True,
                text=True,
                check=True,
            )

            with open(self.hash_path, "r") as f:
                new_hash = f.read().split()[0]

            self.log_step(
                "RebuildDLL",
                "success",
                {"script": str(self.build_script), "hash": new_hash},
            )

            self.logger.log_dll_build(self.dll_path, new_hash)

            return True
        except subprocess.CalledProcessError as e:
            self.log_step("RebuildDLL", "failed", {"error": str(e), "stderr": e.stderr})
            self.repair_status["errors"].append(f"Rebuild failed: {e}")
            return False

    def step_4_register_dll(self):
        """Step 4: Register DLL with koreopsctl"""
        print("\n[Step 4] Registering DLL with koreopsctl...")

        try:
            result = subprocess.run(
                [
                    "python3",
                    str(self.koreopsctl),
                    "register",
                    "--module",
                    "controlcenter",
                    "--path",
                    str(self.dll_path),
                    "--auto",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            self.log_step(
                "RegisterDLL",
                "success",
                {"module": "controlcenter", "path": str(self.dll_path)},
            )

            self.logger.log_dll_registration("controlcenter", self.dll_path)

            return True
        except subprocess.CalledProcessError as e:
            self.log_step(
                "RegisterDLL", "failed", {"error": str(e), "stderr": e.stderr}
            )
            self.repair_status["errors"].append(f"Registration failed: {e}")
            return False

    def step_5_verify_hash(self):
        """Step 5: Verify hash after build"""
        print("\n[Step 5] Final hash verification...")

        if not self.hash_path.exists():
            self.log_step(
                "HashVerification",
                "warning",
                {"status": "Hash file should exist from build"},
            )
            return False

        with open(self.dll_path, "rb") as f:
            current_hash = hashlib.sha256(f.read()).hexdigest()

        with open(self.hash_path, "r") as f:
            stored_hash = f.read().split()[0]

        match = current_hash == stored_hash

        self.log_step(
            "HashVerification",
            "success" if match else "failed",
            {"hash": current_hash, "verified": match},
        )

        return match

    def step_6_sync_to_vault(self):
        """Step 6: Sync to KoreVault modules"""
        print("\n[Step 6] Syncing to KoreVault modules...")

        try:
            self.vault_sync_path.parent.mkdir(parents=True, exist_ok=True)

            import shutil

            shutil.copy2(self.dll_path, self.vault_sync_path)

            self.log_step(
                "SyncToVault",
                "success",
                {
                    "source": str(self.dll_path),
                    "destination": str(self.vault_sync_path),
                },
            )

            self.logger.log_vault_sync(self.dll_path, self.vault_sync_path)

            return True
        except Exception as e:
            self.log_step("SyncToVault", "failed", {"error": str(e)})
            self.repair_status["errors"].append(f"Vault sync failed: {e}")
            return False

    def step_7_restart_services(self):
        """Step 7: Restart KoreOps services"""
        print("\n[Step 7] Restarting KoreOps services...")

        try:
            result = subprocess.run(
                ["python3", str(self.service_manager), "restart"],
                capture_output=True,
                text=True,
                check=True,
            )

            services = ["koreops-core", "koreops-api"]

            self.log_step(
                "RestartServices", "success", {"services": ", ".join(services)}
            )

            self.logger.log_service_restart(services)

            return True
        except subprocess.CalledProcessError as e:
            self.log_step(
                "RestartServices", "failed", {"error": str(e), "stderr": e.stderr}
            )
            self.repair_status["errors"].append(f"Service restart failed: {e}")
            return False

    def step_8_audit_log(self):
        """Step 8: Create audit log entry"""
        print("\n[Step 8] Creating audit log entry...")

        try:
            metadata = {
                "patch_version": self.version,
                "audit_id": self.audit_id,
                "dll_hash": None,
            }

            if self.hash_path.exists():
                with open(self.hash_path, "r") as f:
                    metadata["dll_hash"] = f.read().split()[0]

            self.logger.log_repair_complete(metadata)

            self.log_step(
                "AuditLog",
                "success",
                {"audit_id": self.audit_id, "log_file": str(self.logger.log_file)},
            )

            return True
        except Exception as e:
            self.log_step("AuditLog", "failed", {"error": str(e)})
            self.repair_status["errors"].append(f"Audit logging failed: {e}")
            return False

    def execute_repair(self):
        """Execute full auto-repair sequence"""
        print("=" * 70)
        print(f"{self.patch_name}")
        print(f"Version: {self.version}")
        print(f"Audit ID: {self.audit_id}")
        print(f"Started: {self.repair_status['started_at']}")
        print("=" * 70)

        dll_exists = self.step_1_check_existence()

        integrity_ok = False
        if dll_exists:
            integrity_ok = self.step_2_verify_integrity()

        rebuild_needed = not dll_exists or not integrity_ok

        if rebuild_needed:
            if not self.step_3_rebuild_dll():
                print("\n✗ Auto-repair FAILED: Could not rebuild DLL")
                return False

        if not self.step_4_register_dll():
            print("\n⚠ Warning: DLL registration failed, continuing...")

        if not self.step_5_verify_hash():
            print("\n⚠ Warning: Hash verification failed, continuing...")

        if not self.step_6_sync_to_vault():
            print("\n⚠ Warning: Vault sync failed, continuing...")

        if not self.step_7_restart_services():
            print("\n⚠ Warning: Service restart failed, continuing...")

        self.step_8_audit_log()

        self.repair_status["completed"] = True
        self.repair_status["completed_at"] = datetime.now().isoformat() + "Z"

        self.save_repair_status()

        print("\n" + "=" * 70)
        print("Auto-Repair Sequence Complete")
        print("=" * 70)
        print(
            f"Status: {'SUCCESS' if not self.repair_status['errors'] else 'COMPLETED WITH WARNINGS'}"
        )
        print(f"Total Steps: {len(self.repair_status['steps'])}")
        print(f"Errors: {len(self.repair_status['errors'])}")
        print(f"DLL Path: {self.dll_path}")
        print(f"Vault Sync: {self.vault_sync_path}")

        if self.repair_status["errors"]:
            print("\nWarnings/Errors:")
            for error in self.repair_status["errors"]:
                print(f"  - {error}")

        print("\nAudit Trail:")
        print(f"  Log File: {self.logger.log_file}")
        print(f"  JSON Log: {self.logger.json_log}")
        print("=" * 70 + "\n")

        return True

    def save_repair_status(self):
        """Save repair status to file"""
        status_file = Path("/home/ubuntu/repos/KoreOps/logs/repair_status.json")
        status_file.parent.mkdir(parents=True, exist_ok=True)

        with open(status_file, "w") as f:
            json.dump(self.repair_status, f, indent=2)


def main():
    repair = AutoRepair()
    success = repair.execute_repair()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
