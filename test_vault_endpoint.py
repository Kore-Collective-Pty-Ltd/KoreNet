#!/usr/bin/env python3
import requests

try:
    response = requests.get('http://localhost:8081/api/vault/12345678-1234-5678-9abc-123456789012/balance', timeout=10)
    print(f'Status: {response.status_code}')
    print(f'Response: {response.text}')
except Exception as e:
    print(f'Error: {e}')
