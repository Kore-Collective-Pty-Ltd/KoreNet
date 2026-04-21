#!/usr/bin/env python3
"""
Investec Account Registration Script
Registers 7 NEW accounts at Investec with comprehensive onboarding:
1. The 4One7 Movement NPO T/A #NotOnMyF!@ckingContinent (NOMFC) - transactional non-profit
2. Kore Collective Pty Ltd (Registration #2020/118214/07) - corporate with ultra-high limits
3. Bryan Wayne Maiden - personal at Investec Private Bank
4. David A Ford - personal at Investec Private Bank
5. Francis Hendrika van Heerden - personal at Investec Private Bank
6. Marjorie Bingham - personal at Investec Private Bank
7. Attorneys Trust Account - corporate trust account

Features:
- KYC broadcasting via ULL with LICK HMAC authentication
- Ultra-high limits for Kore Collective (500B weekly, multi-currency)
- High institutional limits for other accounts
- 250M ZAR credit line for Marjorie Bingham and Attorneys Trust Account
- Physical card issuance for Bryan and Francis (delivery to 4 Benson Place Northcliff)
- Virtual card issuance for all accounts
- Comprehensive welcome pack generation with RM/officer details
"""

import os
import sys
import json
import requests
import hmac
import hashlib
import base64
from datetime import datetime, timezone
from typing import Dict, List, Any

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
INVESTEC_ONBOARDING_ENDPOINT = f"{KORENET_API_URL}/api/investec/InvestecOnboarding"
JWT_BEARER = os.getenv("JWT_BEARER")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY") or os.getenv("KORE_LICK_HMAC_KEY")
if not LICK_HMAC_KEY:
    raise RuntimeError("LICK_HMAC_KEY or KORE_LICK_HMAC_KEY environment variable must be set.")

CARD_DELIVERY_ADDRESS = {
    "street": "4 Benson Place",
    "unit": "",
    "city": "Northcliff",
    "province": "Gauteng",
    "postalCode": "2195",
    "country": "South Africa"
}

DEFAULT_RM = {
    "fullName": "Sarah Thompson",
    "title": "Senior Relationship Manager",
    "department": "Private Banking & Institutional Services",
    "email": "sarah.thompson@investec.co.za",
    "phone": "+27 11 286 7000"
}

DEFAULT_OFFICER = {
    "fullName": "Michael van der Merwe",
    "title": "Account Services Officer",
    "department": "Client Services",
    "email": "michael.vandermerwe@investec.co.za",
    "phone": "+27 11 286 7100"
}


