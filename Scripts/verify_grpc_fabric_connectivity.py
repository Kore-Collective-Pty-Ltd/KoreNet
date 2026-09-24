#!/usr/bin/env python3
"""
Comprehensive gRPC and Fabric connectivity verification script for KoreNet.
This script verifies actual gRPC connectivity to Fabric.Data service,
not just health endpoint checks.
"""

import grpc
import sys
import os
import json
from datetime import datetime

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "Fabric.Data", "Protos")
)

try:
    import payments_pb2
    import payments_pb2_grpc
except ImportError:
    print("ERROR: Could not import generated protobuf files.")
    print(
        "Please ensure payments_pb2.py and payments_pb2_grpc.py exist in Fabric.Data/Protos/"
    )
    sys.exit(1)


def test_grpc_connectivity(endpoint: str, use_tls: bool = False):
    """
    Test gRPC connectivity to Fabric.Data service.

    Args:
        endpoint: The gRPC endpoint (e.g., "fabric.data.korenet.cloud:443" or "localhost:50051")
        use_tls: Whether to use TLS for the connection
    """
    print(f"\n{'='*80}")
    print(f"Testing gRPC connectivity to: {endpoint}")
    print(f"TLS Enabled: {use_tls}")
    print(f"{'='*80}\n")

    try:
        if use_tls:
            credentials = grpc.ssl_channel_credentials()
            channel = grpc.secure_channel(endpoint, credentials)
        else:
            channel = grpc.insecure_channel(endpoint)

        stub = payments_pb2_grpc.PaymentsStub(channel)

        print("✓ gRPC channel created successfully")

        try:
            grpc.channel_ready_future(channel).result(timeout=10)
            print("✓ gRPC channel is ready")
        except grpc.FutureTimeoutError:
            print("✗ gRPC channel connection timeout (10s)")
            return False

        print("\nAttempting test gRPC call (dry run)...")
        request = payments_pb2.ExecuteWiseGbpTransferRequest(
            account_holder="Test Account",
            iban="GB00TEST00000000000000",
            swift_bic="TESTGB00",
            currency="GBP",
            amount=1.0,
            reference="gRPC connectivity test",
            flash_settle=False,
            anchoring=False,
            source_bridge="test",
            payout_route="test",
            signers=["test-signer"],
            approved_execution=False,
            dry_run=True,  # Important: dry run mode
        )

        try:
            response = stub.ExecuteWiseGbpTransfer(request, timeout=30)
            print(f"✓ gRPC call successful!")
            print(f"  Response status: {response.status}")
            print(f"  Transfer ID: {response.transfer_id}")
            print(f"  KoreID: {response.kore_id}")
            return True

        except grpc.RpcError as e:
            print(f"✗ gRPC call failed: {e.code()}")
            print(f"  Details: {e.details()}")

            if e.code() in [
                grpc.StatusCode.UNAUTHENTICATED,
                grpc.StatusCode.PERMISSION_DENIED,
            ]:
                print(
                    "\n  Note: Authentication error is expected without proper credentials."
                )
                print("  This confirms the gRPC service is reachable and responding.")
                return True

            return False

    except Exception as e:
        print(f"✗ Connection failed: {type(e).__name__}: {str(e)}")
        return False
    finally:
        try:
            channel.close()
        except:
            pass


def test_dns_resolution(hostname: str):
    """Test DNS resolution for a hostname."""
    import socket

    print(f"\n{'='*80}")
    print(f"Testing DNS resolution for: {hostname}")
    print(f"{'='*80}\n")

    try:
        ip_addresses = socket.getaddrinfo(hostname, None)
        unique_ips = set([addr[4][0] for addr in ip_addresses])

        print(f"✓ DNS resolution successful")
        print(f"  Resolved IPs: {', '.join(unique_ips)}")
        return True
    except socket.gaierror as e:
        print(f"✗ DNS resolution failed: {e}")
        return False


def main():
    """Main verification routine."""
    print("\n" + "=" * 80)
    print("KoreNet gRPC and Fabric Connectivity Verification")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("=" * 80)

    results = {}

    endpoints = [
        ("fabric.data.korenet.cloud:443", True, "Production Fabric.Data (TLS)"),
        ("fabric.korenet.cloud:443", True, "Production Fabric (TLS)"),
        ("localhost:50051", False, "Local Fabric.Data (no TLS)"),
        ("fabric-data:5001", False, "Cluster Internal Fabric.Data"),
    ]

    dns_hosts = [
        "api.korenet.cloud",
        "fabric.data.korenet.cloud",
        "fabric.korenet.cloud",
    ]

    print("\n" + "=" * 80)
    print("PHASE 1: DNS Resolution Tests")
    print("=" * 80)

    for hostname in dns_hosts:
        results[f"dns_{hostname}"] = test_dns_resolution(hostname)

    print("\n" + "=" * 80)
    print("PHASE 2: gRPC Connectivity Tests")
    print("=" * 80)

    for endpoint, use_tls, description in endpoints:
        print(f"\n--- Testing: {description} ---")
        results[f"grpc_{endpoint}"] = test_grpc_connectivity(endpoint, use_tls)

    print("\n" + "=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80 + "\n")

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    print(f"Tests Passed: {passed}/{total}\n")

    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {status}: {test_name}")

    print("\n" + "=" * 80)
    print("RECOMMENDATIONS")
    print("=" * 80 + "\n")

    if not results.get("dns_api.korenet.cloud"):
        print("⚠ DNS Issue: api.korenet.cloud does not resolve")
        print("  Action Required: Configure DNS A record for api.korenet.cloud")
        print("  Expected IP: Check Kubernetes ingress LoadBalancer IP")
        print()

    if not any(v for k, v in results.items() if k.startswith("grpc_")):
        print("⚠ gRPC Issue: No gRPC endpoints are reachable")
        print("  Action Required:")
        print("  1. Verify Fabric.Data service is deployed and running")
        print("  2. Check ingress configuration for gRPC support")
        print("  3. Verify HTTP/2 is enabled on ingress")
        print("  4. Check firewall/network policies")
        print()

    if results.get("dns_api.korenet.cloud") and any(
        v for k, v in results.items() if k.startswith("grpc_")
    ):
        print("✓ System appears healthy!")
        print("  DNS resolution working")
        print("  gRPC connectivity confirmed")
        print("  Fabric layer is accessible")
        print()

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
