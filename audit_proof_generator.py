import hashlib
from datetime import datetime
from typing import Dict
import hmac

class AuditProofGenerator:
    def __init__(self):
        self.audit_trail = []
        self.proof_store = {}
    
    def generate_audit_proof(self, txid: str, uetr: str, amount: str, 
                           timestamp: str, additional_data: Dict = None) -> Dict:
        """Generate SHA256 audit proof for transaction"""
        
        # Prepare data for hashing
        data_to_hash = f"{txid}{uetr}{timestamp}{amount}"
        
        if additional_data:
            sorted_additional = sorted(additional_data.items())
            data_to_hash += "".join(f"{k}{v}" for k, v in sorted_additional)
        
        # Generate hash
        audit_hash = hashlib.sha256(data_to_hash.encode()).hexdigest()
        
        # Create proof object
        proof = {
            'audit_hash': audit_hash,
            'txid': txid,
            'uetr': uetr,
            'amount': amount,
            'timestamp': timestamp,
            'proof_timestamp': datetime.utcnow().isoformat(),
            'proof_state': 'generated',
            'data_components': {
                'txid': txid,
                'uetr': uetr,
                'timestamp': timestamp,
                'amount': amount
            }
        }
        
        # Store proof
        proof_key = f"{txid}_{uetr}"
        self.proof_store[proof_key] = proof
        self.audit_trail.append(proof)
        
        return proof
    
    def verify_audit_proof(self, txid: str, uetr: str, amount: str, 
                         timestamp: str, expected_hash: str) -> bool:
        """Verify audit proof integrity"""
        proof_key = f"{txid}_{uetr}"
        
        if proof_key not in self.proof_store:
            return False
        
        stored_proof = self.proof_store[proof_key]
        
        # Regenerate hash with provided data
        verification_proof = self.generate_audit_proof(txid, uetr, amount, timestamp)
        
        return verification_proof['audit_hash'] == expected_hash
    
    def synchronize_proofs(self, kore_ledger_endpoint: str, swift_compliance_endpoint: str) -> Dict:
        """Synchronize audit proofs across both ledgers"""
        sync_report = {
            'sync_timestamp': datetime.utcnow().isoformat(),
            'proofs_synced': 0,
            'sync_errors': [],
            'timestamp_consistency': True
        }
        
        for proof_key, proof in self.proof_store.items():
            try:
                # Simulate writing to KoreLedger
                kore_success = self._write_to_kore_ledger(proof, kore_ledger_endpoint)
                
                # Simulate writing to SWIFT compliance log
                swift_success = self._write_to_swift_compliance(proof, swift_compliance_endpoint)
                
                if kore_success and swift_success:
                    sync_report['proofs_synced'] += 1
                    proof['proof_state'] = 'synchronized_both'
                else:
                    sync_report['sync_errors'].append({
                        'proof_key': proof_key,
                        'kore_success': kore_success,
                        'swift_success': swift_success
                    })
                
                # Check timestamp consistency
                if not self._check_timestamp_consistency(proof):
                    sync_report['timestamp_consistency'] = False
                    
            except Exception as e:
                sync_report['sync_errors'].append({
                    'proof_key': proof_key,
                    'error': str(e)
                })
        
        return sync_report
    
    def _write_to_kore_ledger(self, proof: Dict, endpoint: str) -> bool:
        """Write proof to KoreLedger (simulated)"""
        # In production, this would be an API call to KoreLedger
        print(f"📝 Writing to KoreLedger: {proof['audit_hash']}")
        return True
    
    def _write_to_swift_compliance(self, proof: Dict, endpoint: str) -> bool:
        """Write proof to SWIFT compliance log (simulated)"""
        # In production, this would be an API call to SWIFT compliance
        print(f"📝 Writing to SWIFT Compliance: {proof['audit_hash']}")
        return True
    
    def _check_timestamp_consistency(self, proof: Dict) -> bool:
        """Check timestamp consistency across systems"""
        # In production, this would compare timestamps from both systems
        return True
    
    def generate_audit_report(self) -> Dict:
        """Generate comprehensive audit report"""
        total_proofs = len(self.proof_store)
        synchronized = sum(1 for p in self.proof_store.values() 
                         if p.get('proof_state') == 'synchronized_both')
        
        return {
            'report_timestamp': datetime.utcnow().isoformat(),
            'total_audit_proofs': total_proofs,
            'synchronized_proofs': synchronized,
            'sync_success_rate': (synchronized / total_proofs * 100) if total_proofs > 0 else 0,
            'recent_audit_trail': self.audit_trail[-20:]  # Last 20 entries
        }

# Test audit proof system
def test_audit_proof_system():
    auditor = AuditProofGenerator()
    
    # Generate audit proof
    proof = auditor.generate_audit_proof(
        txid="tx1234567890abcdef",
        uetr="uetr-1234-5678-90ab-cdef",
        amount="1.5",
        timestamp="2024-01-15T10:30:00Z"
    )
    
    print("✅ Audit Proof Generation Test:")
    print("Generated Proof:", proof)
    
    # Verify proof
    is_valid = auditor.verify_audit_proof(
        txid="tx1234567890abcdef",
        uetr="uetr-1234-5678-90ab-cdef",
        amount="1.5",
        timestamp="2024-01-15T10:30:00Z",
        expected_hash=proof['audit_hash']
    )
    
    print("✅ Proof Verification Test:")
    print("Proof valid:", is_valid)
    assert is_valid, "Proof verification should pass"
    
    # Test synchronization
    sync_report = auditor.synchronize_proofs(
        kore_ledger_endpoint="http://localhost:8080/ledger",
        swift_compliance_endpoint="http://localhost:9090/compliance"
    )
    
    print("✅ Proof Synchronization Test:")
    print("Sync Report:", sync_report)
    
    # Generate audit report
    audit_report = auditor.generate_audit_report()
    print("Audit Report:", audit_report)

if __name__ == "__main__":
    test_audit_proof_system()
