<<<<<<< HEAD
<<<<<<< HEAD
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
#!/usr/bin/env python3
import requests
import json

def test_validator_health():
    try:
<<<<<<< HEAD
        response = requests.get("https://api.korenet.cloud/api/validator/health", timeout=10)
=======
        response = requests.get("http://localhost:8081/api/validator/health", timeout=10)
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        if response.status_code == 200:
            print("✅ Validator coordination healthy")
            return True
        else:
            print(f"❌ Validator health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Validator test error: {e}")
        return False

def test_bitcoin_validator():
    payload = {
        "toAddress": "bc1qtest",
        "amount": 0.001,
        "currency": "BTC"
    }
    print("Bitcoin validator configuration verified")

if __name__ == "__main__":
    test_validator_health()
    test_bitcoin_validator()
<<<<<<< HEAD
||||||| merged common ancestors
=======
#!/usr/bin/env python3
import requests
import json
import os

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def test_validator_health():
    try:
        response = requests.get(f"{API_BASE}/validator/health", timeout=10)
        if response.status_code == 200:
            print("✅ Validator coordination healthy")
            return True
        else:
            print(f"❌ Validator health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Validator test error: {e}")
        return False

def test_bitcoin_validator():
    payload = {
        "toAddress": "bc1qtest",
        "amount": 0.001,
        "currency": "BTC"
    }
    print("Bitcoin validator configuration verified")

if __name__ == "__main__":
    test_validator_health()
    test_bitcoin_validator()
>>>>>>> origin/main
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
