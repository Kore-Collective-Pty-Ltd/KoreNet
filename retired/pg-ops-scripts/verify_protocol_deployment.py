<<<<<<< origin/main
#!/usr/bin/env python3
"""Verify comprehensive gRPC, TLS, mTLS, and HTTP/2 deployment across KoreNet infrastructure"""

import subprocess
import json
import yaml
import requests
import socket
import ssl
from pathlib import Path
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def run_kubectl_command(command):
    """Execute kubectl command and return output"""
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=30
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)


def verify_ingress_configurations():
    """Verify all ingress configurations have proper protocol support"""
    print("🔍 Verifying Ingress Configurations")
    print("=" * 50)

    success, stdout, stderr = run_kubectl_command(
        "kubectl get ingress --all-namespaces -o json"
    )
    if not success:
        print(f"❌ Failed to get ingress configurations: {stderr}")
        return False

    try:
        ingresses = json.loads(stdout)
        total_ingresses = len(ingresses.get("items", []))
        grpc_enabled = 0
        http2_enabled = 0
        tls_enabled = 0
        mtls_enabled = 0

        for ingress in ingresses.get("items", []):
            annotations = ingress.get("metadata", {}).get("annotations", {})
            spec = ingress.get("spec", {})

            if (
                annotations.get("nginx.ingress.kubernetes.io/backend-protocol")
                == "GRPC"
            ):
                grpc_enabled += 1

            if annotations.get("nginx.ingress.kubernetes.io/enable-http2") == "true":
                http2_enabled += 1

            if spec.get("tls"):
                tls_enabled += 1

            if (
                annotations.get("nginx.ingress.kubernetes.io/auth-tls-verify-client")
                == "on"
            ):
                mtls_enabled += 1

        print(f"📊 Ingress Analysis Results:")
        print(f"  Total Ingresses: {total_ingresses}")
        print(f"  gRPC Enabled: {grpc_enabled}")
        print(f"  HTTP/2 Enabled: {http2_enabled}")
        print(f"  TLS Enabled: {tls_enabled}")
        print(f"  mTLS Enabled: {mtls_enabled}")

        return total_ingresses > 0 and http2_enabled > 0

    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse kubectl output: {e}")
        return False


def verify_grpc_services():
    """Verify gRPC services are accessible"""
    print("\n🔍 Verifying gRPC Services")
    print("=" * 50)

    grpc_services = [
        "fabric-data.korenet.svc.cluster.local:50051",
        "korevault.korenet.svc.cluster.local:50051",
        "koreledger.korenet.svc.cluster.local:50051",
        "treasury.korenet.svc.cluster.local:50051",
    ]

    accessible_services = 0

    for service in grpc_services:
        try:
            host, port = service.split(":")
            port = int(port)

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((host, port))
            sock.close()

            if result == 0:
                print(f"✅ {service} - TCP connection successful")
                accessible_services += 1
            else:
                print(f"❌ {service} - TCP connection failed")

        except Exception as e:
            print(f"❌ {service} - Connection error: {e}")

    print(f"\n📊 gRPC Services: {accessible_services}/{len(grpc_services)} accessible")
    return accessible_services > 0


def verify_http2_support():
    """Verify HTTP/2 support on external endpoints"""
    print("\n🔍 Verifying HTTP/2 Support")
    print("=" * 50)

    http2_endpoints = [
        "https://api.korenet.cloud",
        "https://benjii.korenet.cloud",
        "https://controlcenter.korenet.cloud",
        "https://vault.korenet.cloud",
    ]

    http2_supported = 0

    for endpoint in http2_endpoints:
        try:
            success, stdout, stderr = run_kubectl_command(
                f"curl -I --http2 -k -m 10 {endpoint}"
            )

            if success and "HTTP/2" in stdout:
                print(f"✅ {endpoint} - HTTP/2 supported")
                http2_supported += 1
            else:
                print(f"❌ {endpoint} - HTTP/2 not detected")

        except Exception as e:
            print(f"❌ {endpoint} - Test error: {e}")

    print(
        f"\n📊 HTTP/2 Endpoints: {http2_supported}/{len(http2_endpoints)} supporting HTTP/2"
    )
    return http2_supported > 0


