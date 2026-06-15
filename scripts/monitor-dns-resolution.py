#!/usr/bin/env python3
"""
KoreNet DNS Resolution Monitor
Comprehensive DNS monitoring for all KoreNet subdomains
"""
import socket
import subprocess
import json
import time
from datetime import datetime
from typing import Dict, List, Tuple, Optional

KORENET_SUBDOMAINS = [
    "api.korenet.cloud",
    "hooks.korenet.cloud",
    "vault.korenet.cloud",
    "admin.korenet.cloud",
    "monitor.korenet.cloud",
    "globalmesh.korenet.cloud",
    "btc.korenet.cloud",
    "ledger.korenet.cloud",
    "korenow.korenet.cloud",
    "cryptohost.korenet.cloud",
    "payments.korenet.cloud",
    "control.korenet.cloud",
    "command.korenet.cloud",
    "stripe.korenet.cloud",
    "koretreasury.korenet.cloud",
    "openbanking.korenet.cloud",
    "settlement.korenet.cloud",
    "auth.korenet.cloud",
    "korevault.korenet.cloud",
]

EXPECTED_IP = "4.236.240.87"

DNS_SERVERS = [
    ("System Default", None),
    ("Google DNS", "8.8.8.8"),
    ("Cloudflare DNS", "1.1.1.1"),
    ("Quad9 DNS", "9.9.9.9"),
]


