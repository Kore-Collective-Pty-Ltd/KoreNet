#!/usr/bin/env python3
"""
KoreNet Legal Trust Account Transfer Processing
Process ZAR transfers to Buang Jones Attorneys via Standard Bank and FirstRand
"""

import json
import requests
import datetime
import os
from typing import Dict, Any, List

class LegalTrustTransferProcessor:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.getenv('KORENET_API_TOKEN', 'dev-token')}"
        }
    
    def process_standard_bank_transfer(self) -> Dict[str, Any]:
        """Process ZAR 48.98M to Standard Bank SBZAZAJJ"""
        
        transfer_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 48980000.00,
            "currency": "ZAR",
            "beneficiaryName": "BUANG JONES ATTORNEYS INC",
            "accountNumber": "371685885",
            "swiftCode": "SBZAZAJJ",
            "bankName": "STANDARD BANK OF SOUTH AFRICA",
            "beneficiaryAddress": {
                "city": "ROSEBANK",
                "country": "ZA"
            },
            "accountType": "TRUST",
            "purpose": "Legal Trust Payment - ZAR 48,980,000",
            "complianceReference": "20250813-SBZA-BUANGJONES-001",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ],
            "legalTrustAccount": True
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/standard-bank-zar",
                json=transfer_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Standard Bank ZAR Trust Transfer Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Amount: ZAR {result.get('amount'):,.2f}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"Account: {result.get('accountNumber')}")
                print(f"Bank: {result.get('bankName')}")
                return result
            else:
                print(f"❌ Standard Bank transfer failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def process_firstrand_transfer(self) -> Dict[str, Any]:
        """Process ZAR 49M to FirstRand Bank FIRNZAJJ"""
        
        transfer_request = {
            "vaultId": "550e8400-e29b-41d4-a716-446655440000",
            "amount": 49000000.00,
            "currency": "ZAR",
            "beneficiaryName": "Buang Jones Attorneys Inc - Legal Practitioner Trust Account",
            "accountNumber": "63005867528",
            "swiftCode": "FIRNZAJJ",
            "bankName": "FIRSTRAND BANK LTD HEAD OFFICE SANDOWN",
            "purpose": "Legal Trust Payment - ZAR 49,000,000",
            "complianceReference": "20250813-BJAI-0001",
            "signers": [
                "General Benjii",
                "BW Maiden"
            ],
            "legalTrustAccount": True,
            "sepaService": True
        }
        
        try:
            response = requests.post(
                f"{self.api_base_url}/transfer/firstrand-zar",
                json=transfer_request,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ FirstRand ZAR Trust Transfer Successfully Processed")
                print(f"Transfer ID: {result.get('transferId')}")
                print(f"Amount: ZAR {result.get('amount'):,.2f}")
                print(f"Beneficiary: {result.get('beneficiary')}")
                print(f"Account: {result.get('accountNumber')}")
                print(f"Bank: {result.get('bankName')}")
                return result
            else:
                print(f"❌ FirstRand transfer failed: {response.status_code} - {response.text}")
                return {"error": f"HTTP {response.status_code}", "details": response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {str(e)}")
            return {"error": "Network error", "details": str(e)}
    
    def generate_pacs_message(self, transfer_result: Dict[str, Any], swift_code: str, account: str, amount: float) -> str:
        """Generate PACS.008.001.08 message for legal trust transfer"""
        
        message_id = f"20250813-{swift_code[:4].upper()}-BUANGJONES-001"
        
        pacs_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
    <FIToFICstmrCdtTrf>
        <GrpHdr>
            <MsgId>{message_id}</MsgId>
            <CreDtTm>{datetime.datetime.utcnow().isoformat()}Z</CreDtTm>
            <NbOfTxs>1</NbOfTxs>
            <SttlmInf>
                <SttlmMtd>CLRG</SttlmMtd>
            </SttlmInf>
        </GrpHdr>
        <CdtTrfTxInf>
            <PmtId>
                <InstrId>{transfer_result.get('transferId', 'PMT-20250813-001')}</InstrId>
                <EndToEndId>BUANGJONES-TRUST-001</EndToEndId>
                <TxId>TX20250813-001</TxId>
            </PmtId>
            <IntrBkSttlmAmt Ccy="ZAR">{amount:.2f}</IntrBkSttlmAmt>
            <IntrBkSttlmDt>{datetime.datetime.now().strftime('%Y-%m-%d')}</IntrBkSttlmDt>
            <Cdtr>
                <Nm>BUANG JONES ATTORNEYS INC</Nm>
                <PstlAdr>
                    <Ctry>ZA</Ctry>
                    <TwnNm>ROSEBANK</TwnNm>
                </PstlAdr>
            </Cdtr>
            <CdtrAcct>
                <Id>
                    <Othr>
                        <Id>{account}</Id>
                    </Othr>
                </Id>
                <Tp>
                    <Cd>TRUS</Cd>
                </Tp>
            </CdtrAcct>
            <CdtrAgt>
                <FinInstnId>
                    <BIC>{swift_code}</BIC>
                    <Nm>{"STANDARD BANK OF SOUTH AFRICA" if swift_code == "SBZAZAJJ" else "FIRSTRAND BANK LTD"}</Nm>
                    <PstlAdr>
                        <Ctry>ZA</Ctry>
                        <TwnNm>ROSEBANK</TwnNm>
                    </PstlAdr>
                </FinInstnId>
            </CdtrAgt>
            <Dbtr>
                <Nm>KoreNet INF-01-SOV Vault</Nm>
                <PstlAdr>
                    <Ctry>ZA</Ctry>
                </PstlAdr>
            </Dbtr>
            <DbtrAgt>
                <FinInstnId>
                    <BIC>KORENETVXXX</BIC>
                </FinInstnId>
            </DbtrAgt>
            <RmtInf>
                <Ustrd>Legal Trust Payment - ZAR {amount:,.0f}
KORE-TXN-{transfer_result.get('transferId', 'TRUST001')}</Ustrd>
            </RmtInf>
        </CdtTrfTxInf>
    </FIToFICstmrCdtTrf>
</Document>"""
        return pacs_xml

def main():
    processor = LegalTrustTransferProcessor()
    
    print("=" * 80)
    print("KORENET LEGAL TRUST ACCOUNT TRANSFER PROCESSOR")
    print("=" * 80)
    print()
    
    transfers = [
        {
            "method": processor.process_standard_bank_transfer,
            "description": "Standard Bank ZAR 48.98M Trust Transfer",
            "swift": "SBZAZAJJ",
            "account": "371685885",
            "amount": 48980000.00,
            "filename": "standard_bank_48_98m_zar"
        },
        {
            "method": processor.process_firstrand_transfer,
            "description": "FirstRand Bank ZAR 49M Trust Transfer",
            "swift": "FIRNZAJJ", 
            "account": "63005867528",
            "amount": 49000000.00,
            "filename": "firstrand_49m_zar"
        }
    ]
    
    for i, transfer in enumerate(transfers, 1):
        print(f"Processing Transfer {i}: {transfer['description']}")
        print(f"Bank: {transfer['swift']}")
        print(f"Account: {transfer['account']}")
        print(f"Amount: ZAR {transfer['amount']:,.2f}")
        print()
        
        result = transfer['method']()
        
        if "error" not in result:
            pacs_message = processor.generate_pacs_message(
                result,
                transfer['swift'],
                transfer['account'],
                transfer['amount']
            )
            
            with open(f"{transfer['filename']}_pacs.xml", 'w') as f:
                f.write(pacs_message)
            
            with open(f"{transfer['filename']}_result.json", 'w') as f:
                json.dump(result, f, indent=2)
            
            print(f"📄 PACS.008.001.08 saved to: {transfer['filename']}_pacs.xml")
            print(f"📊 Transfer result saved to: {transfer['filename']}_result.json")
        
        print("-" * 80)
        print()
    
    print("=" * 80)

if __name__ == "__main__":
    main()
