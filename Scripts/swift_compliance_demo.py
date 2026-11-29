#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""
SWIFT Compliance Demonstration Script
For SWIFT Head of Technical Meeting - 2024-01-15

This script demonstrates KoreNet's comprehensive SWIFT compliance capabilities
including ISO 20022 support, CSP attestation, API compliance, and gPI integration.
"""

import os
import sys
import json
import time
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
API_TOKEN = os.getenv("KORENET_API_TOKEN")


class SwiftComplianceDemo:
    def __init__(self):
        self.base_url = API_BASE_URL
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_TOKEN}" if API_TOKEN else "",
        }
        self.results = []

    def print_header(self, title: str):
        """Print formatted section header"""
        print("\n" + "=" * 80)
        print(f"  {title}")
        print("=" * 80 + "\n")

    def print_result(self, label: str, value: Any, indent: int = 0):
        """Print formatted result"""
        prefix = "  " * indent
        if isinstance(value, bool):
            value_str = "✓ PASSED" if value else "✗ FAILED"
        elif isinstance(value, dict):
            value_str = json.dumps(value, indent=2)
        elif isinstance(value, list):
            value_str = ", ".join(str(v) for v in value)
        else:
            value_str = str(value)

        print(f"{prefix}{label}: {value_str}")

    def demo_compliance_status(self):
        """Demonstrate current compliance status"""
        self.print_header("1. CURRENT COMPLIANCE STATUS")

        try:
            response = requests.get(
                f"{self.base_url}/swift/compliance/status",
                headers=self.headers,
                timeout=30,
            )
            response.raise_for_status()

            status = response.json()

            self.print_result("Timestamp", status.get("timestamp"))
            self.print_result("SWIFT Version", status.get("version"))
            self.print_result("Compliance Level", status.get("complianceLevel"))

            print("\n  Supported Message Types:")
            for msg_type in status.get("messageTypes", []):
                self.print_result("", msg_type, indent=1)

            print("\n  Feature Compliance:")
            features = status.get("features", {})
            for feature, compliance in features.items():
                self.print_result(feature, compliance, indent=1)

            print("\n  Performance Metrics:")
            performance = status.get("performance", {})
            for metric, value in performance.items():
                self.print_result(metric, value, indent=1)

            self.print_result("\nActive Agreements", status.get("activeAgreements"))
            self.print_result("Missing Agreements", status.get("missingAgreements"))
            self.print_result(
                "Critical Missing", status.get("criticalMissingAgreements")
            )

            self.results.append({"test": "Compliance Status", "status": "UNVERIFIED"})
            return True

        except Exception as e:
            print(f"✗ Error: {str(e)}")
            self.results.append(
                {"test": "Compliance Status", "status": "FAILED", "error": str(e)}
            )
            return False

    def demo_message_validation(self):
        """Demonstrate ISO 20022 message validation"""
        self.print_header("2. ISO 20022 MESSAGE VALIDATION")

        test_message = {
            "requestId": f"DEMO-{int(time.time())}",
            "messageType": "pacs.008.001.08",
            "institutionId": "KORENETVXXX",
            "messageData": {
                "amount": 1000000.00,
                "currency": "USD",
                "debtorBIC": "KORENETVXXX",
                "creditorBIC": "CITIUS33XXX",
                "debtorName": "KoreNet Payment Gateway",
                "creditorName": "Citibank N.A.",
                "remittanceInformation": "Payment for services rendered",
            },
        }

        print("  Test Message:")
        print(json.dumps(test_message, indent=4))

        try:
            response = requests.post(
                f"{self.base_url}/swift/compliance/validate",
                headers=self.headers,
                json=test_message,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()

            print(f"\n  Validation Result:")
            self.print_result("Request ID", result.get("requestId"), indent=1)
            self.print_result("Timestamp", result.get("timestamp"), indent=1)
            self.print_result("Is Compliant", result.get("isCompliant"), indent=1)
            self.print_result(
                "Compliance Level", result.get("complianceLevel"), indent=1
            )

            print("\n  Validation Results:")
            for validation in result.get("validationResults", []):
                print(f"\n    {validation.get('category')}:")
                self.print_result("Status", validation.get("status"), indent=2)
                self.print_result("Message", validation.get("message"), indent=2)

            self.results.append({"test": "Message Validation", "status": "UNVERIFIED"})
            return True

        except Exception as e:
            print(f"✗ Error: {str(e)}")
            self.results.append(
                {"test": "Message Validation", "status": "FAILED", "error": str(e)}
            )
            return False

    def demo_csp_attestation(self):
        """Demonstrate CSP attestation validation"""
        self.print_header("3. SWIFT CSP ATTESTATION")

        institution_id = "KORENETVXXX"

        try:
            response = requests.get(
                f"{self.base_url}/swift/compliance/csp-attestation/{institution_id}",
                headers=self.headers,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()

            self.print_result("Institution ID", result.get("institutionId"))
            self.print_result("Attestation Status", result.get("attestationStatus"))
            self.print_result("Timestamp", result.get("timestamp"))

            print("\n  Security Controls:")
            for control in result.get("securityControls", []):
                print(
                    f"\n    {control.get('controlId')} - {control.get('controlName')}:"
                )
                self.print_result("Status", control.get("status"), indent=2)
                self.print_result("Evidence", control.get("evidence"), indent=2)

            self.results.append({"test": "CSP Attestation", "status": "UNVERIFIED"})
            return True

        except Exception as e:
            print(f"✗ Error: {str(e)}")
            self.results.append(
                {"test": "CSP Attestation", "status": "FAILED", "error": str(e)}
            )
            return False

    def demo_api_compliance(self):
        """Demonstrate API compliance certification"""
        self.print_header("4. API COMPLIANCE CERTIFICATION")

        api_version = "2.0"

        try:
            response = requests.get(
                f"{self.base_url}/swift/compliance/api-compliance/{api_version}",
                headers=self.headers,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()

            self.print_result("API Version", result.get("apiVersion"))
            self.print_result("Certification Status", result.get("certificationStatus"))
            self.print_result("Timestamp", result.get("timestamp"))

            print("\n  Technical Requirements:")
            for requirement in result.get("technicalRequirements", []):
                print(
                    f"\n    {requirement.get('requirementId')} - {requirement.get('requirementName')}:"
                )
                self.print_result("Status", requirement.get("status"), indent=2)
                self.print_result("Metrics", requirement.get("metrics"), indent=2)

            self.results.append({"test": "API Compliance", "status": "UNVERIFIED"})
            return True

        except Exception as e:
            print(f"✗ Error: {str(e)}")
            self.results.append(
                {"test": "API Compliance", "status": "FAILED", "error": str(e)}
            )
            return False

    def demo_gpi_compliance(self):
        """Demonstrate SWIFT gPI compliance"""
        self.print_header("5. SWIFT gPI COMPLIANCE")

        transaction_id = f"UETR-{int(time.time())}"

        try:
            response = requests.get(
                f"{self.base_url}/swift/compliance/gpi-compliance/{transaction_id}",
                headers=self.headers,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()

            self.print_result("Transaction ID", result.get("transactionId"))
            self.print_result("gPI Status", result.get("gpiStatus"))
            self.print_result("Timestamp", result.get("timestamp"))

            print("\n  gPI Features:")
            for feature in result.get("features", []):
                print(
                    f"\n    {feature.get('featureId')} - {feature.get('featureName')}:"
                )
                self.print_result("Status", feature.get("status"), indent=2)
                self.print_result("Description", feature.get("description"), indent=2)

            self.results.append({"test": "gPI Compliance", "status": "UNVERIFIED"})
            return True

        except Exception as e:
            print(f"✗ Error: {str(e)}")
            self.results.append(
                {"test": "gPI Compliance", "status": "FAILED", "error": str(e)}
            )
            return False

    def demo_performance_metrics(self):
        """Demonstrate performance metrics"""
        self.print_header("6. PERFORMANCE METRICS")

        try:
            response = requests.get(
                f"{self.base_url}/swift/compliance/metrics",
                headers=self.headers,
                timeout=30,
            )
            response.raise_for_status()

            metrics = response.json()

            self.print_result("Timestamp", metrics.get("timestamp"))
            self.print_result("Processing Speed", metrics.get("processingSpeed"))
            self.print_result("Availability", metrics.get("availability"))
            self.print_result("Security Score", metrics.get("securityScore"))
            self.print_result("Compliance Score", metrics.get("complianceScore"))

            print("\n  Message Processing:")
            self.print_result(
                "Total Messages Processed",
                metrics.get("totalMessagesProcessed"),
                indent=1,
            )
            self.print_result(
                "Average Processing Time",
                f"{metrics.get('averageProcessingTime')}ms",
                indent=1,
            )
            self.print_result(
                "Success Rate", f"{metrics.get('successRate')}%", indent=1
            )
            self.print_result(
                "Compliance Violations", metrics.get("complianceViolations"), indent=1
            )

            print("\n  Supported Message Types:")
            for msg_type in metrics.get("messageTypes", []):
                self.print_result("", msg_type, indent=1)

            self.results.append({"test": "Performance Metrics", "status": "UNVERIFIED"})
            return True

        except Exception as e:
            print(f"✗ Error: {str(e)}")
            self.results.append(
                {"test": "Performance Metrics", "status": "FAILED", "error": str(e)}
            )
            return False

    def print_summary(self):
        """Print demonstration summary"""
        self.print_header("DEMONSTRATION SUMMARY")

        passed = sum(1 for r in self.results if r["status"] == "PASSED")
        failed = sum(1 for r in self.results if r["status"] == "FAILED")
        total = len(self.results)

        print(f"  Total Tests: {total}")
        print(f"  Passed: {passed}")
        print(f"  Failed: {failed}")
        print(f"  Success Rate: {(passed/total*100):.1f}%")

        print("\n  Test Results:")
        for result in self.results:
            status_icon = "✓" if result["status"] == "PASSED" else "✗"
            print(f"    {status_icon} {result['test']}: {result['status']}")
            if "error" in result:
                print(f"      Error: {result['error']}")

        print("\n" + "=" * 80)
        print(f"  Demonstration completed at {datetime.now(timezone.utc).isoformat()}Z")
        print("=" * 80 + "\n")

    def run_full_demo(self):
        """Run complete demonstration"""
        print("\n" + "=" * 80)
        print("  KORENET SWIFT COMPLIANCE DEMONSTRATION")
        print("  For SWIFT Head of Technical Meeting")
        print("  Date: 2024-01-15")
        print("=" * 80)

        self.demo_compliance_status()
        time.sleep(1)

        self.demo_message_validation()
        time.sleep(1)

        self.demo_csp_attestation()
        time.sleep(1)

        self.demo_api_compliance()
        time.sleep(1)

        self.demo_gpi_compliance()
        time.sleep(1)

        self.demo_performance_metrics()
        time.sleep(1)

        self.print_summary()


def main():
    """Main entry point"""
    demo = SwiftComplianceDemo()

    try:
        demo.run_full_demo()
        return 0
    except KeyboardInterrupt:
        print("\n\nDemonstration interrupted by user.")
        return 1
    except Exception as e:
        print(f"\n\nFatal error: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
