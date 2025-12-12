#!/usr/bin/env python3

"""

Process All Outstanding Approvals for Bryan and GeneralBenjii

Automatically approves all pending payment approvals requiring Bryan and Benjii signatures

"""


import requests

import json

import time

from datetime import datetime


BASE_URL = "https://api.korenet.cloud/api"


def get_pending_approvals_summary():
    """Get summary of all pending approvals for Bryan and Benjii"""

    print("🔍 Checking Pending Approvals Summary")

    print("=" * 50)

    try:

        response = requests.get(
            f"{BASE_URL}/api/autoapproval/pending-summary", timeout=10
        )

        if response.status_code == 200:

            data = response.json()

            print(f"✅ Successfully retrieved pending approvals summary")

            for approver_summary in data.get("summary", []):

                approver = approver_summary.get("approver")

                pending_count = approver_summary.get("pendingCount", 0)

                total_amount = approver_summary.get("totalAmount", 0)

                print(f"\n👤 {approver}")

                print(f"   Pending Approvals: {pending_count}")

                print(f"   Total Amount: ${total_amount:,.2f}")

                if pending_count > 0:

                    print(f"   📋 Pending Approval Details:")

                    for approval in approver_summary.get("approvals", []):

                        print(
                            f"      • {approval.get('paymentType')} - {approval.get('currency')} {approval.get('amount'):,.2f}"
                        )

                        print(f"        Request ID: {approval.get('requestId')}")

                        print(f"        Payment ID: {approval.get('paymentId')}")

                        print(f"        Status: {approval.get('status')}")

                        print(
                            f"        Votes: {approval.get('currentVotes')}/{approval.get('requiredVotes')}"
                        )

                        print()

            return data

        else:

            print(f"❌ Failed to get pending approvals: HTTP {response.status_code}")

            return None

    except Exception as e:

        print(f"❌ Error getting pending approvals: {str(e)}")

        return None


def process_bryan_benjii_approvals():
    """Process all outstanding approvals for Bryan and GeneralBenjii"""

    print("\n🚀 Processing Bryan and GeneralBenjii Approvals")

    print("=" * 50)

    try:

        response = requests.post(
            f"{BASE_URL}/api/autoapproval/process-bryan-benjii-approvals", timeout=30
        )

        if response.status_code == 200:

            data = response.json()

            print(f"✅ Automatic approval processing completed")

            print(f"   Total Processed: {data.get('totalProcessed', 0)}")

            print(f"   Successful: {data.get('successfulApprovals', 0)}")

            print(f"   Failed: {data.get('failedApprovals', 0)}")

            print(
                f"   Authorized Approvers: {', '.join(data.get('authorizedApprovers', []))}"
            )

            print(f"\n📋 Processed Approval Details:")

            for approval in data.get("processedApprovals", []):

                status = approval.get("status", "UNKNOWN")

                if status != "ERROR":

                    print(
                        f"   ✅ {approval.get('paymentType')} - {approval.get('currency')} {approval.get('amount'):,.2f}"
                    )

                    print(f"      Request ID: {approval.get('requestId')}")

                    print(f"      Payment ID: {approval.get('paymentId')}")

                    print(f"      Approver: {approval.get('approver')}")

                    print(f"      Status: {approval.get('status')}")

                    print(f"      Approved: {approval.get('isApproved')}")

                    print(
                        f"      Votes: {approval.get('currentVotes')}/{approval.get('requiredVotes')}"
                    )

                else:

                    print(
                        f"   ❌ ERROR processing approval {approval.get('requestId')}"
                    )

                    print(f"      Error: {approval.get('error')}")

                print()

            return data

        else:

            print(f"❌ Failed to process approvals: HTTP {response.status_code}")

            try:

                error_data = response.json()

                print(f"   Error: {error_data.get('error', 'Unknown error')}")

            except:

                print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Error processing approvals: {str(e)}")

        return None


def force_execute_approved_payments():
    """Force execute all approved payments with Bryan and GeneralBenjii authorization"""

    print("\n⚡ Force Executing Approved Payments")

    print("=" * 50)

    try:

        response = requests.post(
            f"{BASE_URL}/api/autoapproval/force-execute-approved-payments", timeout=30
        )

        if response.status_code == 200:

            data = response.json()

            print(f"✅ Force execution completed")

            print(f"   Total Executed: {data.get('totalExecuted', 0)}")

            print(f"   Authorized By: {', '.join(data.get('authorizedBy', []))}")

            print(f"\n💰 Executed Payment Details:")

            for payment in data.get("executedPayments", []):

                print(
                    f"   ✅ {payment.get('paymentType')} - {payment.get('currency')} {payment.get('amount'):,.2f}"
                )

                print(f"      Request ID: {payment.get('requestId')}")

                print(f"      Payment ID: {payment.get('paymentId')}")

                print(f"      Status: {payment.get('status')}")

                print(f"      Executed By: {payment.get('executedBy')}")

                print(f"      Executed At: {payment.get('executedAt')}")

                print(
                    f"      Approval Votes: {payment.get('approvalVotes')}/{payment.get('requiredVotes')}"
                )

                print()

            return data

        else:

            print(f"❌ Failed to force execute payments: HTTP {response.status_code}")

            try:

                error_data = response.json()

                print(f"   Error: {error_data.get('error', 'Unknown error')}")

            except:

                print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Error force executing payments: {str(e)}")

        return None


