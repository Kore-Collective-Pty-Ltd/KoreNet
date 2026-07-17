#!/usr/bin/env python3
"""
Test complete DAO-style approval workflow with user onboarding integration
"""

import requests
import json
import jwt
import base64
from datetime import datetime, timedelta, timezone


def generate_jwt(user_id, username, role="vault_operator"):
    """Generate JWT for testing"""
    import os

    jwt_secret_b64 = os.getenv("JWT_SECRET")
    if not jwt_secret_b64:
        raise ValueError("JWT_SECRET environment variable is required for testing")

    try:
        jwt_secret = base64.b64decode(jwt_secret_b64)
    except:
        jwt_secret = jwt_secret_b64.encode("utf-8")

    payload = {
        "sub": user_id,
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=2)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": username,
        "role": role,
        "vault_access": ["kcsa"],
    }

    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def test_complete_dao_workflow():
    """Test complete DAO workflow from user onboarding to payment approval"""
    print("🏛️ Testing Complete DAO Workflow")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"

    print("\n👤 Step 1: Register New VIP User")
    registration_response = requests.post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "Treasury Manager",
            "email": "treasury@korenet.vip",
            "userType": "vip",
            "requestedVaultAccess": ["kcsa"],
        },
        headers={"Content-Type": "application/json"},
    )

    print(f"Registration Status: {registration_response.status_code}")
    if registration_response.status_code == 200:
        reg_data = registration_response.json()
        print(f"✅ User registered: {reg_data.get('username')}")

        print("\n👨‍💼 Step 2: Admin Approval for Vault Access")
        admin_jwt = generate_jwt("admin@korenet.vip", "admin@korenet.vip", "admin")

        approval_response = requests.post(
            f"{base_url}/api/onboarding/approve-user",
            json={"userId": reg_data.get("userId"), "approvedVaultAccess": ["kcsa"]},
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin_jwt}",
            },
        )

        print(f"Approval Status: {approval_response.status_code}")
        if approval_response.status_code == 200:
            print("✅ User approved for KCSA vault access")

            print("\n💰 Step 3: Initiate Payment with DAO Approval")
            user_jwt = generate_jwt(
                reg_data.get("userId"), reg_data.get("username"), "vault_operator"
            )

            payment_request = {
                "paymentType": "crypto_withdrawal",
                "amount": 1000.0,
                "currency": "USDT",
                "fromVaultId": "12345678-1234-5678-9abc-123456789012",
                "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                "description": "DAO-approved USDT transfer",
                "metadata": '{"priority": "high", "department": "treasury"}',
            }

            initiate_response = requests.post(
                f"{base_url}/api/approval/initiate-payment",
                json=payment_request,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {user_jwt}",
                },
            )

            print(f"Payment Initiation Status: {initiate_response.status_code}")
            if initiate_response.status_code == 200:
                initiate_data = initiate_response.json()
                print(
                    f"✅ Payment approval request created: {initiate_data.get('requestId')}"
                )

                request_id = initiate_data.get("requestId")

                print("\n✅ Step 4: First Approver Vote")
                approver1_jwt = generate_jwt(
                    "bryan.maiden@korenet.vip",
                    "bryan.maiden@korenet.vip",
                    "vault_admin",
                )

                vote1_response = requests.post(
                    f"{base_url}/api/approval/vote",
                    json={
                        "requestId": request_id,
                        "decision": "Approve",
                        "reason": "Approved by Bryan Maiden - amount within limits",
                    },
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {approver1_jwt}",
                    },
                )

                print(f"Vote 1 Status: {vote1_response.status_code}")
                if vote1_response.status_code == 200:
                    print("✅ First approval vote submitted")

                    print("\n✅ Step 5: Second Approver Vote")
                    approver2_jwt = generate_jwt(
                        "cfo.authorized@korenet.vip",
                        "cfo.authorized@korenet.vip",
                        "vault_admin",
                    )

                    vote2_response = requests.post(
                        f"{base_url}/api/approval/vote",
                        json={
                            "requestId": request_id,
                            "decision": "Approve",
                            "reason": "Approved by CFO - treasury operations",
                        },
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {approver2_jwt}",
                        },
                    )

                    print(f"Vote 2 Status: {vote2_response.status_code}")
                    if vote2_response.status_code == 200:
                        vote2_data = vote2_response.json()
                        print(f"✅ Second approval vote submitted")
                        print(f"Payment Approved: {vote2_data.get('isApproved')}")

                        if vote2_data.get("isApproved"):
                            print("\n🚀 Step 6: Execute Approved Transfer")
                            transfer_request = {
                                "request": {
                                    "fromVaultId": payment_request["fromVaultId"],
                                    "toAddress": payment_request["toAddress"],
                                    "amount": payment_request["amount"],
                                    "currency": payment_request["currency"],
                                    "transferType": "crypto_withdrawal",
                                    "description": payment_request["description"],
                                    "signatures": [
                                        {
                                            "signer": "bryan.maiden@korenet.vip",
                                            "signature": "0x" + "a" * 128,
                                            "publicKey": "0x04" + "b" * 126,
                                            "algorithm": "ECDSA-SHA256",
                                            "timestamp": datetime.now(
                                                timezone.utc
                                            ).isoformat(),
                                        },
                                        {
                                            "signer": "cfo.authorized@korenet.vip",
                                            "signature": "0x" + "c" * 128,
                                            "publicKey": "0x04" + "d" * 126,
                                            "algorithm": "ECDSA-SHA256",
                                            "timestamp": datetime.now(
                                                timezone.utc
                                            ).isoformat(),
                                        },
                                    ],
                                }
                            }

                            transfer_response = requests.post(
                                f"{base_url}/api/transfer/crypto-transfer",
                                json=transfer_request,
                                headers={
                                    "Content-Type": "application/json",
                                    "Authorization": f"Bearer {user_jwt}",
                                },
                            )

                            print(f"Transfer Status: {transfer_response.status_code}")
                            if transfer_response.status_code == 200:
                                transfer_data = transfer_response.json()
                                print(
                                    f"✅ DAO-approved transfer executed: {transfer_data.get('transferId')}"
                                )
                                print(
                                    f"Blockchain TX: {transfer_data.get('blockchainTxId')}"
                                )
                                return True
                            else:
                                print(f"❌ Transfer failed: {transfer_response.text}")
                        else:
                            print("⚠️ Payment not yet approved")
                    else:
                        print(f"❌ Second vote failed: {vote2_response.text}")
                else:
                    print(f"❌ First vote failed: {vote1_response.text}")
            else:
                print(f"❌ Payment initiation failed: {initiate_response.text}")
        else:
            print(f"❌ User approval failed: {approval_response.text}")
    else:
        print(f"❌ User registration failed: {registration_response.text}")

    return False


