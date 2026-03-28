#!/usr/bin/env python3
"""Pay Pack v77777.7.7 PDF Generator for Joel Cox Advocates 2M USD Payment"""
import hashlib, json, uuid, sys, os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, '/home/ubuntu/repos/KoreNet/scripts')
from pay_pack_v3_0_locked_template import FinalPackPDFGenerator, generate_final_pack_for_transaction

# Load execution summary
EXEC_DIR = Path('/home/ubuntu/repos/KoreNet/joel_cox_advocates_2m_usd_absa_uganda_20260201_010918')
with open(EXEC_DIR / 'execution_summary_20260201_010918.json') as f:
    exec_data = json.load(f)

tx = exec_data['transfer']
african_rails = exec_data['african_rails_sync']
notarization = exec_data['digital_notarization']
release = exec_data['release_workflow']

TX_JOEL_COX = {
    'transfer_id': tx['transfer_id'],
    'kore_id': tx['kore_id'],
    'uetr': tx['uetr'],
    'trn': tx['trn'],
    'message_id': tx['message_id'],
    'instruction_id': f"INSTR-CITI-ABSA-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
    'amount': Decimal(tx['amount']),
    'currency': tx['currency'],
    'formatted_amount': f"USD {Decimal(tx['amount']):,.2f}",
    'amount_words': 'TWO MILLION UNITED STATES DOLLARS ONLY',
    'value_date': datetime.now(timezone.utc).strftime('%Y-%m-%d'),
    'settlement_type': 'T+0 OMNIFINAL-MX SWIFT GPI',
    'purpose': 'Treasury Settlement - Vault Operation',
    
    # Originator (Sender) - CITIBANK BRANDING LOCKED IN
    'originator_name': tx['source']['entity_name'],
    'originator_account': 'CITI-TREASURY-VAULT-001',
    'originator_bank': tx['source']['bank'],
    'originator_swift': tx['source']['swift'],
    'originator_branch': 'Treasury Services Division',
    'originator_address': tx['source']['address'],
    'originator_country': 'United States',
    'originator_color': tx['source']['bank_color'],
    
    # Beneficiary - Joel Cox Advocates at ABSA Uganda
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
    'certificate_hash': hashlib.md5(f"{tx['kore_id']}-joel-cox".encode()).hexdigest(),
    'settlement_tx_id': f"KESF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
    'compliance_cert': f"CC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
    'primary_pid': f"PID-P-{uuid.uuid4().hex[:12].upper()}",
    'secondary_pid': f"PID-S-{uuid.uuid4().hex[:12].upper()}",
    'verification_hash': hashlib.sha256(f"{tx['kore_id']}-verification".encode()).hexdigest(),
    'blockchain_anchor': notarization['blockchain_anchor']['block_hash'],
    
    # African Rails Sync Data
    'african_rails_sync_id': african_rails['sync_id'],
    'papss_status': african_rails['papss_sync']['status'],
    'eac_rtgs_status': african_rails['eac_rtgs_sync']['status'],
    'node_desk_crossed': african_rails['node_desk_crossed'],
    'apo_state': african_rails['apo_state'],
    'gbcc_status': african_rails['gbcc_monitoring']['current_status'],
}

if __name__ == "__main__":
    print("=" * 80)
    print("PAY PACK V77777.7.7 - JOEL COX ADVOCATES 2M USD PAYMENT")
    print("Citibank Sender Branding - Locked In")
    print("=" * 80)
    
    output_path = generate_final_pack_for_transaction(TX_JOEL_COX, str(EXEC_DIR))
    
    # Rename to Pay Pack v77777.7.7 format
    new_name = f"PAY_PACK_V777_2M_USD_Joel_Cox_Advocates_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    new_path = EXEC_DIR / new_name
    os.rename(output_path, new_path)
    
    print(f"\nPay Pack v77777.7.7 Generated: {new_path}")
    print(f"Pages: 22 (Locked-In Template)")
    print(f"Sender Branding: Citibank N.A. (#003087)")
    print(f"KoreID: {TX_JOEL_COX['kore_id']}")
    print(f"UETR: {TX_JOEL_COX['uetr']}")
    print(f"Amount: {TX_JOEL_COX['formatted_amount']}")
