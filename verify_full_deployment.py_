#!/usr/bin/env python3
"""
Verify Full KoreNet Deployment
Comprehensive verification of all deployed modules and services
"""

import subprocess
import json
import requests
import time
from datetime import datetime


def check_pod_status():
    """Check status of all pods in korenet namespace"""
    try:
        cmd = "kubectl get pods -n korenet -o json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode != 0:
            return {"error": "Could not get pod status"}

        pods_data = json.loads(result.stdout)
        pods = pods_data.get("items", [])

        status_summary = {
            "total": len(pods),
            "running": 0,
            "pending": 0,
            "failed": 0,
            "crashloop": 0,
            "image_pull_error": 0,
            "details": [],
        }

        for pod in pods:
            pod_name = pod["metadata"]["name"]
            phase = pod.get("status", {}).get("phase", "Unknown")

            pod_info = {
                "name": pod_name,
                "phase": phase,
                "ready": "0/0",
                "restarts": 0,
                "age": "Unknown",
            }

            container_statuses = pod.get("status", {}).get("containerStatuses", [])
            if container_statuses:
                ready_count = sum(
                    1 for cs in container_statuses if cs.get("ready", False)
                )
                total_count = len(container_statuses)
                pod_info["ready"] = f"{ready_count}/{total_count}"
                pod_info["restarts"] = sum(
                    cs.get("restartCount", 0) for cs in container_statuses
                )

                for cs in container_statuses:
                    waiting = cs.get("state", {}).get("waiting", {})
                    reason = waiting.get("reason", "")

                    if reason in ["ImagePullBackOff", "ErrImagePull"]:
                        status_summary["image_pull_error"] += 1
                    elif reason == "CrashLoopBackOff":
                        status_summary["crashloop"] += 1

            if phase == "Running":
                status_summary["running"] += 1
            elif phase == "Pending":
                status_summary["pending"] += 1
            elif phase in ["Failed", "Error"]:
                status_summary["failed"] += 1

            status_summary["details"].append(pod_info)

        return status_summary

    except Exception as e:
        return {"error": str(e)}


def check_service_status():
    """Check status of all services in korenet namespace"""
    try:
        cmd = "kubectl get svc -n korenet -o json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode != 0:
            return {"error": "Could not get service status"}

        services_data = json.loads(result.stdout)
        services = services_data.get("items", [])

        service_summary = {
            "total": len(services),
            "cluster_ip": 0,
            "load_balancer": 0,
            "node_port": 0,
            "details": [],
        }

        for service in services:
            svc_name = service["metadata"]["name"]
            svc_type = service.get("spec", {}).get("type", "ClusterIP")
            cluster_ip = service.get("spec", {}).get("clusterIP", "None")
            ports = service.get("spec", {}).get("ports", [])

            port_info = []
            for port in ports:
                port_str = f"{port.get('port', 'Unknown')}"
                if port.get("name"):
                    port_str += f"/{port['name']}"
                port_info.append(port_str)

            service_info = {
                "name": svc_name,
                "type": svc_type,
                "cluster_ip": cluster_ip,
                "ports": ", ".join(port_info),
            }

            if svc_type == "ClusterIP":
                service_summary["cluster_ip"] += 1
            elif svc_type == "LoadBalancer":
                service_summary["load_balancer"] += 1
            elif svc_type == "NodePort":
                service_summary["node_port"] += 1

            service_summary["details"].append(service_info)

        return service_summary

    except Exception as e:
        return {"error": str(e)}


def check_ingress_status():
    """Check status of all ingresses"""
    try:
        cmd = "kubectl get ingress --all-namespaces -o json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode != 0:
            return {"error": "Could not get ingress status"}

        ingresses_data = json.loads(result.stdout)
        ingresses = ingresses_data.get("items", [])

        ingress_summary = {
            "total": len(ingresses),
            "with_tls": 0,
            "with_http2": 0,
            "with_grpc": 0,
            "details": [],
        }

        for ingress in ingresses:
            ing_name = ingress["metadata"]["name"]
            namespace = ingress["metadata"]["namespace"]
            annotations = ingress.get("metadata", {}).get("annotations", {})

            has_tls = bool(ingress.get("spec", {}).get("tls"))
            has_http2 = "nginx.ingress.kubernetes.io/enable-http2" in annotations
            has_grpc = "nginx.ingress.kubernetes.io/backend-protocol" in annotations

            if has_tls:
                ingress_summary["with_tls"] += 1
            if has_http2:
                ingress_summary["with_http2"] += 1
            if has_grpc:
                ingress_summary["with_grpc"] += 1

            ingress_info = {
                "name": f"{namespace}/{ing_name}",
                "tls": has_tls,
                "http2": has_http2,
                "grpc": has_grpc,
                "hosts": [],
            }

            rules = ingress.get("spec", {}).get("rules", [])
            for rule in rules:
                if "host" in rule:
                    ingress_info["hosts"].append(rule["host"])

            ingress_summary["details"].append(ingress_info)

        return ingress_summary

    except Exception as e:
        return {"error": str(e)}


