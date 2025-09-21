<<<<<<< HEAD
#!/usr/bin/env python3
"""
Test JWT signature generation to match API server expectations
"""

import hashlib
import jwt
import base64
import os
from datetime import datetime, timezone, timedelta

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

def test_key_processing_methods():
    """Test different key processing methods to match API server"""
    print("=== Testing JWT Key Processing Methods ===")
    
    key1 = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    print(f"Method 1 (SHA256): {len(key1)} bytes")
    
    key2_utf8 = JWT_SECRET.encode('utf-8')
    if len(key2_utf8) not in [16, 24, 32]:
        key2 = hashlib.sha256(key2_utf8).digest()
        print(f"Method 2 (UTF8->SHA256): {len(key2)} bytes")
    else:
        key2 = key2_utf8
        print(f"Method 2 (UTF8): {len(key2)} bytes")
    
    try:
        key3_b64 = base64.b64decode(JWT_SECRET)
        if len(key3_b64) not in [16, 24, 32]:
            key3 = hashlib.sha256(key3_b64).digest()
            print(f"Method 3 (B64->SHA256): {len(key3)} bytes")
        else:
            key3 = key3_b64
            print(f"Method 3 (B64): {len(key3)} bytes")
    except:
        print("Method 3 (B64): Failed to decode")
        key3 = key1
    
    return key1, key2, key3

def generate_test_tokens():
    """Generate tokens with different key processing methods"""
    key1, key2, key3 = test_key_processing_methods()
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.now(timezone.utc) + timedelta(hours=1),
        'iat': datetime.now(timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud'
    }
    
    tokens = []
    for i, key in enumerate([key1, key2, key3], 1):
        try:
            token = jwt.encode(payload, key, algorithm='HS256')
            tokens.append((f"Method {i}", token))
            print(f"Method {i} token: {token[:50]}...")
        except Exception as e:
            print(f"Method {i} failed: {e}")
    
    return tokens

if __name__ == "__main__":
    tokens = generate_test_tokens()
    
    print(f"\n=== Testing Tokens ===")
    for method, token in tokens:
        print(f"\n{method}:")
        print(f"export KORENET_PROD_TOKEN='{token}'")
||||||| merged common ancestors

=======
#!/usr/bin/env python3
"""
Test JWT signature generation to match API server expectations
"""

import hashlib
import jwt
import base64
import os
from datetime import datetime, timezone, timedelta

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

def test_key_processing_methods():
    """Test different key processing methods to match API server"""
    print("=== Testing JWT Key Processing Methods ===")
    
    key1 = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    print(f"Method 1 (SHA256): {len(key1)} bytes")
    
    key2_utf8 = JWT_SECRET.encode('utf-8')
    if len(key2_utf8) not in [16, 24, 32]:
        key2 = hashlib.sha256(key2_utf8).digest()
        print(f"Method 2 (UTF8->SHA256): {len(key2)} bytes")
    else:
        key2 = key2_utf8
        print(f"Method 2 (UTF8): {len(key2)} bytes")
    
    try:
        key3_b64 = base64.b64decode(JWT_SECRET)
        if len(key3_b64) not in [16, 24, 32]:
            key3 = hashlib.sha256(key3_b64).digest()
            print(f"Method 3 (B64->SHA256): {len(key3)} bytes")
        else:
            key3 = key3_b64
            print(f"Method 3 (B64): {len(key3)} bytes")
    except:
        print("Method 3 (B64): Failed to decode")
        key3 = key1
    
    return key1, key2, key3

def generate_test_tokens():
    """Generate tokens with different key processing methods"""
    key1, key2, key3 = test_key_processing_methods()
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.now(timezone.utc) + timedelta(hours=1),
        'iat': datetime.now(timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud'
    }
    
    tokens = []
    for i, key in enumerate([key1, key2, key3], 1):
        try:
            token = jwt.encode(payload, key, algorithm='HS256')
            tokens.append((f"Method {i}", token))
            print(f"Method {i} token: {token[:50]}...")
        except Exception as e:
            print(f"Method {i} failed: {e}")
    
    return tokens

if __name__ == "__main__":
    tokens = generate_test_tokens()
    
    print(f"\n=== Testing Tokens ===")
    for method, token in tokens:
        print(f"\n{method}:")
        print(f"export KORENET_PROD_TOKEN='{token}'")

#!/usr/bin/env python3
"""
Test JWT signature generation to match API server expectations
"""

import hashlib
import jwt
import base64
import os
from datetime import datetime, timezone, timedelta

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")

def test_key_processing_methods():
    """Test different key processing methods to match API server"""
    print("=== Testing JWT Key Processing Methods ===")
    
    key1 = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    print(f"Method 1 (SHA256): {len(key1)} bytes")
    
    key2_utf8 = JWT_SECRET.encode('utf-8')
    if len(key2_utf8) not in [16, 24, 32]:
        key2 = hashlib.sha256(key2_utf8).digest()
        print(f"Method 2 (UTF8->SHA256): {len(key2)} bytes")
    else:
        key2 = key2_utf8
        print(f"Method 2 (UTF8): {len(key2)} bytes")
    
    try:
        key3_b64 = base64.b64decode(JWT_SECRET)
        if len(key3_b64) not in [16, 24, 32]:
            key3 = hashlib.sha256(key3_b64).digest()
            print(f"Method 3 (B64->SHA256): {len(key3)} bytes")
        else:
            key3 = key3_b64
            print(f"Method 3 (B64): {len(key3)} bytes")
    except:
        print("Method 3 (B64): Failed to decode")
        key3 = key1
    
    return key1, key2, key3

def generate_test_tokens():
    """Generate tokens with different key processing methods"""
    key1, key2, key3 = test_key_processing_methods()
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': datetime.now(timezone.utc) + timedelta(hours=1),
        'iat': datetime.now(timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud'
    }
    
    tokens = []
    for i, key in enumerate([key1, key2, key3], 1):
        try:
            token = jwt.encode(payload, key, algorithm='HS256')
            tokens.append((f"Method {i}", token))
            print(f"Method {i} token: {token[:50]}...")
        except Exception as e:
            print(f"Method {i} failed: {e}")
    
    return tokens

if __name__ == "__main__":
    tokens = generate_test_tokens()
    
    print(f"\n=== Testing Tokens ===")
    for method, token in tokens:
        print(f"\n{method}:")
        print(f"export KORENET_PROD_TOKEN='{token}'")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
