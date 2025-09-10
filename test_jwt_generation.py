#!/usr/bin/env python3
"""
Test JWT token generation with proven working secret
"""

import jwt
import time

WORKING_JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

def test_jwt_generation():
    """Test JWT token generation"""
    try:
        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": int(time.time()) + 172800,
            "iat": int(time.time()),
            "sub": "bryan@korenet.cloud",
            "role": "superadmin",
            "roles": "transfers.read,transfers.write,korevault.write"
        }
        
        token = jwt.encode(payload, WORKING_JWT_SECRET, algorithm="HS256")
        print(f"✅ JWT token generated successfully: {len(token)} characters")
        print(f"🔑 Secret length: {len(WORKING_JWT_SECRET)} characters")
        print(f"📋 Token preview: {token[:50]}...")
        return True
    except Exception as e:
        print(f"❌ JWT generation failed: {e}")
        return False

if __name__ == "__main__":
    test_jwt_generation()
