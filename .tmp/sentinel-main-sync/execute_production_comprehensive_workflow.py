#!/usr/bin/env python3
"""
KoreNet Production Comprehensive Release Workflow Client
Integrated client for production workflow orchestrator service
Version: 7.7.7
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import aiohttp
import requests
from requests.exceptions import RequestException

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class KoreNetProductionClient:
    """Production client for KoreNet Workflow Orchestrator"""

    def __init__(self, base_url: str = None, auth_token: str = None):
        self.base_url = base_url or os.getenv(
            "KORENET_WORKFLOW_API_URL", "https://workflow.kore.korenet.cloud"
        )
        self.auth_token = auth_token or os.getenv(
            "KORENET_AUTH_TOKEN", "PRODUCTION_SERVICE_TOKEN"
        )
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.auth_token}",
                "Content-Type": "application/json",
                "User-Agent": "KoreNet-Production-Client/7.7.7",
            }
        )

    def execute_comprehensive_workflow(
        self, transfers: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Execute comprehensive workflow via production API"""
        try:
            logger.info(
                f"🚀 Executing comprehensive workflow with {len(transfers)} transfers"
            )

            # Prepare workflow request
            workflow_request = {
                "transfers": transfers,
                "workflow_name": "production_comprehensive_release",
                "metadata": {
                    "executed_by": "production_client",
                    "execution_time": datetime.now(timezone.utc).isoformat(),
                    "client_version": "7.7.7",
                },
            }

            # Start workflow execution
            response = self.session.post(
                f"{self.base_url}/workflow/execute", json=workflow_request, timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                workflow_id = result.get("workflow_id")
                logger.info(f"✅ Workflow started successfully: {workflow_id}")

                # Monitor workflow progress
                return self.monitor_workflow(workflow_id)
            else:
                logger.error(
                    f"❌ Failed to start workflow: {response.status_code} - {response.text}"
                )
                return {
                    "status": "error",
                    "error": f"API request failed: {response.status_code}",
                }

        except Exception as e:
            logger.error(f"❌ Workflow execution failed: {str(e)}")
            return {"status": "error", "error": str(e)}

    def monitor_workflow(
        self, workflow_id: str, max_wait_time: int = 300
    ) -> Dict[str, Any]:
        """Monitor workflow execution until completion"""
        start_time = time.time()
        logger.info(f"📊 Monitoring workflow {workflow_id}...")

        while (time.time() - start_time) < max_wait_time:
            try:
                # Check workflow status
                response = self.session.get(
                    f"{self.base_url}/workflow/{workflow_id}/status", timeout=10
                )

                if response.status_code == 200:
                    status_data = response.json()
                    status = status_data.get("status")

                    logger.info(f"📈 Workflow {workflow_id} status: {status}")
                    logger.info(
                        f"   Processed: {status_data.get('transfers_processed', 0)}"
                    )
                    logger.info(
                        f"   Successful: {status_data.get('successful_transfers', 0)}"
                    )
                    logger.info(f"   Failed: {status_data.get('failed_transfers', 0)}")

                    if status in ["completed", "failed", "cancelled"]:
                        # Get detailed results
                        return self.get_workflow_results(workflow_id)

                    # Wait before next check
                    time.sleep(10)
                else:
                    logger.warning(
                        f"⚠️ Failed to get workflow status: {response.status_code}"
                    )
                    time.sleep(5)

            except Exception as e:
                logger.error(f"❌ Error monitoring workflow: {str(e)}")
                time.sleep(5)

        logger.warning(
            f"⏰ Workflow monitoring timed out after {max_wait_time} seconds"
        )
        return {"status": "timeout", "error": "Workflow monitoring timed out"}

    def get_workflow_results(self, workflow_id: str) -> Dict[str, Any]:
        """Get detailed workflow results"""
        try:
            response = self.session.get(
                f"{self.base_url}/workflow/{workflow_id}/results", timeout=10
            )

            if response.status_code == 200:
                results = response.json()
                logger.info(f"📋 Retrieved workflow results for {workflow_id}")
                return results
            else:
                logger.error(f"❌ Failed to get results: {response.status_code}")
                return {
                    "status": "error",
                    "error": f"Failed to retrieve results: {response.status_code}",
                }

        except Exception as e:
            logger.error(f"❌ Error getting results: {str(e)}")
            return {"status": "error", "error": str(e)}

    def list_workflows(self, status_filter: str = None) -> List[Dict[str, Any]]:
        """List all workflows"""
        try:
            params = {}
            if status_filter:
                params["status"] = status_filter

            response = self.session.get(
                f"{self.base_url}/workflows", params=params, timeout=10
            )

            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"❌ Failed to list workflows: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"❌ Error listing workflows: {str(e)}")
            return []

    def get_metrics(self) -> Dict[str, Any]:
        """Get orchestrator metrics"""
        try:
            response = self.session.get(f"{self.base_url}/metrics", timeout=10)

            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"❌ Failed to get metrics: {response.status_code}")
                return {}

        except Exception as e:
            logger.error(f"❌ Error getting metrics: {str(e)}")
            return {}

    def monitor_workflow(self, *args, **kwargs):
        return self.get_workflow_results(*args, **kwargs)