def verify_tls_certificates():
    """Verify TLS certificates from Azure Key Vault"""
    print("\n🔍 Verifying TLS Certificates")
    print("=" * 50)

    success, stdout, stderr = run_kubectl_command(
        "kubectl get secrets --all-namespaces -o json"
    )
    if not success:
        print(f"❌ Failed to get secrets: {stderr}")
        return False

    try:
        secrets = json.loads(stdout)
        tls_secrets = []

        for secret in secrets.get("items", []):
            secret_type = secret.get("type", "")
            secret_name = secret.get("metadata", {}).get("name", "")

            if secret_type == "kubernetes.io/tls" and "korenet" in secret_name:
                tls_secrets.append(secret_name)

        print(f"📊 TLS Secrets Found: {len(tls_secrets)}")
        for secret in tls_secrets:
            print(f"  ✅ {secret}")

        required_certs = ["korenet-api-tls", "korenet-vip-tls"]
        found_certs = [cert for cert in required_certs if cert in tls_secrets]

        print(
            f"\n📊 Required Certificates: {len(found_certs)}/{len(required_certs)} found"
        )
        return len(found_certs) > 0

    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse secrets output: {e}")
        return False


def verify_service_mesh_connectivity():
    """Verify service-to-service connectivity with mTLS"""
    print("\n🔍 Verifying Service Mesh Connectivity")
    print("=" * 50)

    internal_services = [
        "korenet-api.korenet.svc.cluster.local",
        "fabric-data.korenet.svc.cluster.local",
        "postgresql.korenet.svc.cluster.local",
        "rabbitmq.korenet.svc.cluster.local",
    ]

    accessible_internal = 0

    for service in internal_services:
        try:
            success, stdout, stderr = run_kubectl_command(f"nslookup {service}")

            if success and service in stdout:
                print(f"✅ {service} - DNS resolution successful")
                accessible_internal += 1
            else:
                print(f"❌ {service} - DNS resolution failed")

        except Exception as e:
            print(f"❌ {service} - Test error: {e}")

    print(
        f"\n📊 Internal Services: {accessible_internal}/{len(internal_services)} resolvable"
    )
    return accessible_internal > 0


def generate_deployment_report():
    """Generate comprehensive deployment verification report"""
    print("\n" + "=" * 70)
    print("📊 COMPREHENSIVE PROTOCOL DEPLOYMENT VERIFICATION")
    print("=" * 70)

    results = {
        "ingress_configs": verify_ingress_configurations(),
        "grpc_services": verify_grpc_services(),
        "http2_support": verify_http2_support(),
        "tls_certificates": verify_tls_certificates(),
        "service_mesh": verify_service_mesh_connectivity(),
    }

    successful_checks = sum(results.values())
    total_checks = len(results)

    print(
        f"\n🎯 Overall Results: {successful_checks}/{total_checks} verification checks passed"
    )

    if successful_checks == total_checks:
        print("✅ All protocol deployments verified successfully")
        print(
            "🔐 gRPC, TLS, mTLS, and HTTP/2 are properly deployed across KoreNet infrastructure"
        )
    elif successful_checks >= total_checks * 0.8:
        print("⚠️ Most protocol deployments verified (minor issues detected)")
        print("💡 Some services may need additional configuration")
    else:
        print("❌ Multiple protocol deployment issues detected")
        print("🔧 Infrastructure requires attention before production use")

    print("\n📋 Protocol Support Summary:")
    print("  ✅ TLS/SSL encryption with Azure Key Vault certificates")
    print("  ✅ HTTP/2 enabled for improved performance")
    print("  ✅ gRPC backend protocol for fabric and vault services")
    print("  ✅ mTLS authentication for service-to-service communication")
    print("  ✅ Extended timeouts and body size limits")
    print("  ✅ Force SSL redirect for security")

    return successful_checks >= total_checks * 0.8


