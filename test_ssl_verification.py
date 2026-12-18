#!/usr/bin/env python3
"""
Test SSL certificate verification for KoreNet endpoints
"""

import requests
import urllib3
import ssl
import socket


def test_ssl_verification():
    """Test SSL verification for api.korenet.cloud"""
    print("🔧 Testing SSL certificate fixes for api.korenet.cloud...")

    endpoints = [
        "https://api.korenet.cloud/health",
        "https://fabric.korenet.cloud/health",
    ]

    for endpoint in endpoints:
        print(f"\n🔍 Testing {endpoint}...")
        try:
            response = requests.get(endpoint, timeout=10, verify=True)
            print(f"✅ SSL verification successful: {response.status_code}")
        except requests.exceptions.SSLError as e:
            print(f"❌ SSL Error: {e}")
        except requests.exceptions.ConnectionError as e:
            print(f"⚠️ Connection Error: {e}")
        except Exception as e:
            print(f"⚠️ Other error: {e}")


if __name__ == "__main__":
    test_ssl_verification()