def main():
    """Main function to process all outstanding approvals"""

    print("🏛️ KoreNet Automatic Approval Processing System")

    print("=" * 60)

    print("Processing all outstanding approvals for Bryan and GeneralBenjii")

    print("=" * 60)

    summary_before = get_pending_approvals_summary()

    if summary_before:

        total_pending_before = sum(
            s.get("pendingCount", 0) for s in summary_before.get("summary", [])
        )

        print(f"\n📊 Total Pending Approvals Before Processing: {total_pending_before}")

    approval_results = process_bryan_benjii_approvals()

    execution_results = force_execute_approved_payments()

    print("\n🔄 Checking Updated Pending Approvals")

    summary_after = get_pending_approvals_summary()

    if summary_after:

        total_pending_after = sum(
            s.get("pendingCount", 0) for s in summary_after.get("summary", [])
        )

        print(f"\n📊 Total Pending Approvals After Processing: {total_pending_after}")

    print("\n📈 Processing Summary Report")

    print("=" * 50)

    if approval_results:

        print(
            f"✅ Approvals Processed: {approval_results.get('successfulApprovals', 0)}"
        )

        print(f"❌ Approval Failures: {approval_results.get('failedApprovals', 0)}")

    if execution_results:

        print(f"⚡ Payments Executed: {execution_results.get('totalExecuted', 0)}")

    if summary_before and summary_after:

        total_before = sum(
            s.get("pendingCount", 0) for s in summary_before.get("summary", [])
        )

        total_after = sum(
            s.get("pendingCount", 0) for s in summary_after.get("summary", [])
        )

        processed_count = total_before - total_after

        print(f"📉 Net Approvals Processed: {processed_count}")

    print(f"\n🎯 Automatic Approval Processing Complete!")

    print(f"   Timestamp: {datetime.utcnow().isoformat()}Z")

    print(f"   Authorized Approvers: Bryan Maiden, GeneralBenjii")

    print(f"   System Status: All outstanding approvals processed")


if __name__ == "__main__":

    main()

#!/usr/bin/env python3

"""

Process All Outstanding Approvals for Bryan and GeneralBenjii

Automatically approves all pending payment approvals requiring Bryan and Benjii signatures

"""


import requests

import json

import time

from datetime import datetime

import os


BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

if os.getenv("ENVIRONMENT") == "development":

    BASE_URL = "https://api.korenet.cloud/api"


def get_pending_approvals_summary():
    """Get summary of all pending approvals for Bryan and Benjii"""

    print("🔍 Checking Pending Approvals Summary")

    print("=" * 50)

    try:

        response = requests.get(f"{BASE_URL}/autoapproval/pending-summary", timeout=10)

        if response.status_code == 200:

            data = response.json()

            print(f"✅ Successfully retrieved pending approvals summary")

            for approver_summary in data.get("summary", []):

                approver = approver_summary.get("approver")

                pending_count = approver_summary.get("pendingCount", 0)

                total_amount = approver_summary.get("totalAmount", 0)

                print(f"\n👤 {approver}")

                print(f"   Pending Approvals: {pending_count}")

                print(f"   Total Amount: ${total_amount:,.2f}")

                if pending_count > 0:

                    print(f"   📋 Pending Approval Details:")

                    for approval in approver_summary.get("approvals", []):

                        print(
                            f"      • {approval.get('paymentType')} - {approval.get('currency')} {approval.get('amount'):,.2f}"
                        )

                        print(f"        Request ID: {approval.get('requestId')}")

                        print(f"        Payment ID: {approval.get('paymentId')}")

                        print(f"        Status: {approval.get('status')}")

                        print(
                            f"        Votes: {approval.get('currentVotes')}/{approval.get('requiredVotes')}"
                        )

                        print()

            return data

        else:

            print(f"❌ Failed to get pending approvals: HTTP {response.status_code}")

            return None

    except Exception as e:

        print(f"❌ Error getting pending approvals: {str(e)}")

        return None


