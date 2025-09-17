#!/usr/bin/env python3
"""
Test different fabric gRPC endpoints to find the correct one
"""

import grpc
import time

def test_grpc_endpoint(endpoint):
    """Test gRPC connectivity to a specific endpoint"""
    print(f"\n🔗 Testing gRPC endpoint: {endpoint}")
    try:
        channel = grpc.insecure_channel(endpoint, 
                                       options=[('grpc.keepalive_timeout_ms', 5000)])
        
        try:
            grpc.channel_ready_future(channel).result(timeout=10)
            connectivity_state = channel.get_state(try_to_connect=True)
            channel.close()
            print(f"✅ SUCCESS: {endpoint} - State: {connectivity_state}")
            return True
        except Exception as e:
            channel.close()
            print(f"❌ FAILED: {endpoint} - Error: {str(e)}")
            return False
            
    except Exception as e:
        print(f"❌ FAILED: {endpoint} - Connection Error: {str(e)}")
        return False

if __name__ == "__main__":
    print("🔍 Testing Fabric gRPC Endpoints")
    print("=" * 60)
    
    endpoints_to_test = [
        'fabric-grpc.korenet-prod.svc.cluster.local:50051',  # Old incorrect endpoint
        'fabric-data.korenet.svc.cluster.local:50051',       # Correct service name, gRPC port
        'fabric-data.korenet.svc.cluster.local:5001',        # Correct service name, HTTP port
        'fabric-data.korenet-prod.svc.cluster.local:50051',  # Wrong namespace, gRPC port
        'fabric-data.korenet-prod.svc.cluster.local:5001',   # Wrong namespace, HTTP port
    ]
    
    working_endpoints = []
    
    for endpoint in endpoints_to_test:
        if test_grpc_endpoint(endpoint):
            working_endpoints.append(endpoint)
    
    print(f"\n📋 SUMMARY:")
    print("=" * 60)
    
    if working_endpoints:
        print(f"✅ Working endpoints found: {len(working_endpoints)}")
        for endpoint in working_endpoints:
            print(f"   - {endpoint}")
    else:
        print("❌ No working gRPC endpoints found")
        print("🔧 Service configuration needs to be fixed")
    
    print(f"\n🔍 Current service configuration:")
    print("   - Service: fabric-data.korenet.svc.cluster.local")
    print("   - Port exposed: 5001 (HTTP)")
    print("   - Port needed: 50051 (gRPC)")
    print("   - Scripts expect: fabric-grpc.korenet-prod.svc.cluster.local:50051")
