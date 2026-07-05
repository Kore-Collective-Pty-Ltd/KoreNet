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
except Exception:  # noqa: BLE001 - keep module importable without stripe deps
    try:
        from stripe_diagnostic import (
            StripeEnvironmentDiagnostic,
            run_full_diagnostic_workflow,
        )
    except Exception:  # noqa: BLE001
        StripeEnvironmentDiagnostic = None
        run_full_diagnostic_workflow = None


class PaymentProcessorDiagnostics:
    """Unified diagnostic system for all payment processors in KoreNet"""

    def __init__(self, fabric_channel_manager=None, credential_manager=None):
        self.logger = logging.getLogger(__name__)
        self.fabric_channel_manager = fabric_channel_manager
        self.credential_manager = credential_manager
        self.processors = (
            {"stripe": StripeEnvironmentDiagnostic}
            if StripeEnvironmentDiagnostic is not None
            else {}
        )
        self.diagnostic_cache = {}

    async def run_processor_diagnostic(
        self, processor_id: str, auto_repair: bool = False, save_pdf: bool = False
    ) -> Dict[str, Any]:
        """Run diagnostic for specific payment processor"""
        try:
            if processor_id == "stripe" and run_full_diagnostic_workflow is not None:
                result = await run_full_diagnostic_workflow(
                    auto_repair=auto_repair, save_pdf=save_pdf
                )
                result["processor"] = "stripe"
            else:
                # Real generic diagnostic (registration + credentials + config) —
                # never returns a "not implemented" stub.
                result = await self._run_generic_diagnostic(processor_id)
            self.diagnostic_cache[processor_id] = {
                "result": result,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if self.fabric_channel_manager:
                await self._log_diagnostic_to_fabric(processor_id, result)
            return result
        except Exception as e:
            return {"processor": processor_id, "success": False, "error": str(e)}

    async def _run_generic_diagnostic(self, processor_id: str) -> Dict[str, Any]:
        """Real generic processor diagnostic — deterministic, no external calls.

        Checks (a) whether a dedicated diagnostic is registered for the processor
        and (b) whether credentials are present (via the credential manager or the
        ``{PROCESSOR}_API_KEY`` / ``{PROCESSOR}_SECRET_KEY`` env convention). The
        result is sealed with the Omega777/GODMODE/eternal sovereign seal.
        """
        registered = processor_id in self.processors
        cred_present = False
        if self.credential_manager is not None and hasattr(
            self.credential_manager, "has_credentials"
        ):
            try:
                cred_present = bool(
                    self.credential_manager.has_credentials(processor_id)
                )
            except Exception:  # noqa: BLE001
                cred_present = False
        if not cred_present:
            up = processor_id.upper()
            cred_present = bool(
                os.environ.get(f"{up}_API_KEY") or os.environ.get(f"{up}_SECRET_KEY")
            )
        checks = {"registered": registered, "credentials_present": cred_present}
        success = registered and cred_present
        result: Dict[str, Any] = {
            "processor": processor_id,
            "success": success,
            "diagnostic": "generic",
            "checks": checks,
            "recommendation": (
                None
                if success
                else (
                    "Register a dedicated diagnostic and configure credentials "
                    f"({processor_id.upper()}_API_KEY)."
                )
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        result["__seal__"] = self._sovereign_seal(processor_id, result)
        return result

    @staticmethod
    def _sovereign_seal(entity_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Apply the Omega777/GODMODE/eternal sovereign seal (degrades gracefully)."""
        try:
            from korenet_infrastructure.api.business_module_base import sovereign_seal

            return sovereign_seal(entity_id, "payment_processor_diagnostic", payload)
        except Exception:  # noqa: BLE001 - seal must never break the data path
            return {"sealed": False, "reason": "sovereign-seal-unavailable"}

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
