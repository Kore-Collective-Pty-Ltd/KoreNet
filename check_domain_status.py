#!/usr/bin/env python3

import datetime
from datetime import timezone
import json
import socket
from typing import Any, Dict, List

import requests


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


def check_domain_connectivity(domain: str, use_https: bool = True) -> Dict[str, Any]:
    """Check if domain is accessible via HTTP/HTTPS"""
    protocol = "https" if use_https else "http"
    url = f"{protocol}://{domain}"

    try:
        # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
        response = requests.get(url, timeout=10, verify=True)
        return {
            "domain": domain,
            "url": url,
            "accessible": True,
            "status_code": response.status_code,
            "response_time_ms": round(response.elapsed.total_seconds() * 1000, 2),
            "error": None,
        }
    except requests.exceptions.RequestException as e:
        return {
            "domain": domain,
            "url": url,
            "accessible": False,
            "status_code": None,
            "response_time_ms": None,
            "error": str(e),
        }


def main():
    print("ðŸŒ KoreNet Domain Status Checker")
    print("=" * 50)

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
        "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
        "total_domains": len(domains),
        "domain_status": [],
        "summary": {
            "resolving": 0,
            "accessible_https": 0,
            "accessible_http": 0,
            "failed": 0,
        },
    }

    for domain in domains:
        print(f"\nðŸ” Checking {domain}...")

        dns_result = check_domain_resolution(domain)

        https_result = check_domain_connectivity(domain, use_https=True)

        http_result = None
        if not https_result["accessible"]:
            http_result = check_domain_connectivity(domain, use_https=False)

        domain_status = {
            "domain": domain,
            "dns_resolution": dns_result,
            "https_connectivity": https_result,
            "http_connectivity": http_result,
        }

        results["domain_status"].append(domain_status)

        if dns_result["resolves"]:
            results["summary"]["resolving"] += 1

        if https_result["accessible"]:
            results["summary"]["accessible_https"] += 1
        elif http_result and http_result["accessible"]:
            results["summary"]["accessible_http"] += 1
        else:
            results["summary"]["failed"] += 1

        status_icon = "âœ…" if dns_result["resolves"] else "âŒ"
        connectivity_icon = (
            "ðŸŸ¢"
            if https_result["accessible"]
            else ("ðŸŸ¡" if http_result and http_result["accessible"] else "ðŸ”´")
        )

        print(
            f"  {status_icon} DNS: {dns_result['ip_address'] if dns_result['resolves'] else 'FAILED'}"
        )
        print(
            f"  {connectivity_icon} Connectivity: {https_result['status_code'] if https_result['accessible'] else 'FAILED'}"
        )

    timestamp = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"domain_status_report_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nðŸ“Š Domain Status Summary")
    print("=" * 30)
    print(
        f"Total Domains: {results['summary']['resolving']}/{results['total_domains']} resolving"
    )
    print(f"HTTPS Accessible: {results['summary']['accessible_https']}")
    print(f"HTTP Accessible: {results['summary']['accessible_http']}")
    print(f"Failed: {results['summary']['failed']}")
    print(f"\nðŸ“„ Full report saved to: {filename}")

    failed_domains = []
    for status in results["domain_status"]:
        if (
            not status["dns_resolution"]["resolves"]
            or not status["https_connectivity"]["accessible"]
        ):
            failed_domains.append(status["domain"])

    if failed_domains:
        print(f"\nðŸ”§ Domains requiring repair ({len(failed_domains)}):")
        for domain in failed_domains:
            print(f"  - {domain}")
    else:
        print(f"\nðŸŽ‰ All domains are operational!")


if __name__ == "__main__":
    main()
