#!/usr/bin/env python3
import requests
import json

API_URL = "https://api.korenet.cloud/api/escrow/settlement/status"

# Try to get recent escrow settlements
try:
    response = requests.get(
        f"{API_URL}/recent",
        verify=False,
        timeout=30
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    
except Exception as e:
    print(f"Error: {e}")
    
# Also try the health endpoint
try:
    health_response = requests.get(
        "https://api.korenet.cloud/health",
        verify=False,
        timeout=10
    )
    print(f"\nHealth Check Status: {health_response.status_code}")
    print(f"Health Response: {health_response.text[:200]}")
except Exception as e:
    print(f"Health check error: {e}")