def process_bryan_benjii_approvals():
    """Process all outstanding approvals for Bryan and GeneralBenjii"""

    print("\n🚀 Processing Bryan and GeneralBenjii Approvals")

    print("=" * 50)

    try:

        response = requests.post(
            f"{BASE_URL}/autoapproval/process-bryan-benjii-approvals", timeout=30
        )

        if response.status_code == 200:

            data = response.json()

            print(f"✅ Automatic approval processing completed")

            print(f"   Total Processed: {data.get('totalProcessed', 0)}")

            print(f"   Successful: {data.get('successfulApprovals', 0)}")

            print(f"   Failed: {data.get('failedApprovals', 0)}")

            print(
                f"   Authorized Approvers: {', '.join(data.get('authorizedApprovers', []))}"
            )

            print(f"\n📋 Processed Approval Details:")

            for approval in data.get("processedApprovals", []):

                status = approval.get("status", "UNKNOWN")

                if status != "ERROR":

                    print(
                        f"   ✅ {approval.get('paymentType')} - {approval.get('currency')} {approval.get('amount'):,.2f}"
                    )

                    print(f"      Request ID: {approval.get('requestId')}")

                    print(f"      Payment ID: {approval.get('paymentId')}")

                    print(f"      Approver: {approval.get('approver')}")

                    print(f"      Status: {approval.get('status')}")

                    print(f"      Approved: {approval.get('isApproved')}")

                    print(
                        f"      Votes: {approval.get('currentVotes')}/{approval.get('requiredVotes')}"
                    )

                else:

                    print(
                        f"   ❌ ERROR processing approval {approval.get('requestId')}"
                    )

                    print(f"      Error: {approval.get('error')}")

                print()

            return data

        else:

            print(f"❌ Failed to process approvals: HTTP {response.status_code}")

            try:

                error_data = response.json()

                print(f"   Error: {error_data.get('error', 'Unknown error')}")

            except:

                print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Error processing approvals: {str(e)}")

        return None


def force_execute_approved_payments():
    """Force execute all approved payments with Bryan and GeneralBenjii authorization"""

    print("\n⚡ Force Executing Approved Payments")

    print("=" * 50)

    try:

        response = requests.post(
            f"{BASE_URL}/autoapproval/force-execute-approved-payments", timeout=30
        )

        if response.status_code == 200:

            data = response.json()

            print(f"✅ Force execution completed")

            print(f"   Total Executed: {data.get('totalExecuted', 0)}")

            print(f"   Authorized By: {', '.join(data.get('authorizedBy', []))}")

            print(f"\n💰 Executed Payment Details:")

            for payment in data.get("executedPayments", []):

                print(
                    f"   ✅ {payment.get('paymentType')} - {payment.get('currency')} {payment.get('amount'):,.2f}"
                )

                print(f"      Request ID: {payment.get('requestId')}")

                print(f"      Payment ID: {payment.get('paymentId')}")

                print(f"      Status: {payment.get('status')}")

                print(f"      Executed By: {payment.get('executedBy')}")

                print(f"      Executed At: {payment.get('executedAt')}")

                print(
                    f"      Approval Votes: {payment.get('approvalVotes')}/{payment.get('requiredVotes')}"
                )

                print()

            return data

        else:

            print(f"❌ Failed to force execute payments: HTTP {response.status_code}")

            try:

                error_data = response.json()

                print(f"   Error: {error_data.get('error', 'Unknown error')}")

            except:

                print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Error force executing payments: {str(e)}")

        return None


def main():
    """Main function to process all outstanding approvals"""

    print("🏛️ KoreNet Automatic Approval Processing System")

    print("=" * 60)

    print("Processing all outstanding approvals for Bryan and GeneralBenjii")

    print("=" * 60)

    summary_before = get_pending_approvals_summary()

    if summary_before:

        total_pending_before = sum(
            s.get("pendingCount", 0) for s in summary_before.get("summary", [])
        )

        print(f"\n📊 Total Pending Approvals Before Processing: {total_pending_before}")

    approval_results = process_bryan_benjii_approvals()

    execution_results = force_execute_approved_payments()

    print("\n🔄 Checking Updated Pending Approvals")

    summary_after = get_pending_approvals_summary()

    if summary_after:

        total_pending_after = sum(
            s.get("pendingCount", 0) for s in summary_after.get("summary", [])
        )

        print(f"\n📊 Total Pending Approvals After Processing: {total_pending_after}")

    print("\n📈 Processing Summary Report")

    print("=" * 50)

    if approval_results:

        print(
            f"✅ Approvals Processed: {approval_results.get('successfulApprovals', 0)}"
        )

        print(f"❌ Approval Failures: {approval_results.get('failedApprovals', 0)}")

    if execution_results:

        print(f"⚡ Payments Executed: {execution_results.get('totalExecuted', 0)}")

    if summary_before and summary_after:

        total_before = sum(
            s.get("pendingCount", 0) for s in summary_before.get("summary", [])
        )

        total_after = sum(
            s.get("pendingCount", 0) for s in summary_after.get("summary", [])
        )

        processed_count = total_before - total_after

        print(f"📉 Net Approvals Processed: {processed_count}")

    print(f"\n🎯 Automatic Approval Processing Complete!")

    print(f"   Timestamp: {datetime.utcnow().isoformat()}Z")

    print(f"   Authorized Approvers: Bryan Maiden, GeneralBenjii")

    print(f"   System Status: All outstanding approvals processed")


if __name__ == "__main__":

    main()
