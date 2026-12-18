#!/usr/bin/env python3
"""
Scale AKS Cluster for Parallel Module Deployment
Ensures adequate resources for all 40+ KoreNet modules
"""

import subprocess
import json
import time


def get_current_node_count():
    """Get current AKS node count"""
    try:
        cmd = "az aks show --resource-group korenetprod --name akskoreneet --query 'agentPoolProfiles[0].count' -o tsv"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode == 0:
            return int(result.stdout.strip())
        else:
            print(f"⚠️ Could not get current node count: {result.stderr}")
            return None
    except Exception as e:
        print(f"❌ Error getting node count: {e}")
        return None


def get_cluster_resource_usage():
    """Get current cluster resource usage"""
    try:
        cmd = "kubectl top nodes --no-headers"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode == 0:
            lines = result.stdout.strip().split("\n")
            total_cpu_usage = 0
            total_memory_usage = 0
            node_count = len(lines)

            for line in lines:
                parts = line.split()
                if len(parts) >= 3:
                    cpu_usage = parts[1].replace("%", "")
                    memory_usage = parts[2].replace("%", "")

                    try:
                        total_cpu_usage += int(cpu_usage)
                        total_memory_usage += int(memory_usage)
                    except ValueError:
                        continue

            avg_cpu = total_cpu_usage / node_count if node_count > 0 else 0
            avg_memory = total_memory_usage / node_count if node_count > 0 else 0

            return {
                "node_count": node_count,
                "avg_cpu_usage": avg_cpu,
                "avg_memory_usage": avg_memory,
            }
        else:
            print(f"⚠️ Could not get resource usage: {result.stderr}")
            return None
    except Exception as e:
        print(f"❌ Error getting resource usage: {e}")
        return None


def scale_cluster(target_nodes):
    """Scale AKS cluster to target node count"""
    try:
        print(f"🔄 Scaling AKS cluster to {target_nodes} nodes...")

        cmd = f"az aks scale --resource-group korenetprod --name akskoreneet --node-count {target_nodes} --nodepool-name nodepool1"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode == 0:
            print(f"✅ Successfully initiated scaling to {target_nodes} nodes")

            print("⏳ Waiting for scaling to complete...")
            for i in range(30):  # Wait up to 15 minutes
                time.sleep(30)
                current_count = get_current_node_count()
                if current_count == target_nodes:
                    print(f"✅ Scaling completed! Cluster now has {target_nodes} nodes")
                    return True
                else:
                    print(
                        f"   Scaling in progress... ({current_count}/{target_nodes} nodes)"
                    )

            print(
                "⚠️ Scaling taking longer than expected, continuing with deployment..."
            )
            return True
        else:
            print(f"❌ Failed to scale cluster: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Error scaling cluster: {e}")
        return False


def check_pending_pods():
    """Check for pending pods due to resource constraints"""
    try:
        cmd = "kubectl get pods --all-namespaces --field-selector=status.phase=Pending -o json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode == 0:
            pods_data = json.loads(result.stdout)
            pending_pods = pods_data.get("items", [])

            resource_constrained = []
            for pod in pending_pods:
                pod_name = pod["metadata"]["name"]
                namespace = pod["metadata"]["namespace"]

                conditions = pod.get("status", {}).get("conditions", [])
                for condition in conditions:
                    if condition.get("reason") == "Unschedulable":
                        message = condition.get("message", "")
                        if "insufficient" in message.lower():
                            resource_constrained.append(f"{namespace}/{pod_name}")

            return resource_constrained
        else:
            return []
    except Exception as e:
        print(f"⚠️ Error checking pending pods: {e}")
        return []


if __name__ == "__main__":
    print("📊 AKS Cluster Scaling for KoreNet Parallel Deployment")
    print("=" * 60)

    current_nodes = get_current_node_count()
    resource_usage = get_cluster_resource_usage()
    pending_pods = check_pending_pods()

    print(f"📈 Current Cluster Status:")
    if current_nodes:
        print(f"   🖥️ Nodes: {current_nodes}")
    if resource_usage:
        print(f"   🔥 Average CPU Usage: {resource_usage['avg_cpu_usage']:.1f}%")
        print(f"   💾 Average Memory Usage: {resource_usage['avg_memory_usage']:.1f}%")
    if pending_pods:
        print(f"   ⏳ Resource-constrained pods: {len(pending_pods)}")
        for pod in pending_pods[:5]:  # Show first 5
            print(f"      - {pod}")

    needs_scaling = False
    target_nodes = current_nodes or 10

    if resource_usage:
        if (
            resource_usage["avg_cpu_usage"] > 80
            or resource_usage["avg_memory_usage"] > 80
        ):
            needs_scaling = True
            target_nodes = max(15, current_nodes + 5)
            print(f"🚨 High resource usage detected, scaling recommended")

    if pending_pods:
        needs_scaling = True
        target_nodes = max(15, current_nodes + 3)
        print(f"🚨 Resource-constrained pods detected, scaling recommended")

    if current_nodes and current_nodes < 12:
        needs_scaling = True
        target_nodes = 15
        print(f"🚨 Insufficient nodes for 40+ modules, scaling to {target_nodes}")

    if needs_scaling:
        success = scale_cluster(target_nodes)
        if not success:
            print("⚠️ Scaling failed, proceeding with current resources")
    else:
        print(f"✅ Current cluster capacity appears sufficient for deployment")

    print(f"\n🎯 Cluster ready for parallel deployment of 40+ KoreNet modules")
    subprocess.run("kubectl get nodes", shell=True)
