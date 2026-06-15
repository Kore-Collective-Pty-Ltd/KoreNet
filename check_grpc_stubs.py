#!/usr/bin/env python3
"""Check availability of gRPC stubs for KoreNet"""

import sys

sys.path.insert(0, "/home/ubuntu/repos/KoreNet")

print("Checking gRPC stub availability...\n")

try:
    from fabric.payments.v1 import payments_pb2, payments_pb2_grpc

    print("✅ fabric.payments.v1 stubs available")
except Exception as e:
    print(f"❌ fabric.payments.v1 stubs not available: {e}")

try:
    from KoreSettlement.Module.Protos import koresettlement_pb2, koresettlement_pb2_grpc

    print("✅ koresettlement stubs available")
except Exception as e:
    print(f"❌ koresettlement stubs not available: {e}")

try:
    from KoreSettlement.Module.Protos import (
        postpaymentreport_pb2,
        postpaymentreport_pb2_grpc,
    )

    print("✅ postpaymentreport stubs available")
except Exception as e:
    print(f"❌ postpaymentreport stubs not available: {e}")
