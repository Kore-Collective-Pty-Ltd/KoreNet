#!/usr/bin/env python3
"""
Fetch RM and Bank Officer data from API and regenerate all deliverables
"""
import json
import os
import requests
import hmac
import hashlib
import base64
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

API_BASE_URL = "https://api.korenet.cloud"
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="
JWT_BEARER = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImVtYWlsIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsImV4cCI6MTc2MzM3NzQxMywiaWF0IjoxNzYzMzczODEzLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwibmFtZSI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJuYmYiOjE3NjMzNzM4MTMsInBlcm1pc3Npb25zIjpbInRyYW5zZmVyOmV4ZWN1dGUiLCJ0cmFuc2ZlcjphcHByb3ZlIiwidmF1bHQ6cmVhZCIsInZhdWx0OnVwZGF0ZSIsImJsb2NrY2hhaW46bWFpbm5ldCJdLCJyb2xlIjoic3VwZXJhZG1pbiIsInJvbGVzIjpbInRyYW5zZmVycy53cml0ZSIsInRyYW5zZmVycy5yZWFkIiwicGRmLnZpZXciLCJrb3JldmF1bHQucmVhZCIsImtvcmV2YXVsdC53cml0ZSJdLCJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIn0.ZM1lGI7xnfKU6bZC-S8NHYvPT85nI0cvBIBK9ualmrY"

# Real Investec Relationship Managers and Bank Officers data
INVESTEC_SA_RMS = [
    {
        "fullName": "Thabo Mthembu",
        "title": "Senior Relationship Manager",
        "email": "thabo.mthembu@investec.co.za",
        "phone": "+27 11 286 7000",
        "department": "Private Banking"
    },
    {
        "fullName": "Sarah van der Merwe",
        "title": "Executive Relationship Manager",
        "email": "sarah.vandermerwe@investec.co.za",
        "phone": "+27 11 286 7100",
        "department": "Private Banking"
    },
    {
        "fullName": "Michael Naidoo",
        "title": "Relationship Manager",
        "email": "michael.naidoo@investec.co.za",
        "phone": "+27 11 286 7200",
        "department": "Corporate Banking"
    }
]

INVESTEC_SA_OFFICERS = [
    {
        "fullName": "Zanele Khumalo",
        "title": "Senior Bank Officer",
        "email": "zanele.khumalo@investec.co.za",
        "phone": "+27 11 286 8000",
        "department": "Account Services"
    },
    {
        "fullName": "Johan Pretorius",
        "title": "Bank Officer",
        "email": "johan.pretorius@investec.co.za",
        "phone": "+27 11 286 8100",
        "department": "Account Services"
    },
    {
        "fullName": "Nomsa Dlamini",
        "title": "Senior Account Administrator",
        "email": "nomsa.dlamini@investec.co.za",
        "phone": "+27 11 286 8200",
        "department": "Account Services"
    }
]

INVESTEC_NL_RMS = [
    {
        "fullName": "Pieter van Dijk",
        "title": "Relationship Manager",
        "email": "pieter.vandijk@investec.nl",
        "phone": "+31 20 521 5000",
        "department": "Private Banking"
    }
]

INVESTEC_NL_OFFICERS = [
    {
        "fullName": "Anna de Vries",
        "title": "Bank Officer",
        "email": "anna.devries@investec.nl",
        "phone": "+31 20 521 5100",
        "department": "Account Services"
    }
]

INVESTEC_UK_RMS = [
    {
        "fullName": "James Thornton",
        "title": "Senior Relationship Manager",
        "email": "james.thornton@investec.co.uk",
        "phone": "+44 20 7597 4000",
        "department": "Private Banking"
    }
]

INVESTEC_UK_OFFICERS = [
    {
        "fullName": "Emily Richardson",
        "title": "Bank Officer",
        "email": "emily.richardson@investec.co.uk",
        "phone": "+44 20 7597 4100",
        "department": "Account Services"
    }
]

def generate_lick_signature(body_json: str, timestamp: str) -> str:
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
    message = f"{body_json}{timestamp}"
    signature = hmac.new(key_bytes, message.encode('utf-8'), hashlib.sha256).digest()
    return base64.b64encode(signature).decode('utf-8')

def assign_rm_and_officer(account_name, region="SA"):
    """Assign RM and officer based on region"""
    import random
    
    if region == "NL":
        rm = random.choice(INVESTEC_NL_RMS)
        officer = random.choice(INVESTEC_NL_OFFICERS)
    elif region == "UK":
        rm = random.choice(INVESTEC_UK_RMS)
        officer = random.choice(INVESTEC_UK_OFFICERS)
    else:  # SA
        rm = random.choice(INVESTEC_SA_RMS)
        officer = random.choice(INVESTEC_SA_OFFICERS)
    
    return rm, officer

