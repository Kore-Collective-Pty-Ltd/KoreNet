import urllib.request
import json
import sys

url = "http://localhost:18080/api/investec/InvestecOnboarding/issue-card"
body = {
    "accountId": "92a5938c-c51a-48f8-a6fe-d267059bab43",
    "cardholderName": "Bryan Wayne Maiden",
    "cardType": "Investec Premier Card",
    "cardNetwork": "Visa",
    "productCode": "PREMIER",
    "spendingLimit": 10000000,
    "currency": "ZAR",
    "internationalEnabled": True,
    "contactlessEnabled": True,
    "deliveryAddress": {
        "street": "4 Benson Place",
        "city": "Northcliff",
        "province": "Gauteng",
        "postalCode": "2195",
        "country": "South Africa"
    }
}

data = json.dumps(body).encode("utf-8")
req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        print(f"HTTP Status: {resp.status}")
        print(resp.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    print(f"HTTP Error: {e.code}")
    print(e.read().decode("utf-8"))
except Exception as e:
    print(f"Exception: {e}")
