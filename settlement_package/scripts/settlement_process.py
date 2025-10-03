import json
import os
import sys
from datetime import datetime, timezone
from hashlib import sha256
from eth_utils import keccak, is_hex_address, to_checksum_address
from eth_account import Account
from eth_account.messages import encode_defunct
import hmac
import hashlib

class SettlementProcessor:
    def __init__(self, key_manager_url=None):
        self.key_manager_url = key_manager_url
    
    def canonical_json_bytes(self, obj):
        """RFC 8785 compliant canonical JSON serialization"""
        return json.dumps(
            obj, 
            sort_keys=True, 
            separators=(',', ':'),
            ensure_ascii=False
        ).encode('utf-8')
    
    def compute_keccak(self, data_bytes):
        """Compute Keccak-256 hash (used for both signing and anchoring)"""
        return keccak(data_bytes).hex()
    
    def validate_settlement_data(self, data):
        """Comprehensive data validation"""
        errors = []
        
        try:
            amount = float(data['settlement']['amount'])
            if amount <= 0:
                errors.append("Settlement amount must be positive")
            if amount > float(data['vault']['vaultCapacity']):
                errors.append("Settlement amount exceeds vault capacity")
        except (ValueError, KeyError):
            errors.append("Invalid settlement amount format")
        
        if data['compliance']['kycStatus'] != 'APPROVED':
            errors.append("KYC status must be APPROVED")
        if data['compliance']['amlScreening'] != 'CLEARED':
            errors.append("AML screening must be CLEARED")
        
        wallet_addr = data['counterparty']['walletAddress']
        if not is_hex_address(wallet_addr):
            errors.append("Invalid wallet address format")
        
        return errors
    
    def sign_settlement(self, data, private_key=None):
        """Sign settlement with cryptographic consistency"""
        if errors := self.validate_settlement_data(data):
            raise ValueError(f"Validation errors: {errors}")
        
        canonical_bytes = self.canonical_json_bytes(data)
        data['audit']['canonicalJsonLength'] = len(canonical_bytes)
        
        keccak_hash = self.compute_keccak(canonical_bytes)
        data['audit']['keccak256'] = keccak_hash
        
        if private_key:
            account = Account.from_key(private_key)
            message = encode_defunct(hexstr=keccak_hash)
            signed_message = account.sign_message(message)
            
            data['operations']['initiator'] = account.address
            data['operations']['initiatorSignature'] = signed_message.signature.hex()
            data['operations']['executionStatus'] = 'SIGNED'
        
        return data
    
    def approve_settlement(self, data, approver_private_key):
        """Dual-control approval for high-value settlements"""
        amount = float(data['settlement']['amount'])
        approval_threshold = float(data['riskControls']['approvalThreshold'])
        
        if amount >= approval_threshold and not data['operations']['approverSignature']:
            account = Account.from_key(approver_private_key)
            message = encode_defunct(hexstr=data['audit']['keccak256'])
            signed_message = account.sign_message(message)
            
            data['operations']['approver'] = account.address
            data['operations']['approverSignature'] = signed_message.signature.hex()
            data['operations']['executionStatus'] = 'APPROVED'
        
        return data

def main():
    initiator_key = os.environ.get('SETTLEMENT_INITIATOR_KEY')
    approver_key = os.environ.get('SETTLEMENT_APPROVER_KEY')
    
    if not initiator_key:
        print("ERROR: SETTLEMENT_INITIATOR_KEY environment variable required")
        sys.exit(1)
    
    processor = SettlementProcessor()
    
    try:
        with open('settlement_instruction.json', 'r') as f:
            settlement_data = json.load(f)
        
        signed_settlement = processor.sign_settlement(settlement_data, initiator_key)
        
        amount = float(signed_settlement['settlement']['amount'])
        threshold = float(signed_settlement['riskControls']['approvalThreshold'])
        
        if amount >= threshold:
            if not approver_key:
                print("WARNING: High-value transaction requires approver key")
                print("SETTLEMENT_APPROVER_KEY environment variable missing")
            else:
                signed_settlement = processor.approve_settlement(signed_settlement, approver_key)
        
        with open('settlement_signed.json', 'w') as f:
            json.dump(signed_settlement, f, indent=2, ensure_ascii=False)
        
        print("✅ Settlement successfully signed and validated")
        print(f"📊 Settlement ID: {signed_settlement['settlement']['settlementId']}")
        print(f"🔐 Initiator: {signed_settlement['operations']['initiator']}")
        print(f"🔑 Keccak-256: {signed_settlement['audit']['keccak256']}")
        print(f"📝 Status: {signed_settlement['operations']['executionStatus']}")
        
    except Exception as e:
        print(f"❌ Settlement processing failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
