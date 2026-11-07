#!/usr/bin/env python3
import requests
import json
import os
from datetime import datetime, timezone

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

def onboard_bank_account_owner():
    """
    Onboard Bryan Maiden as bank account owner for all 7 bank accounts
    """
    
    onboarding_request = {
        "fullName": "Bryan Maiden",
        "email": "bryan@korecollective.co.za",
        "dateOfBirth": "1975-06-25T00:00:00Z",
        "bankAccountIds": ["HSBC", "BARCLAYS", "JPMORGAN", "INVESTEC",
                           "CAPITEC-BIZ-TREASURY-001", "CAPITEC-BIZ-OPS-001", "CAPITEC-BIZ-OPS-002"],
        "phoneNumber": "+27 11 123 4567",
        "address": "Johannesburg, South Africa"
    }
    
    print("=" * 80)
    print("KoreNet Bank Account Owner Onboarding")
    print("=" * 80)
    print(f"\nOnboarding Details:")
    print(f"  Name: {onboarding_request['fullName']}")
    print(f"  Email: {onboarding_request['email']}")
    print(f"  DOB: {onboarding_request['dateOfBirth']}")
    print(f"  Bank Accounts: {', '.join(onboarding_request['bankAccountIds'])}")
    print(f"\nExecuting onboarding request...")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/Onboarding/bank-account-owner",
            json=onboarding_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"\nAPI Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ ONBOARDING SUCCESSFUL!")
            print("=" * 80)
            print(f"\nUser Profile Created:")
            print(f"  User ID: {result.get('userId')}")
            print(f"  KoreID: {result.get('koreId')}")
            print(f"  Email: {result.get('email')}")
            
            print(f"\nLinked Bank Accounts:")
            for account in result.get('linkedAccounts', []):
                print(f"  • {account['bank']}")
                print(f"    Account: {account['accountNumber']}")
                print(f"    Currency: {account['currency']}")
                print(f"    Role: {account['role']}")
                print(f"    Link ID: {account['linkId']}")
            
            print(f"\nAssigned ABAC Roles:")
            for role in result.get('assignedRoles', []):
                print(f"  • {role}")
            
            print(f"\nActivation Details:")
            print(f"  Token Expires: {result.get('tokenExpiresAt')}")
            print(f"  Activation URL: {result.get('activationUrl')}")
            
            print(f"\n{result.get('message')}")
            
            output_file = f"bryan_maiden_onboarding_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2)
            print(f"\n📄 Full response saved to: {output_file}")
            
            return result
        else:
            print(f"\n❌ ONBOARDING FAILED!")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ API REQUEST FAILED!")
        print(f"Error: {str(e)}")
        return None

if __name__ == "__main__":
    result = onboard_bank_account_owner()
    
    if result:
        print("\n" + "=" * 80)
        print("NEXT STEPS:")
        print("=" * 80)
        print("1. Check email at bryan@korecollective.co.za for activation link")
        print("2. Click activation link (valid for 24 hours)")
        print("3. Set secure password")
        print("4. Enroll in multi-factor authentication (MFA)")
        print("5. Verify devices")
        print("6. Access online banking at https://cards.korenet.cloud")
        print("7. Download mobile app and sign in with same credentials")
        print("=" * 80)
