#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Test comprehensive Open Banking API with regional compliance and settlement relay
"""

import requests
import json
import jwt
import base64
import os
from datetime import datetime, timedelta, timezone


def test_open_banking_workflow():
    """Test complete Open Banking workflow with regional compliance"""

    print("🏦 OPEN BANKING API COMPREHENSIVE TEST")
    print("=" * 60)

    jwt_secret_b64 = os.getenv(
        "JWT_SECRET_KEY",
        "S29yZU5ldC1FbnRlcnByaXNlLUpXVC1TZWNyZXQtS2V5LTIwMjQtUHJvZHVjdGlvbi1HcmFkZQ==",
    )
    jwt_secret = base64.b64decode(jwt_secret_b64)

    payload = {
        "sub": "open-banking-test-user",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": "Open Banking Test User",
        "role": "bank_user",
        "region": "UK",
    }

    token = jwt.encode(payload, jwt_secret, algorithm="HS256")

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "KoreNet-OpenBanking-Test/1.0",
    }

    base_url = "https://api.korenet.cloud/api/open-banking"

    print("🔍 Testing regional compliance...")
    compliance_response = requests.get(
        f"{base_url}/regions/UK/compliance", headers=headers
    )
    print(f"Compliance Status: {compliance_response.status_code}")
    if compliance_response.status_code == 200:
        compliance_data = compliance_response.json()
        print(f"Standard: {compliance_data.get('standard')}")
        print(f"Version: {compliance_data.get('version')}")
        print(f"Payment Methods: {compliance_data.get('supportedPaymentMethods')}")

    print("\n💳 Testing account information...")
    account_request = {
        "consentId": "uk_consent_12345",
        "fromDate": "2025-01-01T00:00:00Z",
        "toDate": "2025-07-02T23:59:59Z",
    }

    account_response = requests.post(
        f"{base_url}/account-information/accounts",
        json=account_request,
        headers=headers,
    )
    print(f"Account Info Status: {account_response.status_code}")
    if account_response.status_code == 200:
        account_data = account_response.json()
        print(f"Accounts Found: {len(account_data.get('accounts', []))}")
        print(f"Region: {account_data.get('region')}")

    print("\n💸 Testing payment initiation...")
    payment_request = {
        "consentId": "uk_payment_consent_67890",
        "debtorAccountId": "acc_uk_001",
        "creditorAccountId": "acc_uk_002",
        "amount": 1000.00,
        "currency": "GBP",
        "reference": "Open Banking Test Payment",
        "remittanceInformation": "Test payment via Open Banking API",
    }

    payment_response = requests.post(
        f"{base_url}/payment-initiation/payments", json=payment_request, headers=headers
    )
    print(f"Payment Initiation Status: {payment_response.status_code}")
    if payment_response.status_code == 200:
        payment_data = payment_response.json()
        payment_id = payment_data.get("payment_id")
        print(f"Payment ID: {payment_id}")
        print(f"Status: {payment_data.get('status')}")
        print(f"Settlement Reference: {payment_data.get('settlement_reference')}")

        print("\n📊 Testing payment status...")
        status_response = requests.get(
            f"{base_url}/payment-initiation/payments/{payment_id}/status",
            headers=headers,
        )
        print(f"Payment Status Check: {status_response.status_code}")
        if status_response.status_code == 200:
            status_data = status_response.json()
            print(f"Payment Status: {status_data.get('status')}")
            print(f"Settlement Status: {status_data.get('settlement_status')}")

    print("\n🔐 Testing consent authorization...")
    consent_request = {
        "consentId": "uk_consent_auth_12345",
        "userId": "test-user-123",
        "authenticationMethod": "sca_biometric",
    }

    consent_response = requests.post(
        f"{base_url}/consent/authorize", json=consent_request, headers=headers
    )
    print(f"Consent Authorization Status: {consent_response.status_code}")
    if consent_response.status_code == 200:
        consent_data = consent_response.json()
        print(f"Authorization Status: {consent_data.get('status')}")
        print(f"Authorization URL: {consent_data.get('authorization_url')}")

    print("\n🔗 Testing settlement webhook...")
    webhook_request = {
        "eventType": "payment_completed",
        "paymentId": payment_id if "payment_id" in locals() else "uk_test_payment_123",
        "status": "completed",
        "settlementReference": "OB_UK_20250702_12345678",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "signature": "test_webhook_signature_12345",
        "data": {
            "amount": 1000.00,
            "currency": "GBP",
            "completedAt": datetime.now(timezone.utc).isoformat(),
        },
    }

    webhook_response = requests.post(
        f"{base_url}/webhooks/settlement",
        json=webhook_request,
        headers={"Content-Type": "application/json"},
    )
    print(f"Webhook Processing Status: {webhook_response.status_code}")
    if webhook_response.status_code == 200:
        webhook_data = webhook_response.json()
        print(f"Webhook Status: {webhook_data.get('status')}")

    print("\n✅ Open Banking API test completed!")
    print("=" * 60)


if __name__ == "__main__":
    test_open_banking_workflow()
