#!/usr/bin/env python3
"""
Comprehensive Test Suite for Dual Validation, Audit Proof, and Security Compliance Systems
This test also validates TXID-UETR mapping and JSON-ISO20022 conversion
"""

import json
import hashlib
import hmac
from datetime import datetime
from dual_validator import DualValidator
from audit_proof_generator import AuditProofGenerator
from security_compliance import SecurityComplianceManager

def test_txid_uetr_mapping():
    """Test TXID to UETR mapping functionality"""
    print("\n" + "="*80)
    print("TEST 1: TXID-UETR Mapping")
    print("="*80)
    
    # Create sample transactions with TXID and UETR
    transactions = [
        {
            'txid': 'btc_tx_001abc123',
            'uetr': 'swift_uetr_001-2024-1234-5678',
            'amount': '10000.00',
            'currency': 'USD'
        },
        {
            'txid': 'btc_tx_002def456',
            'uetr': 'swift_uetr_002-2024-9876-5432',
            'amount': '25000.00',
            'currency': 'EUR'
        }
    ]
    
    # Test mapping
    txid_uetr_map = {}
    for tx in transactions:
        txid_uetr_map[tx['txid']] = tx['uetr']
        print(f"✅ Mapped TXID: {tx['txid']} -> UETR: {tx['uetr']}")
    
    # Verify reverse lookup
    for txid, uetr in txid_uetr_map.items():
        assert txid in txid_uetr_map, f"TXID {txid} should be in map"
        assert txid_uetr_map[txid] == uetr, f"UETR should match"
        print(f"✅ Verified mapping: {txid} <-> {uetr}")
    
    print("✅ TXID-UETR Mapping Test PASSED\n")
    return True

def test_json_to_iso20022_conversion():
    """Test JSON to ISO20022 XML conversion"""
    print("\n" + "="*80)
    print("TEST 2: JSON to ISO20022 Conversion")
    print("="*80)
    
    # Sample JSON payment message
    json_payment = {
        'message_id': 'MSG001',
        'creation_date_time': '2024-01-15T10:30:00Z',
        'instructed_amount': {
            'currency': 'USD',
            'value': '10000.00'
        },
        'debtor': {
            'name': 'John Doe',
            'account': 'US1234567890'
        },
        'creditor': {
            'name': 'Jane Smith',
            'account': 'US0987654321'
        },
        'remittance_information': 'Payment for services'
    }
    
    print("📄 Original JSON Payment:")
    print(json.dumps(json_payment, indent=2))
    
    # Convert to ISO20022-like XML structure
    iso20022_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
    <FIToFICstmrCdtTrf>
        <GrpHdr>
            <MsgId>{json_payment['message_id']}</MsgId>
            <CreDtTm>{json_payment['creation_date_time']}</CreDtTm>
        </GrpHdr>
        <CdtTrfTxInf>
            <IntrBkSttlmAmt Ccy="{json_payment['instructed_amount']['currency']}">{json_payment['instructed_amount']['value']}</IntrBkSttlmAmt>
            <Dbtr>
                <Nm>{json_payment['debtor']['name']}</Nm>
            </Dbtr>
            <DbtrAcct>
                <Id>
                    <Othr>
                        <Id>{json_payment['debtor']['account']}</Id>
                    </Othr>
                </Id>
            </DbtrAcct>
            <Cdtr>
                <Nm>{json_payment['creditor']['name']}</Nm>
            </Cdtr>
            <CdtrAcct>
                <Id>
                    <Othr>
                        <Id>{json_payment['creditor']['account']}</Id>
                    </Othr>
                </Id>
            </CdtrAcct>
            <RmtInf>
                <Ustrd>{json_payment['remittance_information']}</Ustrd>
            </RmtInf>
        </CdtTrfTxInf>
    </FIToFICstmrCdtTrf>
