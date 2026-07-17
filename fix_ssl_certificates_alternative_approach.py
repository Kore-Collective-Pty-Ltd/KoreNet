#!/usr/bin/env python3

import subprocess
import json
import datetime
import yaml
from typing import Dict, List, Any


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


def create_dns01_cluster_issuer():
    """Create alternative cluster issuer using DNS-01 challenges"""
    dns01_issuer = {
        "apiVersion": "cert-manager.io/v1",
        "kind": "ClusterIssuer",
        "metadata": {
            "name": "letsencrypt-prod-dns01",
            "labels": {"app.kubernetes.io/managed-by": "Helm"},
        },
        "spec": {
            "acme": {
                "email": "bryan.fury@korenet.cloud",
                "server": "https://acme-v02.api.letsencrypt.org/directory",
                "privateKeySecretRef": {"name": "letsencrypt-prod-dns01"},
                "solvers": [
                    {
                        "dns01": {
                            "azureDNS": {
                                "clientID": "azure-client-id",
                                "clientSecretSecretRef": {
                                    "name": "azuredns-config",
                                    "key": "client-secret",
                                },
                                "subscriptionID": "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
                                "tenantID": "azure-tenant-id",
                                "resourceGroupName": "korenet",
                                "hostedZoneName": "korenet.cloud",
                            }
                        }
                    }
                ],
            }
        },
    }

    with open("letsencrypt-prod-dns01-cluster-issuer.yaml", "w") as f:
        yaml.dump(dns01_issuer, f, default_flow_style=False)

    print("✅ Created DNS-01 cluster issuer configuration")
    return "letsencrypt-prod-dns01-cluster-issuer.yaml"


def create_simplified_http01_issuer():
    """Create simplified HTTP-01 cluster issuer without ingressTemplate"""
    simplified_issuer = {
        "apiVersion": "cert-manager.io/v1",
        "kind": "ClusterIssuer",
        "metadata": {
            "name": "letsencrypt-prod-simple",
            "labels": {"app.kubernetes.io/managed-by": "Helm"},
        },
        "spec": {
            "acme": {
                "email": "bryan.fury@korenet.cloud",
                "server": "https://acme-v02.api.letsencrypt.org/directory",
                "privateKeySecretRef": {"name": "letsencrypt-prod-simple"},
                "solvers": [{"http01": {"ingress": {"class": "nginx"}}}],
            }
        },
    }

    with open("letsencrypt-prod-simple-cluster-issuer.yaml", "w") as f:
        yaml.dump(simplified_issuer, f, default_flow_style=False)

    print("✅ Created simplified HTTP-01 cluster issuer configuration")
    return "letsencrypt-prod-simple-cluster-issuer.yaml"


def main():
    print("🔧 KoreNet SSL Certificate Fix - Alternative Approaches")
    print("=" * 60)

    results = {
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "current_cluster_issuer": {},
        "alternative_approaches": [],
        "recommendations": [],
    }

    print("\n📋 Current Cluster Issuer Analysis")
    print("-" * 40)

    issuer_cmd = ["kubectl", "get", "clusterissuer", "letsencrypt-prod", "-o", "yaml"]
    issuer_result = run_kubectl_command(issuer_cmd)

    if issuer_result["success"]:
        try:
            current_issuer = yaml.safe_load(issuer_result["stdout"])
            results["current_cluster_issuer"] = current_issuer

            solver = (
                current_issuer.get("spec", {}).get("acme", {}).get("solvers", [{}])[0]
            )
            if "http01" in solver:
                print("  ✅ Current issuer uses HTTP-01 challenges")
                ingress_template = solver["http01"]["ingress"].get(
                    "ingressTemplate", {}
                )
                if ingress_template:
                    print(
                        "  ⚠️ Current issuer has ingressTemplate (causing pathType issues)"
                    )
                    results["recommendations"].append(
                        "Remove ingressTemplate to use default nginx behavior"
                    )
                else:
                    print("  ✅ Current issuer has no ingressTemplate")
            elif "dns01" in solver:
                print("  ✅ Current issuer uses DNS-01 challenges")
            else:
                print("  ❌ Current issuer has unknown solver type")

        except yaml.YAMLError:
            print("  ❌ Failed to parse current cluster issuer YAML")
    else:
        print(f"  ❌ Failed to get current cluster issuer: {issuer_result['stderr']}")

    print("\n🔄 Alternative Approach 1: Simplified HTTP-01")
    print("-" * 40)

    try:
        simple_file = create_simplified_http01_issuer()
        results["alternative_approaches"].append(
            {
                "type": "simplified_http01",
                "file": simple_file,
                "description": "Remove ingressTemplate to use default nginx pathType behavior",
            }
        )
        print(f"  📄 Created: {simple_file}")
        print(
            "  💡 This approach removes the ingressTemplate that causes pathType issues"
        )
        print(
            "  💡 Relies on nginx ingress controller default behavior for ACME challenges"
        )
    except Exception as e:
        print(f"  ❌ Failed to create simplified HTTP-01 issuer: {e}")

    print("\n🔄 Alternative Approach 2: DNS-01 Challenges")
    print("-" * 40)

    try:
        dns_file = create_dns01_cluster_issuer()
        results["alternative_approaches"].append(
            {
                "type": "dns01",
                "file": dns_file,
                "description": "Use DNS-01 challenges with Azure DNS (requires Azure credentials)",
            }
        )
        print(f"  📄 Created: {dns_file}")
        print("  💡 This approach bypasses HTTP connectivity issues entirely")
        print("  💡 Requires Azure service principal credentials for DNS management")
        print("  ⚠️ Needs Azure client ID, client secret, and tenant ID configuration")
    except Exception as e:
        print(f"  ❌ Failed to create DNS-01 issuer: {e}")

    print("\n📊 Recommendations")
    print("-" * 40)

    recommendations = [
        "1. Try simplified HTTP-01 approach first (easier to implement)",
        "2. If HTTP-01 still fails, investigate nginx ingress controller configuration",
        "3. Consider DNS-01 approach if HTTP connectivity cannot be resolved",
        "4. Check if nginx ingress controller needs pathType configuration updates",
        "5. Verify Azure DNS zone delegation is working correctly",
    ]

    for rec in recommendations:
        print(f"  {rec}")
        results["recommendations"].append(rec)

    print("\n🎯 Next Steps")
    print("-" * 40)
    print("  1. Apply simplified HTTP-01 cluster issuer:")
    print("     kubectl apply -f letsencrypt-prod-simple-cluster-issuer.yaml")
    print("  2. Delete existing failed certificates:")
    print("     kubectl delete certificate --all -n korenet")
    print("  3. Recreate certificates with new issuer:")
    print(
        "     kubectl annotate ingress korenet-korenet-api cert-manager.io/cluster-issuer=letsencrypt-prod-simple"
    )
    print("  4. Monitor new ACME challenges:")
    print("     kubectl get challenges -A -w")

    timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"ssl_certificate_fix_alternatives_{timestamp}.json"

    with open(filename, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n📄 Detailed analysis saved to: {filename}")

    print(f"\n🎉 Alternative SSL certificate approaches ready for testing")
    print("   Choose simplified HTTP-01 for quick fix or DNS-01 for robust solution")


if __name__ == "__main__":
    main()
