<<<<<<< HEAD
#!/usr/bin/env python3
import jwt
import datetime
import sys

def generate_jwt_token():
    secret = 'korenet-JWT-Secret-Key-2024-Production-Grade'
    payload = {
        'sub': 'system',
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1),
        'iat': datetime.datetime.utcnow(),
        'roles': 'korevault.write,transfers.read,transfers.write,pdf.view,korevault.read'
    }
    token = jwt.encode(payload, secret, algorithm='HS256')
    return token

if __name__ == "__main__":
    print(generate_jwt_token())

=======
#!/usr/bin/env python3
import jwt
import datetime
import sys

def generate_jwt_token():
    secret = 'korenet-JWT-Secret-Key-2024-Production-Grade'
    payload = {
        'sub': 'system',
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1),
        'iat': datetime.datetime.utcnow(),
        'roles': 'korevault.write,transfers.read,transfers.write,pdf.view,korevault.read'
    }
    token = jwt.encode(payload, secret, algorithm='HS256')
    return token

if __name__ == "__main__":
    print(generate_jwt_token())
import jwt
import datetime
import requests

def generate_jwt_token():
    """Generate JWT token using KoreNet's default configuration"""
    
    secret_key = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
    issuer = "korenet.cloud"
    audience = "api.korenet.cloud"
    
    payload = {
        'iss': issuer,
        'aud': audience,
        'sub': 'KCSA',  # Subject - vault owner
        'iat': datetime.datetime.utcnow(),
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24),
        'permissions': ['vault:create', 'vault:read', 'transfer:execute'],
        'username': 'kcsa-admin',
        'email': 'admin@kcsa.vault'
    }
    
    token = jwt.encode(payload, secret_key, algorithm='HS256')
    
    print(f"Generated JWT token: {token}")
    return token

def test_auth_endpoint():
    """Test the no-auth endpoint first"""
    try:
        response = requests.get("http://localhost:8081/api/test-auth", timeout=5)
        print(f"Test auth endpoint - Status: {response.status_code}")
        print(f"Response: {response.text}")
        return response.status_code == 200
    except Exception as e:
        print(f"Error testing auth endpoint: {e}")
        return False

def create_kcsa_vault_with_jwt(token):
    """Create KCSA vault using JWT token"""
    
    vault_data = {
        "ownerId": "KCSA",
        "initialBalance": 500000000000.0,  # 500B EUR
        "currency": "EUR", 
        "vaultName": "KCSA Vault (500B EUR Kore Collective SA)",
        "multiSigThreshold": 2,
        "authorizedSigners": ["bryan-maiden", "general-benjii", "thabiso-mokoena"]
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }
    
    try:
        response = requests.post(
            "http://localhost:8081/api/vault/paylockx",
            json=vault_data,
            headers=headers,
            timeout=10
        )
        
        print(f"Vault creation - Status: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            result = response.json()
            vault_id = result.get('vaultId')
            print(f"✅ KCSA Vault created successfully!")
            print(f"Vault ID: {vault_id}")
            return vault_id
        else:
            print(f"❌ Vault creation failed: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Error creating vault: {e}")
        return None

if __name__ == "__main__":
    print("=== Creating KCSA Vault with JWT Authentication ===")
    
    if not test_auth_endpoint():
        print("❌ KoreNet API not responding")
        exit(1)
    
    token = generate_jwt_token()
    
    vault_id = create_kcsa_vault_with_jwt(token)
    
    if vault_id:
        print(f"\n✅ KCSA Vault ready for real USDC transfer!")
        print(f"Vault ID: {vault_id}")
    else:
        print("\n❌ Failed to create KCSA vault")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
