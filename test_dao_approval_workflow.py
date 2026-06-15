#!/usr/bin/env python3
"""
Test DAO-style approval workflow for automated payment routing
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


def test_dao_approval_workflow():
    """Test complete DAO-style approval workflow"""
    print("🏛️ Testing DAO-Style Approval Workflow")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"

    print("\n📝 Step 1: Initiate Payment Approval Request")
    initiator_jwt = generate_jwt(
        "bryan.maiden@korenet.vip", "bryan.maiden@korenet.vip", "vault_operator"
    )

    payment_request = {
        "paymentType": "crypto_withdrawal",
        "amount": 1000.0,
        "currency": "USDT",
        "fromVaultId": "12345678-1234-5678-9abc-123456789012",
        "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
        "description": "Evening operations: 1000 USDT transfer from KCSA vault",
        "metadata": '{"priority": "high", "department": "treasury"}',
    }

    initiate_response = requests.post(
        f"{base_url}/api/approval/initiate-payment",
        json=payment_request,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {initiator_jwt}",
        },
    )

    print(f"Initiation Status: {initiate_response.status_code}")
    if initiate_response.status_code == 200:
        initiate_data = initiate_response.json()
        print(f"✅ Approval request created: {initiate_data.get('requestId')}")
        print(f"Payment ID: {initiate_data.get('paymentId')}")
        print(f"Required approvers: {initiate_data.get('requiredApprovers')}")
        print(f"Required approval count: {initiate_data.get('requiredApprovalCount')}")

        request_id = initiate_data.get("requestId")

        print("\n👥 Step 2: Check Pending Approvals for Approvers")
        approver1_jwt = generate_jwt(
            "cfo.authorized@korenet.vip", "cfo.authorized@korenet.vip", "vault_admin"
        )

        pending_response = requests.get(
            f"{base_url}/api/approval/pending",
            headers={"Authorization": f"Bearer {approver1_jwt}"},
        )

        print(f"Pending Approvals Status: {pending_response.status_code}")
        if pending_response.status_code == 200:
            pending_data = pending_response.json()
            print(f"✅ Pending approvals found: {pending_data.get('count')}")

            print("\n✅ Step 3: Submit First Approval Vote")
            vote_request = {
                "requestId": request_id,
                "decision": "Approve",
                "reason": "Approved for evening operations - amount within limits",
            }

            vote1_response = requests.post(
                f"{base_url}/api/approval/vote",
                json=vote_request,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {approver1_jwt}",
                },
            )

            print(f"Vote 1 Status: {vote1_response.status_code}")
            if vote1_response.status_code == 200:
                vote1_data = vote1_response.json()
                print(f"✅ First vote submitted: {vote1_data.get('status')}")

                print("\n✅ Step 4: Submit Second Approval Vote")
                approver2_jwt = generate_jwt(
                    "bryan.maiden@korenet.vip",
                    "bryan.maiden@korenet.vip",
                    "vault_admin",
                )

                vote2_response = requests.post(
                    f"{base_url}/api/approval/vote",
                    json=vote_request,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {approver2_jwt}",
                    },
                )

                print(f"Vote 2 Status: {vote2_response.status_code}")
                if vote2_response.status_code == 200:
                    vote2_data = vote2_response.json()
                    print(f"✅ Second vote submitted: {vote2_data.get('status')}")
                    print(f"Is Approved: {vote2_data.get('isApproved')}")

                    if vote2_data.get("isApproved"):
                        print("\n💰 Step 5: Execute Approved Transfer")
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
                                        "signer": "cfo.authorized@korenet.vip",
                                        "signature": "0x" + "a" * 128,
                                        "publicKey": "0x04" + "b" * 126,
                                        "algorithm": "ECDSA-SHA256",
                                        "timestamp": datetime.now(
                                            timezone.utc
                                        ).isoformat(),
                                    },
                                    {
                                        "signer": "bryan.maiden@korenet.vip",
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
                                "Authorization": f"Bearer {initiator_jwt}",
                            },
                        )

                        print(f"Transfer Status: {transfer_response.status_code}")
                        if transfer_response.status_code == 200:
                            transfer_data = transfer_response.json()
                            print(
                                f"✅ Transfer executed: {transfer_data.get('transferId')}"
                            )
                            print(
                                f"Blockchain TX: {transfer_data.get('blockchainTxId')}"
                            )
                            return True
                        else:
                            print(f"❌ Transfer failed: {transfer_response.text}")
                    else:
                        print("⚠️ Payment not yet approved - need more votes")
                else:
                    print(f"❌ Second vote failed: {vote2_response.text}")
            else:
                print(f"❌ First vote failed: {vote1_response.text}")
        else:
            print(f"❌ Pending approvals check failed: {pending_response.text}")
    else:
        print(f"❌ Initiation failed: {initiate_response.text}")

    return False


def test_approval_rules():
    """Test approval rules management"""
    print("\n🔧 Testing Approval Rules Management")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"
    admin_jwt = generate_jwt("admin@korenet.vip", "admin@korenet.vip", "admin")

    print("\n📋 Step 1: Get Current Approval Rules")
    rules_response = requests.get(
        f"{base_url}/api/approval/rules",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )

    print(f"Rules Status: {rules_response.status_code}")
    if rules_response.status_code == 200:
        rules_data = rules_response.json()
        print(f"✅ Found {len(rules_data.get('rules', []))} approval rules")
        for rule in rules_data.get("rules", []):
            print(
                f"  - {rule.get('description')}: {rule.get('paymentType')} ${rule.get('minAmount'):,.0f}-${rule.get('maxAmount'):,.0f}"
            )
        return True
    else:
        print(f"❌ Rules check failed: {rules_response.text}")

    return False


def test_notifications():
    """Test notification system"""
    print("\n🔔 Testing Notification System")
    print("=" * 60)

    base_url = "https://api.korenet.cloud/api"
    approver_jwt = generate_jwt(
        "cfo.authorized@korenet.vip", "cfo.authorized@korenet.vip", "vault_admin"
    )

    print("\n📬 Step 1: Get Notifications for Approver")
    notifications_response = requests.get(
        f"{base_url}/api/approval/notifications",
        headers={"Authorization": f"Bearer {approver_jwt}"},
    )

    print(f"Notifications Status: {notifications_response.status_code}")
    if notifications_response.status_code == 200:
        notifications_data = notifications_response.json()
        print(f"✅ Found {notifications_data.get('count', 0)} notifications")
        print(f"Unread: {notifications_data.get('unreadCount', 0)}")
        return True
    else:
        print(f"❌ Notifications check failed: {notifications_response.text}")

    return False


if __name__ == "__main__":
    print("🏛️ KoreNet DAO-Style Approval Workflow Test")
    print("=" * 60)

    workflow_success = test_dao_approval_workflow()
    rules_success = test_approval_rules()
    notifications_success = test_notifications()

    print("\n📊 Test Results Summary")
    print("=" * 60)
    print(f"DAO Approval Workflow: {'✅ PASSED' if workflow_success else '❌ FAILED'}")
    print(f"Approval Rules Management: {'✅ PASSED' if rules_success else '❌ FAILED'}")
    print(
        f"Notification System: {'✅ PASSED' if notifications_success else '❌ FAILED'}"
    )

    if workflow_success and rules_success and notifications_success:
        print(
            "\n🎉 All DAO approval tests passed! System ready for automated payment routing."
        )
    else:
        print("\n⚠️ Some tests failed. Check the logs above for details.")

    exit(0 if (workflow_success and rules_success and notifications_success) else 1)