# Production transfer configurations
PRODUCTION_TRANSFERS = [
    {
        "transfer_id": "PROD_ABSA_2M_ZAR_001",
        "amount": 2000000.00,
        "currency": "ZAR",
        "from_account": "KORENET_VAULT_ZAR_001",
        "to_account": "ABSA_ACCOUNT_123456789",
        "beneficiary_name": "L. Strydom",
        "bank_details": {
            "swift_code": "ABSAZAJJ",
            "bank_name": "ABSA Bank Limited",
            "branch_code": "632005",
            "account_type": "CURRENT",
        },
        "purpose_code": "TRADE",
        "reference": "Production ABSA 2M ZAR Release",
        "priority": "HIGH",
        "vault_release_required": True,
        "swift_required": True,
        "ull_broadcast_required": True,
    },
    {
        "transfer_id": "PROD_FNB_50K_ZAR_001",
        "amount": 50000.00,
        "currency": "ZAR",
        "from_account": "KORENET_VAULT_ZAR_002",
        "to_account": "FNB_ACCOUNT_987654321",
        "beneficiary_name": "B.W. Maiden",
        "bank_details": {
            "swift_code": "FIRNZAJJ",
            "bank_name": "First National Bank",
            "branch_code": "250655",
            "account_type": "SAVINGS",
        },
        "purpose_code": "PERSONAL",
        "reference": "Production FNB 50K ZAR Release",
        "priority": "MEDIUM",
        "vault_release_required": True,
        "swift_required": True,
        "ull_broadcast_required": True,
    },
    {
        "transfer_id": "PROD_WISE_5M_GBP_001",
        "amount": 5000000.00,
        "currency": "GBP",
        "from_account": "KORENET_VAULT_GBP_001",
        "to_account": "WISE_ACCOUNT_GB123456",
        "beneficiary_name": "Z. Sheikh",
        "bank_details": {
            "swift_code": "TRWIGB2L",
            "bank_name": "Wise (formerly TransferWise)",
            "sort_code": "23-14-70",
            "account_type": "CURRENT",
        },
        "purpose_code": "INVESTMENT",
        "reference": "Production Wise 5M GBP Release",
        "priority": "HIGH",
        "vault_release_required": True,
        "swift_required": True,
        "ull_broadcast_required": True,
    },
    {
        "transfer_id": "PROD_CAPITEC_900M_ZAR_001",
        "amount": 900000000.00,
        "currency": "ZAR",
        "from_account": "KORENET_VAULT_ZAR_MAJOR_001",
        "to_account": "CAPITEC_ACCOUNT_456789123",
        "beneficiary_name": "KoreNet Production Holdings",
        "bank_details": {
            "swift_code": "CABLZAJJ",
            "bank_name": "Capitec Bank Limited",
            "branch_code": "470010",
            "account_type": "BUSINESS",
        },
        "purpose_code": "CAPITAL",
        "reference": "Production Capitec 900M ZAR Major Release",
        "priority": "CRITICAL",
        "vault_release_required": True,
        "swift_required": True,
        "ull_broadcast_required": True,
    },
    {
        "transfer_id": "PROD_CHASE_500K_USD_001",
        "amount": 500000.00,
        "currency": "USD",
        "from_account": "KORENET_VAULT_USD_001",
        "to_account": "CHASE_ACCOUNT_US987654321",
        "beneficiary_name": "VX Financial Inc",
        "bank_details": {
            "swift_code": "CHASUS33",
            "bank_name": "JPMorgan Chase Bank N.A.",
            "routing_number": "021000021",
            "account_type": "BUSINESS",
        },
        "purpose_code": "TRADE",
        "reference": "Production Chase 500K USD Release",
        "priority": "HIGH",
        "vault_release_required": True,
        "swift_required": True,
        "ull_broadcast_required": True,
    },
]


