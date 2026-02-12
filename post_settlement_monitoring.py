#!/usr/bin/env python3
"""
Post-Settlement Monitoring System for Global Release and Resync
Monitors settlement status, generates post-payment reports, and tracks operational health
"""

import os
import sys
import json
import logging
import asyncio
import aiohttp
import grpc
import hmac
import hashlib
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List
from concurrent.futures import ThreadPoolExecutor
from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient
from azure.keyvault.secrets import SecretClient

try:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'KoreSettlement', 'Module', 'Protos'))
    import postpaymentreport_pb2
    import postpaymentreport_pb2_grpc
except ImportError:
    logging.warning("gRPC stubs not available, will use REST API fallback")
    postpaymentreport_pb2 = None
    postpaymentreport_pb2_grpc = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("post_settlement_monitoring.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class PostSettlementMonitor:
    """Comprehensive post-settlement monitoring system"""

    def __init__(self, workflow_results_path: Optional[str] = None):
        self.api_base = "https://api.korenet.cloud"
        self.grpc_endpoint = "api.korenet.cloud:443"
        self.sentinel_endpoint = "sentinel.korenet.cloud:443"
        
        self.workflow_results = None
        if workflow_results_path and os.path.exists(workflow_results_path):
            with open(workflow_results_path, 'r') as f:
                self.workflow_results = json.load(f)
                logger.info(f"✅ Loaded workflow results from {workflow_results_path}")
        
        # Azure configuration
        self.workspace_id = os.getenv("AZURE_LOG_ANALYTICS_WORKSPACE_ID")
        self.subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
        self.resource_group = os.getenv("AZURE_RESOURCE_GROUP", "korenetprod")
        
        self.production_token = None
        self.hmac_key_bytes = None
        self.credential = None
        
        self.monitoring_results = {
            "monitoring_id": f"POST-SETTLEMENT-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "vault_status": {},
            "payment_status": {},
            "settlement_health": {},
            "post_payment_reports": [],
            "azure_monitoring": {},
            "sentinel_traces": [],
            "anomalies": [],
            "recommendations": [],
        }

    def setup_authentication(self) -> bool:
        """Setup authentication using Azure Key Vault and environment variables"""
        try:
            logger.info("🔐 Setting up authentication...")
            
            self.credential = DefaultAzureCredential()
            
            try:
                client = SecretClient(
                    vault_url="https://koreconfigsa.vault.azure.net/",
                    credential=self.credential,
                )
                secret = client.get_secret("KORE-LICK-HMAC-KEY")
                hmac_key = secret.value
                
                if hmac_key.startswith("base64:"):
                    import base64
                    hmac_key = hmac_key[7:]
                    self.hmac_key_bytes = base64.b64decode(hmac_key)
                else:
                    self.hmac_key_bytes = hmac_key.encode("utf-8")
                    
                logger.info("✅ Retrieved HMAC key from Azure Key Vault")
                
            except Exception as vault_error:
                logger.warning(f"⚠️ Azure Key Vault access failed: {vault_error}")
                hmac_key = os.getenv("LICK_HMAC_SECRET", "default-hmac-key-for-testing")
                self.hmac_key_bytes = hmac_key.encode("utf-8")
                logger.info("✅ Using fallback HMAC key from environment")
            
            self.production_token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
            if not self.production_token:
                try:
                    client = SecretClient(
                        vault_url="https://koreconfigsa.vault.azure.net/",
                        credential=self.credential,
                    )
                    secret = client.get_secret("JWT-API-KEY")
                    self.production_token = secret.value
                    logger.info("✅ Retrieved JWT token from Azure Key Vault")
                except Exception as e:
                    logger.error(f"❌ Failed to get JWT token: {e}")
                    return False
            
            logger.info("✅ Authentication configured successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to setup authentication: {e}")
            return False

    def generate_lick_signature(self, body: Dict[str, Any], timestamp: str) -> Optional[str]:
        """Generate LICK HMAC-SHA256 signature"""
        try:
            if not self.hmac_key_bytes:
                logger.error("❌ HMAC key not available for signature generation")
                return None
            
            def serialize_datetime(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
            
            canonical_body = json.dumps(
                body, separators=(",", ":"), sort_keys=True, default=serialize_datetime
            )
            message = f"{canonical_body}\n{timestamp}"
            signature = hmac.new(
                self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            return signature
        except Exception as e:
            logger.error(f"❌ Error generating LICK signature: {e}")
            return None

    def get_headers(self, with_lick: bool = False, payload: Dict = None) -> Dict[str, str]:
        """Get request headers with optional LICK authentication"""
        headers = {
            "Authorization": f"Bearer {self.production_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "post-settlement-monitor/v1.0",
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency-key": str(uuid.uuid4()),
        }
        
        if with_lick and payload:
            timestamp = str(int(time.time()))
            signature = self.generate_lick_signature(payload, timestamp)
            if signature:
                headers["x-lick-ts"] = timestamp
                headers["x-lick-sig"] = signature
        
        return headers

    async def monitor_vault_status(self, vault_id: str) -> Dict[str, Any]:
        """Monitor status of a specific vault"""
        logger.info(f"📊 Monitoring vault status: {vault_id}")
        
        try:
            async with aiohttp.ClientSession() as session:
                headers = self.get_headers()
                
                async with session.get(
                    f"{self.api_base}/api/vault/{vault_id}/balance",
                    headers=headers,
                    timeout=30,
                    ssl=False,
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        logger.info(f"✅ Vault {vault_id} status retrieved")
                        return {
                            "vault_id": vault_id,
                            "status": "active",
                            "balance_info": result,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    else:
                        logger.warning(f"⚠️ Vault {vault_id} status check returned {response.status}")
                        return {
                            "vault_id": vault_id,
                            "status": "unavailable",
                            "error": f"HTTP {response.status}",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                        
        except Exception as e:
            logger.error(f"❌ Error monitoring vault {vault_id}: {str(e)}")
            return {
                "vault_id": vault_id,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def monitor_payment_status(self, payment_id: str, uetr: Optional[str] = None) -> Dict[str, Any]:
        """Monitor status of a specific payment"""
        logger.info(f"💳 Monitoring payment status: {payment_id}")
        
        try:
            async with aiohttp.ClientSession() as session:
                headers = self.get_headers()
                
                async with session.get(
                    f"{self.api_base}/api/transfer/status/{payment_id}",
                    headers=headers,
                    timeout=30,
                    ssl=False,
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        logger.info(f"✅ Payment {payment_id} status retrieved")
                        return {
                            "payment_id": payment_id,
                            "uetr": uetr,
                            "status": "completed",
                            "payment_info": result,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    else:
                        logger.warning(f"⚠️ Payment {payment_id} status check returned {response.status}")
                        return {
                            "payment_id": payment_id,
                            "uetr": uetr,
                            "status": "unavailable",
                            "error": f"HTTP {response.status}",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                        
        except Exception as e:
            logger.error(f"❌ Error monitoring payment {payment_id}: {str(e)}")
            return {
                "payment_id": payment_id,
                "uetr": uetr,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def generate_post_payment_report(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate post-payment report for a completed payment"""
        logger.info(f"📄 Generating post-payment report for payment: {payment_data.get('payment_id', 'unknown')}")
        
        try:
            uetr = payment_data.get('uetr', 'AUTO')
            pid = payment_data.get('payment_id', payment_data.get('transfer_id', ''))
            
            if postpaymentreport_pb2 and postpaymentreport_pb2_grpc:
                try:
                    return await self._generate_report_grpc(uetr, pid)
                except Exception as grpc_error:
                    logger.warning(f"⚠️ gRPC report generation failed: {grpc_error}, falling back to REST")
            
            return await self._generate_report_rest(payment_data)
            
        except Exception as e:
            logger.error(f"❌ Error generating post-payment report: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def _generate_report_grpc(self, uetr: str, pid: str) -> Dict[str, Any]:
        """Generate post-payment report using gRPC"""
        logger.info(f"🔌 Generating report via gRPC for UETR: {uetr}, PID: {pid}")
        
        credentials = grpc.ssl_channel_credentials()
        channel = grpc.secure_channel(self.grpc_endpoint, credentials)
        
        try:
            stub = postpaymentreport_pb2_grpc.PostPaymentReportServiceStub(channel)
            
            request = postpaymentreport_pb2.GeneratePostPaymentReportRequest(
                uetr=uetr,
                pid=pid,
                force_complete=True
            )
            
            metadata = [
                ('authorization', f'Bearer {self.production_token}'),
                ('x-sentinel-trace', str(uuid.uuid4())),
            ]
            
            response = stub.GeneratePostPaymentReport(request, metadata=metadata, timeout=60)
            
            logger.info(f"✅ gRPC post-payment report generated: {response.status}")
            
            return {
                "status": response.status,
                "kore_id": response.kore_id,
                "artifacts": [
                    {
                        "artifact_id": art.artifact_id,
                        "type": art.type,
                        "storage_uri": art.storage_uri,
                        "hash": art.hash,
                        "kore_id": art.kore_id,
                        "created_at": art.created_at,
                    }
                    for art in response.artifacts
                ],
                "events": list(response.events),
                "meta": dict(response.meta),
                "consolidated_pdf_uri": response.consolidated_pdf_uri,
                "consolidated_pdf_filename": response.consolidated_pdf_filename,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            
        finally:
            channel.close()

    async def _generate_report_rest(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate post-payment report using REST API"""
        logger.info(f"🌐 Generating report via REST API")
        
        try:
            async with aiohttp.ClientSession() as session:
                body = json.dumps(payment_data)
                timestamp_ms = str(int(time.time() * 1000))
                lick_signature = self.generate_lick_signature(payment_data, timestamp_ms)
                
                headers = {
                    "Authorization": f"Bearer {self.production_token}",
                    "Content-Type": "application/json",
                    "x-lick-ts": timestamp_ms,
                    "x-lick-sig": lick_signature,
                    "x-sentinel-trace": str(uuid.uuid4()),
                    "idempotency-key": str(uuid.uuid4()),
                }
                
                async with session.post(
                    f"{self.api_base}/api/payments/postpaymentreport",
                    json=payment_data,
                    headers=headers,
                    timeout=60,
                    ssl=False,
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        logger.info(f"✅ REST post-payment report generated")
                        return {
                            "status": "success",
                            "report_result": result,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    else:
                        logger.warning(f"⚠️ REST report generation returned {response.status}")
                        text = await response.text()
                        return {
                            "status": "error",
                            "error": f"HTTP {response.status}: {text}",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                        
        except Exception as e:
            logger.error(f"❌ REST report generation error: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def query_azure_monitoring(self) -> Dict[str, Any]:
        """Query Azure Monitor for settlement-related logs"""
        logger.info("📊 Querying Azure Monitor for settlement activity...")
        
        if not self.workspace_id or not self.credential:
            logger.warning("⚠️ Azure Monitor not configured, skipping")
            return {"status": "not_configured"}
        
        try:
            logs_client = LogsQueryClient(self.credential)
            
            query = """
            AppTraces
            | where TimeGenerated >= ago(1h)
            | where Message contains "settlement" or Message contains "vault" or Message contains "payment"
            | where Message contains "release" or Message contains "resync"
            | project TimeGenerated, Message, SeverityLevel, Properties
            | order by TimeGenerated desc
            | limit 100
            """
            
            response = logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=1),
            )
            
            results = []
            for table in response.tables:
                for row in table.rows:
                    row_dict = {
                        table.columns[i].name: row[i] for i in range(len(row))
                    }
                    results.append(row_dict)
            
            logger.info(f"✅ Retrieved {len(results)} Azure Monitor entries")
            
            return {
                "status": "success",
                "entry_count": len(results),
                "entries": results[:20],  # Limit to first 20 for summary
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            
        except Exception as e:
            logger.error(f"❌ Azure Monitor query error: {str(e)}")
            return {
                "status": "error",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    async def check_settlement_health(self) -> Dict[str, Any]:
        """Check overall settlement system health"""
        logger.info("🏥 Checking settlement system health...")
        
        health_checks = {
            "api_health": False,
            "grpc_health": False,
            "sentinel_health": False,
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.api_base}/health",
                    timeout=10,
                    ssl=False,
                ) as response:
                    health_checks["api_health"] = response.status == 200
                    logger.info(f"✅ API health: {health_checks['api_health']}")
        except Exception as e:
            logger.error(f"❌ API health check failed: {e}")
        
        try:
            credentials = grpc.ssl_channel_credentials()
            channel = grpc.secure_channel(self.grpc_endpoint, credentials)
            try:
                grpc.channel_ready_future(channel).result(timeout=5)
                health_checks["grpc_health"] = True
                logger.info(f"✅ gRPC health: {health_checks['grpc_health']}")
            finally:
                channel.close()
        except Exception as e:
            logger.error(f"❌ gRPC health check failed: {e}")
        
        try:
            credentials = grpc.ssl_channel_credentials()
            channel = grpc.secure_channel(self.sentinel_endpoint, credentials)
            try:
                grpc.channel_ready_future(channel).result(timeout=5)
                health_checks["sentinel_health"] = True
                logger.info(f"✅ Sentinel health: {health_checks['sentinel_health']}")
            finally:
                channel.close()
        except Exception as e:
            logger.error(f"❌ Sentinel health check failed: {e}")
        
        overall_health = all(health_checks.values())
        
        return {
            "overall_health": "healthy" if overall_health else "degraded",
            "checks": health_checks,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def detect_anomalies(self) -> List[Dict[str, Any]]:
        """Detect anomalies in monitoring data"""
        logger.info("🔍 Detecting anomalies...")
        
        anomalies = []
        
        vault_errors = sum(
            1 for v in self.monitoring_results["vault_status"].values()
            if v.get("status") == "error"
        )
        if vault_errors > 0:
            anomalies.append({
                "type": "VAULT_ERRORS",
                "severity": "HIGH",
                "count": vault_errors,
                "description": f"{vault_errors} vault(s) reporting errors",
            })
        
        payment_errors = sum(
            1 for p in self.monitoring_results["payment_status"].values()
            if p.get("status") == "error"
        )
        if payment_errors > 0:
            anomalies.append({
                "type": "PAYMENT_ERRORS",
                "severity": "HIGH",
                "count": payment_errors,
                "description": f"{payment_errors} payment(s) reporting errors",
            })
        
        settlement_health = self.monitoring_results.get("settlement_health", {})
        if settlement_health.get("overall_health") == "degraded":
            anomalies.append({
                "type": "SYSTEM_DEGRADED",
                "severity": "CRITICAL",
                "description": "Settlement system health is degraded",
                "details": settlement_health.get("checks", {}),
            })
        
        logger.info(f"✅ Detected {len(anomalies)} anomalies")
        return anomalies

    def generate_recommendations(self, anomalies: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations based on anomalies"""
        recommendations = []
        
        for anomaly in anomalies:
            if anomaly["type"] == "VAULT_ERRORS":
                recommendations.append("Investigate vault connectivity and configuration")
                recommendations.append("Review vault error logs for specific failure reasons")
            
            if anomaly["type"] == "PAYMENT_ERRORS":
                recommendations.append("Review payment processing logs")
                recommendations.append("Check payment gateway connectivity")
            
            if anomaly["type"] == "SYSTEM_DEGRADED":
                recommendations.append("IMMEDIATE ATTENTION: System health degraded")
                recommendations.append("Check API, gRPC, and Sentinel service status")
                recommendations.append("Review infrastructure logs")
        
        if not anomalies:
            recommendations.append("All systems operating normally")
            recommendations.append("Continue routine monitoring")
        
        recommendations.extend([
            "Maintain continuous monitoring",
            "Document all findings for audit trail",
            "Ensure post-payment reports are generated for all settlements",
        ])
        
        return recommendations

    async def execute_monitoring_workflow(self) -> Dict[str, Any]:
        """Execute complete post-settlement monitoring workflow"""
        logger.info("🚀 EXECUTING POST-SETTLEMENT MONITORING WORKFLOW")
        logger.info("=" * 80)
        
        if not self.setup_authentication():
            logger.error("❌ Authentication setup failed")
            return {"status": "error", "error": "Authentication failed"}
        
        self.monitoring_results["settlement_health"] = await self.check_settlement_health()
        
        if self.workflow_results:
            vault_releases = self.workflow_results.get("global_release_results", {}).get("vault_releases", [])
            logger.info(f"📊 Monitoring {len(vault_releases)} vaults...")
            
            vault_tasks = []
            for vault_release in vault_releases[:10]:  # Limit to first 10 for performance
                vault_id = vault_release.get("vault_id")
                if vault_id:
                    vault_tasks.append(self.monitor_vault_status(vault_id))
            
            if vault_tasks:
                vault_results = await asyncio.gather(*vault_tasks, return_exceptions=True)
                for result in vault_results:
                    if isinstance(result, dict):
                        vault_id = result.get("vault_id")
                        self.monitoring_results["vault_status"][vault_id] = result
        
        if self.workflow_results:
            payments_resynced = self.workflow_results.get("global_resync_results", {}).get("payments_resynced", [])
            logger.info(f"💳 Monitoring {len(payments_resynced)} payments...")
            
            payment_tasks = []
            for payment in payments_resynced:
                payment_id = payment.get("payment_id")
                uetr = payment.get("uetr")
                if payment_id:
                    payment_tasks.append(self.monitor_payment_status(payment_id, uetr))
            
            if payment_tasks:
                payment_results = await asyncio.gather(*payment_tasks, return_exceptions=True)
                for result in payment_results:
                    if isinstance(result, dict):
                        payment_id = result.get("payment_id")
                        self.monitoring_results["payment_status"][payment_id] = result
        
        if self.workflow_results:
            payments_resynced = self.workflow_results.get("global_resync_results", {}).get("payments_resynced", [])
            logger.info(f"📄 Generating post-payment reports for {len(payments_resynced)} payments...")
            
            report_tasks = []
            for payment in payments_resynced:
                report_tasks.append(self.generate_post_payment_report(payment))
            
            if report_tasks:
                report_results = await asyncio.gather(*report_tasks, return_exceptions=True)
                for result in report_results:
                    if isinstance(result, dict):
                        self.monitoring_results["post_payment_reports"].append(result)
        
        self.monitoring_results["azure_monitoring"] = await self.query_azure_monitoring()
        
        anomalies = await self.detect_anomalies()
        self.monitoring_results["anomalies"] = anomalies
        
        recommendations = self.generate_recommendations(anomalies)
        self.monitoring_results["recommendations"] = recommendations
        
        self.monitoring_results["overall_status"] = "COMPLETED"
        self.monitoring_results["completion_timestamp"] = datetime.now(timezone.utc).isoformat()
        
        logger.info("✅ POST-SETTLEMENT MONITORING WORKFLOW COMPLETED")
        
        return self.monitoring_results

    def save_monitoring_report(self) -> str:
        """Save monitoring report to file"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"post_settlement_monitoring_report_{timestamp}.json"
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(self.monitoring_results, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"✅ Monitoring report saved: {filename}")
        return filename

    def print_summary(self):
        """Print monitoring summary"""
        print("\n" + "=" * 80)
        print("🎯 POST-SETTLEMENT MONITORING SUMMARY")
        print("=" * 80)
        
        print(f"\n📊 Monitoring ID: {self.monitoring_results['monitoring_id']}")
        print(f"⏰ Timestamp: {self.monitoring_results['timestamp']}")
        
        health = self.monitoring_results.get("settlement_health", {})
        print(f"\n🏥 Settlement Health: {health.get('overall_health', 'unknown').upper()}")
        checks = health.get("checks", {})
        print(f"   API Health: {'✅' if checks.get('api_health') else '❌'}")
        print(f"   gRPC Health: {'✅' if checks.get('grpc_health') else '❌'}")
        print(f"   Sentinel Health: {'✅' if checks.get('sentinel_health') else '❌'}")
        
        vault_status = self.monitoring_results.get("vault_status", {})
        print(f"\n💰 Vaults Monitored: {len(vault_status)}")
        vault_healthy = sum(1 for v in vault_status.values() if v.get("status") == "active")
        print(f"   Healthy: {vault_healthy}/{len(vault_status)}")
        
        payment_status = self.monitoring_results.get("payment_status", {})
        print(f"\n💳 Payments Monitored: {len(payment_status)}")
        payment_completed = sum(1 for p in payment_status.values() if p.get("status") == "completed")
        print(f"   Completed: {payment_completed}/{len(payment_status)}")
        
        reports = self.monitoring_results.get("post_payment_reports", [])
        print(f"\n📄 Post-Payment Reports Generated: {len(reports)}")
        reports_success = sum(1 for r in reports if r.get("status") == "success")
        print(f"   Successful: {reports_success}/{len(reports)}")
        
        anomalies = self.monitoring_results.get("anomalies", [])
        print(f"\n🚨 Anomalies Detected: {len(anomalies)}")
        if anomalies:
            for anomaly in anomalies:
                severity_icon = "🔴" if anomaly["severity"] == "CRITICAL" else "🟡"
                print(f"   {severity_icon} {anomaly['type']}: {anomaly['description']}")
        
        recommendations = self.monitoring_results.get("recommendations", [])
        print(f"\n💡 Recommendations:")
        for i, rec in enumerate(recommendations[:5], 1):
            print(f"   {i}. {rec}")
        
        print("\n" + "=" * 80)


async def main():
    """Main execution function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Post-Settlement Monitoring System")
    parser.add_argument(
        "--workflow-results",
        type=str,
        help="Path to workflow results JSON file",
        default=None,
    )
    args = parser.parse_args()
    
    if not args.workflow_results:
        import glob
        results_files = glob.glob("unified_global_release_resync_*/complete_results_*.json")
        if results_files:
            args.workflow_results = sorted(results_files)[-1]
            logger.info(f"📁 Using most recent workflow results: {args.workflow_results}")
    
    monitor = PostSettlementMonitor(workflow_results_path=args.workflow_results)
    
    results = await monitor.execute_monitoring_workflow()
    
    # Save report
    report_file = monitor.save_monitoring_report()
    
    monitor.print_summary()
    
    print(f"\n📄 Full report saved to: {report_file}")
    
    return results


if __name__ == "__main__":
    results = asyncio.run(main())
