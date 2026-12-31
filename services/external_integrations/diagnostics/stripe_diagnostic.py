#!/usr/bin/env python3
"""
Stripe Environment Diagnostic System for KoreNet
Automated diagnostic and reporting for Stripe API configurations
"""

import os
import json
import logging
import stripe
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from pathlib import Path
import asyncio


class StripeEnvironmentDiagnostic:
    """Comprehensive Stripe environment diagnostic and auto-repair system"""

    def __init__(
        self,
        secret_key: Optional[str] = None,
        publishable_key: Optional[str] = None,
        output_dir: str = "/tmp/stripe_diagnostics",
    ):
        self.logger = logging.getLogger(__name__)
        self.secret_key = secret_key or os.getenv("STRIPE_SECRET_KEY")
        self.publishable_key = publishable_key or os.getenv("STRIPE_PUBLISHABLE_KEY")
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.report = {
            "timestamp": None,
            "status": {},
            "account": {},
            "webhooks": [],
            "recommendations": [],
            "errors": [],
        }

    def run_diagnostic(self) -> Dict[str, Any]:
        """Execute complete diagnostic workflow"""
        self.logger.info("Starting Stripe environment diagnostic...")
        try:
            self.report["timestamp"] = datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
            config_check = self._check_configuration()
            self.report["status"].update(config_check)
            if not config_check.get("keys_present"):
                self.report["status"]["success"] = False
                return self.report
            api_check = self._test_api_connectivity()
            self.report["account"] = api_check.get("account", {})
            self.report["status"].update(api_check.get("status", {}))
            webhook_check = self._check_webhooks()
            self.report["webhooks"] = webhook_check.get("webhooks", [])
            self._generate_recommendations()
            self.report["status"]["success"] = not bool(self.report["errors"])
            return self.report
        except Exception as e:
            self.logger.error(f"Diagnostic failed: {e}")
            self.report["status"]["success"] = False
            self.report["errors"].append(str(e))
            return self.report

    def _check_configuration(self) -> Dict[str, Any]:
        """Check API key configuration"""
        config_status = {}
        if not self.secret_key or not self.publishable_key:
            config_status["keys_present"] = False
            self.report["recommendations"].append(
                "Missing API keys. Set STRIPE_SECRET_KEY and STRIPE_PUBLISHABLE_KEY."
            )
            return config_status
        config_status["keys_present"] = True
        config_status["mode"] = "test" if "test" in self.secret_key.lower() else "live"
        config_status["secret_key_format"] = self._validate_key_format(
            self.secret_key, "secret"
        )
        config_status["publishable_key_format"] = self._validate_key_format(
            self.publishable_key, "publishable"
        )
        return config_status

    def _validate_key_format(self, key: str, key_type: str) -> str:
        """Validate Stripe key format"""
        if key_type == "secret":
            if key.startswith("sk_test_"):
                return "valid_test"
            elif key.startswith("sk_live_"):
                return "valid_live"
            elif key.startswith("rk_"):
                return "restricted_key"
            else:
                return "invalid_format"
        elif key_type == "publishable":
            if key.startswith("pk_test_"):
                return "valid_test"
            elif key.startswith("pk_live_"):
                return "valid_live"
            else:
                return "invalid_format"
        return "unknown"

    def _test_api_connectivity(self) -> Dict[str, Any]:
        """Test Stripe API connectivity"""
        result = {"status": {}, "account": {}}
        try:
            stripe.api_key = self.secret_key
            account = stripe.Account.retrieve()
            result["account"] = {
                "id": account.get("id"),
                "email": account.get("email"),
                "type": account.get("type"),
                "country": account.get("country"),
                "charges_enabled": account.get("charges_enabled"),
                "payouts_enabled": account.get("payouts_enabled"),
            }
            if account.get("type") != "standard":
                result["status"]["platform_linked"] = True
            else:
                result["status"]["platform_linked"] = False
            result["status"]["api_connected"] = True
        except Exception as e:
            self.report["errors"].append(f"API error: {str(e)}")
            result["status"]["api_connected"] = False
        return result

    def _check_webhooks(self) -> Dict[str, Any]:
        """Check webhook endpoint configuration"""
        result = {"webhooks": []}
        try:
            stripe.api_key = self.secret_key
            endpoints = stripe.WebhookEndpoint.list(limit=100)
            for endpoint in endpoints.get("data", []):
                result["webhooks"].append(
                    {
                        "url": endpoint.get("url"),
                        "enabled_events": endpoint.get("enabled_events", []),
                    }
                )
            if not result["webhooks"]:
                self.report["recommendations"].append(
                    "No webhook endpoints configured."
                )
        except Exception as e:
            self.logger.warning(f"Webhook check failed: {e}")
        return result

    def _generate_recommendations(self):
        """Generate recommendations based on diagnostic results"""
        if self.report["status"].get("mode") == "live":
            self.report["recommendations"].append(
                "Using live mode keys. Ensure secure storage."
            )

    def save_json_report(self) -> str:
        """Save diagnostic report as JSON"""
        report_path = (
            self.output_dir
            / f"stripe_diagnostic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(report_path, "w") as f:
            json.dump(self.report, f, indent=4)
        return str(report_path)


async def run_full_diagnostic_workflow(
    auto_repair: bool = False, save_pdf: bool = False
) -> Dict[str, Any]:
    """Run complete diagnostic workflow"""
    diagnostic = StripeEnvironmentDiagnostic()
    report = diagnostic.run_diagnostic()
    report["json_report_path"] = diagnostic.save_json_report()
    return report


def main():
    """CLI entry point"""
    diagnostic = StripeEnvironmentDiagnostic()
    result = diagnostic.run_diagnostic()
    print(
        f"\nStripe Diagnostic: {'SUCCESS' if result['status'].get('success') else 'FAILED'}"
    )
    print(f"JSON Report: {diagnostic.save_json_report()}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
