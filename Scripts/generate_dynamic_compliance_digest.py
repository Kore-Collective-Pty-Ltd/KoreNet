#!/usr/bin/env python3
"""
KoreNet Dynamic Compliance Digest Generator
Integrates with KoreNet API to generate real-time compliance digests
Author: KoreNet Integration Team
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime
from typing import Dict, List, Optional

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class KoreNetComplianceClient:
    def __init__(
        self, api_base_url: Optional[str] = None, jwt_token: Optional[str] = None
    ):
        self.api_base_url = api_base_url or os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api/v1"
        )
        self.jwt_token = jwt_token or os.getenv("KORENET_JWT_TOKEN")

        if not self.jwt_token:
            print(
                "âŒ JWT token required. Set KORENET_JWT_TOKEN environment variable or pass --token"
            )
            sys.exit(1)

        self.headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
        }

        print(f"ðŸ”— Connecting to KoreNet API: {self.api_base_url}")

    def test_connection(self) -> bool:
        """Test API connectivity and authentication"""
        response = requests.get(
            f"{self.api_base_url}/health",
            headers=self.headers,
            verify=True,
            timeout=10,
        )
        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"API health check failed: HTTP {response.status_code} — {response.text[:300]}"
            )
        print("KoreNet API connection successful")
        return True

    def generate_compliance_digest(self, format_type: str = "json") -> Dict:
        """Generate compliance digest from KoreNet API"""
        print(f"Generating compliance digest (format: {format_type})...")

        response = requests.get(
            f"{self.api_base_url}/ComplianceDigest/generate",
            params={"format": format_type},
            headers=self.headers,
            verify=True,
            timeout=30,
        )
        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"ComplianceDigest/generate failed: HTTP {response.status_code} — {response.text[:300]}"
            )
        print("Compliance digest generated successfully")
        return response.json()

    def get_vault_status(self, vault_name: str) -> Dict:
        """Get individual vault status"""
        print(f"Getting status for vault: {vault_name}")

        response = requests.get(
            f"{self.api_base_url}/ComplianceDigest/vault/{vault_name}/status",
            headers=self.headers,
            verify=True,
            timeout=15,
        )
        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"ComplianceDigest/vault/{vault_name}/status failed: HTTP {response.status_code} — {response.text[:300]}"
            )
        return response.json()

    def export_digest(
        self, format_type: str = "json", include_details: bool = True
    ) -> bytes:
        """Export compliance digest as file"""
        print(f"Exporting compliance digest (format: {format_type})...")

        headers = dict(self.headers)
        headers["X-Idempotency-Key"] = str(uuid.uuid4())
        response = requests.post(
            f"{self.api_base_url}/ComplianceDigest/export",
            json={"format": format_type, "includeDetails": include_details},
            headers=headers,
            verify=True,
            timeout=30,
        )
        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"ComplianceDigest/export failed: HTTP {response.status_code} — {response.text[:300]}"
            )
        print("Digest exported successfully")
        return response.content

    def get_compliance_summary(self) -> Dict:
        """Get compliance summary"""
        print("Getting compliance summary...")

        response = requests.get(
            f"{self.api_base_url}/ComplianceDigest/summary",
            headers=self.headers,
            verify=True,
            timeout=15,
        )
        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"ComplianceDigest/summary failed: HTTP {response.status_code} — {response.text[:300]}"
            )
        return response.json()


def print_digest_summary(digest: Dict):
    """Print formatted digest summary"""
    if not digest:
        return

    print("\n" + "=" * 60)
    print("KoreVault Consolidated Compliance Digest")
    print("=" * 60)
    print(f"Generated: {digest['generatedAt']}")
    print(f"Digest ID: {digest['digestId']}")
    print(f"System Status: {digest['systemStatus']}")
    print(f"Master Vault: {digest['masterVaultId']} ({digest['masterVaultBalance']})")

    summary = digest["complianceSummary"]
    print(f"\nVault Summary:")
    print(f"  Total Vaults: {summary['totalVaults']}")
    print(f"  âœ… Synced: {summary['syncedVaults']}")
    print(f"  ðŸŸ¡ Pending Bank ID: {summary['pendingBankId']}")
    print(f"  ðŸ”´ Blocked Signatures: {summary['blockedSignatures']}")
    print(f"  Average Compliance Score: {summary['averageComplianceScore']:.2f}")

    vault_entries = digest["vaultEntries"]
    if vault_entries:
        print(f"\nVault Details:")
        for vault in vault_entries:
            print(f"  {vault['vaultName']}: {vault['statusText']}")
            print(f"    Bank: {vault['bankName']} ({vault['swiftCode']})")
            print(f"    Compliance Score: {vault['complianceScore']:.2f}")
            print(f"    KoreID: {vault['koreId']}")

    next_actions = summary["nextActions"]
    if next_actions:
        print(f"\nRecommended Actions:")
        for action in next_actions:
            print(f"  â€¢ {action}")

    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="KoreNet Dynamic Compliance Digest Generator"
    )
    parser.add_argument("--api-url", help="KoreNet API base URL")
    parser.add_argument("--token", help="JWT authentication token")
    parser.add_argument(
        "--format",
        choices=["json", "text", "csv"],
        default="json",
        help="Output format",
    )
    parser.add_argument("--vault", help="Get status for specific vault")
    parser.add_argument("--export", action="store_true", help="Export digest to file")
    parser.add_argument("--summary-only", action="store_true", help="Show summary only")
    parser.add_argument("--output-file", help="Output file path")
    parser.add_argument(
        "--test-connection", action="store_true", help="Test API connection only"
    )

    args = parser.parse_args()

    client = KoreNetComplianceClient(args.api_url, args.token)

    if args.test_connection:
        client.test_connection()
        print("Connection test successful")
        sys.exit(0)

    client.test_connection()

    if args.vault:
        vault_status = client.get_vault_status(args.vault)
        if vault_status:
            print(json.dumps(vault_status, indent=2))
        sys.exit(0)

    if args.summary_only:
        summary = client.get_compliance_summary()
        if summary:
            print(json.dumps(summary, indent=2))
        sys.exit(0)

    if args.export:
        export_data = client.export_digest(args.format, True)
        if export_data:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = (
                args.output_file
                or f"korevault_compliance_digest_{timestamp}.{args.format}"
            )

            with open(filename, "wb") as f:
                f.write(export_data)

            print(f"ðŸ“„ Digest exported to: {filename}")
        sys.exit(0)

    digest = client.generate_compliance_digest(args.format)
    if digest:
        if args.format == "json":
            if args.output_file:
                with open(args.output_file, "w") as f:
                    json.dump(digest, f, indent=2)
                print(f"ðŸ“„ Digest saved to: {args.output_file}")
            else:
                print_digest_summary(digest)
        else:
            digest_text = digest["digest"]
            if args.output_file:
                with open(args.output_file, "w") as f:
                    f.write(digest_text)
                print(f"ðŸ“„ Digest saved to: {args.output_file}")
            else:
                print(digest_text)


if __name__ == "__main__":
    main()
