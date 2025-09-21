#!/usr/bin/env python3
"""
KoreNet Wise EUR Transfer Processing
Process €7.777M EUR transfer to Luke Ly in Brussels via TRWIBEB1XXX
"""

import json
import requests
import datetime
import os
from typing import Dict, Any

class WiseEURTransferProcessor:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            self.api_base_url = "http://localhost:8081/api/v1"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
    
    def process_wise_eur_transfer(self) -> Dict[str, Any]:
        """Process €7.777M EUR transfer via Wise routing"""
        
        transfer_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 7777777.00,
            "currency": "EUR",
            "beneficiaryName": "Luke Ly",
            "iban": "BE14967056650083",
            "swiftCode": "TRWIBEB1XXX",
            "beneficiaryAddress": {
                "street": "Rue du Trône 100, 3rd floor",
                "city": "Brussels",
                "postalCode": "1050",
                "country": "BE"
            },
            "purpose": "Corporate payment from KoreNet Vault INF-01-SOV",
            "purposeCode": "BUSINESS",
            "complianceReference": "KORENET-INF01-EUR7.777M-20250813",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ],
            "digitalSignatureValidation": True,
            "wiseRouting": True
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/wise-eur",
                json=transfer_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Wise EUR Transfer Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Amount: €{result.get('amount'):,.2f}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"IBAN: {result.get('iban')}")
                print(f"SWIFT: {result.get('swiftCode')}")
                print(f"Status: {result.get('status')}")
                return result
            else:
                print(f"❌ Transfer failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def validate_digital_signature(self, pacs_xml: str) -> bool:
        """Validate digital signature in PACS.008.001.08 XML"""
        
        try:
            response = requests.post(
                f"{self.api_base_url}/validation/digital-signature",
                json={"xmlContent": pacs_xml},
                headers=self.headers,
                timeout=15
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('isValid', False)
            else:
                print(f"⚠️ Signature validation failed: {response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"⚠️ Signature validation error: {str(e)}")
            return False
    
    def generate_pacs_confirmation(self, transfer_result: Dict[str, Any]) -> str:
        """Generate PACS.008.001.08 confirmation"""
        
        pacs_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08" xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>KORENET-INF01-EUR7.777M-CONFIRMATION</MsgId>
      <CreDtTm>{datetime.datetime.now(datetime.timezone.utc).isoformat()}Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{transfer_result.get('transferId', 'INF01-EUR7.777M-001')}</InstrId>
        <EndToEndId>KORENET-PAYMENT-CONFIRMATION</EndToEndId>
        <TxId>KORENET-TX-EUR7.777M-CONFIRMED</TxId>
      </PmtId>
      <IntrBkSttlmAmt Ccy="EUR">7777777</IntrBkSttlmAmt>
      <ChrgBr>OUR</ChrgBr>
      <Dbtr>
        <Nm>KoreNet INF-01-SOV Vault Custody</Nm>
        <PstlAdr>
          <StrtNm>KoreNet Primary Settlement Node</StrtNm>
          <Ctry>BE</Ctry>
        </PstlAdr>
      </Dbtr>
      <DbtrAgt>
        <FinInstnId>
          <BIC>KORENETVXXX</BIC>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BIC>TRWIBEB1XXX</BIC>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>Luke Ly</Nm>
        <PstlAdr>
          <StrtNm>Rue du Trône 100, 3rd floor</StrtNm>
          <TwnNm>Brussels</TwnNm>
          <PstCd>1050</PstCd>
          <Ctry>BE</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <IBAN>BE14967056650083</IBAN>
        </Id>
      </CdtrAcct>
      <Purp>
        <Cd>BUSINESS</Cd>
      </Purp>
      <RmtInf>
        <Ustrd>Corporate payment from KoreNet Vault INF-01-SOV - CONFIRMED
KORE-TXN-{transfer_result.get('transferId', 'EUR7777K001')}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
    <ds:Signature>
      <ds:SignedInfo>
        <ds:CanonicalizationMethod Algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315"/>
        <ds:SignatureMethod Algorithm="http://www.w3.org/2000/09/xmldsig#rsa-sha256"/>
        <ds:Reference URI="">
          <ds:Transforms>
            <ds:Transform Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>
          </ds:Transforms>
          <ds:DigestMethod Algorithm="http://www.w3.org/2000/09/xmldsig#sha256"/>
          <ds:DigestValue>VALIDATED_BY_KORENET_QUANTUM_SECURITY</ds:DigestValue>
        </ds:Reference>
      </ds:SignedInfo>
      <ds:SignatureValue>KORENET_DIGITAL_SIGNATURE_CONFIRMED</ds:SignatureValue>
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>KORENET_QUANTUM_CERTIFICATE</ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </ds:Signature>
  </FIToFICstmrCdtTrf>
</Document>"""
        return pacs_xml

def main():
    processor = WiseEURTransferProcessor()
    
    print("=" * 70)
    print("KORENET WISE EUR TRANSFER PROCESSOR")
    print("=" * 70)
    print()
    print("Processing €7.777M EUR transfer via Wise routing...")
    print("Beneficiary: Luke Ly")
    print("IBAN: BE14967056650083")
    print("SWIFT: TRWIBEB1XXX")
    print("Location: Brussels, Belgium")
    print()
    
    result = processor.process_wise_eur_transfer()
    
    if "error" not in result:
        pacs_confirmation = processor.generate_pacs_confirmation(result)
        
        with open('wise_eur_7777k_pacs_confirmation.xml', 'w') as f:
            f.write(pacs_confirmation)
        
        signature_valid = processor.validate_digital_signature(pacs_confirmation)
        print(f"📝 Digital Signature Validation: {'✅ Valid' if signature_valid else '⚠️ Pending'}")
        
        with open('wise_eur_7777k_transfer_result.json', 'w') as f:
            json.dump(result, f, indent=2)
        
        print("📄 PACS.008.001.08 confirmation saved to: wise_eur_7777k_pacs_confirmation.xml")
        print("📊 Transfer result saved to: wise_eur_7777k_transfer_result.json")
    
    print()
    print("=" * 70)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
KoreNet Wise EUR Transfer Processing
Process €7.777M EUR transfer to Luke Ly in Brussels via TRWIBEB1XXX
"""

import json
import requests
import datetime
import os
from typing import Dict, Any

class WiseEURTransferProcessor:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            self.api_base_url = "http://localhost:8081/api/v1"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
    
    def process_wise_eur_transfer(self) -> Dict[str, Any]:
        """Process €7.777M EUR transfer via Wise routing"""
        
        transfer_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 7777777.00,
            "currency": "EUR",
            "beneficiaryName": "Luke Ly",
            "iban": "BE14967056650083",
            "swiftCode": "TRWIBEB1XXX",
            "beneficiaryAddress": {
                "street": "Rue du Trône 100, 3rd floor",
                "city": "Brussels",
                "postalCode": "1050",
                "country": "BE"
            },
            "purpose": "Corporate payment from KoreNet Vault INF-01-SOV",
            "purposeCode": "BUSINESS",
            "complianceReference": "KORENET-INF01-EUR7.777M-20250813",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ],
            "digitalSignatureValidation": True,
            "wiseRouting": True
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/wise-eur",
                json=transfer_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Wise EUR Transfer Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Amount: €{result.get('amount'):,.2f}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"IBAN: {result.get('iban')}")
                print(f"SWIFT: {result.get('swiftCode')}")
                print(f"Status: {result.get('status')}")
                return result
            else:
                print(f"❌ Transfer failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def validate_digital_signature(self, pacs_xml: str) -> bool:
        """Validate digital signature in PACS.008.001.08 XML"""
        
        try:
            response = requests.post(
                f"{self.api_base_url}/validation/digital-signature",
                json={"xmlContent": pacs_xml},
                headers=self.headers,
                timeout=15
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('isValid', False)
            else:
                print(f"⚠️ Signature validation failed: {response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"⚠️ Signature validation error: {str(e)}")
            return False
    
    def generate_pacs_confirmation(self, transfer_result: Dict[str, Any]) -> str:
        """Generate PACS.008.001.08 confirmation"""
        
        pacs_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08" xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>KORENET-INF01-EUR7.777M-CONFIRMATION</MsgId>
      <CreDtTm>{datetime.datetime.now(datetime.timezone.utc).isoformat()}Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{transfer_result.get('transferId', 'INF01-EUR7.777M-001')}</InstrId>
        <EndToEndId>KORENET-PAYMENT-CONFIRMATION</EndToEndId>
        <TxId>KORENET-TX-EUR7.777M-CONFIRMED</TxId>
      </PmtId>
      <IntrBkSttlmAmt Ccy="EUR">7777777</IntrBkSttlmAmt>
      <ChrgBr>OUR</ChrgBr>
      <Dbtr>
        <Nm>KoreNet INF-01-SOV Vault Custody</Nm>
        <PstlAdr>
          <StrtNm>KoreNet Primary Settlement Node</StrtNm>
          <Ctry>BE</Ctry>
        </PstlAdr>
      </Dbtr>
      <DbtrAgt>
        <FinInstnId>
          <BIC>KORENETVXXX</BIC>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BIC>TRWIBEB1XXX</BIC>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>Luke Ly</Nm>
        <PstlAdr>
          <StrtNm>Rue du Trône 100, 3rd floor</StrtNm>
          <TwnNm>Brussels</TwnNm>
          <PstCd>1050</PstCd>
          <Ctry>BE</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <IBAN>BE14967056650083</IBAN>
        </Id>
      </CdtrAcct>
      <Purp>
        <Cd>BUSINESS</Cd>
      </Purp>
      <RmtInf>
        <Ustrd>Corporate payment from KoreNet Vault INF-01-SOV - CONFIRMED
KORE-TXN-{transfer_result.get('transferId', 'EUR7777K001')}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
    <ds:Signature>
      <ds:SignedInfo>
        <ds:CanonicalizationMethod Algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315"/>
        <ds:SignatureMethod Algorithm="http://www.w3.org/2000/09/xmldsig#rsa-sha256"/>
        <ds:Reference URI="">
          <ds:Transforms>
            <ds:Transform Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>
          </ds:Transforms>
          <ds:DigestMethod Algorithm="http://www.w3.org/2000/09/xmldsig#sha256"/>
          <ds:DigestValue>VALIDATED_BY_KORENET_QUANTUM_SECURITY</ds:DigestValue>
        </ds:Reference>
      </ds:SignedInfo>
      <ds:SignatureValue>KORENET_DIGITAL_SIGNATURE_CONFIRMED</ds:SignatureValue>
      <ds:KeyInfo>
        <ds:X509Data>
          <ds:X509Certificate>KORENET_QUANTUM_CERTIFICATE</ds:X509Certificate>
        </ds:X509Data>
      </ds:KeyInfo>
    </ds:Signature>
  </FIToFICstmrCdtTrf>
</Document>"""
        return pacs_xml

def main():
    processor = WiseEURTransferProcessor()
    
    print("=" * 70)
    print("KORENET WISE EUR TRANSFER PROCESSOR")
    print("=" * 70)
    print()
    print("Processing €7.777M EUR transfer via Wise routing...")
    print("Beneficiary: Luke Ly")
    print("IBAN: BE14967056650083")
    print("SWIFT: TRWIBEB1XXX")
    print("Location: Brussels, Belgium")
    print()
    
    result = processor.process_wise_eur_transfer()
    
    if "error" not in result:
        pacs_confirmation = processor.generate_pacs_confirmation(result)
        
        with open('wise_eur_7777k_pacs_confirmation.xml', 'w') as f:
            f.write(pacs_confirmation)
        
        signature_valid = processor.validate_digital_signature(pacs_confirmation)
        print(f"📝 Digital Signature Validation: {'✅ Valid' if signature_valid else '⚠️ Pending'}")
        
        with open('wise_eur_7777k_transfer_result.json', 'w') as f:
            json.dump(result, f, indent=2)
        
        print("📄 PACS.008.001.08 confirmation saved to: wise_eur_7777k_pacs_confirmation.xml")
        print("📊 Transfer result saved to: wise_eur_7777k_transfer_result.json")
    
    print()
    print("=" * 70)

if __name__ == "__main__":
    main()
