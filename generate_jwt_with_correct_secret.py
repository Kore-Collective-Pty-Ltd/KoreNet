<<<<<<< HEAD
#!/usr/bin/env python3
"""
Generate JWT token using the exact secret key from appsettings.json
"""

import jwt
import datetime

def generate_jwt_token():
    secret_key = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud', 
        'exp': int((datetime.datetime.utcnow() + datetime.timedelta(hours=24)).timestamp()),
        'iat': int(datetime.datetime.utcnow().timestamp()),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'permissions': [
            'vault:create', 'vault:read', 'vault:update', 'vault:delete',
            'transfer:execute', 'transfer:read', 'transfer:approve',
            'blockchain:access', 'blockchain:mainnet', 'blockchain:production',
            'admin:access', 'vault_admin:access'
        ],
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    token = jwt.encode(payload, secret_key, algorithm='HS256')
    return token

if __name__ == "__main__":
    token = generate_jwt_token()
    print(f"Generated JWT Token: {token}")
||||||| merged common ancestors

=======
#!/usr/bin/env python3
"""
Generate JWT token using the exact secret key from appsettings.json
"""

import jwt
import datetime

def generate_jwt_token():
    secret_key = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud', 
        'exp': int((datetime.datetime.utcnow() + datetime.timedelta(hours=24)).timestamp()),
        'iat': int(datetime.datetime.utcnow().timestamp()),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'permissions': [
            'vault:create', 'vault:read', 'vault:update', 'vault:delete',
            'transfer:execute', 'transfer:read', 'transfer:approve',
            'blockchain:access', 'blockchain:mainnet', 'blockchain:production',
            'admin:access', 'vault_admin:access'
        ],
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    token = jwt.encode(payload, secret_key, algorithm='HS256')
    return token

if __name__ == "__main__":
    token = generate_jwt_token()
    print(f"Generated JWT Token: {token}")

#!/usr/bin/env python3
"""
Generate JWT token using the exact secret key from appsettings.json
"""

import jwt
import datetime
import os

def generate_jwt_token():
    secret_key = os.getenv("KORENET_JWT_SECRET", "")
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud', 
        'exp': int((datetime.datetime.utcnow() + datetime.timedelta(hours=24)).timestamp()),
        'iat': int(datetime.datetime.utcnow().timestamp()),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'permissions': [
            'vault:create', 'vault:read', 'vault:update', 'vault:delete',
            'transfer:execute', 'transfer:read', 'transfer:approve',
            'blockchain:access', 'blockchain:mainnet', 'blockchain:production',
            'admin:access', 'vault_admin:access'
        ],
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    token = jwt.encode(payload, secret_key, algorithm='HS256')
    return token

if __name__ == "__main__":
    token = generate_jwt_token()
    print(f"Generated JWT Token: {token}")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
