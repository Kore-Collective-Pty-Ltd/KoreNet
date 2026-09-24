#!/usr/bin/env python3

import socket
import json
import datetime
from typing import Dict, List, Any


def check_domain_resolution(domain: str) -> Dict[str, Any]:
    """Check if domain resolves to an IP address"""
    try:
        ip = socket.gethostbyname(domain)
        return {"domain": domain, "resolves": True, "ip_address": ip, "error": None}
    except socket.gaierror as e:
        return {
            "domain": domain,
            "resolves": False,
            "ip_address": None,
            "error": str(e),
        }


def main():
    print("🌐 KoreNet DNS Resolution Verification (DNS Only)")
    print("=" * 60)

    domains = [
        "api.korenet.cloud",
        "hooks.korenet.cloud",
        "openbanking.korenet.cloud",
        "settlement.korenet.cloud",
        "onboarding.korenet.cloud",
        "lick.korenet.cloud",
        "pulse.korenet.cloud",
        "ids.korenet.cloud",
        "id.korenet.cloud",
        "values.korenet.cloud",
        "rrr.korenet.cloud",
        "sahara.korenet.cloud",
        "control.korenet.cloud",
        "admin.korenet.cloud",
        "vault.korenet.cloud",
        "payments.korenet.cloud",
        "command.korenet.cloud",
        "koreTreasury.korenet.cloud",
        "watchdog.korenet.cloud",
        "doctor.korenet.cloud",
        "ledger.korenet.cloud",
        "verify.korenet.cloud",
        "sentinel.korenet.cloud",
        "sentinelapi.korenet.cloud",
        "sentinelmobile.korenet.cloud",
        "explorer.korenet.cloud",
        "audit.korenet.cloud",
        "bond.korenet.cloud",
        "crypto.korenet.cloud",
        "one.korenet.cloud",
        "monitor.korenet.cloud",
        "auth.korenet.cloud",
        "chain.korenet.cloud",
        "benjii.korenet.cloud",
        "api.korecollective.co.za",
    ]

    results = {
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "total_domains": len(domains),
        "domain_status": [],
        "summary": {"resolving": 0, "failed": 0, "ip_addresses": {}},
    }

    for domain in domains:
        print(f"🔍 Checking {domain}...")

        dns_result = check_domain_resolution(domain)
        results["domain_status"].append(dns_result)

        if dns_result["resolves"]:
            results["summary"]["resolving"] += 1
            ip = dns_result["ip_address"]
            if ip not in results["summary"]["ip_addresses"]:
                results["summary"]["ip_addresses"][ip] = []
            results["summary"]["ip_addresses"][ip].append(domain)
        else:
            results["summary"]["failed"] += 1

        status_icon = "✅" if dns_result["resolves"] else "❌"
        print(
            f"  {status_icon} DNS: {dns_result['ip_address'] if dns_result['resolves'] else 'FAILED'}"
        )

    timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"dns_resolution_verification_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n📊 DNS Resolution Summary")
    print("=" * 40)
    print(
        f"Total Domains: {results['summary']['resolving']}/{results['total_domains']} resolving"
    )
    print(f"Failed: {results['summary']['failed']}")

    print(f"\n📍 IP Address Distribution:")
    for ip, domains_list in results["summary"]["ip_addresses"].items():
        print(f"  {ip}: {len(domains_list)} domains")
        for domain in domains_list[:5]:  # Show first 5 domains
            print(f"    - {domain}")
        if len(domains_list) > 5:
            print(f"    ... and {len(domains_list) - 5} more")

    print(f"\n📄 Full report saved to: {filename}")

    if results["summary"]["failed"] == 0:
        print(
            f"\n🎉 SUCCESS: All {results['total_domains']} domains are resolving correctly!"
        )
        print("✅ Domain repair completed successfully!")
    else:
        failed_domains = [
            status["domain"]
            for status in results["domain_status"]
            if not status["resolves"]
        ]
        print(f"\n⚠️ {len(failed_domains)} domains still failing:")
        for domain in failed_domains:
            print(f"  - {domain}")


if __name__ == "__main__":
    main()
