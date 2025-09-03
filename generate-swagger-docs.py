#!/usr/bin/env python3
"""
Generate and expose Swagger documentation for KoreNet APIs
"""

import requests
import json
import time
import subprocess
import os

def start_korenet_api():
    """Start KoreNet API if not running"""
    API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        API_BASE = "http://localhost:8081/api"
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        if response.status_code == 200:
            print("✅ KoreNet API is already running")
            return True
    except:
        pass
    
    print("🚀 Starting KoreNet API...")
    os.chdir("/home/ubuntu/korenet-enhanced")
    
    subprocess.Popen([
        "dotnet", "run", "--project", "KoreNet.API"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    for i in range(30):
        try:
            response = requests.get(f"{API_BASE}/health", timeout=2)
            if response.status_code == 200:
                print("✅ KoreNet API started successfully")
                return True
        except:
            pass
        time.sleep(2)
    
    print("❌ Failed to start KoreNet API")
    return False

def test_swagger_endpoints():
    """Test Swagger documentation endpoints"""
    print("\n📚 SWAGGER DOCUMENTATION TEST")
    print("=" * 60)
    
    API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        API_BASE = "http://localhost:8081/api"
    endpoints = [
        {
            "name": "Complete KoreNet API",
            "swagger_json": f"{API_BASE}/swagger/v1/swagger.json",
            "swagger_ui": f"{API_BASE}/swagger/index.html"
        },
        {
            "name": "Open Banking API",
            "swagger_json": f"{API_BASE}/swagger/openbanking/swagger.json", 
            "swagger_ui": f"{API_BASE}/swagger/index.html"
        }
    ]
    
    for endpoint in endpoints:
        print(f"\n🔍 Testing {endpoint['name']}...")
        
        try:
            swagger_response = requests.get(endpoint['swagger_json'], timeout=10)
            if swagger_response.status_code == 200:
                swagger_data = swagger_response.json()
                print(f"✅ Swagger JSON: {endpoint['swagger_json']}")
                print(f"   Title: {swagger_data.get('info', {}).get('title', 'N/A')}")
                print(f"   Version: {swagger_data.get('info', {}).get('version', 'N/A')}")
                print(f"   Paths: {len(swagger_data.get('paths', {}))}")
                
                components = swagger_data.get('components', {})
                schemas = components.get('schemas', {})
                print(f"   Schemas: {len(schemas)}")
            else:
                print(f"❌ Swagger JSON failed: {swagger_response.status_code}")
        except Exception as e:
            print(f"❌ Swagger JSON error: {e}")
        
        try:
            ui_response = requests.get(endpoint['swagger_ui'], timeout=10)
            if ui_response.status_code == 200:
                print(f"✅ Swagger UI: {endpoint['swagger_ui']}")
            else:
                print(f"❌ Swagger UI failed: {ui_response.status_code}")
        except Exception as e:
            print(f"❌ Swagger UI error: {e}")
    
    print(f"\n🌐 PUBLIC ACCESS URLS:")
    print(f"📖 Complete API Documentation: {API_BASE}/swagger/index.html")
    print(f"📋 Complete API JSON: {API_BASE}/swagger/v1/swagger.json")
    print(f"🏦 Open Banking API JSON: {API_BASE}/swagger/openbanking/swagger.json")
    print(f"🔗 Interactive Swagger UI: {API_BASE}/swagger")
    
    print("\n" + "=" * 60)

def main():
    if start_korenet_api():
        time.sleep(5)
        test_swagger_endpoints()
    else:
        print("❌ Cannot test Swagger - API failed to start")

if __name__ == "__main__":
    main()
