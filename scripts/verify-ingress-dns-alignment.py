#!/usr/bin/env python3
"""
Verify Ingress DNS Alignment
Checks that all Kubernetes ingress hosts have corresponding DNS records
"""
import subprocess
import json
import sys
from typing import Dict, List, Set


def get_ingress_hosts() -> Set[str]:
    """Get all hosts from Kubernetes ingress resources"""
    try:
        result = subprocess.run(
            ["kubectl", "get", "ingress", "-A", "-o", "json"],
            capture_output=True,
            text=True,
            check=True,
        )

        ingress_data = json.loads(result.stdout)
        hosts = set()

        for item in ingress_data.get("items", []):
            spec = item.get("spec", {})
            rules = spec.get("rules", [])

            for rule in rules:
                host = rule.get("host")
                if host and "korenet.cloud" in host:
                    hosts.add(host)

        return hosts

    except subprocess.CalledProcessError as e:
        print(f"Error getting ingress data: {e}")
        return set()
    except json.JSONDecodeError as e:
        print(f"Error parsing ingress JSON: {e}")
        return set()


def test_dns_resolution(domain: str) -> bool:
    """Test if domain resolves to expected IP"""
    try:
        result = subprocess.run(
            ["dig", "+short", domain], capture_output=True, text=True, timeout=10
        )

        if result.returncode == 0:
            ip = result.stdout.strip()
            return ip == "4.236.240.87"
        return False

    except subprocess.TimeoutExpired:
        return False
    except Exception:
        return False


def main():
    """Main function"""
    print("🔍 Verifying Ingress DNS Alignment for KoreNet")
    print("=" * 50)

    ingress_hosts = get_ingress_hosts()

    if not ingress_hosts:
        print("❌ No ingress hosts found or error accessing cluster")
        sys.exit(1)

    print(f"📋 Found {len(ingress_hosts)} ingress hosts:")
    for host in sorted(ingress_hosts):
        print(f"   - {host}")
    print()

    working_dns = []
    missing_dns = []

    print("🧪 Testing DNS resolution...")
    for host in sorted(ingress_hosts):
        if test_dns_resolution(host):
            working_dns.append(host)
            print(f"   ✅ {host}")
        else:
            missing_dns.append(host)
            print(f"   ❌ {host}")

    print()
    print("📊 Summary:")
    print(f"   Total ingress hosts: {len(ingress_hosts)}")
    print(f"   Working DNS: {len(working_dns)}")
    print(f"   Missing DNS: {len(missing_dns)}")

    if missing_dns:
        print()
        print("🔧 Missing DNS Records (need to be added in GoDaddy):")
        for host in missing_dns:
            subdomain = host.replace(".korenet.cloud", "")
            print(f"   {subdomain} → 4.236.240.87")

        print()
        print("📋 GoDaddy A Record Configuration:")
        for host in missing_dns:
            subdomain = host.replace(".korenet.cloud", "")
            print(f"   Name: {subdomain}, Type: A, Value: 4.236.240.87, TTL: 600")

    else:
        print()
        print("🎉 All ingress hosts have working DNS records!")

    report = {
        "timestamp": subprocess.run(
            ["date", "-Iseconds"], capture_output=True, text=True
        ).stdout.strip(),
        "total_hosts": len(ingress_hosts),
        "working_dns": len(working_dns),
        "missing_dns": len(missing_dns),
        "ingress_hosts": sorted(list(ingress_hosts)),
        "working_hosts": sorted(working_dns),
        "missing_hosts": sorted(missing_dns),
    }

    with open("ingress_dns_alignment_report.json", "w") as f:
        json.dump(report, f, indent=2)

    print(f"\n📄 Report saved to: ingress_dns_alignment_report.json")

    return len(missing_dns) == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