def test_approval_rules_management():
    """Test approval rules management"""
    print("\n🔧 Testing Approval Rules Management")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"
    admin_jwt = generate_jwt("admin@korenet.vip", "admin@korenet.vip", "admin")

    print("\n📋 Get Current Approval Rules")
    rules_response = requests.get(
        f"{base_url}/api/approval/rules",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )

    print(f"Rules Status: {rules_response.status_code}")
    if rules_response.status_code == 200:
        rules_data = rules_response.json()
        print(f"✅ Found {len(rules_data.get('rules', []))} approval rules")
        for rule in rules_data.get("rules", []):
            print(f"  - {rule.get('description')}")

        print("\n➕ Create New Approval Rule")
        new_rule = {
            "paymentType": "test_payment",
            "minAmount": 100.0,
            "maxAmount": 1000.0,
            "currency": "USD",
            "requiredApprovers": ["bryan.maiden@korenet.vip"],
            "requiredApprovalCount": 1,
            "expirationHours": 6,
            "description": "Test payment rule for small amounts",
        }

        create_response = requests.post(
            f"{base_url}/api/approval/rules",
            json=new_rule,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin_jwt}",
            },
        )

        print(f"Create Rule Status: {create_response.status_code}")
        if create_response.status_code == 200:
            print("✅ New approval rule created successfully")
            return True
        else:
            print(f"❌ Rule creation failed: {create_response.text}")
    else:
        print(f"❌ Rules retrieval failed: {rules_response.text}")

    return False


if __name__ == "__main__":
    print("🏛️ KoreNet Complete DAO Workflow Test")
    print("=" * 60)

    workflow_success = test_complete_dao_workflow()
    rules_success = test_approval_rules_management()

    print("\n📊 Complete DAO Workflow Results")
    print("=" * 60)
    print(f"Complete DAO Workflow: {'✅ PASSED' if workflow_success else '❌ FAILED'}")
    print(f"Approval Rules Management: {'✅ PASSED' if rules_success else '❌ FAILED'}")

    if workflow_success and rules_success:
        print("\n🎉 Complete DAO workflow operational!")
        print("✅ User onboarding integrated with approval system")
        print("✅ Automated payment routing working")
        print("✅ User-friendly approval interface functional")
        print("✅ Multi-signature validation with DAO voting")
    else:
        print("\n⚠️ Some components need attention. Check logs above.")

    exit(0 if (workflow_success and rules_success) else 1)
