#!/usr/bin/env python3
"""
Activate credit lines for Kore Collective Pty Ltd and IOLTA account
using the credit facility registration system with LICK authentication.
"""

import os
import sys
import json
import hmac
import hashlib
import base64
import time
import uuid
import requests
from datetime import datetime, timezone

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN")

def to_camel_case(snake_str):
    """Convert snake_case to camelCase"""
    components = snake_str.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])

def convert_keys_to_camel_case(obj):
    """Recursively convert all dictionary keys to camelCase"""
    if isinstance(obj, dict):
        return {to_camel_case(k): convert_keys_to_camel_case(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys_to_camel_case(item) for item in obj]
    else:
        return obj

def generate_lick_signature(payload_dict, timestamp):
    """Generate LICK HMAC-SHA256 signature matching KoreNet API expectations"""
    if not LICK_HMAC_KEY:
        print("ERROR: KORE_LICK_HMAC_KEY environment variable not set")
        sys.exit(1)
    
    camel_payload = convert_keys_to_camel_case(payload_dict)
    
    payload_json = json.dumps(camel_payload, separators=(',', ':'), ensure_ascii=False, sort_keys=False)
    canonical = payload_json.strip()
    
    message = canonical + "\n" + str(timestamp)
    
    try:
        key_bytes = base64.b64decode(LICK_HMAC_KEY)
    except Exception as e:
        print(f"ERROR: Failed to base64-decode LICK HMAC key: {e}")
        sys.exit(1)
    
    message_bytes = message.encode('utf-8')
    signature = hmac.new(key_bytes, message_bytes, hashlib.sha256).hexdigest().lower()
    
    return signature, payload_json

def activate_iolta_credit_line():
    """Activate 1B USD credit line for IOLTA account (Media Law Group Inc, BofA 138135116634)"""
    
    print("\n" + "="*80)
    print("ACTIVATING IOLTA ACCOUNT CREDIT LINE")
    print("="*80)
    
    timestamp = int(time.time())
    
    payload = {
        "IoltaAccount": {
            "AccountName": "Media Law Group Inc",
            "Bank": "Bank of America",
            "AccountNumber": "138135116634",
            "RoutingNumber": "026009593",
            "AchNumber": "125000024",
            "SwiftCode": "BOFAUS3N",
            "Address": {
                "Street": "3601 Stone Way N",
                "City": "Seattle",
                "State": "WA",
                "PostalCode": "98103",
                "Country": "US"
            }
        },
        "IoltaCreditLineAmount": 1000000000,  # 1B USD
        "IoltaCreditLineCurrency": "USD",
        "CorporateAccount": None,  # Not creating corporate account in this request
        "CorporateAccountLimit": 0,
        "CorporateCreditLineAmount": 0,
        "CorporateCreditLineCurrency": "USD",
        "BankerLevel": "Level25",
        "FundingAmount": 0,  # No funding, just credit line activation
        "FundingCurrency": "USD",
        "AuthorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "settlement.executor@korenet.vip"
        ]
    }
    
    signature, payload_json = generate_lick_signature(payload, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {BEARER_TOKEN}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "credit-facility-orchestrator",
        "idempotency-key": f"iolta-credit-line-{timestamp}"
    }
    
    print(f"\nEndpoint: {API_BASE_URL}/api/credit-facilities/register-and-fund")
    print(f"Account: Media Law Group Inc (BofA 138135116634)")
    print(f"Credit Line: 1,000,000,000 USD")
    print(f"LICK Timestamp: {timestamp}")
    print(f"LICK Signature: {signature[:32]}...")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/credit-facilities/register-and-fund",
            headers=headers,
            data=payload_json,
            timeout=120
        )
        
        print(f"\nResponse Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✓ IOLTA CREDIT LINE ACTIVATED SUCCESSFULLY")
            print(f"  Operation KoreID: {result.get('OperationKoreId', 'N/A')}")
            
            if result.get('IoltaAccount'):
                iolta = result['IoltaAccount']
                print(f"  Account ID: {iolta.get('AccountId', 'N/A')}")
                print(f"  Account KoreID: {iolta.get('KoreId', 'N/A')}")
                print(f"  Status: {iolta.get('Status', 'N/A')}")
                
                if iolta.get('CreditLine'):
                    cl = iolta['CreditLine']
                    print(f"  Credit Line ID: {cl.get('CreditLineId', 'N/A')}")
                    print(f"  Amount: {cl.get('Amount', 0):,.2f} {cl.get('Currency', 'USD')}")
                    print(f"  Status: {cl.get('Status', 'N/A')}")
                    print(f"  Interest Rate: {cl.get('InterestRate', 0)}%")
                
                print(f"  Sovereign Certificate: {iolta.get('SovereignCertificateId', 'N/A')}")
                print(f"  ULL Broadcast ID: {iolta.get('UllBroadcastId', 'N/A')}")
            
            if result.get('Documents'):
                print(f"\n  Generated Documents: {len(result['Documents'])}")
                for doc in result['Documents']:
                    print(f"    - {doc.get('DocumentType', 'Unknown')}: {doc.get('FilePath', 'N/A')}")
            
            if result.get('ConsolidatedPdfPath'):
                print(f"\n  Consolidated PDF: {result['ConsolidatedPdfPath']}")
            
            return result
        else:
            print(f"\n✗ ACTIVATION FAILED")
            print(f"  Error: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"\n✗ REQUEST FAILED: {e}")
        return None

def activate_kore_collective_credit_line():
    """Activate 1B USD credit line for Kore Collective Pty Ltd with 2T USD account limit"""
    
    print("\n" + "="*80)
    print("ACTIVATING KORE COLLECTIVE PTY LTD CREDIT LINE")
    print("="*80)
    
    timestamp = int(time.time())
    
    payload = {
        "IoltaAccount": None,  # Not creating IOLTA account in this request
        "IoltaCreditLineAmount": 0,
        "IoltaCreditLineCurrency": "USD",
        "CorporateAccount": {
            "EntityName": "Kore Collective Pty Ltd",
            "TradingAs": "Kore Collective",
            "Email": "corporate@korecollective.korenet.cloud",
            "PhoneNumber": "+27 11 123 4567",
            "Address": {
                "Street": "1 Sandton Drive",
                "City": "Sandton",
                "State": "Gauteng",
                "PostalCode": "2196",
                "Country": "ZA"
            },
            "KYC": {
                "RegistrationNumber": "2024/123456/07",
                "TaxNumber": "9876543210",
                "VerificationStatus": "VERIFIED",
                "ComplianceLevel": "SOVEREIGN"
            }
        },
        "CorporateAccountLimit": 2000000000000,  # 2T USD monthly limit
        "CorporateCreditLineAmount": 1000000000,  # 1B USD credit line
        "CorporateCreditLineCurrency": "USD",
        "BankerLevel": "Level25",
        "RelationshipManager": {
            "Name": "Senior Relationship Manager",
            "Email": "rm@korecollective.korenet.cloud",
            "Phone": "+27 11 123 4567",
            "Level": "Level25"
        },
        "BankOfficer": {
            "Name": "Chief Banking Officer",
            "Email": "cbo@korecollective.korenet.cloud",
            "Phone": "+27 11 123 4567",
            "Level": "Level28"
        },
        "FundingAmount": 0,  # No funding, just credit line activation
        "FundingCurrency": "USD",
        "AuthorizedSigners": [
            "General Benjii",
            "BW Maiden",
            "Governor",
            "Kore Society Sovereign DAO Cooperative"
        ]
    }
    
    signature, payload_json = generate_lick_signature(payload, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {BEARER_TOKEN}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "credit-facility-orchestrator",
        "idempotency-key": f"kore-collective-credit-line-{timestamp}"
    }
    
    print(f"\nEndpoint: {API_BASE_URL}/api/credit-facilities/register-and-fund")
    print(f"Entity: Kore Collective Pty Ltd")
    print(f"Account Limit: 2,000,000,000,000 USD (2T USD)")
    print(f"Credit Line: 1,000,000,000 USD (1B USD)")
    print(f"Banker Level: Level 25+")
    print(f"LICK Timestamp: {timestamp}")
    print(f"LICK Signature: {signature[:32]}...")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/credit-facilities/register-and-fund",
            headers=headers,
            data=payload_json,
            timeout=120
        )
        
        print(f"\nResponse Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("\n✓ KORE COLLECTIVE CREDIT LINE ACTIVATED SUCCESSFULLY")
            print(f"  Operation KoreID: {result.get('OperationKoreId', 'N/A')}")
            
            if result.get('CorporateAccount'):
                corp = result['CorporateAccount']
                print(f"  Account ID: {corp.get('AccountId', 'N/A')}")
                print(f"  Account KoreID: {corp.get('KoreId', 'N/A')}")
                print(f"  Status: {corp.get('Status', 'N/A')}")
                
                if corp.get('LimitConfiguration'):
                    limits = corp['LimitConfiguration']
                    print(f"  Monthly Limit: {limits.get('MonthlyTransactionLimit', 0):,.2f} {limits.get('Currency', 'USD')}")
                    print(f"  Daily Limit: {limits.get('DailyTransactionLimit', 0):,.2f} {limits.get('Currency', 'USD')}")
                    print(f"  Per Transaction: {limits.get('PerTransactionLimit', 0):,.2f} {limits.get('Currency', 'USD')}")
                
                if corp.get('CreditLine'):
                    cl = corp['CreditLine']
                    print(f"  Credit Line ID: {cl.get('CreditLineId', 'N/A')}")
                    print(f"  Amount: {cl.get('Amount', 0):,.2f} {cl.get('Currency', 'USD')}")
                    print(f"  Status: {cl.get('Status', 'N/A')}")
                    print(f"  Interest Rate: {cl.get('InterestRate', 0)}%")
                
                if corp.get('RelationshipManager'):
                    rm = corp['RelationshipManager']
                    print(f"  Relationship Manager: {rm.get('Name', 'N/A')} ({rm.get('Level', 'N/A')})")
                
                if corp.get('BankOfficer'):
                    bo = corp['BankOfficer']
                    print(f"  Bank Officer: {bo.get('Name', 'N/A')} ({bo.get('Level', 'N/A')})")
                
                print(f"  Sovereign Certificate: {corp.get('SovereignCertificateId', 'N/A')}")
                print(f"  ULL Broadcast ID: {corp.get('UllBroadcastId', 'N/A')}")
            
            if result.get('Documents'):
                print(f"\n  Generated Documents: {len(result['Documents'])}")
                for doc in result['Documents']:
                    print(f"    - {doc.get('DocumentType', 'Unknown')}: {doc.get('FilePath', 'N/A')}")
            
            if result.get('ConsolidatedPdfPath'):
                print(f"\n  Consolidated PDF: {result['ConsolidatedPdfPath']}")
            
            return result
        else:
            print(f"\n✗ ACTIVATION FAILED")
            print(f"  Error: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"\n✗ REQUEST FAILED: {e}")
        return None

def main():
    """Main execution function"""
    print("\n" + "="*80)
    print("CREDIT LINE ACTIVATION SYSTEM")
    print("Kore Collective Pty Ltd & IOLTA Account")
    print("="*80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"API Base URL: {API_BASE_URL}")
    
    if not BEARER_TOKEN:
        print("\nERROR: KORENET_PROD_TOKEN environment variable not set")
        print("Please set the bearer token for API authentication")
        sys.exit(1)
    
    if not LICK_HMAC_KEY:
        print("\nERROR: KORE_LICK_HMAC_KEY environment variable not set")
        print("Please set the LICK HMAC key for signature generation")
        sys.exit(1)
    
    iolta_result = activate_iolta_credit_line()
    
    time.sleep(2)
    
    kore_result = activate_kore_collective_credit_line()
    
    print("\n" + "="*80)
    print("ACTIVATION SUMMARY")
    print("="*80)
    print(f"IOLTA Account (BofA 138135116634): {'✓ ACTIVATED' if iolta_result else '✗ FAILED'}")
    print(f"Kore Collective Pty Ltd: {'✓ ACTIVATED' if kore_result else '✗ FAILED'}")
    print("="*80 + "\n")
    
    if iolta_result and kore_result:
        print("✓ ALL CREDIT LINES ACTIVATED SUCCESSFULLY")
        return 0
    else:
        print("✗ SOME ACTIVATIONS FAILED - CHECK LOGS ABOVE")
        return 1

if __name__ == "__main__":
    sys.exit(main())
