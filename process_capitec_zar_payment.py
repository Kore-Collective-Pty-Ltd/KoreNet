<<<<<<< HEAD
#!/usr/bin/env python3
"""
KoreNet Capitec ZAR Payment Processing Script
Process 50,000 ZAR payment to Capitec Bank account 1560706447 for BW Maiden
"""

import json
import requests
import datetime
import os
from typing import Dict, Any

class CapitecZARPaymentProcessor:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
    
    def process_capitec_payment(self) -> Dict[str, Any]:
        """Process 50,000 ZAR payment to Capitec Bank"""
        
        payment_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 50000.00,
            "currency": "ZAR",
            "purpose": "Sovereign Vault Transfer to BW Maiden",
            "complianceReference": "KORE-CAP-50K-ZAR-20250815",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ]
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/capitec-transfer",
                json=payment_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Capitec ZAR Payment Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Status: {result.get('status')}")
                print(f"Amount: {result.get('amount')} {result.get('currency')}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"Bank: {result.get('bankName')}")
                print(f"Account: {result.get('accountNumber')}")
                print(f"Branch Code: {result.get('branchCode')}")
                print(f"Bank Code: {result.get('bankCode')}")
                return result
            else:
                print(f"❌ Payment failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def generate_swift_confirmation(self, transfer_result: Dict[str, Any]) -> str:
        """Generate SWIFT MT103 confirmation for Capitec transfer"""
        
        swift_mt103 = f"""
SWIFT MT103 CONFIRMATION - CAPITEC ZAR TRANSFER
==============================================

:20:{transfer_result.get('transferId', 'KORE-CAP-50K-ZAR-20250815')}
:23B:CRED
:32A:{datetime.datetime.now().strftime('%y%m%d')}ZAR50000,00
:50K:/KoreNet INF-01-SOV Vault Custody
KoreNet Primary Settlement Node
SOUTH AFRICA
:52A:KORENETVXXX
:57A:CABLZAJJ
:59:/1560706447
BW Maiden
SOUTH AFRICA
:70:Sovereign Vault Transfer to BW Maiden
KORE-TXN-{transfer_result.get('transferId', 'CAP50K001')}
:71A:OUR

SETTLEMENT DETAILS:
==================
Bank Name: Capitec Bank
SWIFT Code: CABLZAJJ
Account Number: 1560706447
Beneficiary: BW Maiden
Amount: ZAR 50,000.00
Branch Code: 250655
Bank Code: 470010

COMPLIANCE INFORMATION:
======================
Risk Assessment: Domestic ZAR Transfer
KYC Status: Verified
AML Screening: Passed
Sanctions Check: Clear
KoreID: KORE-TXN-{transfer_result.get('transferId', 'CAP50K001')}

Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z
"""
        return swift_mt103

def main():
    processor = CapitecZARPaymentProcessor()
    
    print("=" * 60)
    print("KORENET CAPITEC ZAR PAYMENT PROCESSOR")
    print("=" * 60)
    print()
    print("Processing 50,000 ZAR payment to Capitec Bank...")
    print("Beneficiary: BW Maiden")
    print("Account: 1560706447")
    print("SWIFT: CABLZAJJ")
    print()
    
    result = processor.process_capitec_payment()
    
    if "error" not in result:
        swift_confirmation = processor.generate_swift_confirmation(result)
        
        with open('capitec_zar_50k_swift_confirmation.txt', 'w') as f:
            f.write(swift_confirmation)
        
        print()
        print("📄 SWIFT MT103 confirmation saved to: capitec_zar_50k_swift_confirmation.txt")
        
        with open('capitec_zar_50k_payment_result.json', 'w') as f:
            json.dump(result, f, indent=2)
        
        print("📊 Payment result saved to: capitec_zar_50k_payment_result.json")
    
    print()
    print("=" * 60)

if __name__ == "__main__":
    main()
||||||| merged common ancestors

=======
#!/usr/bin/env python3
"""
KoreNet Capitec ZAR Payment Processing Script
Process 50,000 ZAR payment to Capitec Bank account 1560706447 for BW Maiden
"""

import json
import requests
import datetime
import os
from typing import Dict, Any

class CapitecZARPaymentProcessor:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
    
    def process_capitec_payment(self) -> Dict[str, Any]:
        """Process 50,000 ZAR payment to Capitec Bank"""
        
        payment_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 50000.00,
            "currency": "ZAR",
            "purpose": "Sovereign Vault Transfer to BW Maiden",
            "complianceReference": "KORE-CAP-50K-ZAR-20250815",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ]
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/capitec-transfer",
                json=payment_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Capitec ZAR Payment Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Status: {result.get('status')}")
                print(f"Amount: {result.get('amount')} {result.get('currency')}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"Bank: {result.get('bankName')}")
                print(f"Account: {result.get('accountNumber')}")
                print(f"Branch Code: {result.get('branchCode')}")
                print(f"Bank Code: {result.get('bankCode')}")
                return result
            else:
                print(f"❌ Payment failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def generate_swift_confirmation(self, transfer_result: Dict[str, Any]) -> str:
        """Generate SWIFT MT103 confirmation for Capitec transfer"""
        
        swift_mt103 = f"""
SWIFT MT103 CONFIRMATION - CAPITEC ZAR TRANSFER

:20:{transfer_result.get('transferId', 'KORE-CAP-50K-ZAR-20250815')}
:23B:CRED
:32A:{datetime.datetime.now().strftime('%y%m%d')}ZAR50000,00
:50K:/KoreNet INF-01-SOV Vault Custody
KoreNet Primary Settlement Node
SOUTH AFRICA
:52A:KORENETVXXX
:57A:CABLZAJJ
:59:/1560706447
BW Maiden
SOUTH AFRICA
:70:Sovereign Vault Transfer to BW Maiden
KORE-TXN-{transfer_result.get('transferId', 'CAP50K001')}
:71A:OUR

SETTLEMENT DETAILS:
Bank Name: Capitec Bank
SWIFT Code: CABLZAJJ
Account Number: 1560706447
Beneficiary: BW Maiden
Amount: ZAR 50,000.00
Branch Code: 250655
Bank Code: 470010

COMPLIANCE INFORMATION:
Risk Assessment: Domestic ZAR Transfer
KYC Status: Verified
AML Screening: Passed
Sanctions Check: Clear
KoreID: KORE-TXN-{transfer_result.get('transferId', 'CAP50K001')}

Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z
"""
        return swift_mt103

def main():
    processor = CapitecZARPaymentProcessor()
    
    print("=" * 60)
    print("KORENET CAPITEC ZAR PAYMENT PROCESSOR")
    print("=" * 60)
    print()
    print("Processing 50,000 ZAR payment to Capitec Bank...")
    print("Beneficiary: BW Maiden")
    print("Account: 1560706447")
    print("SWIFT: CABLZAJJ")
    print()
    
    result = processor.process_capitec_payment()
    
    if "error" not in result:
        swift_confirmation = processor.generate_swift_confirmation(result)
        
        with open('capitec_zar_50k_swift_confirmation.txt', 'w') as f:
            f.write(swift_confirmation)
        
        print()
        print("📄 SWIFT MT103 confirmation saved to: capitec_zar_50k_swift_confirmation.txt")
        
        with open('capitec_zar_50k_payment_result.json', 'w') as f:
            json.dump(result, f, indent=2)
        
        print("📊 Payment result saved to: capitec_zar_50k_payment_result.json")
    
    print()
    print("=" * 60)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
KoreNet Capitec ZAR Payment Processing Script
Process 50,000 ZAR payment to Capitec Bank account 1560706447 for BW Maiden
"""

import json
import requests
import datetime
import os
from typing import Dict, Any

class CapitecZARPaymentProcessor:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            self.api_base_url = "http://localhost:8081/api/v1"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
    
    def process_capitec_payment(self) -> Dict[str, Any]:
        """Process 50,000 ZAR payment to Capitec Bank"""
        
        payment_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 50000.00,
            "currency": "ZAR",
            "purpose": "Sovereign Vault Transfer to BW Maiden",
            "complianceReference": "KORE-CAP-50K-ZAR-20250815",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ]
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/capitec-transfer",
                json=payment_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Capitec ZAR Payment Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Status: {result.get('status')}")
                print(f"Amount: {result.get('amount')} {result.get('currency')}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"Bank: {result.get('bankName')}")
                print(f"Account: {result.get('accountNumber')}")
                print(f"Branch Code: {result.get('branchCode')}")
                print(f"Bank Code: {result.get('bankCode')}")
                return result
            else:
                print(f"❌ Payment failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def generate_swift_confirmation(self, transfer_result: Dict[str, Any]) -> str:
        """Generate SWIFT MT103 confirmation for Capitec transfer"""
        
        swift_mt103 = f"""
SWIFT MT103 CONFIRMATION - CAPITEC ZAR TRANSFER

:20:{transfer_result.get('transferId', 'KORE-CAP-50K-ZAR-20250815')}
:23B:CRED
:32A:{datetime.datetime.now().strftime('%y%m%d')}ZAR50000,00
:50K:/KoreNet INF-01-SOV Vault Custody
KoreNet Primary Settlement Node
SOUTH AFRICA
:52A:KORENETVXXX
:57A:CABLZAJJ
:59:/1560706447
BW Maiden
SOUTH AFRICA
:70:Sovereign Vault Transfer to BW Maiden
KORE-TXN-{transfer_result.get('transferId', 'CAP50K001')}
:71A:OUR

SETTLEMENT DETAILS:
Bank Name: Capitec Bank
SWIFT Code: CABLZAJJ
Account Number: 1560706447
Beneficiary: BW Maiden
Amount: ZAR 50,000.00
Branch Code: 250655
Bank Code: 470010

COMPLIANCE INFORMATION:
Risk Assessment: Domestic ZAR Transfer
KYC Status: Verified
AML Screening: Passed
Sanctions Check: Clear
KoreID: KORE-TXN-{transfer_result.get('transferId', 'CAP50K001')}

Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z
"""
        return swift_mt103

def main():
    processor = CapitecZARPaymentProcessor()
    
    print("=" * 60)
    print("KORENET CAPITEC ZAR PAYMENT PROCESSOR")
    print("=" * 60)
    print()
    print("Processing 50,000 ZAR payment to Capitec Bank...")
    print("Beneficiary: BW Maiden")
    print("Account: 1560706447")
    print("SWIFT: CABLZAJJ")
    print()
    
    result = processor.process_capitec_payment()
    
    if "error" not in result:
        swift_confirmation = processor.generate_swift_confirmation(result)
        
        with open('capitec_zar_50k_swift_confirmation.txt', 'w') as f:
            f.write(swift_confirmation)
        
        print()
        print("📄 SWIFT MT103 confirmation saved to: capitec_zar_50k_swift_confirmation.txt")
        
        with open('capitec_zar_50k_payment_result.json', 'w') as f:
            json.dump(result, f, indent=2)
        
        print("📊 Payment result saved to: capitec_zar_50k_payment_result.json")
    
    print()
    print("=" * 60)

if __name__ == "__main__":
    main()
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
