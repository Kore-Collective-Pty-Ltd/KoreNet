#!/usr/bin/env python3
"""
trigger_realignment_api.py
Trigger the realignment job via API with dry-run and apply modes
"""

import os
import sys
import json
import requests
from datetime import datetime, timezone
from typing import Dict, Any, Optional

API_BASE = os.getenv('REALIGN_API', 'https://api.korenet.cloud/api/v1')
API_KEY = os.getenv('REALIGN_API_KEY', os.getenv('KORENET_PROD_TOKEN'))
TIMEOUT = int(os.getenv('API_TIMEOUT', '60'))

class RealignmentTrigger:
    """Handles realignment job triggering via API"""
    
    def __init__(self, api_base: str, api_key: str):
        self.api_base = api_base.rstrip('/')
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
            'User-Agent': 'KoreNet-Realignment-Trigger/1.0'
        })
    
    def trigger_realignment(self, dry_run: bool = True) -> Dict[str, Any]:
        """
        Trigger the realignment job
        
        Args:
            dry_run: If True, runs in dry-run mode without making changes
            
        Returns:
            Response data from API
        """
        url = f"{self.api_base}/jobs/realignment/run"
        payload = {
            "dry_run": dry_run,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "transaction_realignment_script"
        }
        
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Triggering realignment job...")
        print(f"  URL: {url}")
        print(f"  Mode: {'DRY-RUN' if dry_run else 'APPLY'}")
        print(f"  Payload: {json.dumps(payload, indent=2)}")
        
        try:
            response = self.session.post(
                url,
                json=payload,
                timeout=TIMEOUT
            )
            
            print(f"\n[Response] Status Code: {response.status_code}")
            print(f"[Response] Headers: {dict(response.headers)}")
            
            try:
                response_data = response.json()
                print(f"[Response] Body:\n{json.dumps(response_data, indent=2)}")
            except json.JSONDecodeError:
                response_data = {"raw_text": response.text}
                print(f"[Response] Body (raw):\n{response.text}")
            
            response.raise_for_status()
            
            return {
                "success": True,
                "status_code": response.status_code,
                "data": response_data,
                "dry_run": dry_run
            }
            
        except requests.exceptions.RequestException as e:
            error_msg = f"API request failed: {str(e)}"
            print(f"\n[ERROR] {error_msg}")
            
            if hasattr(e, 'response') and e.response is not None:
                try:
                    error_data = e.response.json()
                except:
                    error_data = {"raw_text": e.response.text}
                
                return {
                    "success": False,
                    "status_code": e.response.status_code,
                    "error": error_msg,
                    "data": error_data,
                    "dry_run": dry_run
                }
            
            return {
                "success": False,
                "error": error_msg,
                "dry_run": dry_run
            }
    
    def check_job_status(self, job_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Check the status of a realignment job
        
        Args:
            job_id: Optional job ID to check specific job
            
        Returns:
            Job status data
        """
        if job_id:
            url = f"{self.api_base}/jobs/realignment/{job_id}/status"
        else:
            url = f"{self.api_base}/jobs/realignment/status"
        
        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Checking job status...")
        print(f"  URL: {url}")
        
        try:
            response = self.session.get(url, timeout=TIMEOUT)
            response.raise_for_status()
            
            status_data = response.json()
            print(f"[Status] {json.dumps(status_data, indent=2)}")
            
            return {
                "success": True,
                "data": status_data
            }
            
        except requests.exceptions.RequestException as e:
            error_msg = f"Status check failed: {str(e)}"
            print(f"\n[ERROR] {error_msg}")
            
            return {
                "success": False,
                "error": error_msg
            }
    
    def get_realignment_logs(self, limit: int = 100) -> Dict[str, Any]:
        """
        Retrieve recent realignment logs
        
        Args:
            limit: Maximum number of log entries to retrieve
            
        Returns:
            Log data
        """
        url = f"{self.api_base}/jobs/realignment/logs"
        params = {"limit": limit}
        
        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Retrieving logs...")
        print(f"  URL: {url}")
        print(f"  Limit: {limit}")
        
        try:
            response = self.session.get(url, params=params, timeout=TIMEOUT)
            response.raise_for_status()
            
            logs_data = response.json()
            print(f"[Logs] Retrieved {len(logs_data.get('logs', []))} entries")
            
            return {
                "success": True,
                "data": logs_data
            }
            
        except requests.exceptions.RequestException as e:
            error_msg = f"Log retrieval failed: {str(e)}"
            print(f"\n[ERROR] {error_msg}")
            
            return {
                "success": False,
                "error": error_msg
            }


def main():
    """Main entry point"""
    
    dry_run = True
    check_status = False
    get_logs = False
    
    if len(sys.argv) > 1:
        if sys.argv[1] == 'apply':
            dry_run = False
        elif sys.argv[1] == 'status':
            check_status = True
        elif sys.argv[1] == 'logs':
            get_logs = True
        elif sys.argv[1] in ['--help', '-h']:
            print("""
Usage: python3 trigger_realignment_api.py [command]

Commands:
  (none)    Run in dry-run mode (default)
  apply     Run in apply mode (actually execute realignment)
  status    Check realignment job status
  logs      Retrieve realignment logs
  --help    Show this help message

Environment Variables:
  REALIGN_API           API base URL (default: https://api.korenet.cloud/api/v1)
  REALIGN_API_KEY       API authentication key
  KORENET_PROD_TOKEN    Alternative API token variable
  API_TIMEOUT           Request timeout in seconds (default: 60)

Examples:
  REALIGN_API=https://api.korenet.cloud/api/v1 REALIGN_API_KEY=xxx python3 trigger_realignment_api.py
  
  REALIGN_API=https://api.korenet.cloud/api/v1 REALIGN_API_KEY=xxx python3 trigger_realignment_api.py apply
  
  REALIGN_API=https://api.korenet.cloud/api/v1 REALIGN_API_KEY=xxx python3 trigger_realignment_api.py status
""")
            sys.exit(0)
    
    if not API_KEY:
        print("[ERROR] API key not configured!")
        print("Set REALIGN_API_KEY or KORENET_PROD_TOKEN environment variable")
        sys.exit(1)
    
    print("=" * 80)
    print("KoreNet Transaction Realignment Trigger")
    print("=" * 80)
    print(f"API Base: {API_BASE}")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    
    trigger = RealignmentTrigger(API_BASE, API_KEY)
    
    if check_status:
        result = trigger.check_job_status()
    elif get_logs:
        result = trigger.get_realignment_logs()
    else:
        result = trigger.trigger_realignment(dry_run=dry_run)
    
    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Success: {result.get('success', False)}")
    if not result.get('success'):
        print(f"Error: {result.get('error', 'Unknown error')}")
        sys.exit(1)
    
    print("\nRealignment trigger completed successfully")
    
    if not dry_run and not check_status and not get_logs:
        print("\n[IMPORTANT] Realignment job has been triggered in APPLY mode")
        print("Monitor the job status and logs to verify completion")
    
    sys.exit(0)


if __name__ == "__main__":
    main()
