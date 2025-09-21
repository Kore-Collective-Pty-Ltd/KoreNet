<<<<<<< HEAD
#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def test_api_connectivity():
    """Test basic API connectivity"""
    try:
        response = requests.get('https://api.korenet.cloud/api/health', timeout=10)
        print(f"API Health Check: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"API connectivity test failed: {e}")
        return False

def execute_1m_zar_settlement():
    """Execute R1M ZAR FIToFI customer credit transfer to TM Mokoena at TymeBank"""
    
    settlement_request = {
        "messageId": "KORENET-INF01-ZAR1M-20250813",
        "instructionId": "INF01-ZAR1M-001",
        "transactionId": "KORENET-TX-ZAR1M-20250813",
        "endToEndId": "KORENET-PAYMENT-017",
        "creationDateTime": "2025-08-13T17:25:00Z",
        "settlementAmount": 1000000.0,
        "currency": "ZAR",
        "debtorBIC": "KORENETVXXX",
        "debtorName": "KoreNet INF-01-SOV Vault Custody",
        "debtorAddress": "KoreNet Primary Settlement Node",
        "debtorCountry": "ZA",
        "creditorBIC": "TYMEBANKXXX",
        "creditorName": "TM Mokoena",
        "creditorAccount": "51002285785",
        "creditorCountry": "ZA",
        "settlementMethod": "CLRG",
        "chargeBearer": "OUR",
        "purposeCode": "BUSINESS",
        "remittanceInfo": "Payment from KoreNet Vault INF-01-SOV",
        "priority": "HIGH",
        "settlementType": "REAL",
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "signatures": [
            {
                "signer": "General Benjii",
                "role": "PRIMARY_SETTLEMENT_AUTHORITY",
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0x1a2b3c4d5e6f7890abcdef1234567890fedcba0987654321"
            },
            {
                "signer": "BW Maiden", 
                "role": "SECONDARY_SETTLEMENT_AUTHORITY",
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0x9876543210fedcba0987654321abcdef1234567890"
            },
            {
                "signer": "settlement.executor@korenet.vip",
                "role": "SYSTEM_SETTLEMENT_AUTHORITY", 
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0xabcdef1234567890fedcba09876543211a2b3c4d5e6f7890"
            }
        ]
    }
    
    headers = {
        'Content-Type': 'application/json',
        'X-PACS-Message-Type': 'pacs.008.001.08',
        'X-Settlement-Amount': str(settlement_request['settlementAmount']),
        'X-Settlement-Currency': settlement_request['currency'],
        'X-KoreNet-Client': 'settlement-executor/v1.0',
        'X-Settlement-Type': 'REAL',
        'X-Transaction-Priority': 'HIGH',
        'X-Message-ID': settlement_request['messageId'],
        'X-Instruction-ID': settlement_request['instructionId'],
        'X-Transaction-ID': settlement_request['transactionId'],
        'X-End-To-End-ID': settlement_request['endToEndId'],
        'X-Debtor-BIC': settlement_request['debtorBIC'],
        'X-Creditor-BIC': settlement_request['creditorBIC'],
        'X-Settlement-Method': settlement_request['settlementMethod'],
        'X-Charge-Bearer': settlement_request['chargeBearer']
    }
    
    try:
        print("Executing R1M ZAR settlement to TM Mokoena at TymeBank...")
        print(f"Amount: R{settlement_request['settlementAmount']:,.2f} ZAR")
        print(f"Beneficiary: {settlement_request['creditorName']}")
        print(f"Bank: TymeBank ({settlement_request['creditorBIC']})")
        print(f"Account: {settlement_request['creditorAccount']}")
        print(f"Transaction ID: {settlement_request['transactionId']}")
        
        response = requests.post(
            'https://api.korenet.cloud/api/pacs/webhook',
            json=settlement_request,
            headers=headers,
            timeout=30
        )
        
        print(f"\nAPI Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"Response Body: {response_data}")
            
            if response_data.get('success'):
                print("\n✅ Settlement executed successfully!")
                print("SWIFT network processing initiated")
                print(f"MT103 Reference: {settlement_request['instructionId']}")
                return True
            else:
                print(f"\n❌ Settlement failed: {response_data.get('message', 'Unknown error')}")
                return False
        else:
            print(f"\n❌ HTTP Error {response.status_code}: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Request failed: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return False

def main():
    print("KoreNet R1M ZAR Settlement Execution")
    print("=" * 50)
    print(f"Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print()
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed. Cannot proceed with settlement.")
        sys.exit(1)
    
    print("✅ API connectivity confirmed")
    print()
    
    success = execute_1m_zar_settlement()
    
    if success:
        print("\n🎉 R1M ZAR settlement to TM Mokoena at TymeBank completed successfully!")
        print("Settlement is now processing through the SWIFT network.")
        sys.exit(0)
    else:
        print("\n💥 Settlement execution failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()
||||||| merged common ancestors

=======
#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def test_api_connectivity():
    """Test basic API connectivity"""
    try:
        response = requests.get('https://api.korenet.cloud/api/health', timeout=10)
        print(f"API Health Check: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"API connectivity test failed: {e}")
        return False

def execute_1m_zar_settlement():
    """Execute R1M ZAR FIToFI customer credit transfer to TM Mokoena at TymeBank"""
    
    settlement_request = {
        "messageId": "KORENET-INF01-ZAR1M-20250813",
        "instructionId": "INF01-ZAR1M-001",
        "transactionId": "KORENET-TX-ZAR1M-20250813",
        "endToEndId": "KORENET-PAYMENT-017",
        "creationDateTime": "2025-08-13T17:25:00Z",
        "settlementAmount": 1000000.0,
        "currency": "ZAR",
        "debtorBIC": "KORENETVXXX",
        "debtorName": "KoreNet INF-01-SOV Vault Custody",
        "debtorAddress": "KoreNet Primary Settlement Node",
        "debtorCountry": "ZA",
        "creditorBIC": "TYMEBANKXXX",
        "creditorName": "TM Mokoena",
        "creditorAccount": "51002285785",
        "creditorCountry": "ZA",
        "settlementMethod": "CLRG",
        "chargeBearer": "OUR",
        "purposeCode": "BUSINESS",
        "remittanceInfo": "Payment from KoreNet Vault INF-01-SOV",
        "priority": "HIGH",
        "settlementType": "REAL",
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "signatures": [
            {
                "signer": "General Benjii",
                "role": "PRIMARY_SETTLEMENT_AUTHORITY",
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0x1a2b3c4d5e6f7890abcdef1234567890fedcba0987654321"
            },
            {
                "signer": "BW Maiden", 
                "role": "SECONDARY_SETTLEMENT_AUTHORITY",
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0x9876543210fedcba0987654321abcdef1234567890"
            },
            {
                "signer": "settlement.executor@korenet.vip",
                "role": "SYSTEM_SETTLEMENT_AUTHORITY", 
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0xabcdef1234567890fedcba09876543211a2b3c4d5e6f7890"
            }
        ]
    }
    
    headers = {
        'Content-Type': 'application/json',
        'X-PACS-Message-Type': 'pacs.008.001.08',
        'X-Settlement-Amount': str(settlement_request['settlementAmount']),
        'X-Settlement-Currency': settlement_request['currency'],
        'X-KoreNet-Client': 'settlement-executor/v1.0',
        'X-Settlement-Type': 'REAL',
        'X-Transaction-Priority': 'HIGH',
        'X-Message-ID': settlement_request['messageId'],
        'X-Instruction-ID': settlement_request['instructionId'],
        'X-Transaction-ID': settlement_request['transactionId'],
        'X-End-To-End-ID': settlement_request['endToEndId'],
        'X-Debtor-BIC': settlement_request['debtorBIC'],
        'X-Creditor-BIC': settlement_request['creditorBIC'],
        'X-Settlement-Method': settlement_request['settlementMethod'],
        'X-Charge-Bearer': settlement_request['chargeBearer']
    }
    
    try:
        print("Executing R1M ZAR settlement to TM Mokoena at TymeBank...")
        print(f"Amount: R{settlement_request['settlementAmount']:,.2f} ZAR")
        print(f"Beneficiary: {settlement_request['creditorName']}")
        print(f"Bank: TymeBank ({settlement_request['creditorBIC']})")
        print(f"Account: {settlement_request['creditorAccount']}")
        print(f"Transaction ID: {settlement_request['transactionId']}")
        
        response = requests.post(
            'https://api.korenet.cloud/api/pacs/webhook',
            json=settlement_request,
            headers=headers,
            timeout=30
        )
        
        print(f"\nAPI Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"Response Body: {response_data}")
            
            if response_data.get('success'):
                print("\n✅ Settlement executed successfully!")
                print("SWIFT network processing initiated")
                print(f"MT103 Reference: {settlement_request['instructionId']}")
                return True
            else:
                print(f"\n❌ Settlement failed: {response_data.get('message', 'Unknown error')}")
                return False
        else:
            print(f"\n❌ HTTP Error {response.status_code}: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Request failed: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return False

def main():
    print("KoreNet R1M ZAR Settlement Execution")
    print("=" * 50)
    print(f"Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print()
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed. Cannot proceed with settlement.")
        sys.exit(1)
    
    print("✅ API connectivity confirmed")
    print()
    
    success = execute_1m_zar_settlement()
    
    if success:
        print("\n🎉 R1M ZAR settlement to TM Mokoena at TymeBank completed successfully!")
        print("Settlement is now processing through the SWIFT network.")
        sys.exit(0)
    else:
        print("\n💥 Settlement execution failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3

import requests
import json
import sys
from datetime import datetime

def test_api_connectivity():
    """Test basic API connectivity"""
    try:
        response = requests.get(f'{BASE}/health', timeout=10)
        print(f"API Health Check: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"API connectivity test failed: {e}")
        return False

def execute_1m_zar_settlement():
    """Execute R1M ZAR FIToFI customer credit transfer to TM Mokoena at TymeBank"""
    
    settlement_request = {
        "messageId": "KORENET-INF01-ZAR1M-20250813",
        "instructionId": "INF01-ZAR1M-001",
        "transactionId": "KORENET-TX-ZAR1M-20250813",
        "endToEndId": "KORENET-PAYMENT-017",
        "creationDateTime": "2025-08-13T17:25:00Z",
        "settlementAmount": 1000000.0,
        "currency": "ZAR",
        "debtorBIC": "KORENETVXXX",
        "debtorName": "KoreNet INF-01-SOV Vault Custody",
        "debtorAddress": "KoreNet Primary Settlement Node",
        "debtorCountry": "ZA",
        "creditorBIC": "TYMEBANKXXX",
        "creditorName": "TM Mokoena",
        "creditorAccount": "51002285785",
        "creditorCountry": "ZA",
        "settlementMethod": "CLRG",
        "chargeBearer": "OUR",
        "purposeCode": "BUSINESS",
        "remittanceInfo": "Payment from KoreNet Vault INF-01-SOV",
        "priority": "HIGH",
        "settlementType": "REAL",
        "vaultId": "550e8400-e29b-41d4-a716-446655440000",
        "signatures": [
            {
                "signer": "General Benjii",
                "role": "PRIMARY_SETTLEMENT_AUTHORITY",
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0x1a2b3c4d5e6f7890abcdef1234567890fedcba0987654321"
            },
            {
                "signer": "BW Maiden", 
                "role": "SECONDARY_SETTLEMENT_AUTHORITY",
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0x9876543210fedcba0987654321abcdef1234567890"
            },
            {
                "signer": "settlement.executor@korenet.vip",
                "role": "SYSTEM_SETTLEMENT_AUTHORITY", 
                "timestamp": "2025-08-13T17:25:00Z",
                "signature": "0xabcdef1234567890fedcba09876543211a2b3c4d5e6f7890"
            }
        ]
    }
    
    headers = {
        'Content-Type': 'application/json',
        'X-PACS-Message-Type': 'pacs.008.001.08',
        'X-Settlement-Amount': str(settlement_request['settlementAmount']),
        'X-Settlement-Currency': settlement_request['currency'],
        'X-KoreNet-Client': 'settlement-executor/v1.0',
        'X-Settlement-Type': 'REAL',
        'X-Transaction-Priority': 'HIGH',
        'X-Message-ID': settlement_request['messageId'],
        'X-Instruction-ID': settlement_request['instructionId'],
        'X-Transaction-ID': settlement_request['transactionId'],
        'X-End-To-End-ID': settlement_request['endToEndId'],
        'X-Debtor-BIC': settlement_request['debtorBIC'],
        'X-Creditor-BIC': settlement_request['creditorBIC'],
        'X-Settlement-Method': settlement_request['settlementMethod'],
        'X-Charge-Bearer': settlement_request['chargeBearer']
    }
    
    try:
        print("Executing R1M ZAR settlement to TM Mokoena at TymeBank...")
        print(f"Amount: R{settlement_request['settlementAmount']:,.2f} ZAR")
        print(f"Beneficiary: {settlement_request['creditorName']}")
        print(f"Bank: TymeBank ({settlement_request['creditorBIC']})")
        print(f"Account: {settlement_request['creditorAccount']}")
        print(f"Transaction ID: {settlement_request['transactionId']}")
        
        response = requests.post(
            f'{BASE}/pacs/webhook',
            json=settlement_request,
            headers=headers,
            timeout=30
        )
        
        print(f"\nAPI Response Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        
        if response.status_code == 200:
            response_data = response.json()
            print(f"Response Body: {response_data}")
            
            if response_data.get('success'):
                print("\n✅ Settlement executed successfully!")
                print("SWIFT network processing initiated")
                print(f"MT103 Reference: {settlement_request['instructionId']}")
                return True
            else:
                print(f"\n❌ Settlement failed: {response_data.get('message', 'Unknown error')}")
                return False
        else:
            print(f"\n❌ HTTP Error {response.status_code}: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Request failed: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return False

def main():
    print("KoreNet R1M ZAR Settlement Execution")
    print("=" * 50)
    print(f"Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print()
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed. Cannot proceed with settlement.")
        sys.exit(1)
    
    print("✅ API connectivity confirmed")
    print()
    
    success = execute_1m_zar_settlement()
    
    if success:
        print("\n🎉 R1M ZAR settlement to TM Mokoena at TymeBank completed successfully!")
        print("Settlement is now processing through the SWIFT network.")
        sys.exit(0)
    else:
        print("\n💥 Settlement execution failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
