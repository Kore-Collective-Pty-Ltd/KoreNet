#!/usr/bin/env python3
"""
KoreNet Dynamic Compliance Digest Generator
Integrates with KoreNet API to generate real-time compliance digests
Author: KoreNet Integration Team
"""

import os
import sys
import json
import requests
import argparse
from datetime import datetime
from typing import Dict, List, Optional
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
        try:
            response = requests.get(
                f"{self.api_base_url}/health",
                headers=self.headers,
                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False,
                timeout=10,
            )

            if response.status_code == 200:
                print("âœ… KoreNet API connection successful")
                return True
            else:
                print(f"âŒ API connection failed: {response.status_code}")
                return False

        except requests.exceptions.RequestException as e:
            print(f"âŒ Connection error: {e}")
            return False

    def generate_compliance_digest(self, format_type: str = "json") -> Optional[Dict]:
        """Generate compliance digest from KoreNet API"""
        try:
            print(f"ðŸ“Š Generating compliance digest (format: {format_type})...")

            response = requests.get(
                f"{self.api_base_url}/ComplianceDigest/generate",
                params={"format": format_type},
                headers=self.headers,
                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False,
                timeout=30,
            )

            if response.status_code == 200:
                print("âœ… Compliance digest generated successfully")
                return response.json()
            else:
                print(f"âŒ Failed to generate digest: {response.status_code}")
                print(f"   Response: {response.text}")
                return None

        except requests.exceptions.RequestException as e:
            print(f"âŒ Request error: {e}")
            return None

    def get_vault_status(self, vault_name: str) -> Optional[Dict]:
        """Get individual vault status"""
        try:
            print(f"ðŸ” Getting status for vault: {vault_name}")

            response = requests.get(
                f"{self.api_base_url}/ComplianceDigest/vault/{vault_name}/status",
                headers=self.headers,
                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False,
                timeout=15,
            )

            if response.status_code == 200:
                return response.json()
            else:
                print(f"âŒ Failed to get vault status: {response.status_code}")
                return None

        except requests.exceptions.RequestException as e:
            print(f"âŒ Request error: {e}")
            return None

    def export_digest(
        self, format_type: str = "json", include_details: bool = True
    ) -> Optional[bytes]:
        """Export compliance digest as file"""
        try:
            print(f"ðŸ“¤ Exporting compliance digest (format: {format_type})...")

            response = requests.post(
                f"{self.api_base_url}/ComplianceDigest/export",
                json={"format": format_type, "includeDetails": include_details},
                headers=self.headers,
                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False,
                timeout=30,
            )

            if response.status_code == 200:
                print("âœ… Digest exported successfully")
                return response.content
            else:
                print(f"âŒ Failed to export digest: {response.status_code}")
                return None

        except requests.exceptions.RequestException as e:
            print(f"âŒ Request error: {e}")
            return None

    def get_compliance_summary(self) -> Optional[Dict]:
        """Get compliance summary"""
        try:
            print("ðŸ“ˆ Getting compliance summary...")

            response = requests.get(
                f"{self.api_base_url}/ComplianceDigest/summary",
                headers=self.headers,
                # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False,
                timeout=15,
            )

            if response.status_code == 200:
                return response.json()
            else:
                print(f"âŒ Failed to get summary: {response.status_code}")
                return None

        except requests.exceptions.RequestException as e:
            print(f"âŒ Request error: {e}")
            return None


def print_digest_summary(digest: Dict):
    """Print formatted digest summary"""
    if not digest:
        return

    print("\n" + "=" * 60)
    print("KoreVault Consolidated Compliance Digest")
    print("=" * 60)
    print(f"Generated: {digest.get('generatedAt', 'Unknown')}")
    print(f"Digest ID: {digest.get('digestId', 'Unknown')}")
    print(f"System Status: {digest.get('systemStatus', 'Unknown')}")
    print(
        f"Master Vault: {digest.get('masterVaultId', 'Unknown')} ({digest.get('masterVaultBalance', 'Unknown')})"
    )

    summary = digest.get("complianceSummary", {})
    print(f"\nVault Summary:")
    print(f"  Total Vaults: {summary.get('totalVaults', 0)}")
    print(f"  âœ… Synced: {summary.get('syncedVaults', 0)}")
    print(f"  ðŸŸ¡ Pending Bank ID: {summary.get('pendingBankId', 0)}")
    print(f"  ðŸ”´ Blocked Signatures: {summary.get('blockedSignatures', 0)}")
    print(f"  Average Compliance Score: {summary.get('averageComplianceScore', 0):.2f}")

    vault_entries = digest.get("vaultEntries", [])
    if vault_entries:
        print(f"\nVault Details:")
        for vault in vault_entries:
            print(
                f"  {vault.get('vaultName', 'Unknown')}: {vault.get('statusText', 'Unknown')}"
            )
            print(
                f"    Bank: {vault.get('bankName', 'Unknown')} ({vault.get('swiftCode', 'Unknown')})"
            )
            print(f"    Compliance Score: {vault.get('complianceScore', 0):.2f}")
            print(f"    KoreID: {vault.get('koreId', 'Unknown')}")

    next_actions = summary.get("nextActions", [])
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
        if client.test_connection():
            print("âœ… Connection test successful")
            sys.exit(0)
        else:
            print("âŒ Connection test failed")
            sys.exit(1)

    if not client.test_connection():
        print("âŒ Cannot connect to KoreNet API")
        sys.exit(1)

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
            digest_text = digest.get("digest", str(digest))
            if args.output_file:
                with open(args.output_file, "w") as f:
                    f.write(digest_text)
                print(f"ðŸ“„ Digest saved to: {args.output_file}")
            else:
                print(digest_text)


if __name__ == "__main__":
    main()