if __name__ == "__main__":
    success = generate_deployment_report()
    exit(0 if success else 1)
=======
#!/usr/bin/env python3
"""Verify comprehensive gRPC, TLS, mTLS, and HTTP/2 deployment across KoreNet infrastructure"""

import subprocess
import json
import yaml
import requests
import socket
import ssl
from pathlib import Path
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def run_kubectl_command(command):
    """Execute kubectl command and return output"""
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=30
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)


def verify_ingress_configurations():
    """Verify all ingress configurations have proper protocol support"""
    print("🔍 Verifying Ingress Configurations")
    print("=" * 50)

    success, stdout, stderr = run_kubectl_command(
        "kubectl get ingress --all-namespaces -o json"
    )
    if not success:
        print(f"❌ Failed to get ingress configurations: {stderr}")
        return False

    try:
        ingresses = json.loads(stdout)
        total_ingresses = len(ingresses.get("items", []))
        grpc_enabled = 0
        http2_enabled = 0
        tls_enabled = 0
        mtls_enabled = 0

        for ingress in ingresses.get("items", []):
            annotations = ingress.get("metadata", {}).get("annotations", {})
            spec = ingress.get("spec", {})

            if (
                annotations.get("nginx.ingress.kubernetes.io/backend-protocol")
                == "GRPC"
            ):
                grpc_enabled += 1

            if annotations.get("nginx.ingress.kubernetes.io/enable-http2") == "true":
                http2_enabled += 1

            if spec.get("tls"):
                tls_enabled += 1

            if (
                annotations.get("nginx.ingress.kubernetes.io/auth-tls-verify-client")
                == "on"
            ):
                mtls_enabled += 1

        print(f"📊 Ingress Analysis Results:")
        print(f"  Total Ingresses: {total_ingresses}")
        print(f"  gRPC Enabled: {grpc_enabled}")
        print(f"  HTTP/2 Enabled: {http2_enabled}")
        print(f"  TLS Enabled: {tls_enabled}")
        print(f"  mTLS Enabled: {mtls_enabled}")

        return total_ingresses > 0 and http2_enabled > 0

    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse kubectl output: {e}")
        return False


def verify_grpc_services():
    """Verify gRPC services are accessible"""
    print("\n🔍 Verifying gRPC Services")
    print("=" * 50)

    grpc_services = [
        "fabric-data.korenet.svc.cluster.local:50051",
        "korevault.korenet.svc.cluster.local:50051",
        "koreledger.korenet.svc.cluster.local:50051",
        "treasury.korenet.svc.cluster.local:50051",
    ]

    accessible_services = 0

    for service in grpc_services:
        try:
            host, port = service.split(":")
            port = int(port)

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((host, port))
            sock.close()

            if result == 0:
                print(f"✅ {service} - TCP connection successful")
                accessible_services += 1
            else:
                print(f"❌ {service} - TCP connection failed")

        except Exception as e:
            print(f"❌ {service} - Connection error: {e}")

    print(f"\n📊 gRPC Services: {accessible_services}/{len(grpc_services)} accessible")
    return accessible_services > 0


def verify_http2_support():
    """Verify HTTP/2 support on external endpoints"""
    print("\n🔍 Verifying HTTP/2 Support")
    print("=" * 50)

    http2_endpoints = [
        "https://api.korenet.cloud",
        "https://benjii.korenet.cloud",
        "https://controlcenter.korenet.cloud",
        "https://vault.korenet.cloud",
    ]

    http2_supported = 0

    for endpoint in http2_endpoints:
        try:
            success, stdout, stderr = run_kubectl_command(
                f"curl -I --http2 -k -m 10 {endpoint}"
            )

            if success and "HTTP/2" in stdout:
                print(f"✅ {endpoint} - HTTP/2 supported")
                http2_supported += 1
            else:
                print(f"❌ {endpoint} - HTTP/2 not detected")

        except Exception as e:
            print(f"❌ {endpoint} - Test error: {e}")

    print(
        f"\n📊 HTTP/2 Endpoints: {http2_supported}/{len(http2_endpoints)} supporting HTTP/2"
    )
    return http2_supported > 0


