<<<<<<< HEAD
#!/usr/bin/env python3
import socket
import requests

def test_dns_resolution():
    try:
        ip = socket.gethostbyname('api.korenet.cloud')
        print(f"DNS resolution successful: api.korenet.cloud -> {ip}")
        return ip
    except socket.gaierror as e:
        print(f"DNS resolution failed: {e}")
        return None

def test_api_connectivity(ip=None):
    if ip:
        url = f"https://{ip}/api/vault/aggregated-balance"
        headers = {'Host': 'api.korenet.cloud'}
    else:
        url = "https://api.korenet.cloud/api/vault/aggregated-balance"
        headers = {}
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"API connectivity test: {response.status_code} - {response.reason}")
        return response.status_code
    except Exception as e:
        print(f"API connectivity failed: {e}")
        return None

if __name__ == "__main__":
    print("=== DNS and API Connectivity Test ===")
    ip = test_dns_resolution()
    test_api_connectivity(ip)
||||||| merged common ancestors
=======
#!/usr/bin/env python3
import socket
import requests
import os

def test_dns_resolution():
    try:
        ip = socket.gethostbyname('api.korenet.cloud')
        print(f"DNS resolution successful: api.korenet.cloud -> {ip}")
        return ip
    except socket.gaierror as e:
        print(f"DNS resolution failed: {e}")
        return None

def test_api_connectivity(ip=None):
    if ip:
        url = f"https://{ip}/api/vault/aggregated-balance"
        headers = {'Host': 'api.korenet.cloud'}
    else:
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api"
        url = f"{base}/vault/aggregated-balance"
        headers = {}
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"API connectivity test: {response.status_code} - {response.reason}")
        return response.status_code
    except Exception as e:
        print(f"API connectivity failed: {e}")
        return None

if __name__ == "__main__":
    print("=== DNS and API Connectivity Test ===")
    ip = test_dns_resolution()
    test_api_connectivity(ip)
>>>>>>> origin/main
