#!/usr/bin/env python3
"""
Payment Processor Diagnostics Integration for KoreNet
Integrates Stripe diagnostics with KoreNet payment processing infrastructure
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import asyncio

try:
    from .stripe_diagnostic import (
        StripeEnvironmentDiagnostic,
        run_full_diagnostic_workflow,
    )
except ImportError:
    from stripe_diagnostic import (
        StripeEnvironmentDiagnostic,
        run_full_diagnostic_workflow,
    )


class PaymentProcessorDiagnostics:
    """Unified diagnostic system for all payment processors in KoreNet"""

    def __init__(self, fabric_channel_manager=None, credential_manager=None):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager
        self.credential_manager = credential_manager
        self.processors = {"stripe": StripeEnvironmentDiagnostic}
        self.diagnostic_cache = {}

    async def run_processor_diagnostic(
        self, processor_id: str, auto_repair: bool = False, save_pdf: bool = False
    ) -> Dict[str, Any]:
        """Run diagnostic for specific payment processor"""
        try:
            if processor_id == "stripe":
                result = await run_full_diagnostic_workflow(
                    auto_repair=auto_repair, save_pdf=save_pdf
                )
                result["processor"] = "stripe"
            else:
                return {
                    "processor": processor_id,
                    "success": False,
                    "error": f"Diagnostic not implemented for {processor_id}",
                }
            self.diagnostic_cache[processor_id] = {
                "result": result,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if self.fabric_channel_manager:
                await self._log_diagnostic_to_fabric(processor_id, result)
            return result
        except Exception as e:
            return {"processor": processor_id, "success": False, "error": str(e)}

    async def _log_diagnostic_to_fabric(
        self, processor_id: str, diagnostic_result: Dict[str, Any]
    ):
        """Log diagnostic results to Fabric blockchain"""
        try:
            log_data = {
                "action": "payment_processor_diagnostic",
                "processor_id": processor_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await self.fabric_channel_manager.invoke_chaincode(
                channel_name="external-integrations",
                chaincode_name="external-integration-chaincode",
                function_name="LogProcessorDiagnostic",
                args=[json.dumps(log_data)],
            )
        except Exception as e:
            self.logger.error(f"Failed to log diagnostic to Fabric: {e}")

    def get_diagnostic_summary(self) -> Dict[str, Any]:
        """Get summary of all cached diagnostics"""
        return {
            "total_diagnostics": len(self.diagnostic_cache),
            "processors": {
                k: v["result"].get("status", {})
                for k, v in self.diagnostic_cache.items()
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


async def main():
    """CLI entry point"""
    diagnostics = PaymentProcessorDiagnostics()
    result = await diagnostics.run_processor_diagnostic(
        "stripe", auto_repair=False, save_pdf=False
    )
    print(f"\nStripe Diagnostic: {result.get('status', {}).get('success', False)}")
    print(f"JSON Report: {result.get('json_report_path')}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
