#!/usr/bin/env python3
"""
Generate Final Pack PDF for 100M to Altax Logistics at Investec
Using the HARD LOCKED template format.
"""

import sys
import os
sys.path.insert(0, '/home/ubuntu/repos/KoreNet/scripts')

from generate_final_pack_locked_template import generate_final_pack_for_transaction
from decimal import Decimal
from pathlib import Path
import hashlib
import uuid
from datetime import datetime

# ============================================================================
# 100M ZAR TO ALTAX LOGISTICS AT INVESTEC
# Originator: Investec Treasury
# ============================================================================

# Generate unique identifiers
timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
uetr_raw = uuid.uuid4().hex.upper()
kore_id_suffix = uuid.uuid4().hex[:8].upper()

ALTAX_INVESTEC_100M = {
    # Transaction identifiers
    'transfer_id': f'INV-{timestamp[:8]}-{uuid.uuid4().hex[:8].upper()}',
    'kore_id': f'KORE-TXN-{kore_id_suffix[:8]}-{kore_id_suffix[8:12].upper()}',
    'uetr': uetr_raw[:32],  # 32 chars, no hyphens
    'trn': f'INV-ALTAX-{timestamp}',
    'message_id': f'PACS008-{timestamp[:8]}-{uuid.uuid4().hex[:8].upper()}',
    'instruction_id': f'INSTR-INV-ALTAX-100M-{timestamp[:8]}',
    
    # Amount details
    'amount': Decimal('100000000.00'),
    'currency': 'ZAR',
    'formatted_amount': 'R100,000,000.00',
    'amount_words': 'ONE HUNDRED MILLION SOUTH AFRICAN RAND ONLY',
    
    # Dates
    'value_date': datetime.now().strftime('%Y-%m-%d'),
    'settlement_type': 'T+0 SAMOS RTGS',
    'purpose': 'Treasury Settlement - Altax Logistics',
    
    # Originator (Investec Treasury - ORIGINATOR BRANDED)
    'originator_name': 'KORE COLLECTIVE PTY LTD',
    'originator_account': 'INVESTEC-TREASURY-ZAR-001',
    'originator_bank': 'INVESTEC BANK LIMITED',
    'originator_swift': 'IVESZAJJ',
    'originator_branch': 'Sandton',
    'originator_color': '#003366',  # Investec dark blue
    
    # Beneficiary (Altax Logistics at Investec)
    'beneficiary_name': 'ALTAX LOGISTICS (PTY) LTD',
    'beneficiary_account': '10012345678',  # Investec account
    'beneficiary_bank': 'Investec Bank Limited',
    'beneficiary_swift': 'IVESZAJJ',
    'beneficiary_branch': 'Sandton Corporate',
    
    # Escrow and Release codes
    'escrow_id': f'ESC-{timestamp[:8]}-{uuid.uuid4().hex[:12].upper()}',
    'release_id': f'REL-{timestamp}-{uuid.uuid4().hex[:8].upper()}',
    'certificate_hash': hashlib.md5(f'investec-altax-100m-{timestamp}'.encode()).hexdigest().upper(),
    'settlement_tx_id': f'KESF-{timestamp[:8]}-{uuid.uuid4().hex[:12]}',
    'compliance_cert': f'CC-{timestamp[:8]}-{uuid.uuid4().hex[:12].upper()}',
    'primary_pid': f'PID-P-{uuid.uuid4().hex[:12].upper()}',
    'secondary_pid': f'PID-S-{uuid.uuid4().hex[:12].upper()}',
    'verification_hash': hashlib.sha256(f'investec-altax-100m-{timestamp}-verification'.encode()).hexdigest(),
    'blockchain_anchor': hashlib.sha256(f'investec-altax-100m-{timestamp}-blockchain'.encode()).hexdigest(),
}

if __name__ == "__main__":
    print("=" * 80)
    print("GENERATING FINAL PACK PDF - 100M ZAR TO ALTAX LOGISTICS AT INVESTEC")
    print("=" * 80)
    print(f"\nUsing HARD LOCKED template format")
    print(f"Originator: {ALTAX_INVESTEC_100M['originator_bank']} ({ALTAX_INVESTEC_100M['originator_swift']})")
    print(f"Beneficiary: {ALTAX_INVESTEC_100M['beneficiary_name']}")
    print(f"Amount: {ALTAX_INVESTEC_100M['formatted_amount']}")
    print(f"UETR: {ALTAX_INVESTEC_100M['uetr']}")
    print(f"KoreID: {ALTAX_INVESTEC_100M['kore_id']}")
    
    # Create output directory
    output_dir = f'/home/ubuntu/repos/KoreNet/investec_altax_logistics_100m_zar_{timestamp}'
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Generate Final Pack PDF
    pdf_path = generate_final_pack_for_transaction(ALTAX_INVESTEC_100M, output_dir)
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"\nFinal Pack PDF: {pdf_path}")
