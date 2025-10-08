#!/usr/bin/env python3
"""
🔍 Azure Monitor FNB Transaction Tracker
=======================================
Real-time monitoring for FNB 4B Rand transaction
Integrated with KoreNet and Azure services
"""

import os
import json
import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient, MetricsQueryClient
from azure.storage.blob import BlobServiceClient
import logging

class AzureFNBTransactionMonitor:
    def __init__(self):
        self.transaction_id = "FNB_4B_BW_MAIDEN"
        self.amount = 4000000000.00
        self.beneficiary = "BW MAIDEN"
        
        # Azure configuration
        self.workspace_id = os.getenv("AZURE_LOG_ANALYTICS_WORKSPACE_ID")
        self.subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
        self.resource_group = os.getenv("AZURE_RESOURCE_GROUP", "korenet-prod")
        
        # KoreNet configuration
        self.korenet_api = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")
        
        self.credential = DefaultAzureCredential()
        self.logs_client = LogsQueryClient(self.credential)
        
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
    async def monitor_transaction_flow(self) -> dict:
        """Monitor transaction flow through Azure services"""
        
        print("🔍 Monitoring FNB 4B Transaction Flow")
        print("=" * 50)
        
        # KQL queries for different aspects
        queries = {
            "api_calls": """
            AppTraces
            | where TimeGenerated >= ago(1h)
            | where Message contains "4000000000" or Message contains "BW MAIDEN"
            | where Message contains "FNB"
            | project TimeGenerated, Message, SeverityLevel, Properties
            | order by TimeGenerated desc
            """,
            
            "function_executions": """
            FunctionAppLogs
            | where TimeGenerated >= ago(1h)
            | where Message contains "4000000000" or Message contains "BW MAIDEN"
            | project TimeGenerated, FunctionName, Message, Level
            | order by TimeGenerated desc
            """,
            
            "database_operations": """
            AzureDiagnostics
            | where TimeGenerated >= ago(1h)
            | where ResourceProvider == "MICROSOFT.SQL"
            | where Category == "SQLSecurityAuditEvents"
            | where statement_s contains "4000000000" or statement_s contains "BW MAIDEN"
            | project TimeGenerated, statement_s, succeeded_s, database_name_s
            """,
            
            "security_alerts": """
            SecurityAlert
            | where TimeGenerated >= ago(1h)
            | where Description contains "4000000000" or Description contains "BW MAIDEN"
            | project TimeGenerated, AlertName, AlertSeverity, Description
            """
        }
        
        monitoring_results = {
            "transaction_status": "MONITORING",
            "api_activity": [],
            "function_activity": [],
            "database_activity": [],
            "security_alerts": [],
            "anomalies_detected": [],
            "real_time_status": "ACTIVE"
        }
        
        # Execute queries
        for query_name, query in queries.items():
            try:
                response = self.logs_client.query_workspace(
                    workspace_id=self.workspace_id,
                    query=query,
                    timespan=timedelta(hours=1)
                )
                
                results = []
                for table in response.tables:
                    for row in table.rows:
                        row_dict = {table.columns[i].name: row[i] for i in range(len(row))}
                        results.append(row_dict)
                
                if query_name == "api_calls":
                    monitoring_results["api_activity"] = results
                elif query_name == "function_executions":
                    monitoring_results["function_activity"] = results
                elif query_name == "database_operations":
                    monitoring_results["database_activity"] = results
                elif query_name == "security_alerts":
                    monitoring_results["security_alerts"] = results
                    
                print(f"   📊 {query_name}: {len(results)} entries found")
                
            except Exception as e:
                self.logger.error(f"Query {query_name} failed: {e}")
        
        # Analyze for anomalies
        anomalies = self.detect_anomalies(monitoring_results)
        monitoring_results["anomalies_detected"] = anomalies
        
        return monitoring_results
    
    def detect_anomalies(self, monitoring_data: dict) -> list:
        """Detect anomalies in transaction monitoring data"""
        
        anomalies = []
        
        # Check API activity patterns
        api_activities = monitoring_data.get("api_activity", [])
        if len(api_activities) > 100:  # Unusual API volume
            anomalies.append({
                "type": "HIGH_API_VOLUME",
                "severity": "MEDIUM",
                "count": len(api_activities),
                "description": "Unusually high API activity detected"
            })
        
        # Check for errors in function executions
        function_activities = monitoring_data.get("function_activity", [])
        error_count = sum(1 for activity in function_activities 
                         if activity.get("Level", "").upper() in ["ERROR", "CRITICAL"])
        
        if error_count > 5:
            anomalies.append({
                "type": "FUNCTION_ERRORS",
                "severity": "HIGH",
                "count": error_count,
                "description": "Multiple function execution errors detected"
            })
        
        # Check security alerts
        security_alerts = monitoring_data.get("security_alerts", [])
        if security_alerts:
            anomalies.append({
                "type": "SECURITY_ALERT",
                "severity": "CRITICAL",
                "count": len(security_alerts),
                "description": "Security alerts triggered for transaction"
            })
        
        # Check database activity
        db_activities = monitoring_data.get("database_activity", [])
        failed_db_ops = sum(1 for activity in db_activities 
                           if activity.get("succeeded_s", "").upper() == "FALSE")
        
        if failed_db_ops > 0:
            anomalies.append({
                "type": "DATABASE_FAILURES",
                "severity": "HIGH",
                "count": failed_db_ops,
                "description": "Database operation failures detected"
            })
        
        return anomalies
    
    async def check_korenet_status(self) -> dict:
        """Check transaction status via KoreNet API"""
        
        if not self.korenet_token:
            return {"status": "API_NOT_AVAILABLE"}
        
        try:
            headers = {
                "Authorization": f"Bearer {self.korenet_token}",
                "Content-Type": "application/json"
            }
            
            status_payload = {
                "transaction_reference": self.transaction_id,
                "amount": self.amount,
                "beneficiary": self.beneficiary,
                "bank": "FNB"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.korenet_api}/transaction/status",
                    json=status_payload,
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return {"status": "API_ERROR", "code": response.status}
                        
        except Exception as e:
            self.logger.error(f"KoreNet status check failed: {e}")
            return {"status": "CONNECTION_ERROR", "error": str(e)}
    
    async def generate_real_time_report(self) -> dict:
        """Generate real-time monitoring report"""
        
        print("\n📊 Generating Real-Time Monitoring Report")
        print("=" * 50)
        
        # Get monitoring data
        azure_monitoring = await self.monitor_transaction_flow()
        korenet_status = await self.check_korenet_status()
        
        report = {
            "report_header": {
                "report_id": f"FNB_4B_REALTIME_{int(datetime.now().timestamp())}",
                "transaction_id": self.transaction_id,
                "monitoring_timestamp": datetime.now(timezone.utc).isoformat(),
                "report_type": "REAL_TIME_MONITORING"
            },
            
            "transaction_overview": {
                "amount": self.amount,
                "beneficiary": self.beneficiary,
                "bank": "FNB",
                "currency": "ZAR",
                "status": "MONITORING"
            },
            
            "azure_monitoring": azure_monitoring,
            "korenet_status": korenet_status,
            
            "alert_status": {
                "critical_alerts": 0,
                "warning_alerts": 0,
                "info_alerts": 0,
                "total_anomalies": len(azure_monitoring.get("anomalies_detected", []))
            },
            
            "recommendations": []
        }
        
        # Count alerts by severity
        for anomaly in azure_monitoring.get("anomalies_detected", []):
            severity = anomaly.get("severity", "INFO").upper()
            if severity == "CRITICAL":
                report["alert_status"]["critical_alerts"] += 1
            elif severity == "HIGH":
                report["alert_status"]["warning_alerts"] += 1
            else:
                report["alert_status"]["info_alerts"] += 1
        
        # Generate recommendations based on findings
        recommendations = []
        
        if report["alert_status"]["critical_alerts"] > 0:
            recommendations.append("IMMEDIATE ATTENTION: Critical alerts detected")
            recommendations.append("Escalate to security team immediately")
        
        if report["alert_status"]["warning_alerts"] > 0:
            recommendations.append("Review high-severity anomalies")
            recommendations.append("Consider transaction hold for investigation")
        
        if azure_monitoring.get("security_alerts"):
            recommendations.append("Security alerts triggered - full investigation required")
        
        if korenet_status.get("status") == "CONNECTION_ERROR":
            recommendations.append("KoreNet API connectivity issues detected")
        
        recommendations.extend([
            "Continue real-time monitoring",
            "Document all findings for audit trail",
            "Prepare for regulatory reporting if required"
        ])
        
        report["recommendations"] = recommendations
        
        print(f"   🚨 Critical Alerts: {report['alert_status']['critical_alerts']}")
        print(f"   ⚠️  Warning Alerts: {report['alert_status']['warning_alerts']}")
        print(f"   📊 Total Anomalies: {report['alert_status']['total_anomalies']}")
        
        return report
    
    def save_monitoring_report(self, report: dict) -> str:
        """Save real-time monitoring report"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"FNB_4B_REALTIME_MONITOR_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"   ✅ Monitoring Report: {filename}")
        return filename

async def main():
    """Main monitoring execution"""
    monitor = AzureFNBTransactionMonitor()
    
    print("🔍 Starting Real-Time FNB Transaction Monitoring")
    print("=" * 60)
    
    try:
        # Generate monitoring report
        report = await monitor.generate_real_time_report()
        
        # Save report
        report_file = monitor.save_monitoring_report(report)
        
        # Summary
        print("\n🎯 REAL-TIME MONITORING SUMMARY")
        print("=" * 50)
        print(f"   💰 Transaction: R{monitor.amount:,.2f}")
        print(f"   👤 Beneficiary: {monitor.beneficiary}")
        print(f"   🚨 Critical Alerts: {report['alert_status']['critical_alerts']}")
        print(f"   ⚠️  Warning Alerts: {report['alert_status']['warning_alerts']}")
        print(f"   📄 Report File: {report_file}")
        
        if report['alert_status']['critical_alerts'] > 0:
            print("\n🚨 CRITICAL ALERTS DETECTED!")
            print("   Immediate investigation required")
        
        return report
        
    except Exception as e:
        print(f"❌ Monitoring failed: {e}")
        return None

if __name__ == "__main__":
    report = asyncio.run(main())