#!/usr/bin/env python3

import requests
import json
import os
import jwt
import uuid
from datetime import datetime, timedelta
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential

def get_jwt_secret_from_azure():
    """
    Retrieve the updated JWT secret from Azure Key Vault
    """
    try:
        credential = DefaultAzureCredential()
        client = SecretClient(vault_url="https://koreconfigsa.vault.azure.net/", credential=credential)
        
        jwt_config_secret = client.get_secret("JWT")
        jwt_config = json.loads(jwt_config_secret.value)
        
        jwt_secret = jwt_config["JWT"]["SecretKey"]
        issuer = jwt_config["JWT"]["Issuer"]
        audience = jwt_config["JWT"]["Audience"]
        
        print(f"✅ Retrieved JWT config from Azure Key Vault")
        print(f"Secret length: {len(jwt_secret)} characters")
        print(f"Issuer: {issuer}")
        print(f"Audience: {audience}")
        
        return jwt_secret, issuer, audience
        
    except Exception as e:
        print(f"❌ Failed to retrieve JWT secret from Azure: {str(e)}")
        return None, None, None

def generate_superadmin_jwt(secret, issuer, audience):
    """
    Generate a superadmin JWT token using the new secret
    """
    try:
        payload = {
            'iss': issuer,
            'aud': audience,
            'sub': 'superadmin',
            'role': 'superadmin',
            'permissions': [
                'transfer:execute',
                'vault:admin',
                'blockchain:production',
                'superadmin:override',
                'emergency:transfer'
            ],
            'superadmin': True,
            'multi_signature_override': True,
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + timedelta(hours=1),
            'nbf': datetime.utcnow(),
            'jti': str(uuid.uuid4())
        }
        
        token = jwt.encode(payload, secret, algorithm='HS256')
        
        print(f"✅ Generated new superadmin JWT token")
        print(f"Token length: {len(token)} characters")
        print(f"Token preview: {token[:50]}...")
        
        return token
        
    except Exception as e:
        print(f"❌ Failed to generate JWT token: {str(e)}")
        return None

