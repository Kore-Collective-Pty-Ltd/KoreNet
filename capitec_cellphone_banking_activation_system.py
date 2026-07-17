#!/usr/bin/env python3
"""
Capitec Cellphone Banking Activation System
===========================================

This system guides you through activating Capitec cellphone banking after card operations.
Cellphone banking will allow you to:
- Activate your card *8353
- Manage vault 1560706447 funding
- Monitor transactions
- Reset limits and controls
"""

import os
import sys
import json
import time
from datetime import datetime, timezone


class CapitecCellphoneBankingActivationSystem:
    def __init__(self):
        self.card_last_four = "8353"
        self.vault_id = "1560706447"
        self.bank_code = "CAPITEC"
        self.activation_id = f"CELLPHONE_BANKING_ACTIVATION_{int(time.time())}"

        # Activation steps tracking
        self.activation_steps = []

    def log_step(self, step: str, status: str, details: str = "", action: str = ""):
        """Log activation step"""
        step_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "step": step,
            "status": status,
            "details": details,
            "action": action,
        }
        self.activation_steps.append(step_entry)

        status_icon = (
            "✅" if status == "READY" else "🔄" if status == "IN_PROGRESS" else "📱"
        )
        print(f"   {status_icon} {step}: {status}")
        if details:
            print(f"      {details}")
        if action:
            print(f"      🎯 ACTION: {action}")

    def step_1_check_prerequisites(self) -> dict:
        """Check prerequisites for cellphone banking activation"""
        print(f"\n📋 STEP 1: Checking Prerequisites")
        print("=" * 45)

        time.sleep(0.5)

        # Check requirements
        requirements = [
            (
                "SA ID Document",
                "Required for identity verification",
                "Have your SA ID ready",
            ),
            (
                "Registered Cellphone",
                "Must be the number registered with Capitec",
                "Use your registered cellphone number",
            ),
            (
                "Branch PIN",
                "4-digit PIN from when you opened account",
                "Remember your branch PIN (different from card PIN)",
            ),
            (
                "Account Number",
                "Your Capitec account number",
                "Find on your bank statement or card",
            ),
            (
                "Card *8353",
                "Physical card in your possession",
                "Have your card ready for verification",
            ),
        ]

        for requirement, details, action in requirements:
            self.log_step(f"Requirement: {requirement}", "READY", details, action)

        return {"prerequisites_ready": True, "requirements_count": len(requirements)}

    def step_2_ussd_activation_process(self) -> dict:
        """Guide through USSD cellphone banking activation"""
        print(f"\n📱 STEP 2: USSD Cellphone Banking Activation")
        print("=" * 45)

        activation_sequence = [
            {
                "action": "Dial *120*3279#",
                "description": "Access Capitec USSD menu",
                "expected": "Main menu will appear with options",
                "next": "Select option for banking services",
            },
            {
                "action": "Select '1' - Banking",
                "description": "Choose banking services option",
                "expected": "Banking submenu appears",
                "next": "Look for cellphone banking activation",
            },
            {
                "action": "Select 'Cellphone Banking' or '7'",
                "description": "Choose cellphone banking option",
                "expected": "Activation menu appears",
                "next": "Follow activation prompts",
            },
            {
                "action": "Enter SA ID Number",
                "description": "Provide your SA ID for verification",
                "expected": "ID verification prompt",
                "next": "Enter your account details",
            },
            {
                "action": "Enter Account Number",
                "description": "Provide your Capitec account number",
                "expected": "Account verification",
                "next": "Set up banking PIN",
            },
            {
                "action": "Enter Branch PIN",
                "description": "Your original 4-digit branch PIN",
                "expected": "PIN verification",
                "next": "Create cellphone banking PIN",
            },
            {
                "action": "Create New Banking PIN",
                "description": "Create 5-digit cellphone banking PIN",
                "expected": "PIN creation confirmation",
                "next": "Confirm your new PIN",
            },
            {
                "action": "Confirm Banking PIN",
                "description": "Re-enter your 5-digit PIN",
                "expected": "Activation confirmation",
                "next": "Banking activated successfully",
            },
        ]

        print(f"📱 Follow these steps on your registered cellphone:")
        print(f"   (Use the cellphone number registered with Capitec)")
        print()

        for i, step in enumerate(activation_sequence, 1):
            time.sleep(0.3)
            print(f"   {i}. {step['action']}")
            print(f"      📝 {step['description']}")
            print(f"      ✅ Expected: {step['expected']}")
            print(f"      ➡️  Next: {step['next']}")
            print()

        return {"activation_steps": len(activation_sequence), "method": "USSD"}

    def step_3_alternative_app_activation(self) -> dict:
        """Guide through mobile app activation"""
        print(f"\n📲 STEP 3: Alternative - Mobile App Activation")
        print("=" * 45)

        app_steps = [
            {
                "action": "Download Capitec Bank App",
                "description": "Install from Google Play Store or Apple App Store",
                "detail": "Search for 'Capitec Bank' - official app",
            },
            {
                "action": "Open App and Select 'Register'",
                "description": "Choose registration for new users",
                "detail": "Don't select 'Login' - you need to register first",
            },
            {
                "action": "Enter SA ID Number",
                "description": "Provide your SA ID for verification",
                "detail": "Must match the ID used to open your account",
            },
            {
                "action": "Enter Cellphone Number",
                "description": "Use your registered cellphone number",
                "detail": "Must be the number registered with your account",
            },
            {
                "action": "Enter Account Number",
                "description": "Your Capitec account number",
                "detail": "Found on bank statements or your card",
            },
            {
                "action": "Enter Branch PIN",
                "description": "Your original 4-digit branch PIN",
                "detail": "The PIN you created when opening the account",
            },
            {
                "action": "Create App PIN",
                "description": "Create a 5-digit app access PIN",
                "detail": "This will be your login PIN for the app",
            },
            {
                "action": "Verify via SMS",
                "description": "Enter OTP sent to your cellphone",
                "detail": "Check SMS for verification code",
            },
            {
                "action": "Complete Registration",
                "description": "Finish setup and login",
                "detail": "Your mobile banking is now active",
            },
        ]

        print(f"📲 Mobile App Registration Steps:")
        print()

        for i, step in enumerate(app_steps, 1):
            time.sleep(0.3)
            print(f"   {i}. {step['action']}")
            print(f"      📝 {step['description']}")
            print(f"      💡 {step['detail']}")
            print()

        return {"app_steps": len(app_steps), "method": "MOBILE_APP"}

    def step_4_post_activation_card_management(self) -> dict:
        """Guide through card activation after cellphone banking is set up"""
        print(f"\n💳 STEP 4: Card Activation & Management")
        print("=" * 45)

        card_management_steps = [
            {
                "task": "Activate Card *8353",
                "method": "USSD: *120*3279# → Banking → Cards → Activate",
                "app_method": "App: Cards → Manage → Activate Card",
                "description": "Activate your card after re-registration",
            },
            {
                "task": "Set Transaction Limits",
                "method": "USSD: *120*3279# → Banking → Limits",
                "app_method": "App: Cards → Limits & Controls",
                "description": "Set daily withdrawal and purchase limits",
            },
            {
                "task": "Enable Vault Funding",
                "method": "USSD: *120*3279# → Banking → Linked Accounts",
                "app_method": "App: Accounts → Link External Account",
                "description": "Link vault 1560706447 as funding source",
            },
            {
                "task": "Reset Velocity Controls",
                "method": "USSD: *120*3279# → Banking → Security → Reset",
                "app_method": "App: Security → Transaction Controls → Reset",
                "description": "Clear velocity limits from recent operations",
            },
            {
                "task": "Enable Notifications",
                "method": "USSD: *120*3279# → Settings → Notifications",
                "app_method": "App: Settings → Notifications",
                "description": "Get SMS/push notifications for transactions",
            },
        ]

        print(f"💳 After cellphone banking activation, manage your card:")
        print()

        for i, step in enumerate(card_management_steps, 1):
            time.sleep(0.3)
            print(f"   {i}. {step['task']}")
            print(f"      📱 USSD: {step['method']}")
            print(f"      📲 App: {step['app_method']}")
            print(f"      📝 {step['description']}")
            print()

        return {"management_tasks": len(card_management_steps)}

    def step_5_troubleshooting_common_issues(self) -> dict:
        """Provide troubleshooting for common activation issues"""
        print(f"\n🔧 STEP 5: Troubleshooting Common Issues")
        print("=" * 45)

        common_issues = [
            {
                "issue": "Invalid ID Number Error",
                "cause": "ID not matching bank records",
                "solution": "Use exact ID as registered with Capitec, including check digit",
            },
            {
                "issue": "Cellphone Number Not Recognized",
                "cause": "Number not registered with account",
                "solution": "Visit Capitec branch to update registered number",
            },
            {
                "issue": "Branch PIN Incorrect",
                "cause": "Forgotten or incorrect branch PIN",
                "solution": "Visit branch with ID to reset branch PIN",
            },
            {
                "issue": "Account Number Invalid",
                "cause": "Incorrect account number format",
                "solution": "Check bank statement or card for correct account number",
            },
            {
                "issue": "SMS OTP Not Received",
                "cause": "Network delays or wrong number",
                "solution": "Wait 5 minutes and request new OTP, check signal",
            },
            {
                "issue": "Already Registered Error",
                "cause": "Previous registration exists",
                "solution": "Try 'Forgot PIN' option or visit branch to reset",
            },
        ]

        print(f"🔧 Common Issues and Solutions:")
        print()

        for issue_data in common_issues:
            time.sleep(0.3)
            print(f"   ❌ Issue: {issue_data['issue']}")
            print(f"      🔍 Cause: {issue_data['cause']}")
            print(f"      ✅ Solution: {issue_data['solution']}")
            print()

        return {"troubleshooting_items": len(common_issues)}

    def execute_activation_guide(self) -> dict:
        """Execute complete cellphone banking activation guide"""
        print(f"\n📱 Capitec Cellphone Banking Activation System")
        print("=" * 60)
        print(f"Card: *{self.card_last_four}")
        print(f"Vault: {self.vault_id}")
        print(f"Activation ID: {self.activation_id}")
        print(f"Time: {datetime.now(timezone.utc).isoformat()}")

        results = {}

        try:
            # Execute all activation steps
            results["prerequisites"] = self.step_1_check_prerequisites()
            results["ussd_activation"] = self.step_2_ussd_activation_process()
            results["app_activation"] = self.step_3_alternative_app_activation()
            results["card_management"] = self.step_4_post_activation_card_management()
            results["troubleshooting"] = self.step_5_troubleshooting_common_issues()

            print(f"\n{'='*60}")
            print(f"🏁 ACTIVATION GUIDE COMPLETE")
            print(f"{'='*60}")

            print(f"\n🎯 RECOMMENDED APPROACH:")
            print(f"   1. ✅ FASTEST: Use USSD *120*3279# (5-10 minutes)")
            print(f"   2. 📲 ALTERNATIVE: Download Capitec app (10-15 minutes)")
            print(f"   3. 💳 IMMEDIATE: Activate card *8353 once banking is set up")
            print(f"   4. 🔗 IMPORTANT: Link vault 1560706447 as funding source")

            print(f"\n📞 SUPPORT CONTACTS:")
            print(f"   📱 Capitec Support: 0860 102 043")
            print(f"   💬 WhatsApp: Send 'Hi' to 0860 102 043")
            print(f"   🌐 Online: www.capitecbank.co.za")

            print(f"\n⏱️ EXPECTED TIMELINE:")
            print(f"   📱 Cellphone Banking Activation: 5-15 minutes")
            print(f"   💳 Card Activation: 2-5 minutes after banking setup")
            print(f"   🔗 Vault Linking: 5-10 minutes")
            print(f"   ✅ Full Functionality: 30 minutes total")

            return {
                "success": True,
                "activation_methods": ["USSD", "MOBILE_APP"],
                "total_steps": sum(
                    len(self.activation_steps)
                    for step in results.values()
                    if isinstance(step, dict)
                ),
                "estimated_time": "30 minutes",
                "support_available": True,
            }

        except Exception as e:
            print(f"\n❌ Activation guide failed: {str(e)}")
            return {"success": False, "error": str(e)}

    def save_activation_guide(self, results: dict):
        """Save activation guide to file"""
        guide_filename = (
            f"capitec_cellphone_banking_activation_guide_{int(time.time())}.json"
        )

        guide_data = {
            "activation_summary": {
                "activation_id": self.activation_id,
                "card_last_four": self.card_last_four,
                "vault_id": self.vault_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "methods_available": results.get("activation_methods", []),
            },
            "quick_reference": {
                "ussd_code": "*120*3279#",
                "app_name": "Capitec Bank",
                "support_number": "0860 102 043",
                "estimated_time": results.get("estimated_time", "30 minutes"),
            },
            "step_by_step": {
                "prerequisites": "SA ID, registered cellphone, branch PIN, account number, card",
                "activation": "USSD or mobile app registration",
                "card_activation": "Activate card *8353 through banking platform",
                "vault_linking": "Link vault 1560706447 as funding source",
            },
            "post_activation_tasks": [
                "Activate card *8353",
                "Set transaction limits",
                "Enable vault funding",
                "Reset velocity controls",
                "Enable notifications",
            ],
        }

        try:
            with open(guide_filename, "w") as f:
                json.dump(guide_data, f, indent=2, default=str)
            print(f"\n📄 Activation guide saved: {guide_filename}")
        except Exception as e:
            print(f"\n⚠️  Could not save activation guide: {e}")


def main():
    """Main activation guide execution"""
    print("📱 Capitec Cellphone Banking Activation System")
    print("Complete guide for activating cellphone banking and card management")
    print("=" * 75)

    activation_system = CapitecCellphoneBankingActivationSystem()
    results = activation_system.execute_activation_guide()

    # Save activation guide
    activation_system.save_activation_guide(results)

    if results["success"]:
        print(f"\n🎉 ACTIVATION GUIDE READY!")
        print(
            f"Follow the steps above to activate cellphone banking and resolve card issues."
        )
        return 0
    else:
        print(f"\n❌ ACTIVATION GUIDE FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