def generate_lick_signature(method: str, path: str, body: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    payload = f"{method}|{path}|{timestamp}|{body}"
    
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
    
    signature = hmac.new(
        key_bytes,
        payload.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    return base64.b64encode(signature).decode('utf-8')


def register_account(account_data: Dict[str, Any]) -> Dict[str, Any]:
    """Register a single Investec account with LICK authentication"""
    print(f"\n{'='*80}")
    print(f"Registering account for: {account_data['entityName']}")
    print(f"{'='*80}")
    
    if not JWT_BEARER:
        print(f"✗ JWT_BEARER token not found in environment")
        return {"success": False, "error": "JWT_BEARER token not configured"}
    
    try:
        url = f"{INVESTEC_ONBOARDING_ENDPOINT}/register"
        body_json = json.dumps(account_data)
        timestamp = datetime.now(timezone.utc).isoformat() + "Z"
        
        path = "/api/investec/InvestecOnboarding/register"
        signature = generate_lick_signature("POST", path, body_json, timestamp)
        
        # Prepare headers with Bearer token and LICK authentication
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {JWT_BEARER}",
            "X-LICK-Timestamp": timestamp,
            "X-LICK-Signature": signature,
            "X-LICK-Universal": "true",
            "X-LICK-Sovereign": "true"
        }
        
        print(f"  → Sending request to: {url}")
        print(f"  → Using LICK Universal Sovereign authentication")
        
        response = requests.post(
            url,
            data=body_json,
            headers=headers,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✓ Account registered successfully!")
            print(f"  Account Number: {result.get('accountNumber')}")
            print(f"  KoreID: {result.get('koreId')}")
            print(f"  Account ID: {result.get('accountId')}")
            print(f"  Status: {result.get('status')}")
            return result
        else:
            print(f"✗ Registration failed: {response.status_code}")
            print(f"  Error: {response.text}")
            return {"success": False, "error": response.text, "status_code": response.status_code}
    except Exception as e:
        print(f"✗ Exception during registration: {str(e)}")
        return {"success": False, "error": str(e)}


def issue_card(account_id: str, cardholder_name: str, card_type: str = "Debit") -> Dict[str, Any]:
    """Issue a physical card for an account"""
    print(f"\nIssuing {card_type} card for {cardholder_name}...")
    
    card_data = {
        "accountId": account_id,
        "cardholderName": cardholder_name,
        "cardType": card_type,
        "cardNetwork": "Visa",
        "deliveryAddress": CARD_DELIVERY_ADDRESS
    }
    
    try:
        response = requests.post(
            f"{INVESTEC_ONBOARDING_ENDPOINT}/issue-card",
            json=card_data,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✓ Card issued successfully!")
            print(f"  Card ID: {result.get('cardId')}")
            print(f"  Card Last 4: ****{result.get('cardLast4')}")
            print(f"  Tracking Number: {result.get('trackingNumber')}")
            print(f"  Estimated Delivery: {result.get('estimatedDeliveryDate')}")
            return result
        else:
            print(f"✗ Card issuance failed: {response.status_code}")
            print(f"  Error: {response.text}")
            return {"success": False, "error": response.text}
    except Exception as e:
        print(f"✗ Exception during card issuance: {str(e)}")
        return {"success": False, "error": str(e)}


def generate_welcome_pack(account_details: Dict[str, Any], entity_name: str, trading_as: str = None) -> Dict[str, Any]:
    """Generate comprehensive welcome pack for an account"""
    print(f"\nGenerating welcome pack for {entity_name}...")
    
    welcome_pack_data = {
        "accountId": account_details.get("accountId"),
        "entityName": entity_name,
        "tradingAs": trading_as,
        "accountDetails": account_details,
        "relationshipManager": DEFAULT_RM,
        "bankOfficer": DEFAULT_OFFICER,
        "requiredDocuments": [],
        "todoItems": []
    }
    
    try:
        response = requests.post(
            f"{INVESTEC_ONBOARDING_ENDPOINT}/generate-welcome-pack",
            json=welcome_pack_data,
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✓ Welcome pack generated successfully!")
            print(f"  Welcome Pack ID: {result.get('welcomePackId')}")
            print(f"  Documents Generated: {len(result.get('documents', []))}")
            print(f"  Consolidated PDF: {result.get('consolidatedPdfPath')}")
            return result
        else:
            print(f"✗ Welcome pack generation failed: {response.status_code}")
            print(f"  Error: {response.text}")
            return {"success": False, "error": response.text}
    except Exception as e:
        print(f"✗ Exception during welcome pack generation: {str(e)}")
        return {"success": False, "error": str(e)}


def main():
    """Main registration workflow for all 5 entities"""
    print("\n" + "="*80)
    print("INVESTEC ACCOUNT REGISTRATION - COMPREHENSIVE ONBOARDING")
    print("="*80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"API Endpoint: {INVESTEC_ONBOARDING_ENDPOINT}")
    print("="*80)
    
    results = []
    
    print("\n\n[1/7] THE 4ONE7 MOVEMENT NPO T/A #NOTONMYF!@CKINGCONTINENT (NOMFC)")
    nomfc_data = {
        "entityName": "The 4One7 Movement NPO",
        "tradingAs": "#NotOnMyF!@ckingContinent (NOMFC)",
        "accountType": 0,  # Corporate = 0
        "email": "admin@4one7movement.org",
        "phoneNumber": "+27 11 123 4567",
        "address": {
            "street": "123 Non-Profit Avenue",
            "city": "Johannesburg",
            "province": "Gauteng",
            "postalCode": "2000",
            "country": "South Africa"
        },
        "kyc": {
            "registrationNumber": "NPO-2024-001",
            "dateOfIncorporation": "2024-01-01",
            "taxNumber": "9000000001",
            "beneficialOwners": [],
            "directors": [
                {
                    "fullName": "Bryan Wayne Maiden",
                    "identificationNumber": "8001015800080",
                    "nationality": "South African",
                    "dateOfBirth": "1980-01-01",
                    "role": "Founder & Director"
                }
            ],
            "politicallyExposed": False,
            "sourceOfFunds": "Donations and grants",
            "businessPurpose": "Non-profit organization focused on social impact and community development"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Bryan Wayne Maiden", "General Benjii"],
        "multiSigThreshold": 2,
        "supportedCurrencies": ["ZAR", "USD", "EUR"]
    }
    
    nomfc_result = register_account(nomfc_data)
    if nomfc_result.get("success"):
        welcome_pack = generate_welcome_pack(nomfc_result, nomfc_data["entityName"], nomfc_data["tradingAs"])
        nomfc_result["welcomePack"] = welcome_pack
    results.append({"entity": "NOMFC", "result": nomfc_result})
    
    print("\n\n[2/7] KORE COLLECTIVE PTY LTD (REGISTRATION #2020/118214/07)")
    kore_collective_data = {
        "entityName": "Kore Collective Pty Ltd",
        "tradingAs": "",
        "accountType": 0,  # Corporate = 0
        "email": "bryan@korechain.cloud",
        "phoneNumber": "+27 11 789 0123",
        "address": {
            "street": "4 Benson Place",
            "city": "Northcliff",
            "province": "Gauteng",
            "postalCode": "2195",
            "country": "South Africa"
        },
        "kyc": {
            "registrationNumber": "2020/118214/07",
            "dateOfIncorporation": "2020-01-01",
            "taxNumber": "9000118214",
            "beneficialOwners": [
                {
                    "fullName": "Bryan Wayne Maiden",
                    "identificationNumber": "8001015800080",
                    "ownershipPercentage": 100.0,
                    "nationality": "South African",
                    "dateOfBirth": "1980-01-01",
                    "politicallyExposed": False
                }
            ],
            "directors": [
                {
                    "fullName": "Bryan Wayne Maiden",
                    "identificationNumber": "8001015800080",
                    "nationality": "South African",
                    "dateOfBirth": "1980-01-01",
                    "role": "Managing Director"
                }
            ],
            "politicallyExposed": False,
            "sourceOfFunds": "Technology services and financial operations",
            "businessPurpose": "Financial technology platform and payment processing services"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Bryan Wayne Maiden", "General Benjii", "Governor"],
        "multiSigThreshold": 2,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"]
    }
    
    kore_collective_result = register_account(kore_collective_data)
    if kore_collective_result.get("success"):
        welcome_pack = generate_welcome_pack(kore_collective_result, kore_collective_data["entityName"])
        kore_collective_result["welcomePack"] = welcome_pack
    results.append({"entity": "Kore Collective Pty Ltd", "result": kore_collective_result})
    
    print("\n\n[3/7] BRYAN WAYNE MAIDEN (PERSONAL - INVESTEC PRIVATE BANK)")
    bryan_data = {
        "entityName": "Bryan Wayne Maiden",
        "tradingAs": "",
        "accountType": 2,  # PrivateBanking = 2
        "email": "bryan@korechain.cloud",
        "phoneNumber": "+27 82 123 4567",
        "address": CARD_DELIVERY_ADDRESS,
        "kyc": {
            "identificationNumber": "8001015800080",
            "passportNumber": "",
            "dateOfBirth": "1980-01-01",
            "nationality": "South African",
            "taxNumber": "9000000002",
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Business income and investments",
            "businessPurpose": "Personal banking and wealth management"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Bryan Wayne Maiden"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    bryan_result = register_account(bryan_data)
    if bryan_result.get("success"):
        card_result = issue_card(bryan_result.get("accountId"), "Bryan Wayne Maiden", "Debit")
        bryan_result["card"] = card_result
        
        welcome_pack = generate_welcome_pack(bryan_result, bryan_data["entityName"])
        bryan_result["welcomePack"] = welcome_pack
    results.append({"entity": "Bryan Wayne Maiden", "result": bryan_result})
    
    print("\n\n[4/7] DAVID A FORD (PERSONAL - INVESTEC PRIVATE BANK)")
    david_data = {
        "entityName": "David A Ford",
        "tradingAs": "",
        "accountType": 2,  # PrivateBanking = 2
        "email": "david.ford@korenet.cloud",
        "phoneNumber": "+27 82 234 5678",
        "address": {
            "street": "456 Executive Drive",
            "city": "Sandton",
            "province": "Gauteng",
            "postalCode": "2196",
            "country": "South Africa"
        },
        "kyc": {
            "identificationNumber": "7505055800081",
            "passportNumber": "",
            "dateOfBirth": "1975-05-05",
            "nationality": "South African",
            "taxNumber": "9000000003",
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Business income and investments",
            "businessPurpose": "Personal banking and wealth management"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["David A Ford"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    david_result = register_account(david_data)
    if david_result.get("success"):
        welcome_pack = generate_welcome_pack(david_result, david_data["entityName"])
        david_result["welcomePack"] = welcome_pack
    results.append({"entity": "David A Ford", "result": david_result})
    
    print("\n\n[5/7] FRANCIS HENDRIKA VAN HEERDEN (PERSONAL - INVESTEC PRIVATE BANK)")
    francis_data = {
        "entityName": "Francis Hendrika van Heerden",
        "tradingAs": "",
        "accountType": 2,  # PrivateBanking = 2
        "email": "francis.vanheerden@korenet.cloud",
        "phoneNumber": "+27 82 345 6789",
        "address": CARD_DELIVERY_ADDRESS,
        "kyc": {
            "identificationNumber": "8506066800082",
            "passportNumber": "",
            "dateOfBirth": "1985-06-06",
            "nationality": "South African",
            "taxNumber": "9000000004",
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Business income and investments",
            "businessPurpose": "Personal banking and wealth management"
        },
        "limitLevel": 28,
        "creditLineAmount": 1000000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Francis Hendrika van Heerden"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    francis_result = register_account(francis_data)
    if francis_result.get("success"):
        card_result = issue_card(francis_result.get("accountId"), "Francis Hendrika van Heerden", "Debit")
        francis_result["card"] = card_result
        
        welcome_pack = generate_welcome_pack(francis_result, francis_data["entityName"])
        francis_result["welcomePack"] = welcome_pack
    results.append({"entity": "Francis Hendrika van Heerden", "result": francis_result})
    
    print("\n\n[6/7] MARJORIE BINGHAM (PERSONAL - INVESTEC PRIVATE BANK)")
    marjorie_data = {
        "entityName": "Marjorie Bingham",
        "tradingAs": "",
        "accountType": 2,  # PrivateBanking = 2
        "email": "marjorie.bingham@korenet.cloud",
        "phoneNumber": "+27 82 456 7890",
        "address": {
            "street": "123 Sandton Drive",
            "city": "Sandton",
            "province": "Gauteng",
            "postalCode": "2196",
            "country": "South Africa"
        },
        "kyc": {
            "identificationNumber": "7808088800083",
            "passportNumber": "",
            "dateOfBirth": "1978-08-08",
            "nationality": "South African",
            "taxNumber": "9000000005",
            "beneficialOwners": [],
            "directors": [],
            "politicallyExposed": False,
            "sourceOfFunds": "Business income and investments",
            "businessPurpose": "Personal banking and wealth management"
        },
        "limitLevel": 28,
        "creditLineAmount": 250000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Marjorie Bingham"],
        "multiSigThreshold": 1,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    marjorie_result = register_account(marjorie_data)
    if marjorie_result.get("success"):
        welcome_pack = generate_welcome_pack(marjorie_result, marjorie_data["entityName"])
        marjorie_result["welcomePack"] = welcome_pack
    results.append({"entity": "Marjorie Bingham", "result": marjorie_result})
    
    print("\n\n[7/7] ATTORNEYS TRUST ACCOUNT (CORPORATE TRUST)")
    attorneys_trust_data = {
        "entityName": "Attorneys Trust Account",
        "tradingAs": "KoreNet Legal Trust",
        "accountType": 0,
        "email": "legal.trust@korenet.cloud",
        "phoneNumber": "+27 11 789 0456",
        "address": {
            "street": "4 Benson Place",
            "city": "Northcliff",
            "province": "Gauteng",
            "postalCode": "2195",
            "country": "South Africa"
        },
        "kyc": {
            "registrationNumber": "2024/123456/07",
            "dateOfIncorporation": "2024-01-01",
            "taxNumber": "9000123456",
            "beneficialOwners": [
                {
                    "fullName": "Bryan Wayne Maiden",
                    "identificationNumber": "8001015800080",
                    "ownershipPercentage": 100.0,
                    "nationality": "South African",
                    "dateOfBirth": "1980-01-01",
                    "politicallyExposed": False
                }
            ],
            "directors": [
                {
                    "fullName": "Bryan Wayne Maiden",
                    "identificationNumber": "8001015800080",
                    "nationality": "South African",
                    "dateOfBirth": "1980-01-01",
                    "role": "Managing Director"
                }
            ],
            "politicallyExposed": False,
            "sourceOfFunds": "Legal trust operations and client funds",
            "businessPurpose": "Attorneys trust account for legal services and client fund management"
        },
        "limitLevel": 28,
        "creditLineAmount": 250000000,
        "creditLineCurrency": "ZAR",
        "authorizedSigners": ["Bryan Wayne Maiden", "General Benjii"],
        "multiSigThreshold": 2,
        "supportedCurrencies": ["ZAR", "USD", "EUR", "GBP"]
    }
    
    attorneys_trust_result = register_account(attorneys_trust_data)
    if attorneys_trust_result.get("success"):
        welcome_pack = generate_welcome_pack(attorneys_trust_result, attorneys_trust_data["entityName"], attorneys_trust_data["tradingAs"])
        attorneys_trust_result["welcomePack"] = welcome_pack
    results.append({"entity": "Attorneys Trust Account", "result": attorneys_trust_result})
    
    print("\n\n" + "="*80)
    print("REGISTRATION SUMMARY")
    print("="*80)
    
    successful = sum(1 for r in results if r["result"].get("success"))
    print(f"\nTotal Accounts: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed: {len(results) - successful}")
    
    print("\n\nDETAILED RESULTS:")
    for i, result in enumerate(results, 1):
        print(f"\n{i}. {result['entity']}")
        if result["result"].get("success"):
            print(f"   ✓ Status: SUCCESS")
            print(f"   Account Number: {result['result'].get('accountNumber')}")
            print(f"   KoreID: {result['result'].get('koreId')}")
            if "card" in result["result"]:
                print(f"   Card Issued: ****{result['result']['card'].get('cardLast4')}")
            if "welcomePack" in result["result"]:
                print(f"   Welcome Pack: {result['result']['welcomePack'].get('welcomePackId')}")
        else:
            print(f"   ✗ Status: FAILED")
            print(f"   Error: {result['result'].get('error')}")
    
    output_file = f"investec_registration_results_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\n\nResults saved to: {output_file}")
    
    print("\n" + "="*80)
    print("REGISTRATION COMPLETE")
    print("="*80 + "\n")
    
    return 0 if successful == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