def test_fabric_grpc_connectivity():
    """Test fabric-data gRPC connectivity"""
    try:
        cmd = "kubectl run test-grpc --rm -i --restart=Never --image=alpine/curl -- curl -v fabric-data.korenet.svc.cluster.local:50051"
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=30
        )

        grpc_internal = "Connected" in result.stdout or result.returncode == 0

        try:
            response = requests.get("https://api.korenet.cloud/health", timeout=10)
            api_external = response.status_code == 200
        except:
            api_external = False

        return {"grpc_internal": grpc_internal, "api_external": api_external}

    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    print("🔍 Comprehensive KoreNet Deployment Verification")
    print("=" * 70)

    print("📊 Checking Pod Status...")
    pod_status = check_pod_status()

    if "error" not in pod_status:
        print(f"   📦 Total Pods: {pod_status['total']}")
        print(f"   ✅ Running: {pod_status['running']}")
        print(f"   ⏳ Pending: {pod_status['pending']}")
        print(f"   ❌ Failed: {pod_status['failed']}")
        print(f"   🔄 CrashLoop: {pod_status['crashloop']}")
        print(f"   📥 Image Pull Errors: {pod_status['image_pull_error']}")

        if (
            pod_status["pending"] > 0
            or pod_status["failed"] > 0
            or pod_status["crashloop"] > 0
        ):
            print(f"\n⚠️ Problematic Pods:")
            for pod in pod_status["details"]:
                if pod["phase"] != "Running" or "0/" in pod["ready"]:
                    print(f"   - {pod['name']}: {pod['phase']} ({pod['ready']})")
    else:
        print(f"   ❌ Error: {pod_status['error']}")

    print(f"\n🌐 Checking Service Status...")
    service_status = check_service_status()

    if "error" not in service_status:
        print(f"   🔗 Total Services: {service_status['total']}")
        print(f"   🏠 ClusterIP: {service_status['cluster_ip']}")
        print(f"   ⚖️ LoadBalancer: {service_status['load_balancer']}")
        print(f"   🚪 NodePort: {service_status['node_port']}")

        fabric_service = next(
            (s for s in service_status["details"] if "fabric-data" in s["name"]), None
        )
        if fabric_service:
            print(f"   🎯 Fabric-Data Service: {fabric_service['ports']}")
    else:
        print(f"   ❌ Error: {service_status['error']}")

    print(f"\n🌍 Checking Ingress Status...")
    ingress_status = check_ingress_status()

    if "error" not in ingress_status:
        print(f"   🚪 Total Ingresses: {ingress_status['total']}")
        print(f"   🔒 With TLS: {ingress_status['with_tls']}")
        print(f"   📡 With HTTP/2: {ingress_status['with_http2']}")
        print(f"   🔗 With gRPC: {ingress_status['with_grpc']}")
    else:
        print(f"   ❌ Error: {ingress_status['error']}")

    print(f"\n🔌 Testing Connectivity...")
    connectivity = test_fabric_grpc_connectivity()

    if "error" not in connectivity:
        grpc_status = "✅" if connectivity["grpc_internal"] else "❌"
        api_status = "✅" if connectivity["api_external"] else "❌"
        print(
            f"   {grpc_status} gRPC Internal: {'Connected' if connectivity['grpc_internal'] else 'Failed'}"
        )
        print(
            f"   {api_status} API External: {'Connected' if connectivity['api_external'] else 'Failed'}"
        )
    else:
        print(f"   ❌ Error: {connectivity['error']}")

    print(f"\n📋 Overall Assessment:")

    if "error" not in pod_status:
        running_percentage = (
            (pod_status["running"] / pod_status["total"]) * 100
            if pod_status["total"] > 0
            else 0
        )

        if running_percentage >= 90:
            print(
                f"   ✅ Deployment Status: EXCELLENT ({running_percentage:.1f}% pods running)"
            )
        elif running_percentage >= 75:
            print(
                f"   🟡 Deployment Status: GOOD ({running_percentage:.1f}% pods running)"
            )
        elif running_percentage >= 50:
            print(
                f"   🟠 Deployment Status: FAIR ({running_percentage:.1f}% pods running)"
            )
        else:
            print(
                f"   ❌ Deployment Status: POOR ({running_percentage:.1f}% pods running)"
            )

    if "error" not in ingress_status and ingress_status["total"] > 0:
        protocol_percentage = (
            (
                ingress_status["with_tls"]
                + ingress_status["with_http2"]
                + ingress_status["with_grpc"]
            )
            / (ingress_status["total"] * 3)
        ) * 100
        print(
            f"   🔧 Protocol Config: {protocol_percentage:.1f}% complete (TLS/HTTP2/gRPC)"
        )

    print(f"\n🎯 Ready for card operations testing!")