def execute_production_comprehensive_workflow():
    """Execute the production comprehensive workflow"""
    logger.info("🏭 Starting KoreNet Production Comprehensive Release Workflow")
    logger.info(f"📊 Processing {len(PRODUCTION_TRANSFERS)} production transfers")

    # Initialize production client
    client = KoreNetProductionClient()

    # Check service health
    try:
        health_response = client.session.get(f"{client.base_url}/health", timeout=10)
        if health_response.status_code == 200:
            health_data = health_response.json()
            logger.info("✅ Workflow orchestrator service is healthy")
            logger.info(f"   Version: {health_data.get('version')}")
            logger.info(f"   Active workflows: {health_data.get('active_workflows')}")
        else:
            logger.warning("⚠️ Workflow orchestrator health check failed")
    except Exception as e:
        logger.warning(f"⚠️ Could not check service health: {str(e)}")

    # Execute workflow
    start_time = datetime.now(timezone.utc)
    result = client.execute_comprehensive_workflow(PRODUCTION_TRANSFERS)
    end_time = datetime.now(timezone.utc)

    # Generate comprehensive summary
    execution_time = (end_time - start_time).total_seconds()

    summary = {
        "workflow_type": "production_comprehensive_release",
        "execution_summary": {
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "execution_time_seconds": execution_time,
            "transfers_requested": len(PRODUCTION_TRANSFERS),
            "total_amount_requested": sum(t["amount"] for t in PRODUCTION_TRANSFERS),
        },
        "workflow_result": result,
        "transfer_configurations": PRODUCTION_TRANSFERS,
        "client_info": {
            "client_version": "7.7.7",
            "api_endpoint": client.base_url,
            "execution_mode": "production",
        },
    }

    # Save results
    timestamp = int(time.time())
    filename = f"production_comprehensive_workflow_results_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    logger.info(f"📄 Results saved to: {filename}")

    # Print summary
    if result.get("status") == "completed":
        logger.info("🎉 Production Comprehensive Workflow COMPLETED SUCCESSFULLY!")
    elif result.get("status") == "error":
        logger.error("❌ Production Comprehensive Workflow FAILED")
    else:
        logger.warning("⚠️ Production Comprehensive Workflow completed with issues")

    # Get final metrics
    try:
        metrics = client.get_metrics()
        if metrics:
            logger.info("📊 Final Production Metrics:")
            logger.info(
                f"   Total workflows: {metrics.get('workflows', {}).get('total', 0)}"
            )
            logger.info(
                f"   Success rate: {metrics.get('transfers', {}).get('success_rate', 0):.2f}%"
            )
            logger.info(
                f"   Total amount processed: ${metrics.get('amounts', {}).get('total_processed', 0):,.2f}"
            )
    except Exception as e:
        logger.warning(f"⚠️ Could not retrieve final metrics: {str(e)}")

    return summary


if __name__ == "__main__":
    try:
        result = execute_production_comprehensive_workflow()
        print("\n" + "=" * 80)
        print("PRODUCTION COMPREHENSIVE WORKFLOW EXECUTION COMPLETE")
        print("=" * 80)

        if result["workflow_result"].get("status") == "completed":
            print("STATUS: ✅ SUCCESS")
        else:
            print("STATUS: ❌ FAILED OR PARTIAL")

        print(
            f"EXECUTION TIME: {result['execution_summary']['execution_time_seconds']:.2f} seconds"
        )
        print(
            f"TRANSFERS REQUESTED: {result['execution_summary']['transfers_requested']}"
        )
        print(
            f"TOTAL AMOUNT: ${result['execution_summary']['total_amount_requested']:,.2f}"
        )

    except KeyboardInterrupt:
        logger.info("🛑 Production workflow execution interrupted by user")
    except Exception as e:
        logger.error(f"💥 Production workflow execution failed: {str(e)}")
        raise
