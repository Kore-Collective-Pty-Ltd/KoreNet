#!/usr/bin/env python3

import secrets
import base64
import os

def generate_jwt_secret():
    """
    Generate a new JWT secret for KoreNet authentication
    Based on the JWT processing logic found in the codebase
    """
    print("🔐 GENERATING NEW JWT SECRET FOR KORENET")
    print("=" * 50)
    
    jwt_secret_bytes = secrets.token_bytes(32)
    jwt_secret_b64 = base64.b64encode(jwt_secret_bytes).decode('utf-8')
    
    print(f"Raw bytes length: {len(jwt_secret_bytes)} bytes")
    print(f"Base64 encoded: {jwt_secret_b64}")
    print(f"Base64 length: {len(jwt_secret_b64)} characters")
    
    jwt_secret_string = secrets.token_urlsafe(32)
    print(f"URL-safe string version: {jwt_secret_string}")
    print(f"String length: {len(jwt_secret_string)} characters")
    
    current_jwt_secret = os.environ.get("JWT_SECRET", "")
    current_jwt_bearer = os.environ.get("JWT_BEARER", "")
    
    print("\n📋 CURRENT ENVIRONMENT SECRETS")
    print("=" * 50)
    print(f"Current JWT_SECRET: {current_jwt_secret[:20]}... (length: {len(current_jwt_secret)})")
    print(f"Current JWT_BEARER: {current_jwt_bearer[:50]}... (length: {len(current_jwt_bearer)})")
    
    with open('new_jwt_secret.txt', 'w') as f:
        f.write(f"NEW_JWT_SECRET_B64={jwt_secret_b64}\n")
        f.write(f"NEW_JWT_SECRET_STRING={jwt_secret_string}\n")
    
    print(f"\n✅ New JWT secrets saved to: new_jwt_secret.txt")
    print("\n🔄 NEXT STEPS:")
    print("1. Update Devin secrets with new JWT_SECRET")
    print("2. Update Azure Key Vault (koreconfigsa) with new JWT secret")
    print("3. Update AKS cluster (akskoreneet) production values")
    print("4. Test emergency transfers with new authentication")
    
    return jwt_secret_b64, jwt_secret_string

if __name__ == "__main__":
    generate_jwt_secret()
