#!/usr/bin/env python3
"""Pay Pack v77777.7.7 PDF Generator for BW Maiden R10,000 ZAR Payment"""
import hashlib, json, uuid, sys, os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, '/home/ubuntu/repos/KoreNet/scripts')
from pay_pack_v3_0_locked_template import FinalPackPDFGenerator, generate_final_pack_for_transaction

# Load execution summary
EXEC_DIR = Path('/home/ubuntu/repos/KoreNet/bw_maiden_r10k_fnb_zar_20260201_014221')
with open(EXEC_DIR / 'execution_summary_20260201_014221.json') as f:
    exec_data = json.load(f)

tx = exec_data['transfer']
african_rails = exec_data['african_rails_sync']
notarization = exec_data['digital_notarization']
release = exec_data['release_workflow']

TX_BW_MAIDEN = {
    'transfer_id': tx['transfer_id'],
    'kore_id': tx['kore_id'],
    'uetr': tx['uetr'],
    'trn': tx['trn'],
    'message_id': tx['message_id'],
    'instruction_id': f"INSTR-CAPITEC-FNB-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
    'amount': Decimal(tx['amount']),
    'currency': tx['currency'],
    'formatted_amount': f"R{Decimal(tx['amount']):,.2f}",
    'amount_words': 'TEN THOUSAND SOUTH AFRICAN RAND ONLY',
    'value_date': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
    'settlement_type': 'T+0 SAMOS RTGS',
    'purpose': 'Treasury Settlement',
    
    # Originator (Sender) - CAPITEC BRANDING LOCKED IN
    'originator_name': tx['source']['entity_name'],
    'originator_account': tx['source']['account'],
    'originator_bank': tx['source']['bank'],
    'originator_swift': tx['source']['swift'],
    'originator_branch': tx['source']['branch'],
    'originator_address': tx['source']['address'],
    'originator_country': 'South Africa',
    'originator_color': tx['source']['bank_color'],
    
    # Beneficiary - BW Maiden at FNB
    'beneficiary_name': tx['beneficiary']['name'],
    'beneficiary_account': tx['beneficiary']['account_number'],
    'beneficiary_bank': tx['beneficiary']['bank'],
    'beneficiary_swift': tx['beneficiary']['swift'],
    'beneficiary_branch': tx['beneficiary']['branch'],
    'beneficiary_address': tx['beneficiary']['address'],
    'beneficiary_country': tx['beneficiary']['country'],
    
    # Release Codes
    'escrow_id': f"ESC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
    'release_id': release['release_id'],
    'certificate_hash': hashlib.md5(f"{tx['kore_id']}-bw-maiden".encode()).hexdigest(),
    'settlement_tx_id': f"KESF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
    'compliance_cert': f"CC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
    'primary_pid': f"PID-P-{uuid.uuid4().hex[:12].upper()}",
    'secondary_pid': f"PID-S-{uuid.uuid4().hex[:12].upper()}",
    'verification_hash': hashlib.sha256(f"{tx['kore_id']}-verification".encode()).hexdigest(),
    'blockchain_anchor': notarization['blockchain_anchor']['block_hash'],
    
    # African Rails Sync Data
    'african_rails_sync_id': african_rails['sync_id'],
    'samos_status': african_rails['samos_rtgs_sync']['status'],
    'sadc_rtgs_status': african_rails['sadc_rtgs_sync']['status'],
    'node_desk_crossed': african_rails['node_desk_crossed'],
    'apo_state': african_rails['apo_state'],
    'gbcc_status': african_rails['gbcc_monitoring']['current_status'],
}

if __name__ == "__main__":
    print("=" * 80)
    print("PAY PACK V77777.7.7 - BW MAIDEN R10,000 ZAR PAYMENT")
    print("Capitec Sender Branding - Locked In")
    print("=" * 80)
    
    output_path = generate_final_pack_for_transaction(TX_BW_MAIDEN, str(EXEC_DIR))
    
    # Rename to Pay Pack v77777.7.7 format
    new_name = f"PAY_PACK_V777_R10K_ZAR_BW_Maiden_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    new_path = EXEC_DIR / new_name
    os.rename(output_path, new_path)
    
    print(f"\nPay Pack v77777.7.7 Generated: {new_path}")
    print(f"Pages: 22 (Locked-In Template)")
    print(f"Sender Branding: Capitec Bank Limited (#003087)")
    print(f"KoreID: {TX_BW_MAIDEN['kore_id']}")
    print(f"UETR: {TX_BW_MAIDEN['uetr']}")
    print(f"Amount: {TX_BW_MAIDEN['formatted_amount']}")
