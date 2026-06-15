#!/usr/bin/env python3
"""
Diagnose KoreNet API connectivity and DNS issues
"""

import json
import socket
import sys
from urllib.parse import urlparse

import requests


def test_dns_resolution(hostname):
    """Test DNS resolution for a hostname"""
    try:
        print(f"🔍 Testing DNS resolution for {hostname}...")
        ip_address = socket.gethostbyname(hostname)
        print(f"✅ DNS Resolution: {hostname} -> {ip_address}")
        return ip_address
    except socket.gaierror as e:
        print(f"❌ DNS Resolution failed: {e}")
        return None


def test_api_endpoint(url, timeout=10):
    """Test API endpoint connectivity"""
    try:
        print(f"🌐 Testing endpoint: {url}")
        response = requests.get(url, timeout=timeout, verify=True)
        print(f"Status Code: {response.status_code}")
        print(f"Headers: {dict(response.headers)}")
        if response.status_code == 200:
            try:
                content = response.json()
                print(f"Response: {json.dumps(content, indent=2)}")
            except:
                print(f"Response: {response.text[:500]}")
        else:
            print(f"Error Response: {response.text[:500]}")
        return response
    except requests.exceptions.RequestException as e:
        print(f"❌ Connection failed: {e}")
        return None


def test_swagger_endpoint(base_url):
    """Test swagger endpoint accessibility"""
    swagger_urls = [
        f"{base_url}/swagger",
        f"{base_url}/swagger/index.html",
        f"{base_url}/swagger/v1/swagger.json",
    ]

    for url in swagger_urls:
        print(f"\n📋 Testing Swagger: {url}")
        response = test_api_endpoint(url)
        if response and response.status_code == 200:
            print(f"✅ Swagger accessible at: {url}")
        else:
            print(f"❌ Swagger not accessible at: {url}")


def main():
    print("🔧 KoreNet API Connectivity Diagnosis")
    print("=" * 60)

    hostname = "api.korenet.cloud"
    ip_address = test_dns_resolution(hostname)

    base_urls = [
        "https://api.korenet.cloud",
        "https://api.korenet.cloud/api",
        "https://api.korenet.cloud/api/v1",
    ]

    for base_url in base_urls:
        print(f"\n🚀 Testing base URL: {base_url}")

        health_response = test_api_endpoint(f"{base_url}/health")

        info_response = test_api_endpoint(f"{base_url}/info")

        test_swagger_endpoint(base_url)

    if ip_address:
        print(f"\n🎯 Testing direct IP access: {ip_address}")
        direct_urls = [
            f"https://{ip_address}/health",
            f"https://{ip_address}/api/health",
            f"https://{ip_address}/api/v1/health",
        ]

        for url in direct_urls:
            test_api_endpoint(url)

    print("\n" + "=" * 60)
    print("🏁 Diagnosis complete")


if __name__ == "__main__":
    main()
