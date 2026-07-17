#!/usr/bin/env python3
"""
KoreNet Ingress Status Verification Script
Checks DNS resolution and ingress connectivity for all korenet.cloud subdomains
"""

import requests
import socket
import json
from datetime import datetime, timezone
import subprocess

INGRESS_IP = "4.236.240.87"
KORENET_DOMAINS = [
    "api.korenet.cloud",
    "vault.korenet.cloud",
    "admin.korenet.cloud",
    "monitor.korenet.cloud",
    "settlement.korenet.cloud",
    "openbanking.korenet.cloud",
    "hooks.korenet.cloud",
    "control.korenet.cloud",
    "command.korenet.cloud",
    "payments.korenet.cloud",
    "auth.korenet.cloud",
]


def check_dns_resolution(domain):
    """Check if domain resolves to correct IP"""
    try:
        ip = socket.gethostbyname(domain)
        return {"domain": domain, "resolved_ip": ip, "correct": ip == INGRESS_IP}
    except socket.gaierror:
        return {
            "domain": domain,
            "resolved_ip": None,
            "correct": False,
            "error": "DNS resolution failed",
        }


def check_https_connectivity(domain):
    """Check HTTPS connectivity to domain"""
    try:
        response = requests.get(f"https://{domain}", timeout=10, verify=True)
        return {
            "domain": domain,
            "status_code": response.status_code,
            "accessible": response.status_code < 500,
            "server": response.headers.get("Server", "Unknown"),
        }
    except requests.RequestException as e:
        return {"domain": domain, "accessible": False, "error": str(e)}


def main():
    print("🔍 KoreNet Ingress Status Verification")
    print("=" * 50)

    results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "expected_ingress_ip": INGRESS_IP,
        "dns_results": [],
        "connectivity_results": [],
        "summary": {},
    }

    print("\n📡 DNS Resolution Check:")
    for domain in KORENET_DOMAINS:
        dns_result = check_dns_resolution(domain)
        results["dns_results"].append(dns_result)

        status = "✅" if dns_result["correct"] else "❌"
        ip = dns_result.get("resolved_ip", "FAILED")
        print(f"  {status} {domain} → {ip}")

    print("\n🌐 HTTPS Connectivity Check:")
    for domain in KORENET_DOMAINS:
        conn_result = check_https_connectivity(domain)
        results["connectivity_results"].append(conn_result)

        if conn_result["accessible"]:
            print(f"  ✅ {domain} → {conn_result['status_code']}")
        else:
            print(f"  ❌ {domain} → FAILED")

    dns_working = sum(1 for r in results["dns_results"] if r["correct"])
    conn_working = sum(1 for r in results["connectivity_results"] if r["accessible"])

    results["summary"] = {
        "dns_working": dns_working,
        "dns_total": len(KORENET_DOMAINS),
        "connectivity_working": conn_working,
        "connectivity_total": len(KORENET_DOMAINS),
        "overall_status": (
            "HEALTHY"
            if dns_working == len(KORENET_DOMAINS) and conn_working > 0
            else "DEGRADED"
        ),
    }

    print(f"\n📊 Summary:")
    print(f"  DNS Resolution: {dns_working}/{len(KORENET_DOMAINS)} working")
    print(f"  HTTPS Connectivity: {conn_working}/{len(KORENET_DOMAINS)} working")
    print(f"  Overall Status: {results['summary']['overall_status']}")

    filename = f"ingress_verification_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n💾 Results saved to: {filename}")


if __name__ == "__main__":
    main()
