#!/usr/bin/env python3
"""
KoreNet Production Workflow Management & Monitoring
Production management interface for workflow orchestrator
Version: 7.7.7
"""

import requests
import json
import time
import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import argparse

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ProductionWorkflowManager:
    """Production workflow management interface"""
    
    def __init__(self, api_url: str = None, auth_token: str = None):
        self.api_url = api_url or os.getenv("KORENET_WORKFLOW_API_URL", "https://workflow.kore.network")
        self.auth_token = auth_token or os.getenv("KORENET_AUTH_TOKEN", "PRODUCTION_SERVICE_TOKEN")
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.auth_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-Production-Manager/7.7.7"
        })
        
    def check_service_health(self) -> Dict:
        """Check orchestrator service health"""
        try:
            response = self.session.get(f"{self.api_url}/health", timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"status": "unreachable", "error": str(e)}
    
    def get_service_metrics(self) -> Dict:
        """Get comprehensive service metrics"""
        try:
            response = self.session.get(f"{self.api_url}/metrics", timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def list_workflows(self, status_filter: str = None, limit: int = 50) -> List[Dict]:
        """List workflows with optional filtering"""
        try:
            params = {}
            if status_filter:
                params["status"] = status_filter
                
            response = self.session.get(f"{self.api_url}/workflows", params=params, timeout=10)
            if response.status_code == 200:
                workflows = response.json()
                return workflows[:limit] if limit else workflows
            else:
                logger.error(f"Failed to list workflows: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Error listing workflows: {str(e)}")
            return []
    
    def get_workflow_details(self, workflow_id: str) -> Dict:
        """Get detailed workflow information"""
        try:
            response = self.session.get(f"{self.api_url}/workflow/{workflow_id}/results", timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a running workflow"""
        try:
            response = self.session.delete(f"{self.api_url}/workflow/{workflow_id}", timeout=10)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Error cancelling workflow: {str(e)}")
            return False
    
    def monitor_system_status(self, duration_minutes: int = 60):
        """Monitor system status for specified duration"""
        logger.info(f"🔍 Monitoring system for {duration_minutes} minutes...")
        
        start_time = datetime.utcnow()
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        metrics_history = []
        
        while datetime.utcnow() < end_time:
            try:
                # Get current metrics
                health = self.check_service_health()
                metrics = self.get_service_metrics()
                
                current_status = {
                    "timestamp": datetime.utcnow().isoformat(),
                    "health": health,
                    "metrics": metrics
                }
                
                metrics_history.append(current_status)
                
                # Display current status
                if health.get("status") == "healthy":
                    active_workflows = health.get("active_workflows", 0)
                    uptime = health.get("uptime_seconds", 0)
                    
                    logger.info(f"✅ System healthy - Active workflows: {active_workflows}, Uptime: {uptime:.0f}s")
                    
                    if metrics and "workflows" in metrics:
                        total_workflows = metrics["workflows"].get("total", 0)
                        success_rate = metrics["transfers"].get("success_rate", 0)
                        logger.info(f"📊 Total workflows: {total_workflows}, Success rate: {success_rate:.2f}%")
                else:
                    logger.warning(f"⚠️ System status: {health.get('status')}")
                
                # Wait before next check
                time.sleep(30)
                
            except KeyboardInterrupt:
                logger.info("🛑 Monitoring interrupted by user")
                break
            except Exception as e:
                logger.error(f"❌ Monitoring error: {str(e)}")
                time.sleep(30)
        
        # Save monitoring results
        monitoring_filename = f"production_monitoring_{int(time.time())}.json"
        with open(monitoring_filename, 'w') as f:
            json.dump(metrics_history, f, indent=2, default=str)
        
        logger.info(f"📄 Monitoring results saved to: {monitoring_filename}")
        return metrics_history
    
    def generate_status_report(self) -> Dict:
        """Generate comprehensive status report"""
        logger.info("📋 Generating production status report...")
        
        # Get current health and metrics
        health = self.check_service_health()
        metrics = self.get_service_metrics()
        
        # Get workflow summary
        all_workflows = self.list_workflows()
        recent_workflows = [w for w in all_workflows 
                          if datetime.fromisoformat(w.get("timestamp", "1970-01-01T00:00:00")) 
                          > datetime.utcnow() - timedelta(hours=24)]
        
        report = {
            "report_timestamp": datetime.utcnow().isoformat(),
            "service_health": health,
            "system_metrics": metrics,
            "workflow_summary": {
                "total_workflows": len(all_workflows),
                "recent_workflows_24h": len(recent_workflows),
                "workflow_statuses": {}
            },
            "recent_activity": recent_workflows[:10] if recent_workflows else []
        }
        
        # Calculate workflow status distribution
        status_counts = {}
        for workflow in all_workflows:
            status = workflow.get("status", "unknown")
            status_counts[status] = status_counts.get(status, 0) + 1
        
        report["workflow_summary"]["workflow_statuses"] = status_counts
        
        # Save report
        report_filename = f"production_status_report_{int(time.time())}.json"
        with open(report_filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        logger.info(f"📄 Status report saved to: {report_filename}")
        return report
    
    def emergency_shutdown(self):
        """Emergency workflow system management"""
        logger.warning("🚨 Initiating emergency workflow management...")
        
        # Get all running workflows
        running_workflows = self.list_workflows(status_filter="running")
        
        if not running_workflows:
            logger.info("✅ No running workflows found")
            return
        
        logger.warning(f"⚠️ Found {len(running_workflows)} running workflows")
        
        # Ask for confirmation
        response = input("❓ Cancel all running workflows? (yes/NO): ")
        if response.lower() != 'yes':
            logger.info("🛑 Emergency cancellation aborted")
            return
        
        # Cancel all running workflows
        cancelled_count = 0
        for workflow in running_workflows:
            workflow_id = workflow.get("workflow_id")
            if workflow_id and self.cancel_workflow(workflow_id):
                cancelled_count += 1
                logger.info(f"✅ Cancelled workflow: {workflow_id}")
            else:
                logger.error(f"❌ Failed to cancel workflow: {workflow_id}")
        
        logger.warning(f"🚨 Emergency cancellation complete: {cancelled_count}/{len(running_workflows)} workflows cancelled")

def main():
    """Main management interface"""
    parser = argparse.ArgumentParser(description="KoreNet Production Workflow Management")
    parser.add_argument("command", choices=["health", "metrics", "list", "monitor", "report", "emergency"],
                       help="Management command to execute")
    parser.add_argument("--workflow-id", help="Specific workflow ID for detailed operations")
    parser.add_argument("--status", help="Filter workflows by status")
    parser.add_argument("--duration", type=int, default=60, help="Monitoring duration in minutes")
    parser.add_argument("--api-url", help="Override API URL")
    parser.add_argument("--auth-token", help="Override auth token")
    
    args = parser.parse_args()
    
    # Initialize manager
    manager = ProductionWorkflowManager(
        api_url=args.api_url,
        auth_token=args.auth_token
    )
    
    logger.info("🏭 KoreNet Production Workflow Manager v7.7.7")
    logger.info(f"🌐 API Endpoint: {manager.api_url}")
    
    try:
        if args.command == "health":
            health = manager.check_service_health()
            print(json.dumps(health, indent=2))
            
            if health.get("status") == "healthy":
                logger.info("✅ Service is healthy")
            else:
                logger.error("❌ Service health check failed")
                sys.exit(1)
        
        elif args.command == "metrics":
            metrics = manager.get_service_metrics()
            print(json.dumps(metrics, indent=2))
        
        elif args.command == "list":
            workflows = manager.list_workflows(status_filter=args.status)
            
            if workflows:
                logger.info(f"📊 Found {len(workflows)} workflows")
                for workflow in workflows:
                    status = workflow.get("status")
                    workflow_id = workflow.get("workflow_id", "")[:8]
                    transfers = workflow.get("transfers_processed", 0)
                    amount = workflow.get("total_amount", 0)
                    
                    print(f"  {workflow_id}... | {status:10} | {transfers:3} transfers | ${amount:,.2f}")
            else:
                logger.info("📭 No workflows found")
        
        elif args.command == "monitor":
            manager.monitor_system_status(duration_minutes=args.duration)
        
        elif args.command == "report":
            report = manager.generate_status_report()
            
            print("\n🏭 PRODUCTION STATUS REPORT")
            print("="*50)
            
            health = report["service_health"]
            print(f"Service Status: {health.get('status', 'unknown')}")
            print(f"Active Workflows: {health.get('active_workflows', 0)}")
            print(f"Service Uptime: {health.get('uptime_seconds', 0):.0f} seconds")
            
            workflow_summary = report["workflow_summary"]
            print(f"\nTotal Workflows: {workflow_summary['total_workflows']}")
            print(f"Recent (24h): {workflow_summary['recent_workflows_24h']}")
            
            print("\nWorkflow Status Distribution:")
            for status, count in workflow_summary["workflow_statuses"].items():
                print(f"  {status}: {count}")
        
        elif args.command == "emergency":
            manager.emergency_shutdown()
        
        else:
            logger.error(f"❌ Unknown command: {args.command}")
            sys.exit(1)
    
    except KeyboardInterrupt:
        logger.info("🛑 Operation interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"💥 Operation failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()