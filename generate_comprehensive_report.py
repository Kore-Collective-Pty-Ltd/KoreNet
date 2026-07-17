#!/usr/bin/env python3
"""
Generate Comprehensive 11-Page PDF Transaction Report
Using PostPaymentReport gRPC Service
"""

import grpc
import sys
import os

# Import generated proto files
sys.path.insert(0, 'KoreSettlement.Module/Protos')

try:
    from postpaymentreport_pb2 import GeneratePostPaymentReportRequest
    from postpaymentreport_pb2_grpc import PostPaymentReportServiceStub
except ImportError:
    print("ERROR: Proto files not generated. Run:")
    print("python3 -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. KoreSettlement.Module/Protos/postpaymentreport.proto")
    sys.exit(1)

# Transaction details
UETR = "be477db5-7331-405e-8b54-e647968af669"  # From original payment
KORE_ID = "KORE-TXN-20251028-37F85719"  # From actual execution
TRANSFER_ID = "b41b095b-6b34-4d8b-a5a4-eefc89988711"  # From actual execution

print("=" * 80)
print("GENERATING COMPREHENSIVE 11-PAGE PDF TRANSACTION REPORT")
print("=" * 80)
print()
print(f"Transfer ID: {TRANSFER_ID}")
print(f"KoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print()

# Create gRPC channel
channel = grpc.insecure_channel('localhost:50051')
stub = PostPaymentReportServiceStub(channel)

# Build request
request = GeneratePostPaymentReportRequest(
    uetr=UETR,
    pid=KORE_ID,
    force_complete=True
)

print("🚀 Calling PostPaymentReportService.GeneratePostPaymentReport...")
print()

try:
    response = stub.GeneratePostPaymentReport(request, timeout=120)
    
    print("=" * 80)
    print("✅ COMPREHENSIVE REPORT GENERATED")
    print("=" * 80)
    print()
    print(f"Status: {response.status}")
    print(f"KoreID: {response.kore_id}")
    print(f"Consolidated PDF URI: {response.consolidated_pdf_uri}")
    print(f"Consolidated PDF Filename: {response.consolidated_pdf_filename}")
    print()
    
    if response.artifacts:
        print(f"📄 Artifacts Generated: {len(response.artifacts)}")
        for artifact in response.artifacts:
            print(f"   - {artifact.type}: {artifact.artifact_id}")
    
    if response.events:
        print(f"\n📋 Events: {len(response.events)}")
        for event in response.events:
            print(f"   - {event}")
    
    if response.meta:
        print(f"\n🔍 Metadata:")
        for key, value in response.meta.items():
            print(f"   {key}: {value}")
    
    print()
    
except grpc.RpcError as e:
    print("=" * 80)
    print("❌ REPORT GENERATION FAILED")
    print("=" * 80)
    print()
    print(f"Status Code: {e.code()}")
    print(f"Details: {e.details()}")
    print()
    sys.exit(1)

finally:
    channel.close()

print("✅ Report generation complete")