def test_dns_resolution(
    domain: str, dns_server: Optional[str] = None
) -> Tuple[bool, str]:
    """Test DNS resolution for a domain using specified DNS server"""
    try:
        if dns_server:
            result = subprocess.run(
                ["nslookup", domain, dns_server],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0 and "Address:" in result.stdout:
                lines = result.stdout.split("\n")
                for line in lines:
                    if "Address:" in line and not line.startswith("Server:"):
                        ip = line.split("Address:")[-1].strip()
                        if ip and ip != dns_server:
                            return True, ip
            return False, "NXDOMAIN"
        else:
            ip = socket.gethostbyname(domain)
            return True, ip
    except (socket.gaierror, subprocess.TimeoutExpired, subprocess.CalledProcessError):
        return False, "NXDOMAIN"
    except Exception as e:
        return False, f"ERROR: {str(e)}"


def test_all_subdomains() -> Dict:
    """Test DNS resolution for all KoreNet subdomains"""
    results = {
        "timestamp": datetime.now().isoformat(),
        "expected_ip": EXPECTED_IP,
        "subdomains": {},
        "summary": {
            "total": len(KORENET_SUBDOMAINS),
            "working": 0,
            "missing": 0,
            "errors": 0,
        },
    }

    for subdomain in KORENET_SUBDOMAINS:
        subdomain_results = {}

        for dns_name, dns_server in DNS_SERVERS:
            success, ip = test_dns_resolution(subdomain, dns_server)
            subdomain_results[dns_name] = {
                "success": success,
                "ip": ip,
                "correct_ip": ip == EXPECTED_IP if success else False,
            }

        system_result = subdomain_results["System Default"]
        if system_result["success"]:
            if system_result["correct_ip"]:
                status = "WORKING"
                results["summary"]["working"] += 1
            else:
                status = "WRONG_IP"
                results["summary"]["errors"] += 1
        else:
            status = "MISSING"
            results["summary"]["missing"] += 1

        results["subdomains"][subdomain] = {
            "status": status,
            "dns_servers": subdomain_results,
        }

    return results


def generate_godaddy_dns_guide(results: Dict) -> str:
    """Generate GoDaddy DNS configuration guide"""
    missing_domains = []
    wrong_ip_domains = []

    for domain, data in results["subdomains"].items():
        if data["status"] == "MISSING":
            missing_domains.append(domain)
        elif data["status"] == "WRONG_IP":
            wrong_ip_domains.append(domain)

    guide = f"""

Add the following A records in GoDaddy DNS management:

"""

    for domain in missing_domains:
        subdomain = domain.replace(".korenet.cloud", "")
        guide += f"- **{subdomain}** → {EXPECTED_IP}\n"

    if wrong_ip_domains:
        guide += f"\n## Incorrect IP Address ({len(wrong_ip_domains)} domains)\nUpdate the following A records to point to {EXPECTED_IP}:\n\n"
        for domain in wrong_ip_domains:
            subdomain = domain.replace(".korenet.cloud", "")
            current_ip = results["subdomains"][domain]["dns_servers"]["System Default"][
                "ip"
            ]
            guide += f"- **{subdomain}** → {EXPECTED_IP} (currently: {current_ip})\n"

    guide += f"""

1. Log in to GoDaddy account
2. Go to "My Products" → "DNS" → "Manage DNS" for korenet.cloud
3. Click "Add" to create new A record
4. Set:
   - Type: A
   - Name: [subdomain name]
   - Value: {EXPECTED_IP}
   - TTL: 600 (10 minutes)
5. Save changes
6. Wait 10-60 minutes for DNS propagation

```bash
"""

    for domain in missing_domains + wrong_ip_domains:
        guide += f"dig +short {domain}\n"

    guide += "```\n\nAll should return: " + EXPECTED_IP

    return guide


def print_summary_report(results: Dict):
    """Print a formatted summary report"""
    print("=" * 60)
    print("🔍 KoreNet DNS Resolution Status Report")
    print("=" * 60)
    print(f"📅 Timestamp: {results['timestamp']}")
    print(f"🎯 Expected IP: {results['expected_ip']}")
    print(f"📊 Total Subdomains: {results['summary']['total']}")
    print(f"✅ Working: {results['summary']['working']}")
    print(f"❌ Missing: {results['summary']['missing']}")
    print(f"⚠️  Errors: {results['summary']['errors']}")
    print()

    working_domains = [
        d for d, data in results["subdomains"].items() if data["status"] == "WORKING"
    ]
    if working_domains:
        print("✅ WORKING DNS Records:")
        for domain in working_domains:
            ip = results["subdomains"][domain]["dns_servers"]["System Default"]["ip"]
            print(f"   {domain} → {ip}")
        print()

    missing_domains = [
        d for d, data in results["subdomains"].items() if data["status"] == "MISSING"
    ]
    if missing_domains:
        print("❌ MISSING DNS Records:")
        for domain in missing_domains:
            print(f"   {domain} → NXDOMAIN")
        print()

    wrong_ip_domains = [
        d for d, data in results["subdomains"].items() if data["status"] == "WRONG_IP"
    ]
    if wrong_ip_domains:
        print("⚠️  WRONG IP Address:")
        for domain in wrong_ip_domains:
            ip = results["subdomains"][domain]["dns_servers"]["System Default"]["ip"]
            print(f"   {domain} → {ip} (should be {results['expected_ip']})")
        print()


def main():
    """Main function"""
    print("🚀 Starting KoreNet DNS Resolution Monitor...")

    results = test_all_subdomains()

    print_summary_report(results)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"korenet_dns_status_{timestamp}.json"
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)
    print(f"📄 Detailed results saved to: {results_file}")

    if results["summary"]["missing"] > 0 or results["summary"]["errors"] > 0:
        guide = generate_godaddy_dns_guide(results)
        guide_file = f"godaddy_dns_guide_{timestamp}.md"
        with open(guide_file, "w") as f:
            f.write(guide)
        print(f"📋 GoDaddy DNS guide saved to: {guide_file}")
        print()
        print("🔧 NEXT STEPS:")
        print("1. Review the GoDaddy DNS guide")
        print("2. Add missing DNS A records in GoDaddy")
        print("3. Wait 10-60 minutes for DNS propagation")
        print("4. Re-run this script to verify changes")
    else:
        print("🎉 All DNS records are working correctly!")

    return results


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n🛑 Monitoring stopped by user")
    except Exception as e:
        print(f"\n❌ Monitor error: {e}")