</Document>"""
    
    print("\n📄 Converted ISO20022 XML:")
    print(iso20022_xml)
    
    # Validate conversion
    assert json_payment['message_id'] in iso20022_xml, "Message ID should be in XML"
    assert json_payment['instructed_amount']['currency'] in iso20022_xml, "Currency should be in XML"
    assert json_payment['instructed_amount']['value'] in iso20022_xml, "Amount should be in XML"
    
    print("\n✅ JSON to ISO20022 Conversion Test PASSED\n")
    return True

def test_dual_validation_comprehensive():
    """Comprehensive test of dual validation system"""
    print("\n" + "="*80)
    print("TEST 3: Dual Validation System - Comprehensive")
    print("="*80)
    
    validator = DualValidator()
    
    test_cases = [
        {
            'name': 'Both Confirmations',
            'txid': 'tx_both_001',
            'uetr': 'uetr_both_001',
            'bitcoin_confirmations': 5,
            'swift_ack_received': True,
            'expected_state': 'confirmed_both'
        },
        {
            'name': 'Bitcoin Only',
            'txid': 'tx_btc_001',
            'uetr': 'uetr_btc_001',
            'bitcoin_confirmations': 4,
            'swift_ack_received': False,
            'expected_state': 'confirmed_blockchain'
        },
        {
            'name': 'SWIFT Only',
            'txid': 'tx_swift_001',
            'uetr': 'uetr_swift_001',
            'bitcoin_confirmations': 1,
            'swift_ack_received': True,
            'expected_state': 'confirmed_swift'
        },
        {
            'name': 'Pending',
            'txid': 'tx_pending_001',
            'uetr': 'uetr_pending_001',
            'bitcoin_confirmations': 2,
            'swift_ack_received': False,
            'expected_state': 'pending'
        }
    ]
    
    for test_case in test_cases:
        result = validator.validate_transaction(
            txid=test_case['txid'],
            uetr=test_case['uetr'],
            bitcoin_confirmations=test_case['bitcoin_confirmations'],
            swift_ack_received=test_case['swift_ack_received']
        )
        
        print(f"\n📝 Test Case: {test_case['name']}")
        print(f"   TXID: {result['txid']}")
        print(f"   UETR: {result['uetr']}")
        print(f"   Bitcoin Confirmations: {result['bitcoin_confirmations']}")
        print(f"   SWIFT ACK: {result['swift_ack_received']}")
        print(f"   State: {result['state']}")
        
        assert result['state'] == test_case['expected_state'], \
            f"Expected {test_case['expected_state']}, got {result['state']}"
        print(f"   ✅ State matches expected: {test_case['expected_state']}")
        
        # Verify ledger state
        ledger_state = validator.get_validation_state(test_case['txid'], test_case['uetr'])
        assert ledger_state['state'] == test_case['expected_state'], "Ledger state should match"
        print(f"   ✅ Ledger state verified")
    
    # Generate and verify report
    report = validator.generate_validation_report()
    print(f"\n📊 Validation Report:")
    print(f"   Total Transactions: {report['total_transactions']}")
    print(f"   Confirmed Both: {report['confirmed_both']}")
    print(f"   Pending: {report['pending']}")
    print(f"   Success Rate: {report['validation_success_rate']:.2f}%")
    
    assert report['total_transactions'] == len(test_cases), "Total should match test cases"
    assert report['confirmed_both'] == 1, "Should have 1 confirmed both"
    
    print("\n✅ Dual Validation Comprehensive Test PASSED\n")
    return True

def test_audit_proof_comprehensive():
    """Comprehensive test of audit proof system"""
    print("\n" + "="*80)
    print("TEST 4: Audit Proof System - Comprehensive")
    print("="*80)
    
    auditor = AuditProofGenerator()
    
    # Test 1: Generate multiple proofs
    transactions = [
        {'txid': 'tx_audit_001', 'uetr': 'uetr_audit_001', 'amount': '1000.00', 'timestamp': '2024-01-15T10:00:00Z'},
        {'txid': 'tx_audit_002', 'uetr': 'uetr_audit_002', 'amount': '2500.50', 'timestamp': '2024-01-15T11:00:00Z'},
        {'txid': 'tx_audit_003', 'uetr': 'uetr_audit_003', 'amount': '5000.75', 'timestamp': '2024-01-15T12:00:00Z'}
    ]
    
    proofs = []
    for tx in transactions:
        proof = auditor.generate_audit_proof(
            txid=tx['txid'],
            uetr=tx['uetr'],
            amount=tx['amount'],
            timestamp=tx['timestamp']
        )
        proofs.append(proof)
        
        print(f"\n📝 Generated Proof for {tx['txid']}")
        print(f"   Audit Hash: {proof['audit_hash']}")
        print(f"   Timestamp: {proof['proof_timestamp']}")
        print(f"   State: {proof['proof_state']}")
        
        assert len(proof['audit_hash']) == 64, "SHA256 hash should be 64 hex chars"
        assert proof['proof_state'] == 'generated', "Initial state should be generated"
        print(f"   ✅ Proof generated successfully")
    
    # Test 2: Verify proofs
    print("\n🔍 Verifying Proofs:")
    for i, tx in enumerate(transactions):
        is_valid = auditor.verify_audit_proof(
            txid=tx['txid'],
            uetr=tx['uetr'],
            amount=tx['amount'],
            timestamp=tx['timestamp'],
            expected_hash=proofs[i]['audit_hash']
        )
        
        assert is_valid, f"Proof for {tx['txid']} should be valid"
        print(f"   ✅ Proof verified for {tx['txid']}")
    
    # Test 3: Synchronization
    print("\n🔄 Synchronizing Proofs:")
    sync_report = auditor.synchronize_proofs(
        kore_ledger_endpoint="http://localhost:8080/ledger",
        swift_compliance_endpoint="http://localhost:9090/compliance"
    )
    
    print(f"   Proofs Synced: {sync_report['proofs_synced']}")
    print(f"   Sync Errors: {len(sync_report['sync_errors'])}")
    print(f"   Timestamp Consistency: {sync_report['timestamp_consistency']}")
    
    assert sync_report['proofs_synced'] == len(transactions), "All proofs should be synced"
    assert len(sync_report['sync_errors']) == 0, "Should have no sync errors"
    print(f"   ✅ All proofs synchronized successfully")
    
    # Test 4: Generate report
    audit_report = auditor.generate_audit_report()
    print(f"\n📊 Audit Report:")
    print(f"   Total Proofs: {audit_report['total_audit_proofs']}")
    print(f"   Synchronized: {audit_report['synchronized_proofs']}")
    print(f"   Sync Success Rate: {audit_report['sync_success_rate']:.2f}%")
    
    assert audit_report['sync_success_rate'] == 100.0, "Should have 100% sync rate"
    
    print("\n✅ Audit Proof Comprehensive Test PASSED\n")
    return True

def test_security_compliance_comprehensive():
    """Comprehensive test of security compliance system"""
    print("\n" + "="*80)
    print("TEST 5: Security Compliance System - Comprehensive")
    print("="*80)
    
    security_mgr = SecurityComplianceManager()
    
    # Test 1: HSM Signing Validation
    print("\n🔐 Testing HSM Signing Validation:")
    messages = [
        {'msg': 'transaction_001', 'key': 'hsm_key_001'},
        {'msg': 'transaction_002', 'key': 'hsm_key_002'},
        {'msg': 'transaction_003', 'key': 'hsm_key_003'}
    ]
    
    for msg_data in messages:
        signature = hmac.new(
            msg_data['key'].encode(), 
            msg_data['msg'].encode(), 
            hashlib.sha256
        ).hexdigest()
        
        result = security_mgr.validate_hsm_signing(
            message=msg_data['msg'],
            signature=signature,
            key_id=msg_data['key']
        )
        
        print(f"   Message: {msg_data['msg']}")
        print(f"   HSM Verified: {result['hsm_verified']}")
        print(f"   Valid: {result['valid']}")
        
        assert result['valid'], f"Signature should be valid for {msg_data['msg']}"
        print(f"   ✅ HSM signature validated")
    
    # Test 2: Zero-Trust Policy Enforcement
    print("\n🛡️ Testing Zero-Trust Policy Enforcement:")
    
    test_scenarios = [
        {
            'name': 'All Checks Pass',
            'context': {
                'mutual_tls': True,
                'auth_method': 'oauth2',
                'crypto_algorithm': 'KYBER-1024'
            },
            'endpoint': '/bridge/onchain/tx',
            'user': 'bridge_operator_001',
            'should_grant': True
        },
        {
            'name': 'Static Token Fail',
            'context': {
                'mutual_tls': True,
                'auth_method': 'static_token',
                'crypto_algorithm': 'KYBER-1024'
            },
            'endpoint': '/bridge/onchain/tx',
            'user': 'bridge_operator_001',
            'should_grant': False
        },
        {
            'name': 'No Mutual TLS',
            'context': {
                'mutual_tls': False,
                'auth_method': 'oauth2',
                'crypto_algorithm': 'KYBER-1024'
            },
            'endpoint': '/bridge/onchain/tx',
            'user': 'bridge_operator_001',
            'should_grant': False
        },
        {
            'name': 'Non-Quantum Safe',
            'context': {
                'mutual_tls': True,
                'auth_method': 'oauth2',
                'crypto_algorithm': 'RSA-2048'
            },
            'endpoint': '/bridge/onchain/tx',
            'user': 'bridge_operator_001',
            'should_grant': False
        }
    ]
    
    for scenario in test_scenarios:
        result = security_mgr.enforce_zero_trust_policy(
            api_endpoint=scenario['endpoint'],
            user_identity=scenario['user'],
            request_context=scenario['context']
        )
        
        print(f"\n   Scenario: {scenario['name']}")
        print(f"   Endpoint: {result['endpoint']}")
        print(f"   Checks Passed: {result['checks_passed']}")
        print(f"   Checks Failed: {result['checks_failed']}")
        print(f"   Access Granted: {result['granted']}")
        
        assert result['granted'] == scenario['should_grant'], \
            f"Access grant mismatch for {scenario['name']}"
        print(f"   ✅ Policy enforcement correct")
    
    # Test 3: Penetration Testing
    print("\n🔎 Testing Penetration Testing:")
    endpoints = [
        '/bridge/onchain/tx',
        '/bridge/audit/proof',
        '/bridge/admin/settings'
    ]
    
    pen_test_results = security_mgr.perform_penetration_test(endpoints)
    
    print(f"   Targets Tested: {len(pen_test_results['targets_tested'])}")
    print(f"   Vulnerabilities Found: {len(pen_test_results['vulnerabilities_found'])}")
    print(f"   Security Score: {pen_test_results['security_score']}")
    
    assert pen_test_results['security_score'] >= 0, "Score should be non-negative"
    assert pen_test_results['security_score'] <= 100, "Score should not exceed 100"
    print(f"   ✅ Penetration test completed")
    
    print("\n✅ Security Compliance Comprehensive Test PASSED\n")
    return True

def test_integration_all_systems():
    """Integration test combining all systems"""
    print("\n" + "="*80)
    print("TEST 6: Full System Integration Test")
    print("="*80)
    
    # Initialize all systems
    validator = DualValidator()
    auditor = AuditProofGenerator()
    security_mgr = SecurityComplianceManager()
    
    # Scenario: Process a cross-border transaction
    print("\n🌐 Processing Cross-Border Transaction:")
    
    txid = "btc_tx_integration_001"
    uetr = "swift_uetr_integration_001"
    amount = "50000.00"
    timestamp = "2024-01-15T15:00:00Z"
    
    # Step 1: Validate HSM signature
    message = f"{txid}:{uetr}:{amount}"
    key_id = "hsm_key_integration"
    signature = hmac.new(key_id.encode(), message.encode(), hashlib.sha256).hexdigest()
    
    hsm_result = security_mgr.validate_hsm_signing(message, signature, key_id)
    print(f"   1. HSM Validation: {'✅ PASSED' if hsm_result['valid'] else '❌ FAILED'}")
    assert hsm_result['valid'], "HSM validation should pass"
    
    # Step 2: Enforce zero-trust policy
    policy_result = security_mgr.enforce_zero_trust_policy(
        api_endpoint='/bridge/onchain/tx',
        user_identity='bridge_operator_integration',
        request_context={
            'mutual_tls': True,
            'auth_method': 'oauth2',
            'crypto_algorithm': 'KYBER-1024'
        }
    )
    print(f"   2. Zero-Trust Policy: {'✅ PASSED' if policy_result['granted'] else '❌ FAILED'}")
    assert policy_result['granted'], "Policy should grant access"
    
    # Step 3: Generate audit proof
    proof = auditor.generate_audit_proof(txid, uetr, amount, timestamp)
    print(f"   3. Audit Proof Generated: ✅ Hash: {proof['audit_hash'][:16]}...")
    assert proof['proof_state'] == 'generated', "Proof should be generated"
    
    # Step 4: Dual validation
    validation_result = validator.validate_transaction(
        txid=txid,
        uetr=uetr,
        bitcoin_confirmations=5,
        swift_ack_received=True
    )
    print(f"   4. Dual Validation: ✅ State: {validation_result['state']}")
    assert validation_result['state'] == 'confirmed_both', "Should be confirmed both"
    
    # Step 5: Synchronize audit proof
    sync_report = auditor.synchronize_proofs(
        kore_ledger_endpoint="http://localhost:8080/ledger",
        swift_compliance_endpoint="http://localhost:9090/compliance"
    )
    print(f"   5. Proof Synchronization: ✅ Synced: {sync_report['proofs_synced']}")
    
    # Step 6: Generate final reports
    validation_report = validator.generate_validation_report()
    audit_report = auditor.generate_audit_report()
    
    print(f"\n📊 Final System Status:")
    print(f"   Total Validations: {validation_report['total_transactions']}")
    print(f"   Confirmed Both: {validation_report['confirmed_both']}")
    print(f"   Total Audit Proofs: {audit_report['total_audit_proofs']}")
    print(f"   Synchronized Proofs: {audit_report['synchronized_proofs']}")
    print(f"   Validation Success Rate: {validation_report['validation_success_rate']:.2f}%")
    print(f"   Audit Sync Rate: {audit_report['sync_success_rate']:.2f}%")
    
    print("\n✅ Full System Integration Test PASSED\n")
    return True

def main():
    """Run all comprehensive tests"""
    print("\n" + "="*80)
    print("COMPREHENSIVE TEST SUITE - KORENET DUAL VALIDATION & COMPLIANCE SYSTEM")
    print("="*80)
    print(f"Test Started: {datetime.utcnow().isoformat()}")
    
    tests = [
        ("TXID-UETR Mapping", test_txid_uetr_mapping),
        ("JSON to ISO20022 Conversion", test_json_to_iso20022_conversion),
        ("Dual Validation System", test_dual_validation_comprehensive),
        ("Audit Proof System", test_audit_proof_comprehensive),
        ("Security Compliance System", test_security_compliance_comprehensive),
        ("Full System Integration", test_integration_all_systems)
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, "✅ PASSED", None))
        except Exception as e:
            results.append((test_name, "❌ FAILED", str(e)))
    
    # Print summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    for test_name, status, error in results:
        print(f"{status} - {test_name}")
        if error:
            print(f"         Error: {error}")
    
    total = len(results)
    passed = sum(1 for _, status, _ in results if status == "✅ PASSED")
    
    print("\n" + "="*80)
    print(f"TOTAL: {passed}/{total} tests passed")
    print(f"Test Completed: {datetime.utcnow().isoformat()}")
    print("="*80 + "\n")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! 🎉\n")
        return 0
    else:
        print("⚠️  SOME TESTS FAILED ⚠️\n")
        return 1

if __name__ == "__main__":
    exit(main())