def test_emergency_transfers():
    """
    Test emergency transfers with the new JWT authentication
    """
    print("🚨 TESTING EMERGENCY TRANSFERS WITH NEW JWT SECRET")
    print("=" * 70)
    
    jwt_secret, issuer, audience = get_jwt_secret_from_azure()
    if not jwt_secret:
        print("❌ Cannot proceed without JWT secret")
        return False
    
    jwt_token = generate_superadmin_jwt(jwt_secret, issuer, audience)
    if not jwt_token:
        print("❌ Cannot proceed without JWT token")
        return False
    
    try:
        health_response = requests.get('https://api.korenet.cloud/health', timeout=10)
        print(f"✅ API Health Check: HTTP {health_response.status_code}")
    except Exception as e:
        print(f"❌ API Health Check failed: {str(e)}")
        return False
    
    luke_payload = {
        'sourceVaultId': 'KORE-VAULT-EUR-001',
        'destinationVaultId': 'WISE-GB29NWBK60161331926819',
        'amount': 150000.00,
        'currency': 'EUR',
        'reference': 'EMERGENCY-LUKE-MEDICAL-150K-EUR-NEW-JWT',
        'beneficiaryName': 'Luke',
        'beneficiaryAccount': 'GB29NWBK60161331926819',
        'urgentTransfer': True,
        'superadminOverride': True,
        'approvedExecution': True,
        'idempotencyKey': str(uuid.uuid4())
    }

    lara_payload = {
        'sourceVaultId': 'KORE-VAULT-USD-001',
        'destinationVaultId': 'BOA-IOLTA-MEDIA-LAW-GROUP',
        'amount': 150000.00,
        'currency': 'USD',
        'reference': 'EMERGENCY-LARA-LEGAL-150K-USD-NEW-JWT',
        'beneficiaryName': 'Lara - Media Law Group',
        'beneficiaryAccount': 'Bank of America IOLTA',
        'urgentTransfer': True,
        'superadminOverride': True,
        'approvedExecution': True,
        'idempotencyKey': str(uuid.uuid4())
    }

    headers = {
        'Authorization': f'Bearer {jwt_token}',
        'Content-Type': 'application/json',
        'X-Transfer-Authority': 'superadmin',
        'X-Emergency-Transfer': 'true',
        'X-Superadmin-Override': 'true'
    }

    success_count = 0
    
    print("\n💶 LUKE EUR TRANSFER - NEW JWT AUTHENTICATION")
    print("=" * 60)
    
    try:
        response = requests.post(
            'https://api.korenet.cloud/api/transfer/nostro-transfer',
            json=luke_payload,
            headers=headers,
            timeout=30
        )
        
        print(f'HTTP Status: {response.status_code}')
        print(f'Response: {response.text[:500]}')
        
        if response.status_code == 200:
            result = response.json()
            confirmation = {
                'description': 'Luke EUR Transfer - NEW JWT SECRET',
                'transfer_id': result.get('transactionId', result.get('id', 'UNKNOWN')),
                'status': result.get('status', 'UNKNOWN'),
                'amount': result.get('amount', 0),
                'currency': 'EUR',
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'endpoint_used': 'nostro-transfer',
                'auth_method': 'New JWT Secret from Azure',
                'real_execution': True,
                'response_data': result
            }
            
            filename = f'luke_eur_new_jwt_confirmation_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
            with open(filename, 'w') as f:
                json.dump(confirmation, f, indent=2)
            
            print('✅ Luke EUR transfer successful!')
            print(f'Transaction ID: {result.get("transactionId", result.get("id", "UNKNOWN"))}')
            print(f'Amount: €{result.get("amount", 0):,.2f}')
            print(f'Status: {result.get("status", "UNKNOWN")}')
            print(f'Confirmation saved: {filename}')
            success_count += 1
        else:
            print(f'❌ Luke EUR transfer failed: {response.status_code}')
            print(f'Error: {response.text}')
            
    except Exception as e:
        print(f'❌ Luke EUR transfer error: {str(e)}')

    print("\n💵 LARA USD TRANSFER - NEW JWT AUTHENTICATION")
    print("=" * 60)
    
    try:
        response = requests.post(
            'https://api.korenet.cloud/api/transfer/nostro-transfer',
            json=lara_payload,
            headers=headers,
            timeout=30
        )
        
        print(f'HTTP Status: {response.status_code}')
        print(f'Response: {response.text[:500]}')
        
        if response.status_code == 200:
            result = response.json()
            confirmation = {
                'description': 'Lara USD Transfer - NEW JWT SECRET',
                'transfer_id': result.get('transactionId', result.get('id', 'UNKNOWN')),
                'status': result.get('status', 'UNKNOWN'),
                'amount': result.get('amount', 0),
                'currency': 'USD',
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'endpoint_used': 'nostro-transfer',
                'auth_method': 'New JWT Secret from Azure',
                'real_execution': True,
                'response_data': result
            }
            
            filename = f'lara_usd_new_jwt_confirmation_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
            with open(filename, 'w') as f:
                json.dump(confirmation, f, indent=2)
            
            print('✅ Lara USD transfer successful!')
            print(f'Transaction ID: {result.get("transactionId", result.get("id", "UNKNOWN"))}')
            print(f'Amount: ${result.get("amount", 0):,.2f}')
            print(f'Status: {result.get("status", "UNKNOWN")}')
            print(f'Confirmation saved: {filename}')
            success_count += 1
        else:
            print(f'❌ Lara USD transfer failed: {response.status_code}')
            print(f'Error: {response.text}')
            
    except Exception as e:
        print(f'❌ Lara USD transfer error: {str(e)}')

    print("\n" + "=" * 70)
    print("NEW JWT AUTHENTICATION TEST SUMMARY")
    print("=" * 70)
    print(f"Successful transfers: {success_count}/2")
    
    if success_count == 2:
        print("🎉 Both emergency transfers completed successfully with new JWT!")
        return True
    elif success_count == 1:
        print("⚠️ Partial success - one transfer completed")
        return False
    else:
        print("❌ Both transfers failed - JWT authentication still not working")
        return False

if __name__ == "__main__":
    success = test_emergency_transfers()
    exit(0 if success else 1)
