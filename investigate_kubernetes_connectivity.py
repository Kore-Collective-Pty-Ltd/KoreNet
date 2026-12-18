#!/usr/bin/env python3

import subprocess
import json
import datetime
import socket
from typing import Dict, List, Any


def run_command(cmd: List[str]) -> Dict[str, Any]:
    """Run command and return result"""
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


def test_connectivity(host: str, port: int = 80, timeout: int = 10) -> Dict[str, Any]:
    """Test TCP connectivity to host:port"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()

        return {
            "host": host,
            "port": port,
            "connected": result == 0,
            "error": None if result == 0 else f"Connection failed with code {result}",
        }
    except Exception as e:
        return {"host": host, "port": port, "connected": False, "error": str(e)}


def main():
    print("🔍 KoreNet Kubernetes Connectivity Investigation")
    print("=" * 60)

    results = {
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "connectivity_tests": [],
        "azure_network_config": {},
        "kubernetes_status": {},
        "dns_resolution": {},
        "recommendations": [],
    }

    print("\n🌐 Testing Connectivity to Critical IPs")
    print("-" * 40)

    test_ips = [
        ("51.8.19.83", "DNS Target IP"),
        ("172.214.22.67", "Azure Load Balancer IP"),
    ]

    for ip, description in test_ips:
        print(f"🔍 Testing {description} ({ip})...")

        for port in [80, 443]:
            conn_result = test_connectivity(ip, port, timeout=10)
            results["connectivity_tests"].append(
                {
                    "ip": ip,
                    "description": description,
                    "port": port,
                    "connected": conn_result["connected"],
                    "error": conn_result["error"],
                }
            )

            status_icon = "✅" if conn_result["connected"] else "❌"
            print(
                f"  {status_icon} Port {port}: {'Connected' if conn_result['connected'] else 'Failed'}"
            )
            if conn_result["error"]:
                print(f"    Error: {conn_result['error']}")

    print("\n🔧 Azure Network Security Group Analysis")
    print("-" * 40)

    nsg_cmd = [
        "az",
        "network",
        "nsg",
        "rule",
        "list",
        "--resource-group",
        "MC_korenet_korenet-cluster_australiaeast",
        "--nsg-name",
        "aks-agentpool-30761937-nsg",
        "--output",
        "json",
    ]

    nsg_result = run_command(nsg_cmd)
    if nsg_result["success"]:
        try:
            nsg_rules = json.loads(nsg_result["stdout"])
            results["azure_network_config"]["nsg_rules"] = nsg_rules

            print(f"  ✅ Found {len(nsg_rules)} NSG rules")

            http_rules = [
                rule
                for rule in nsg_rules
                if rule.get("direction") == "Inbound"
                and rule.get("access") == "Allow"
                and (
                    rule.get("destinationPortRange") in ["80", "443", "*"]
                    or "80" in str(rule.get("destinationPortRanges", []))
                    or "443" in str(rule.get("destinationPortRanges", []))
                )
            ]

            if http_rules:
                print(f"  ✅ Found {len(http_rules)} rules allowing HTTP/HTTPS")
                for rule in http_rules:
                    print(
                        f"    - {rule['name']}: {rule.get('destinationPortRange', 'Multiple ports')}"
                    )
            else:
                print("  ❌ No rules found allowing HTTP/HTTPS traffic")
                results["recommendations"].append(
                    "Create NSG rules to allow inbound traffic on ports 80 and 443"
                )

        except json.JSONDecodeError:
            print("  ❌ Failed to parse NSG rules JSON")
    else:
        print(f"  ❌ Failed to get NSG rules: {nsg_result['stderr']}")

    print("\n🎯 Kubernetes Cluster Status")
    print("-" * 40)

    k8s_commands = [
        (["kubectl", "get", "nodes", "-o", "json"], "nodes"),
        (
            [
                "kubectl",
                "get",
                "svc",
                "ingress-nginx-controller",
                "-n",
                "ingress-nginx",
                "-o",
                "json",
            ],
            "ingress_service",
        ),
        (["kubectl", "get", "certificates", "-A", "-o", "json"], "certificates"),
    ]

    for cmd, key in k8s_commands:
        k8s_result = run_command(cmd)
        if k8s_result["success"]:
            try:
                data = json.loads(k8s_result["stdout"])
                results["kubernetes_status"][key] = data

                if key == "nodes":
                    node_count = len(data.get("items", []))
                    ready_nodes = sum(
                        1
                        for item in data.get("items", [])
                        if any(
                            condition.get("type") == "Ready"
                            and condition.get("status") == "True"
                            for condition in item.get("status", {}).get(
                                "conditions", []
                            )
                        )
                    )
                    print(f"  ✅ Kubernetes Nodes: {ready_nodes}/{node_count} ready")

                elif key == "ingress_service":
                    external_ip = (
                        data.get("status", {})
                        .get("loadBalancer", {})
                        .get("ingress", [{}])[0]
                        .get("ip")
                    )
                    print(f"  ✅ Ingress Controller External IP: {external_ip}")

                elif key == "certificates":
                    cert_count = len(data.get("items", []))
                    ready_certs = sum(
                        1
                        for item in data.get("items", [])
                        if any(
                            condition.get("type") == "Ready"
                            and condition.get("status") == "True"
                            for condition in item.get("status", {}).get(
                                "conditions", []
                            )
                        )
                    )
                    print(f"  ⚠️ SSL Certificates: {ready_certs}/{cert_count} ready")

            except json.JSONDecodeError:
                print(f"  ❌ Failed to parse {key} JSON")
        else:
            print(f"  ❌ Failed to get {key}: {k8s_result['stderr']}")

    print("\n🌍 DNS Resolution Verification")
    print("-" * 40)

    critical_domains = [
        "vault.korenet.cloud",
        "settlement.korenet.cloud",
        "openbanking.korenet.cloud",
        "monitor.korenet.cloud",
        "koretreasury.korenet.cloud",
        "watchdog.korenet.cloud",
        "doctor.korenet.cloud",
    ]

    for domain in critical_domains:
        try:
            ip = socket.gethostbyname(domain)
            results["dns_resolution"][domain] = {"ip": ip, "resolves": True}
            print(f"  ✅ {domain} → {ip}")
        except socket.gaierror:
            results["dns_resolution"][domain] = {"ip": None, "resolves": False}
            print(f"  ❌ {domain} → DNS FAILED")

    print("\n📋 Root Cause Analysis")
    print("-" * 40)

    root_causes = []

    if not any(test["connected"] for test in results["connectivity_tests"]):
        root_causes.append(
            "Network connectivity blocked - both DNS target and load balancer IPs unreachable"
        )

    if results["dns_resolution"]:
        dns_working = sum(
            1
            for domain_info in results["dns_resolution"].values()
            if domain_info["resolves"]
        )
        if dns_working < len(critical_domains):
            root_causes.append(
                f"DNS resolution issues - {dns_working}/{len(critical_domains)} domains resolving"
            )

    if results["kubernetes_status"].get("certificates"):
        cert_data = results["kubernetes_status"]["certificates"]
        ready_certs = sum(
            1
            for item in cert_data.get("items", [])
            if any(
                condition.get("type") == "Ready" and condition.get("status") == "True"
                for condition in item.get("status", {}).get("conditions", [])
            )
        )
        if ready_certs == 0:
            root_causes.append(
                "SSL certificates not ready - ACME challenges failing due to connectivity"
            )

    for cause in root_causes:
        print(f"  🚨 {cause}")
        results["recommendations"].append(f"Address: {cause}")

    print("\n💡 Recommendations")
    print("-" * 40)

    recommendations = [
        "1. Verify Azure NSG rules allow inbound traffic on ports 80/443 from Internet",
        "2. Check if Azure Load Balancer is properly configured with backend pools",
        "3. Ensure Kubernetes ingress controller is running and healthy",
        "4. Verify Azure public IP is correctly assigned to load balancer",
        "5. Test connectivity from within Azure network to isolate external vs internal issues",
        "6. Consider using Azure Network Watcher for detailed connectivity diagnostics",
        "7. Check if Azure DDoS protection or other security features are blocking traffic",
    ]

    for rec in recommendations:
        print(f"  {rec}")
        results["recommendations"].append(rec)

    timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"kubernetes_connectivity_investigation_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n📄 Detailed investigation saved to: {filename}")

    print(f"\n🎯 Summary")
    print("=" * 40)

    connected_tests = sum(
        1 for test in results["connectivity_tests"] if test["connected"]
    )
    total_tests = len(results["connectivity_tests"])

    if connected_tests == 0:
        print("🚨 CRITICAL: No connectivity to Kubernetes cluster")
        print("   Production services are completely inaccessible")
        print("   ACME challenges will continue to fail")
        print("   Immediate Azure network configuration required")
    elif connected_tests < total_tests:
        print(f"⚠️ PARTIAL: {connected_tests}/{total_tests} connectivity tests passed")
        print("   Some services may be accessible")
    else:
        print(f"✅ SUCCESS: All {total_tests} connectivity tests passed")
        print("   Kubernetes cluster is accessible from internet")


if __name__ == "__main__":
    main()
