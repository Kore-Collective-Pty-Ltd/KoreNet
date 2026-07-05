#!/usr/bin/env python3
"""Check gRPC rollback service connectivity"""
import grpc
import sys

try:
    channel = grpc.insecure_channel("localhost:50051")
    grpc.channel_ready_future(channel).result(timeout=5)
    print("✅ gRPC service is reachable on localhost:50051")
    channel.close()
    sys.exit(0)
except Exception as e:
    print(f"❌ gRPC service not reachable: {e}")
    sys.exit(1)
