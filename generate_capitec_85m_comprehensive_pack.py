#!/usr/bin/env python3
"""
Generate Capitec 85M ZAR Comprehensive Document Pack
"""

import json
import datetime
from generate_comprehensive_document_pack_template import ComprehensiveDocumentPackGenerator

def generate_capitec_85m_pack():
    """Generate Capitec 85M ZAR comprehensive document pack"""
    
    transaction_data = {
        'transaction_id': 'CAPITEC-85M-ZAR-VAULT',
        'amount': 85000000.00,
        'currency': 'ZAR',
        'bank_name': 'Capitec Bank',
        'swift_reference': f'CAP85M{datetime.datetime.now().strftime("%Y%m%d")}',
        'kore_id': f'10092501/capitec-85m-vault-{datetime.datetime.now().strftime("%Y%m%d")}',
        'sender_account': 'KORENET-ZAR-VAULT',
        'receiver_account': 'CAPITEC-VAULT-ACCOUNT',
        'receiver_bic': 'CABLZAJJXXX',
        'beneficiary_name': 'Capitec Bank Vault Account',
        'beneficiary_address': 'Cape Town, South Africa',
        'remittance_info': 'Capitec 85M ZAR Vault Transfer',
        'reference': 'CAPITEC-85M-VAULT',
        'purpose': 'Vault Transfer',
        'message_id': f'CAP85M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        'instruction_id': f'INST85M{datetime.datetime.now().strftime("%Y%m%d%H%M")}',
        'payment_reference': f'PAY-CAPITEC-85M-{datetime.datetime.now().strftime("%Y%m%d")}'
    }
    
    generator = ComprehensiveDocumentPackGenerator("Capitec", transaction_data)
    filename = generator.generate_comprehensive_pack()
    
    print(f"✅ Generated Capitec 85M ZAR comprehensive document pack: {filename}")
    return filename

if __name__ == "__main__":
    generate_capitec_85m_pack()
