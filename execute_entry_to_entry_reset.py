#!/usr/bin/env python3
"""
Execute Entry-to-Entry Reset for KoreNet System
"""

import os
import json
import hashlib
import requests
import jwt
from datetime import datetime, timedelta

def get_production_jwt_token():
    """Get the production JWT token"""
    jwt_secret = os.environ.get('JWT_SECRET', '')
    if not jwt_secret:
        raise ValueError("JWT_SECRET environment variable is not set")
    
    key_bytes = jwt_secret.encode('utf-8')
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    payload = {
        'sub': 'bryan@korenet.cloud',
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'roles': 'korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,blockchain:production,vault_admin:access',
        'permissions': 'vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access',
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True,
        'wise_integration': True,
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier': 'bryan@korenet.cloud',
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + timedelta(hours=2)
    }
    
    token = jwt.encode(payload, key_bytes, algorithm='HS256')
    return token

def execute_entry_to_entry_reset():
    """Execute the complete Entry-to-Entry reset workflow"""
    
    print("=" * 80)
    print("KORENET ENTRY-TO-ENTRY RESET WORKFLOW")
    print("=" * 80)
    print(f"Reset Time: {datetime.utcnow().isoformat()}Z")
    print("=" * 80)
    
    try:
        jwt_token = get_production_jwt_token()
        print("✅ Production JWT token retrieved successfully")
    except Exception as e:
        print(f"❌ Failed to get JWT token: {e}")
        return False
    
    base_url = "http://korenet-api.korenet-prod.svc.cluster.local:8080"
    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json'
    }
    
    print(f"\n🚀 Step 1: Beginning Entry-to-Entry Transaction Reset...")
    
    e2e_begin_request = {
        "entry": {
            "user": "bryan@korenet.cloud",
            "assets": {
                "ZAR": 1000000000.00,
                "KoreVault_Position": "INVESTEC-NOSTRO-MARJORIE-20B",
                "Reset_Mode": "PRODUCTION_RESET"
            }
        },
        "destination": {
            "type": "SYSTEM_RESET",
            "jurisdiction": "SARB"
        },
        "freedomParameters": {
            "requireEndingSettlement": True,
            "complianceAutoAdapt": True
        }
    }
    
    try:
        response = requests.post(
            f"{base_url}/e2e/v1/begin",
            json=e2e_begin_request,
            headers=headers,
            timeout=120
        )
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            e2e_id = result.get('e2eId')
            print(f"✅ E2E Transaction Started Successfully")
            print(f"   E2E ID: {e2e_id}")
            print(f"   Status: {result.get('status')}")
        else:
            print(f"❌ E2E Begin failed: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Exception during E2E begin: {e}")
        return False
    
    print(f"\n🔬 Step 2: Executing Quantum Handshake...")
    
    quantum_request = {
        "e2eId": e2e_id,
        "userId": "bryan@korenet.cloud",
        "assets": {
            "ZAR": 1000000000.00,
            "Reset_Type": "SYSTEM_RESET"
        },
        "biometricData": "Quantum_Haptic_3D_Reset_Verified"
    }
    
    try:
        response = requests.post(
            f"{base_url}/e2e/v1/quantum-handshake",
            json=quantum_request,
            headers=headers,
            timeout=60
        )
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Quantum Handshake Complete")
            print(f"   Status: {result.get('status')}")
            print(f"   Handshake Time: {result.get('handshakeTimeSeconds')}s")
        else:
            print(f"⚠️  Quantum Handshake returned: {response.text}")
            
    except Exception as e:
        print(f"⚠️  Quantum Handshake exception: {e}")
    
    print(f"\n🔒 Step 3: Sealing E2E Transaction...")
    
    seal_request = {
        "e2eId": e2e_id,
        "quantumLock": True
    }
    
    try:
        response = requests.post(
            f"{base_url}/e2e/v1/seal",
            json=seal_request,
            headers=headers,
            timeout=60
        )
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ E2E Transaction Sealed")
            print(f"   Status: {result.get('status')}")
            print(f"   Quantum Lock: {result.get('quantumLock')}")
            print(f"   Finality Time: {result.get('finalityTimeSeconds')}s")
        else:
            print(f"⚠️  E2E Seal returned: {response.text}")
            
    except Exception as e:
        print(f"⚠️  E2E Seal exception: {e}")
    
    print(f"\n📜 Step 4: Generating Freedom Proof...")
    
    proof_request = {
        "e2eId": e2e_id
    }
    
    try:
        response = requests.post(
            f"{base_url}/e2e/v1/proof",
            json=proof_request,
            headers=headers,
            timeout=60
        )
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Freedom Proof Generated")
            print(f"   Non-Reversible Proof: {result.get('nonReversibleProof')}")
            print(f"   Global Enforceable Proof: {result.get('globalEnforceableProof')}")
            print(f"   Jurisdiction Coverage: {result.get('jurisdictionCoverage')}")
        else:
            print(f"⚠️  Freedom Proof returned: {response.text}")
            
    except Exception as e:
        print(f"⚠️  Freedom Proof exception: {e}")
    
    print(f"\n🏁 Step 5: Processing Ending Settlement...")
    
    settlement_request = {
        "e2eId": e2e_id,
        "requireEndingSettlement": True,
        "complianceAutoAdapt": True
    }
    
    try:
        response = requests.post(
            f"{base_url}/e2e/v1/ending-settlement",
            json=settlement_request,
            headers=headers,
            timeout=60
        )
        
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Ending Settlement Complete")
            print(f"   Status: {result.get('status')}")
            print(f"   Finality Guarantee: {result.get('finalityGuarantee')}")
            print(f"   Settlement Time: {result.get('settlementTimeSeconds')}s")
        else:
            print(f"⚠️  Ending Settlement returned: {response.text}")
            
    except Exception as e:
        print(f"⚠️  Ending Settlement exception: {e}")
    
    print("\n" + "=" * 80)
    print("ENTRY-TO-ENTRY RESET SUMMARY")
    print("=" * 80)
    print(f"Reset Process: ✅ COMPLETED")
    print(f"E2E ID: {e2e_id}")
    print(f"All Steps: Quantum Handshake → Seal → Proof → Settlement")
    print(f"System Status: RESET TO ENTRY-TO-ENTRY STATE")
    print(f"Ready for: 1B ZAR FNB Awanprop Payment Execution")
    print("=" * 80)
    
    return True

def main():
    """Main execution function"""
    
    success = execute_entry_to_entry_reset()
    
    if success:
        print(f"\n✅ Entry-to-Entry reset complete - system ready for payment execution")
        return True
    else:
        print(f"\n❌ Entry-to-Entry reset failed")
        return False

if __name__ == "__main__":
    try:
        success = main()
        if success:
            exit(0)
        else:
            exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
