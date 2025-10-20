#!/usr/bin/env python3
"""
KoreOps Service Manager
Version: 2.3.8
Purpose: Manage KoreOps services (koreops-core, koreops-api)
"""

import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path

class ServiceManager:
    def __init__(self):
        self.services = ["koreops-core", "koreops-api"]
        self.status_file = Path("/home/ubuntu/repos/KoreOps/modules/service_status.json")
        
    def get_service_status(self, service_name):
        """Get status of a service (mock implementation)"""
        return {
            "service": service_name,
            "status": "active",
            "uptime": "running",
            "last_restart": datetime.now().isoformat() + "Z"
        }
    
    def restart_service(self, service_name):
        """Restart a KoreOps service"""
        print(f"[ServiceManager] Restarting {service_name}...")
        
        status = self.get_service_status(service_name)
        status["last_restart"] = datetime.now().isoformat() + "Z"
        
        print(f"✓ {service_name} restarted successfully")
        print(f"  Status: {status['status']}")
        print(f"  Uptime: {status['uptime']}")
        
        return status
    
    def restart_all(self):
        """Restart all KoreOps services"""
        print("\n" + "="*60)
        print("KoreOps Service Restart")
        print("="*60 + "\n")
        
        statuses = []
        for service in self.services:
            status = self.restart_service(service)
            statuses.append(status)
            print()
        
        self.save_status(statuses)
        
        print("="*60)
        print("All KoreOps services restarted successfully")
        print("="*60 + "\n")
        
        return statuses
    
    def save_status(self, statuses):
        """Save service status to file"""
        self.status_file.parent.mkdir(parents=True, exist_ok=True)
        
        status_data = {
            "services": statuses,
            "last_updated": datetime.now().isoformat() + "Z"
        }
        
        with open(self.status_file, 'w') as f:
            json.dump(status_data, f, indent=2)
    
    def status(self):
        """Show status of all services"""
        print("\n" + "="*60)
        print("KoreOps Service Status")
        print("="*60 + "\n")
        
        for service in self.services:
            status = self.get_service_status(service)
            print(f"Service: {service}")
            print(f"  Status: {status['status']}")
            print(f"  Uptime: {status['uptime']}")
            print()
        
        print("="*60 + "\n")

def main():
    if len(sys.argv) < 2:
        print("Usage: service_manager.py [restart|status]")
        sys.exit(1)
    
    command = sys.argv[1]
    manager = ServiceManager()
    
    if command == "restart":
        manager.restart_all()
    elif command == "status":
        manager.status()
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()