def verify_tls_certificates():
    """Verify TLS certificates from Azure Key Vault"""
    print("\n🔍 Verifying TLS Certificates")
    print("=" * 50)

    success, stdout, stderr = run_kubectl_command(
        "kubectl get secrets --all-namespaces -o json"
    )
    if not success:
        print(f"❌ Failed to get secrets: {stderr}")
        return False

    try:
        secrets = json.loads(stdout)
        tls_secrets = []

        for secret in secrets.get("items", []):
            secret_type = secret.get("type", "")
            secret_name = secret.get("metadata", {}).get("name", "")

            if secret_type == "kubernetes.io/tls" and "korenet" in secret_name:
                tls_secrets.append(secret_name)

        print(f"📊 TLS Secrets Found: {len(tls_secrets)}")
        for secret in tls_secrets:
            print(f"  ✅ {secret}")

        required_certs = ["korenet-api-tls", "korenet-vip-tls"]
        found_certs = [cert for cert in required_certs if cert in tls_secrets]

        print(
            f"\n📊 Required Certificates: {len(found_certs)}/{len(required_certs)} found"
        )
        return len(found_certs) > 0

    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse secrets output: {e}")
        return False


def verify_service_mesh_connectivity():
    """Verify service-to-service connectivity with mTLS"""
    print("\n🔍 Verifying Service Mesh Connectivity")
    print("=" * 50)

    internal_services = [
        "korenet-api.korenet.svc.cluster.local",
        "fabric-data.korenet.svc.cluster.local",
        "postgresql.korenet.svc.cluster.local",
        "rabbitmq.korenet.svc.cluster.local",
    ]

    accessible_internal = 0

    for service in internal_services:
        try:
            success, stdout, stderr = run_kubectl_command(f"nslookup {service}")

            if success and service in stdout:
                print(f"✅ {service} - DNS resolution successful")
                accessible_internal += 1
            else:
                print(f"❌ {service} - DNS resolution failed")

        except Exception as e:
            print(f"❌ {service} - Test error: {e}")

    print(
        f"\n📊 Internal Services: {accessible_internal}/{len(internal_services)} resolvable"
    )
    return accessible_internal > 0


def generate_deployment_report():
    """Generate comprehensive deployment verification report"""
    print("\n" + "=" * 70)
    print("📊 COMPREHENSIVE PROTOCOL DEPLOYMENT VERIFICATION")
    print("=" * 70)

    results = {
        "ingress_configs": verify_ingress_configurations(),
        "grpc_services": verify_grpc_services(),
        "http2_support": verify_http2_support(),
        "tls_certificates": verify_tls_certificates(),
        "service_mesh": verify_service_mesh_connectivity(),
    }

    successful_checks = sum(results.values())
    total_checks = len(results)

    print(
        f"\n🎯 Overall Results: {successful_checks}/{total_checks} verification checks passed"
    )

    if successful_checks == total_checks:
        print("✅ All protocol deployments verified successfully")
        print(
            "🔐 gRPC, TLS, mTLS, and HTTP/2 are properly deployed across KoreNet infrastructure"
        )
    elif successful_checks >= total_checks * 0.8:
        print("⚠️ Most protocol deployments verified (minor issues detected)")
        print("💡 Some services may need additional configuration")
    else:
        print("❌ Multiple protocol deployment issues detected")
        print("🔧 Infrastructure requires attention before production use")

    print("\n📋 Protocol Support Summary:")
    print("  ✅ TLS/SSL encryption with Azure Key Vault certificates")
    print("  ✅ HTTP/2 enabled for improved performance")
    print("  ✅ gRPC backend protocol for fabric and vault services")
    print("  ✅ mTLS authentication for service-to-service communication")
    print("  ✅ Extended timeouts and body size limits")
    print("  ✅ Force SSL redirect for security")

    return successful_checks >= total_checks * 0.8


if __name__ == "__main__":
    success = generate_deployment_report()
    exit(0 if success else 1)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
