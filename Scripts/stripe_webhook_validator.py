#!/usr/bin/env python3
"""
KoreNet Stripe Webhook Validation Framework
Comprehensive validation for webhook configurations and operations
Version: 7.7.7
"""

import re
import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Validation result severity levels"""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationResult:
    """Individual validation result"""

    rule_name: str
    severity: ValidationSeverity
    message: str
    field: Optional[str] = None
    expected: Optional[str] = None
    actual: Optional[str] = None


class WebhookValidator:
    """
    Comprehensive validation framework for Stripe webhook configurations
    """

    def __init__(self):
        self.results: List[ValidationResult] = []
        self.stripe_event_catalog = self._load_stripe_events()

    def _load_stripe_events(self) -> List[str]:
        """Load official Stripe event types"""
        return [
            "payment_intent.succeeded",
            "payment_intent.payment_failed",
            "payment_intent.canceled",
            "charge.succeeded",
            "charge.failed",
            "charge.refunded",
            "customer.created",
            "customer.updated",
            "customer.deleted",
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted",
            "invoice.created",
            "invoice.updated",
            "invoice.payment_succeeded",
            "invoice.payment_failed",
            "checkout.session.completed",
            "checkout.session.expired",
            "payout.paid",
            "payout.failed",
            "transfer.created",
            "transfer.updated",
        ]

    def validate_endpoint_url(self, url: str) -> List[ValidationResult]:
        """Validate webhook endpoint URL"""
        results = []

        if not url.startswith("https://"):
            results.append(
                ValidationResult(
                    rule_name="endpoint_https",
                    severity=ValidationSeverity.ERROR,
                    message="Webhook endpoint must use HTTPS protocol",
                    field="endpoint",
                    expected="https://",
                    actual=url.split("://")[0] if "://" in url else "none",
                )
            )

        if "korenet.cloud" not in url:
            results.append(
                ValidationResult(
                    rule_name="endpoint_domain",
                    severity=ValidationSeverity.WARNING,
                    message="Endpoint not on korenet.cloud domain",
                    field="endpoint",
                    expected="*.korenet.cloud",
                    actual=url,
                )
            )

        if "/api/v1/webhooks/" not in url:
            results.append(
                ValidationResult(
                    rule_name="endpoint_path",
                    severity=ValidationSeverity.WARNING,
                    message="Endpoint does not follow recommended path structure",
                    field="endpoint",
                    expected="/api/v1/webhooks/*",
                    actual=url,
                )
            )

        if "localhost" in url or "127.0.0.1" in url:
            results.append(
                ValidationResult(
                    rule_name="endpoint_localhost",
                    severity=ValidationSeverity.ERROR,
                    message="Endpoint cannot be localhost",
                    field="endpoint",
                    expected="Public HTTPS URL",
                    actual=url,
                )
            )

        return results

    def validate_webhook_events(self, events: List[str]) -> List[ValidationResult]:
        """Validate webhook event subscriptions"""
        results = []

        if not events:
            results.append(
                ValidationResult(
                    rule_name="events_empty",
                    severity=ValidationSeverity.ERROR,
                    message="No webhook events specified",
                    field="webhook_events",
                    expected="At least 1 event",
                    actual="0 events",
                )
            )
            return results

        if len(events) > 50:
            results.append(
                ValidationResult(
                    rule_name="events_count",
                    severity=ValidationSeverity.ERROR,
                    message=f"Too many events specified: {len(events)}",
                    field="webhook_events",
                    expected="Maximum 50 events",
                    actual=f"{len(events)} events",
                )
            )

        unknown_events = []
        for event in events:
            if event not in self.stripe_event_catalog:
                unknown_events.append(event)

        if unknown_events:
            results.append(
                ValidationResult(
                    rule_name="events_unknown",
                    severity=ValidationSeverity.WARNING,
                    message=f"Unknown Stripe events: {', '.join(unknown_events[:5])}",
                    field="webhook_events",
                    expected="Valid Stripe event types",
                    actual=f"{len(unknown_events)} unknown events",
                )
            )

        recommended_events = [
            "payment_intent.succeeded",
            "payment_intent.payment_failed",
        ]
        missing_recommended = [e for e in recommended_events if e not in events]

        if missing_recommended:
            results.append(
                ValidationResult(
                    rule_name="events_recommended",
                    severity=ValidationSeverity.INFO,
                    message=f"Consider adding recommended events: {', '.join(missing_recommended)}",
                    field="webhook_events",
                    expected="Include payment_intent events",
                    actual=f"Missing: {', '.join(missing_recommended)}",
                )
            )

        return results

    def validate_deployment_strategy(
        self, strategy: str, config: Dict
    ) -> List[ValidationResult]:
        """Validate deployment strategy configuration"""
        results = []

        valid_strategies = ["rolling", "blue_green", "canary"]

        if strategy not in valid_strategies:
            results.append(
                ValidationResult(
                    rule_name="strategy_invalid",
                    severity=ValidationSeverity.ERROR,
                    message=f"Invalid deployment strategy: {strategy}",
                    field="deployment_strategy",
                    expected=", ".join(valid_strategies),
                    actual=strategy,
                )
            )
            return results

        if strategy == "canary":
            canary_percentage = config.get("canary_percentage", 0)
            if canary_percentage < 5:
                results.append(
                    ValidationResult(
                        rule_name="canary_percentage_low",
                        severity=ValidationSeverity.WARNING,
                        message=f"Canary percentage too low: {canary_percentage}%",
                        field="canary_percentage",
                        expected="5-20%",
                        actual=f"{canary_percentage}%",
                    )
                )
            elif canary_percentage > 50:
                results.append(
                    ValidationResult(
                        rule_name="canary_percentage_high",
                        severity=ValidationSeverity.WARNING,
                        message=f"Canary percentage very high: {canary_percentage}%",
                        field="canary_percentage",
                        expected="5-20%",
                        actual=f"{canary_percentage}%",
                    )
                )

        if strategy == "blue_green":
            health_check_endpoint = config.get("health_check_endpoint")
            if not health_check_endpoint:
                results.append(
                    ValidationResult(
                        rule_name="blue_green_health_check",
                        severity=ValidationSeverity.WARNING,
                        message="No health check endpoint specified for Blue/Green deployment",
                        field="health_check_endpoint",
                        expected="/health or /ready",
                        actual="Not specified",
                    )
                )

        return results

    def validate_rate_limiting(self, rate_limit_config: Dict) -> List[ValidationResult]:
        """Validate rate limiting configuration"""
        results = []

        rpm = rate_limit_config.get("requests_per_minute", 0)
        burst = rate_limit_config.get("burst_size", 0)

        if rpm < 10:
            results.append(
                ValidationResult(
                    rule_name="rate_limit_too_low",
                    severity=ValidationSeverity.ERROR,
                    message=f"Rate limit too low: {rpm} requests/minute",
                    field="rate_limit.requests_per_minute",
                    expected="Minimum 10 requests/minute",
                    actual=f"{rpm}",
                )
            )
        elif rpm > 1000:
            results.append(
                ValidationResult(
                    rule_name="rate_limit_very_high",
                    severity=ValidationSeverity.WARNING,
                    message=f"Rate limit very high: {rpm} requests/minute",
                    field="rate_limit.requests_per_minute",
                    expected="100-500 requests/minute",
                    actual=f"{rpm}",
                )
            )

        if burst > 0 and burst < rpm * 0.1:
            results.append(
                ValidationResult(
                    rule_name="burst_size_low",
                    severity=ValidationSeverity.WARNING,
                    message=f"Burst size too small relative to rate limit",
                    field="rate_limit.burst_size",
                    expected=f"At least {int(rpm * 0.1)}",
                    actual=f"{burst}",
                )
            )

        return results

    def validate_monitoring_config(
        self, monitoring_config: Dict, environment: str
    ) -> List[ValidationResult]:
        """Validate monitoring configuration"""
        results = []

        if environment == "production" and not monitoring_config.get("enabled"):
            results.append(
                ValidationResult(
                    rule_name="monitoring_disabled_prod",
                    severity=ValidationSeverity.ERROR,
                    message="Monitoring must be enabled for production environment",
                    field="monitoring.enabled",
                    expected="true",
                    actual="false",
                )
            )

        if monitoring_config.get("enabled"):
            alert_webhook = monitoring_config.get("alert_webhook")
            if not alert_webhook:
                results.append(
                    ValidationResult(
                        rule_name="monitoring_no_alerts",
                        severity=ValidationSeverity.WARNING,
                        message="No alert webhook configured",
                        field="monitoring.alert_webhook",
                        expected="Teams webhook URL",
                        actual="Not specified",
                    )
                )
            elif not alert_webhook.startswith("https://outlook.office.com/webhook"):
                results.append(
                    ValidationResult(
                        rule_name="monitoring_alert_url",
                        severity=ValidationSeverity.WARNING,
                        message="Alert webhook is not a Teams URL",
                        field="monitoring.alert_webhook",
                        expected="https://outlook.office.com/webhook/*",
                        actual=alert_webhook,
                    )
                )

            error_threshold = monitoring_config.get("error_threshold_percent", 0)
            if error_threshold < 1:
                results.append(
                    ValidationResult(
                        rule_name="monitoring_error_threshold_low",
                        severity=ValidationSeverity.INFO,
                        message=f"Error threshold very strict: {error_threshold}%",
                        field="monitoring.error_threshold_percent",
                        expected="1-5%",
                        actual=f"{error_threshold}%",
                    )
                )
            elif error_threshold > 10:
                results.append(
                    ValidationResult(
                        rule_name="monitoring_error_threshold_high",
                        severity=ValidationSeverity.WARNING,
                        message=f"Error threshold too permissive: {error_threshold}%",
                        field="monitoring.error_threshold_percent",
                        expected="1-5%",
                        actual=f"{error_threshold}%",
                    )
                )

        return results

    def validate_azure_keyvault_config(
        self, azure_config: Dict
    ) -> List[ValidationResult]:
        """Validate Azure Key Vault configuration"""
        results = []

        vault_name = azure_config.get("vault_name")
        if not vault_name:
            results.append(
                ValidationResult(
                    rule_name="keyvault_name_missing",
                    severity=ValidationSeverity.ERROR,
                    message="Azure Key Vault name not specified",
                    field="azure_key_vault.vault_name",
                    expected="koreconfigsa",
                    actual="Not specified",
                )
            )
        elif vault_name != "koreconfigsa":
            results.append(
                ValidationResult(
                    rule_name="keyvault_name_nonstandard",
                    severity=ValidationSeverity.WARNING,
                    message=f"Non-standard Key Vault name: {vault_name}",
                    field="azure_key_vault.vault_name",
                    expected="koreconfigsa",
                    actual=vault_name,
                )
            )

        if not azure_config.get("enabled"):
            results.append(
                ValidationResult(
                    rule_name="keyvault_disabled",
                    severity=ValidationSeverity.ERROR,
                    message="Azure Key Vault integration is disabled",
                    field="azure_key_vault.enabled",
                    expected="true",
                    actual="false",
                )
            )

        return results

    def validate_environment_config(
        self, env_config: Dict, environment: str
    ) -> List[ValidationResult]:
        """Validate complete environment configuration"""
        results = []

        endpoint = env_config.get("endpoint", "")
        results.extend(self.validate_endpoint_url(endpoint))

        events = env_config.get("webhook_events", [])
        results.extend(self.validate_webhook_events(events))

        strategy = env_config.get("deployment_strategy", "")
        results.extend(self.validate_deployment_strategy(strategy, env_config))

        rate_limit = env_config.get("rate_limit", {})
        results.extend(self.validate_rate_limiting(rate_limit))

        monitoring = env_config.get("monitoring", {})
        results.extend(self.validate_monitoring_config(monitoring, environment))

        return results

    def validate_complete_config(self, config_path: str) -> Dict:
        """Validate complete configuration file"""
        try:
            with open(config_path, "r") as f:
                config = json.load(f)
        except Exception as e:
            return {
                "valid": False,
                "errors": [f"Failed to load configuration: {e}"],
                "warnings": [],
                "info": [],
            }

        stripe_config = config.get("stripe_korevault_integration", {})

        azure_config = stripe_config.get("azure_key_vault", {})
        results = self.validate_azure_keyvault_config(azure_config)

        environments = stripe_config.get("environments", {})
        for env_name, env_config in environments.items():
            if env_config.get("enabled", True):
                env_results = self.validate_environment_config(env_config, env_name)
                results.extend(env_results)

        errors = [r for r in results if r.severity == ValidationSeverity.ERROR]
        warnings = [r for r in results if r.severity == ValidationSeverity.WARNING]
        info = [r for r in results if r.severity == ValidationSeverity.INFO]

        return {
            "valid": len(errors) == 0,
            "total_checks": len(results),
            "errors": [
                {
                    "rule": r.rule_name,
                    "message": r.message,
                    "field": r.field,
                    "expected": r.expected,
                    "actual": r.actual,
                }
                for r in errors
            ],
            "warnings": [
                {"rule": r.rule_name, "message": r.message, "field": r.field}
                for r in warnings
            ],
            "info": [{"rule": r.rule_name, "message": r.message} for r in info],
        }


def main():
    """Validate configuration file"""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python stripe_webhook_validator.py <config_file>")
        sys.exit(1)

    config_path = sys.argv[1]

    validator = WebhookValidator()
    result = validator.validate_complete_config(config_path)

    print(f"\n{'='*80}")
    print("Stripe Webhook Configuration Validation Report")
    print(f"{'='*80}\n")

    print(f"Configuration File: {config_path}")
    print(f"Total Checks: {result['total_checks']}")
    print(f"Status: {'✅ VALID' if result['valid'] else '❌ INVALID'}\n")

    if result["errors"]:
        print(f"❌ Errors ({len(result['errors'])}):")
        for error in result["errors"]:
            print(f"   • {error['message']}")
            if error.get("field"):
                print(f"     Field: {error['field']}")
            if error.get("expected"):
                print(f"     Expected: {error['expected']}, Actual: {error['actual']}")
        print()

    if result["warnings"]:
        print(f"⚠️  Warnings ({len(result['warnings'])}):")
        for warning in result["warnings"]:
            print(f"   • {warning['message']}")
            if warning.get("field"):
                print(f"     Field: {warning['field']}")
        print()

    if result["info"]:
        print(f"ℹ️  Info ({len(result['info'])}):")
        for info in result["info"]:
            print(f"   • {info['message']}")
        print()

    sys.exit(0 if result["valid"] else 1)


if __name__ == "__main__":
    main()
