#!/usr/bin/env python3
"""
KoreOps Audit Logger
Version: 2.3.8
Purpose: Log audit events for KoreOps operations
"""

import sys
import json
from datetime import datetime
from pathlib import Path

class AuditLogger:
    def __init__(self):
        self.log_dir = Path("/home/ubuntu/repos/KoreOps/logs")
        self.log_file = self.log_dir / "repair.log"
        self.json_log = self.log_dir / "audit.json"
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def log_event(self, event_type, message, metadata=None):
        """Log an audit event"""
        timestamp = datetime.now().isoformat() + "Z"
        
        log_entry = f"{timestamp} :: {event_type} :: {message}\n"
        with open(self.log_file, 'a') as f:
            f.write(log_entry)
        
        json_entry = {
            "timestamp": timestamp,
            "event_type": event_type,
            "message": message,
            "metadata": metadata or {}
        }
        
        audit_data = self.load_json_log()
        audit_data["events"].append(json_entry)
        
        with open(self.json_log, 'w') as f:
            json.dump(audit_data, f, indent=2)
        
        print(f"[AuditLogger] {log_entry.strip()}")
    
    def load_json_log(self):
        """Load JSON audit log"""
        if self.json_log.exists():
            with open(self.json_log, 'r') as f:
                return json.load(f)
        return {"events": [], "version": "2.3.8"}
    
    def log_repair_complete(self, metadata=None):
        """Log repair completion"""
        self.log_event(
            "AUTO_REPAIR_COMPLETE",
            "ControlCenter DLL auto-repair complete",
            metadata
        )
    
    def log_dll_build(self, dll_path, hash_value):
        """Log DLL build"""
        metadata = {
            "dll_path": str(dll_path),
            "hash": hash_value,
            "audit_id": "KOPS-AUTO-CCDLL-238"
        }
        self.log_event(
            "DLL_BUILD",
            f"ControlCenter DLL built: {dll_path}",
            metadata
        )
    
    def log_dll_registration(self, module_name, module_path):
        """Log DLL registration"""
        metadata = {
            "module": module_name,
            "path": str(module_path)
        }
        self.log_event(
            "DLL_REGISTRATION",
            f"Module registered: {module_name}",
            metadata
        )
    
    def log_service_restart(self, services):
        """Log service restart"""
        metadata = {
            "services": services
        }
        self.log_event(
            "SERVICE_RESTART",
            f"Services restarted: {', '.join(services)}",
            metadata
        )
    
    def log_vault_sync(self, source, destination):
        """Log vault sync"""
        metadata = {
            "source": str(source),
            "destination": str(destination)
        }
        self.log_event(
            "VAULT_SYNC",
            f"DLL synced to KoreVault modules",
            metadata
        )
    
    def show_recent_logs(self, count=10):
        """Show recent audit logs"""
        if not self.log_file.exists():
            print("No logs found")
            return
        
        with open(self.log_file, 'r') as f:
            lines = f.readlines()
        
        print("\n" + "="*60)
        print(f"Recent Audit Logs (last {count} entries)")
        print("="*60 + "\n")
        
        for line in lines[-count:]:
            print(line.strip())
        
        print("\n" + "="*60 + "\n")

def main():
    if len(sys.argv) < 2:
        print("Usage: audit_logger.py [log|show] [message]")
        sys.exit(1)
    
    command = sys.argv[1]
    logger = AuditLogger()
    
    if command == "log":
        if len(sys.argv) < 3:
            print("Error: message required")
            sys.exit(1)
        message = " ".join(sys.argv[2:])
        logger.log_event("MANUAL_LOG", message)
    
    elif command == "show":
        count = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        logger.show_recent_logs(count)
    
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()