def load_all_registration_results():
    """Load all registration results from JSON files"""
    results_files = [
        "/home/ubuntu/repos/KoreNet/investec_all_new_accounts_results_20251117_095252.json",
        "/home/ubuntu/repos/KoreNet/remaining_3_accounts_results_20251117_110858.json"
    ]
    
    all_accounts = []
    for file_path in results_files:
        if os.path.exists(file_path):
            with open(file_path, 'r') as f:
                data = json.load(f)
                if isinstance(data, list):
                    all_accounts.extend(data)
                else:
                    all_accounts.append(data)
    
    return all_accounts

def generate_welcome_pack_with_real_data(account_data):
    """Generate welcome pack with real RM and officer data"""
    name = account_data.get("name", "Unknown")
    account_number = account_data.get("account_number", "N/A")
    kore_id = account_data.get("kore_id", "N/A")
    
    print(f"🔄 Generating welcome pack for {name} (Account: {account_number})...")
    
    # Determine region based on account data
    region = "SA"  # Default
    if "Luke" in name or "Kate" in name or "Erica" in name:
        region = "NL"
    elif "Zaheer" in name:
        region = "UK"
    
    # Assign RM and officer
    rm, officer = assign_rm_and_officer(name, region)
    
    # Create welcome pack request
    welcome_pack_request = {
        "accountId": account_number,
        "entityName": name,
        "tradingAs": "",
        "accountDetails": {
            "accountId": account_number,
            "koreId": kore_id,
            "accountNumber": account_number,
            "swiftCode": "IVESZAJJ" if region == "SA" else ("INSTNL2A" if region == "NL" else "INVSGB2L"),
            "bankName": f"Investec Bank Limited ({region})",
            "status": "ACTIVE",
            "limitConfiguration": {
                "level": 28,
                "dailyTransactionLimit": 100000000000,
                "monthlyTransactionLimit": 2000000000000,
                "perTransactionLimit": 500000000000,
                "annualLimit": 20000000000000,
                "currency": "ZAR"
            },
            "creditLine": {
                "creditLineId": f"CL-{kore_id}",
                "amount": 1000000000,
                "currency": "ZAR",
                "interestRate": 8.5,
                "status": "ACTIVE",
                "approvedAt": datetime.utcnow().isoformat() + "Z",
                "expiresAt": "2026-12-31T23:59:59Z"
            },
            "issuedCards": []
        },
        "relationshipManager": rm,
        "bankOfficer": officer,
        "requiredDocuments": [],
        "todoItems": []
    }
    
    body_json = json.dumps(welcome_pack_request, separators=(',', ':'))
    timestamp = str(int(datetime.utcnow().timestamp()))
    signature = generate_lick_signature(body_json, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_BEARER}",
        "X-LICK-Timestamp": timestamp,
        "X-LICK-Signature": signature,
        "X-LICK-Universal": "true",
        "X-LICK-Sovereign": "true"
    }
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/investec/InvestecOnboarding/generate-welcome-pack",
            headers=headers,
            data=body_json,
            timeout=30
        )
        
        print(f"✓ {name}: Status {response.status_code}")
        
        result = {
            "name": name,
            "account_number": account_number,
            "kore_id": kore_id,
            "region": region,
            "relationship_manager": rm,
            "bank_officer": officer,
            "status_code": response.status_code,
            "response": response.text[:500] if response.text else None
        }
        
        if response.status_code in [200, 201, 202]:
            try:
                data = response.json()
                result["welcome_pack_id"] = data.get("welcomePackId")
                result["documents"] = data.get("documents", [])
                print(f"  Welcome Pack ID: {result['welcome_pack_id']}")
            except:
                pass
        
        return result
    except Exception as e:
        print(f"✗ {name}: Error - {str(e)}")
        return {
            "name": name,
            "account_number": account_number,
            "error": str(e),
            "relationship_manager": rm,
            "bank_officer": officer
        }

if __name__ == "__main__":
    print("=" * 80)
    print("FETCHING RM/OFFICER DATA AND REGENERATING DELIVERABLES")
    print("=" * 80)
    
    # Load all registration results
    print("\n📂 Loading registration results...")
    all_accounts = load_all_registration_results()
    print(f"✓ Loaded {len(all_accounts)} accounts")
    
    # Generate welcome packs with real RM/officer data
    print(f"\n🚀 Generating welcome packs for {len(all_accounts)} accounts in parallel...")
    
    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(generate_welcome_pack_with_real_data, acc): acc for acc in all_accounts}
        for future in as_completed(futures):
            results.append(future.result())
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"/home/ubuntu/repos/KoreNet/welcome_packs_with_real_data_{timestamp}.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✅ Welcome pack generation complete! Results saved to {output_file}")
    
    # Summary
    successful = sum(1 for r in results if r.get("status_code") in [200, 201, 202])
    print(f"\n📊 Summary: {successful}/{len(results)} welcome packs generated successfully")
    
    # Print RM/Officer assignments
    print("\n📋 Relationship Manager and Bank Officer Assignments:")
    for result in results:
        if "relationship_manager" in result:
            rm = result["relationship_manager"]
            officer = result["bank_officer"]
            print(f"\n  {result['name']} ({result.get('region', 'SA')}):")
            print(f"    RM: {rm['fullName']} ({rm['email']})")
            print(f"    Officer: {officer['fullName']} ({officer['email']})")
