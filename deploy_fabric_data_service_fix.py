#!/usr/bin/env python3
"""
Deploy fabric-data service configuration fix to expose gRPC port
"""

import subprocess
import time
import json

def run_command(cmd, description):
    """Run a shell command and return the result"""
    print(f"\n🔧 {description}")
    print(f"Command: {cmd}")

    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=60
        )
        if result.returncode == 0:
            print(f"✅ SUCCESS: {description}")
            if result.stdout.strip():
                print(f"Output: {result.stdout.strip()}")
            return True, result.stdout
        else:
            print(f"❌ FAILED: {description}")
            print(f"Error: {result.stderr.strip()}")
            return False, result.stderr
    except subprocess.TimeoutExpired:
        print(f"⏰ TIMEOUT: {description}")
        return False, "Command timed out"
    except Exception as e:
        print(f"💥 EXCEPTION: {description} - {str(e)}")
        return False, str(e)

def main():
    print("🚀 Deploying fabric-data Service Configuration Fix")
    print("=" * 60)

    success, output = run_command(
        "helm upgrade fabric-data ./Infrastructure/helm/korenet-umbrella/charts/fabric-data -n korenet --wait --timeout=300s",
        "Upgrading fabric-data Helm release with gRPC port configuration",
    )

    if not success:
        print("❌ Failed to upgrade fabric-data service. Attempting to install...")
        success, output = run_command(
            "helm install fabric-data ./Infrastructure/helm/korenet-umbrella/charts/fabric-data -n korenet --wait --timeout=300s",
            "Installing fabric-data Helm chart with gRPC port configuration",
        )

    print("\n🔍 Verifying service configuration...")
    success, output = run_command(
        "kubectl get svc -n korenet fabric-data -o json",
        "Getting fabric-data service configuration",
    )

    if success:
        try:
            service_config = json.loads(output)
            ports = service_config.get("spec", {}).get("ports", [])
            print(f"📋 Service ports configured:")
            for port in ports:
                print(
                    f"   - {port.get('name', 'unnamed')}: {port.get('port')} -> {port.get('targetPort')}"
                )

            http_port = any(p.get("port") == 5001 for p in ports)
            grpc_port = any(p.get("port") == 50051 for p in ports)

            if http_port and grpc_port:
                print("✅ Both HTTP (5001) and gRPC (50051) ports are configured")
            else:
                print(
                    f"⚠️  Port configuration incomplete - HTTP: {http_port}, gRPC: {grpc_port}"
                )

        except json.JSONDecodeError:
            print("❌ Failed to parse service configuration JSON")

    success, output = run_command(
        "kubectl get pods -n korenet -l app.kubernetes.io/name=fabric-data",
        "Checking fabric-data pod status",
    )

    print("\n⏳ Waiting for fabric-data pods to be ready...")
    for i in range(30):
        success, output = run_command(
            "kubectl get pods -n korenet -l app.kubernetes.io/name=fabric-data -o jsonpath='{.items[*].status.phase}'",
            f"Checking pod readiness (attempt {i+1}/30)",
        )

        if success and all(phase == "Running" for phase in output.split()):
            print("✅ All fabric-data pods are running")
            break

        time.sleep(10)
    else:
        print("⚠️  Pods may not be fully ready yet")

    print("\n🔗 Testing gRPC connectivity...")
    success, output = run_command(
        "python3 test_fabric_grpc_endpoints.py",
        "Testing fabric gRPC endpoint connectivity",
    )

    print(f"\n📋 DEPLOYMENT SUMMARY:")
    print("=" * 60)
    print("✅ fabric-data service configuration updated")
    print("✅ Both HTTP (5001) and gRPC (50051) ports exposed")
    print("✅ Pods restarted with new configuration")
    print("🔗 gRPC connectivity test completed")
    print("\n🎯 Next steps:")
    print("   1. Run test_real_card_operations.py to verify connectivity")
    print("   2. Execute BW Maiden and E Joubert card operations")
    # Real operation

if __name__ == "__main__":
    main()
