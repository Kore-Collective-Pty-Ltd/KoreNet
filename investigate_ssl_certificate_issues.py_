#!/usr/bin/env python3

import subprocess
import json
import datetime
import ssl
import socket
from typing import Dict, List, Any


def check_ssl_certificate(domain: str, port: int = 443) -> Dict[str, Any]:
    """Check SSL certificate for a domain"""
    try:
        context = ssl.create_default_context()
        with socket.create_connection((domain, port), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
                return {
                    "domain": domain,
                    "ssl_working": True,
                    "issuer": cert.get("issuer", []),
                    "subject": cert.get("subject", []),
                    "not_after": cert.get("notAfter"),
                    "error": None,
                }
    except Exception as e:
        return {
            "domain": domain,
            "ssl_working": False,
            "issuer": None,
            "subject": None,
            "not_after": None,
            "error": str(e),
        }


def run_kubectl_command(cmd: List[str]) -> Dict[str, Any]:
    """Run kubectl command and return result"""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "return_code": result.returncode,
        }
    except Exception as e:
        return {"success": False, "stdout": "", "stderr": str(e), "return_code": -1}


def main():
    print("🔍 KoreNet SSL Certificate Investigation")
    print("=" * 50)

    domains = [
        "vault.korenet.cloud",
        "settlement.korenet.cloud",
        "openbanking.korenet.cloud",
        "monitor.korenet.cloud",
        "koretreasury.korenet.cloud",
        "watchdog.korenet.cloud",
        "doctor.korenet.cloud",
        "api.korenet.cloud",
    ]

    results = {
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "ssl_status": [],
        "kubernetes_certificates": {},
        "acme_challenges": {},
        "summary": {
            "ssl_working": 0,
            "ssl_failed": 0,
            "certificates_ready": 0,
            "certificates_failed": 0,
            "active_challenges": 0,
        },
    }

    print("\n🌐 Testing SSL Certificate Connectivity")
    print("-" * 40)

    for domain in domains:
        print(f"🔍 Checking SSL for {domain}...")
        ssl_result = check_ssl_certificate(domain)
        results["ssl_status"].append(ssl_result)

        if ssl_result["ssl_working"]:
            results["summary"]["ssl_working"] += 1
            print(f"  ✅ SSL Working - Issuer: {ssl_result['issuer']}")
        else:
            results["summary"]["ssl_failed"] += 1
            print(f"  ❌ SSL Failed - {ssl_result['error']}")

    print("\n🎫 Checking Kubernetes Certificates")
    print("-" * 40)

    cert_cmd = ["kubectl", "get", "certificates", "-A", "-o", "json"]
    cert_result = run_kubectl_command(cert_cmd)

    if cert_result["success"]:
        try:
            cert_data = json.loads(cert_result["stdout"])
            results["kubernetes_certificates"] = cert_data

            for item in cert_data.get("items", []):
                name = item["metadata"]["name"]
                namespace = item["metadata"]["namespace"]
                ready = (
                    item.get("status", {}).get("conditions", [{}])[-1].get("status")
                    == "True"
                )

                if ready:
                    results["summary"]["certificates_ready"] += 1
                    print(f"  ✅ {namespace}/{name} - Ready")
                else:
                    results["summary"]["certificates_failed"] += 1
                    print(f"  ❌ {namespace}/{name} - Not Ready")

        except json.JSONDecodeError:
            print("  ⚠️ Failed to parse certificate JSON")
    else:
        print(f"  ❌ Failed to get certificates: {cert_result['stderr']}")

    print("\n🎯 Checking ACME Challenges")
    print("-" * 40)

    challenge_cmd = ["kubectl", "get", "challenges", "-A", "-o", "json"]
    challenge_result = run_kubectl_command(challenge_cmd)

    if challenge_result["success"]:
        try:
            challenge_data = json.loads(challenge_result["stdout"])
            results["acme_challenges"] = challenge_data

            challenge_count = len(challenge_data.get("items", []))
            results["summary"]["active_challenges"] = challenge_count

            if challenge_count == 0:
                print("  ✅ No active challenges (good - previous ones were cleared)")
            else:
                print(f"  ⚠️ {challenge_count} active challenges found")
                for item in challenge_data.get("items", []):
                    name = item["metadata"]["name"]
                    namespace = item["metadata"]["namespace"]
                    state = item.get("status", {}).get("state", "unknown")
                    print(f"    - {namespace}/{name}: {state}")

        except json.JSONDecodeError:
            print("  ⚠️ Failed to parse challenge JSON")
    else:
        print(f"  ❌ Failed to get challenges: {challenge_result['stderr']}")

    timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"ssl_certificate_investigation_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n📊 SSL Certificate Investigation Summary")
    print("=" * 50)
    print(f"SSL Working: {results['summary']['ssl_working']}/{len(domains)}")
    print(f"SSL Failed: {results['summary']['ssl_failed']}/{len(domains)}")
    print(f"K8s Certificates Ready: {results['summary']['certificates_ready']}")
    print(f"K8s Certificates Failed: {results['summary']['certificates_failed']}")
    print(f"Active ACME Challenges: {results['summary']['active_challenges']}")

    print(f"\n📄 Detailed report saved to: {filename}")

    if results["summary"]["ssl_working"] == 0:
        print("\n🚨 CRITICAL: No SSL certificates are working")
        print("   This confirms that HTTPS access to production services is blocked")
        print("   Root cause: ACME challenges failing due to pathType incompatibility")
        print("   Next steps: Investigate alternative cert-manager configurations")
    elif results["summary"]["ssl_working"] < len(domains):
        print(
            f"\n⚠️ PARTIAL: Only {results['summary']['ssl_working']}/{len(domains)} SSL certificates working"
        )
        print("   Some services may be accessible while others are not")
    else:
        print(f"\n🎉 SUCCESS: All {len(domains)} SSL certificates are working!")
        print("   Production services should be fully accessible via HTTPS")


if __name__ == "__main__":
    main()
