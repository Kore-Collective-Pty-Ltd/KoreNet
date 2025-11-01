#!/usr/bin/env python3
import requests
import jwt
import hashlib
import time
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()

payload = {
    "sub": "bryan@korenet.cloud",
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "exp": int(time.time()) + 3600,
    "iat": int(time.time()),
    "name": "Bryan Maiden",
    "email": "bryan@korenet.cloud",
    "role": "superadmin",
}

token = jwt.encode(payload, key_bytes, algorithm="HS256")
headers = {
    "Host": "api.korenet.cloud",
    "Content-Type": "application/json",
    "Authorization": f"Bearer {token}",
}


def test_vault_endpoint():
    """Test vault creation endpoint"""
    print("Testing vault creation endpoint...")
    response = requests.get(
        "https://4.156.27.147/api/vault/paylockx",
        headers=headers,
        verify=False,
        timeout=10,
    )
    print(f"GET Status: {response.status_code}")
    print(f"GET Response: {response.text[:200]}")

    vault_data = {
        "ownerId": "bryan@korenet.cloud",
        "initialBalance": 1000,
        "authorizedSigners": ["bryan-maiden", "general-benjii", "koresafe-admin"],
        "signatureThreshold": 2,
    }

    response = requests.post(
        "https://4.156.27.147/api/vault/paylockx",
        headers=headers,
        json=vault_data,
        verify=False,
        timeout=10,
    )
    print(f"POST Status: {response.status_code}")
    print(f"POST Response: {response.text[:500]}")


if __name__ == "__main__":
    test_vault_endpoint()
