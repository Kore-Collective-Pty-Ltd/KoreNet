#!/usr/bin/env python3
"""
Capitec USSD Mobile Banking Registration System
==============================================

This system handles the "not registered for mobile banking" error
and guides you through the initial registration process.
"""

import os
import sys
import json
import time
from datetime import datetime, timezone


class CapitecUSSDRegistrationSystem:
    def __init__(self):
        self.card_last_four = "8353"
        self.vault_id = "1560706447"
        self.registration_id = f"USSD_REGISTRATION_{int(time.time())}"

    def step_1_ussd_registration_process(self) -> dict:
        """Handle initial USSD registration when not registered"""
        print(f"\n📱 STEP 1: Initial USSD Mobile Banking Registration")
        print("=" * 55)
        print(f"🔍 Issue: 'Not registered for mobile banking' error")
        print(f"✅ Solution: Complete initial registration first")
        print()

        registration_sequence = [
            {
                "step": "1. Dial *120*3279#",
                "action": "Access Capitec USSD menu",
                "screen": "Main USSD menu appears",
                "next": "Look for 'Register' or 'New User' option",
            },
            {
                "step": "2. Select 'Register' or '9'",
                "action": "Choose new user registration",
                "screen": "Registration menu appears",
                "next": "Follow registration wizard",
            },
            {
                "step": "3. Select 'Mobile Banking Registration'",
                "action": "Choose mobile banking registration",
                "screen": "Registration form starts",
                "next": "Enter personal details",
            },
            {
                "step": "4. Enter SA ID Number",
                "action": "Provide your South African ID",
                "screen": "ID verification screen",
                "next": "System validates your ID",
            },
            {
                "step": "5. Enter Cellphone Number",
                "action": "Enter THIS cellphone number",
                "screen": "Phone number verification",
                "next": "Must match registered number",
            },
            {
                "step": "6. Enter Account Number",
                "action": "Your Capitec account number",
                "screen": "Account verification screen",
                "next": "System links account to phone",
            },
            {
                "step": "7. Enter Branch PIN",
                "action": "4-digit PIN from account opening",
                "screen": "PIN verification screen",
                "next": "Authenticates your identity",
            },
            {
                "step": "8. Create Mobile Banking PIN",
                "action": "Create 5-digit mobile banking PIN",
                "screen": "PIN creation screen",
                "next": "This becomes your mobile banking PIN",
            },
            {
                "step": "9. Confirm Mobile Banking PIN",
                "action": "Re-enter your 5-digit PIN",
                "screen": "PIN confirmation screen",
                "next": "Registration completes",
            },
            {
                "step": "10. SMS Verification",
                "action": "Check SMS for verification code",
                "screen": "OTP entry screen",
                "next": "Enter code to complete registration",
            },
        ]

        print(f"📱 INITIAL REGISTRATION SEQUENCE:")
        print(f"   (This must be done BEFORE you can use mobile banking)")
        print()

        for reg_step in registration_sequence:
            time.sleep(0.3)
            print(f"   {reg_step['step']}")
            print(f"      🎯 {reg_step['action']}")
            print(f"      📺 Screen: {reg_step['screen']}")
            print(f"      ➡️  {reg_step['next']}")
            print()

        return {"registration_steps": len(registration_sequence), "status": "READY"}

    def step_2_alternative_branch_registration(self) -> dict:
        """Alternative branch registration method"""
        print(f"\n🏦 STEP 2: Alternative - Branch Registration")
        print("=" * 45)
        print(f"🔍 If USSD registration fails or is unavailable:")
        print()

        branch_process = [
            {
                "requirement": "Visit Capitec Branch",
                "action": "Go to nearest Capitec branch",
                "documents": "Bring SA ID and your card *8353",
                "purpose": "Register for mobile banking services",
            },
            {
                "requirement": "Request Mobile Banking",
                "action": "Ask to register for mobile banking",
                "documents": "Provide cellphone number to register",
                "purpose": "Link phone number to account",
            },
            {
                "requirement": "Identity Verification",
                "action": "Complete identity verification",
                "documents": "ID verification and signature",
                "purpose": "Security compliance",
            },
            {
                "requirement": "PIN Setup",
                "action": "Set up mobile banking PIN",
                "documents": "Create 5-digit PIN at branch",
                "purpose": "Mobile banking access credentials",
            },
            {
                "requirement": "Test Registration",
                "action": "Test mobile banking from branch",
                "documents": "Verify with *120*3279# works",
                "purpose": "Confirm registration successful",
            },
        ]

        print(f"🏦 BRANCH REGISTRATION PROCESS:")
        print()

        for i, process in enumerate(branch_process, 1):
            time.sleep(0.3)
            print(f"   {i}. {process['requirement']}")
            print(f"      🎯 Action: {process['action']}")
            print(f"      📋 Documents: {process['documents']}")
            print(f"      💡 Purpose: {process['purpose']}")
            print()

        return {"branch_steps": len(branch_process), "estimated_time": "30-45 minutes"}

    def step_3_post_registration_card_activation(self) -> dict:
        """Steps after successful mobile banking registration"""
        print(f"\n💳 STEP 3: After Successful Registration")
        print("=" * 45)
        print(f"✅ Once registered, immediately activate your card:")
        print()

        post_reg_tasks = [
            {
                "task": "Activate Card *8353",
                "command": "*120*3279# → 1 (Banking) → Cards → Activate",
                "purpose": "Activate your card for transactions",
                "time": "2-3 minutes",
            },
            {
                "task": "Link Vault 1560706447",
                "command": "*120*3279# → 1 (Banking) → Accounts → Link",
                "purpose": "Set vault as primary funding source",
                "time": "3-5 minutes",
            },
            {
                "task": "Set Transaction Limits",
                "command": "*120*3279# → 1 (Banking) → Limits",
                "purpose": "Configure daily transaction limits",
                "time": "2-3 minutes",
            },
            {
                "task": "Enable Notifications",
                "command": "*120*3279# → 9 (Settings) → Notifications",
                "purpose": "Get SMS alerts for transactions",
                "time": "1-2 minutes",
            },
            {
                "task": "Test Small Transaction",
                "command": "Try R10 purchase or balance inquiry",
                "purpose": "Verify everything works correctly",
                "time": "1 minute",
            },
        ]

        print(f"📋 POST-REGISTRATION TASKS:")
        print()

        for task in post_reg_tasks:
            time.sleep(0.3)
            print(f"   ✅ {task['task']}")
            print(f"      📱 Command: {task['command']}")
            print(f"      💡 Purpose: {task['purpose']}")
            print(f"      ⏱️  Time: {task['time']}")
            print()

        return {"post_reg_tasks": len(post_reg_tasks)}

    def step_4_troubleshooting_registration_issues(self) -> dict:
        """Troubleshoot common registration problems"""
        print(f"\n🔧 STEP 4: Registration Troubleshooting")
        print("=" * 45)

        registration_issues = [
            {
                "error": "'Number not linked to account'",
                "cause": "Cellphone number not registered with Capitec",
                "solution": "Visit branch to update registered cellphone number",
                "urgency": "HIGH - Must be resolved at branch",
            },
            {
                "error": "'Account not found'",
                "cause": "Incorrect account number entered",
                "solution": "Check bank statement or card for correct account number",
                "urgency": "MEDIUM - Check documentation",
            },
            {
                "error": "'Invalid ID number'",
                "cause": "ID doesn't match bank records exactly",
                "solution": "Use exact ID as on file, including check digit",
                "urgency": "MEDIUM - Verify ID format",
            },
            {
                "error": "'Branch PIN incorrect'",
                "cause": "Forgotten or wrong branch PIN",
                "solution": "Visit branch with ID to reset branch PIN",
                "urgency": "HIGH - Branch visit required",
            },
            {
                "error": "'Registration failed'",
                "cause": "System error or account restrictions",
                "solution": "Wait 1 hour and retry, or visit branch",
                "urgency": "MEDIUM - Retry or branch visit",
            },
            {
                "error": "'Service temporarily unavailable'",
                "cause": "USSD system maintenance",
                "solution": "Try again in 30 minutes or use branch",
                "urgency": "LOW - Wait and retry",
            },
        ]

        print(f"🔧 COMMON REGISTRATION ERRORS:")
        print()

        for issue in registration_issues:
            time.sleep(0.3)
            urgency_icon = (
                "🚨"
                if issue["urgency"].startswith("HIGH")
                else "⚠️" if issue["urgency"].startswith("MEDIUM") else "ℹ️"
            )

            print(f"   {urgency_icon} Error: {issue['error']}")
            print(f"      🔍 Cause: {issue['cause']}")
            print(f"      ✅ Solution: {issue['solution']}")
            print(f"      🚨 Urgency: {issue['urgency']}")
            print()

        return {"troubleshooting_items": len(registration_issues)}

    def execute_registration_guide(self) -> dict:
        """Execute complete registration guide"""
        print(f"\n📱 Capitec USSD Mobile Banking Registration System")
        print("=" * 65)
        print(f"🔍 Issue: 'Not registered for mobile banking' error")
        print(f"Card: *{self.card_last_four}")
        print(f"Vault: {self.vault_id}")
        print(f"Registration ID: {self.registration_id}")
        print(f"Time: {datetime.now(timezone.utc).isoformat()}")

        results = {}

        try:
            # Execute all registration steps
            results["ussd_registration"] = self.step_1_ussd_registration_process()
            results["branch_alternative"] = (
                self.step_2_alternative_branch_registration()
            )
            results["post_registration"] = (
                self.step_3_post_registration_card_activation()
            )
            results["troubleshooting"] = (
                self.step_4_troubleshooting_registration_issues()
            )

            print(f"\n{'='*65}")
            print(f"🏁 REGISTRATION GUIDE COMPLETE")
            print(f"{'='*65}")

            print(f"\n🎯 IMMEDIATE ACTION REQUIRED:")
            print(f"   1. 📱 Dial *120*3279# → Select 'Register' or '9'")
            print(f"   2. 📋 Complete initial mobile banking registration")
            print(f"   3. ✅ Then activate card *8353")
            print(f"   4. 🔗 Link vault 1560706447 as funding source")

            print(f"\n⚡ CRITICAL INFORMATION:")
            print(f"   🚨 You MUST register BEFORE you can use mobile banking")
            print(f"   📞 If registration fails: Visit Capitec branch immediately")
            print(f"   📱 Registration takes 10-15 minutes via USSD")
            print(f"   🏦 Branch registration takes 30-45 minutes")

            print(f"\n📞 SUPPORT CONTACTS:")
            print(f"   📱 Capitec Support: 0860 102 043")
            print(f"   💬 WhatsApp: Send 'Hi' to 0860 102 043")
            print(f"   🌐 Branch Locator: www.capitecbank.co.za/find-us")

            return {
                "success": True,
                "registration_required": True,
                "methods": ["USSD_REGISTRATION", "BRANCH_REGISTRATION"],
                "estimated_time": "10-45 minutes depending on method",
            }

        except Exception as e:
            print(f"\n❌ Registration guide failed: {str(e)}")
            return {"success": False, "error": str(e)}


def main():
    """Main registration guide execution"""
    print("📱 Capitec USSD Registration - 'Not Registered' Error Handler")
    print("Resolving 'not registered for mobile banking' error")
    print("=" * 70)

    registration_system = CapitecUSSDRegistrationSystem()
    results = registration_system.execute_registration_guide()

    if results["success"]:
        print(f"\n🎉 REGISTRATION GUIDE READY!")
        print(f"Follow the steps above to complete initial registration.")
        return 0
    else:
        print(f"\n❌ REGISTRATION GUIDE FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
