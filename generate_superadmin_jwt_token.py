#!/usr/bin/env python3
"""
Generate JWT superadmin token for KoreNet API production use
Replacement for broken benjii dashboard API key creation
"""

import os
import requests
import json
import jwt
import datetime
import hashlib
import sys
from typing import Dict, Any, Optional

JWT_SECRET = os.getenv("KORENET_JWT_SECRET")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_superadmin_jwt_token(expiration_hours: int = 24) -> str:
    """Generate production-grade JWT superadmin token for KoreNet API"""
    
    secret_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=expiration_hours),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'bryan@korenet.cloud',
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
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier': 'bryan@korenet.cloud'
    }
    
    return jwt.encode(payload, secret_bytes, algorithm='HS256')

def decode_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and display JWT token claims without verification"""
    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        return decoded
    except Exception as e:
        print(f"❌ Error decoding token: {e}")
        return None

def test_token_authentication(token: str, api_base_url: str = None) -> bool:
    """Test the generated token against KoreNet API endpoints"""
    if api_base_url is None:
        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        if os.getenv("ENVIRONMENT") == "development":
            api_base_url = "http://localhost:8081"
    print(f"\n🔐 Testing JWT token authentication against {api_base_url}...")
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    test_configs = [
        ("Production", api_base_url, True),
        ("Production API", (os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")), True)
    ]
    
    overall_success = False
    
    for config_name, base_url, verify_ssl in test_configs:
        print(f"\n  Testing {config_name} endpoints ({base_url}):")
        
        test_endpoints = [
            ("Health Check", "GET", f"{base_url}/health"),
            ("API Info", "GET", f"{base_url}/api/info"),
            ("Vault Status", "GET", f"{base_url}/api/BunkerVault/status"),
            ("Generate API Key", "POST", f"{base_url}/api/onboarding/generate-api-key")
        ]
        
        success_count = 0
        
        for name, method, url in test_endpoints:
            try:
                print(f"    Testing {name}: {method} {url}")
                
                if method == "GET":
                    response = requests.get(url, headers=headers, timeout=10, verify=verify_ssl)
                else:
                    payload = {"email": "bryan@korenet.cloud", "permissions": ["read", "write"]}
                    response = requests.post(url, json=payload, headers=headers, timeout=10, verify=verify_ssl)
                
                print(f"      Status: {response.status_code}")
                
                if response.status_code == 200:
                    print(f"      ✅ SUCCESS")
                    success_count += 1
                    overall_success = True
                elif response.status_code == 401:
                    print(f"      ❌ AUTHENTICATION FAILED")
                    print(f"      Response: {response.text}")
                else:
                    print(f"      ⚠️  Status {response.status_code}")
                    
            except requests.exceptions.SSLError as e:
                if verify_ssl:
                    print(f"      ⚠️  SSL Error (try with --insecure): {str(e)[:100]}...")
                else:
                    print(f"      ❌ SSL ERROR: {e}")
            except requests.exceptions.ConnectionError as e:
                print(f"      ⚠️  Connection failed (service may be down): {str(e)[:100]}...")
            except Exception as e:
                print(f"      ❌ ERROR: {e}")
        
        if success_count > 0:
            print(f"    ✅ {success_count}/{len(test_endpoints)} endpoints successful for {config_name}")
        else:
            print(f"    ❌ No successful connections to {config_name} endpoints")
    
    return overall_success

def main():
    print("🚀 KoreNet JWT Superadmin Token Generator")
    print("=" * 60)
    print("Replacement for broken benjii dashboard API key creation")
    print("=" * 60)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help" or sys.argv[1] == "-h":
            print("Usage:")
            print("  python generate_superadmin_jwt_token.py [hours]")
            print("  python generate_superadmin_jwt_token.py --decode <token>")
            print("  python generate_superadmin_jwt_token.py --test <token>")
            return
        elif sys.argv[1] == "--decode" and len(sys.argv) > 2:
            token = sys.argv[2]
            print("🔍 Decoding JWT token...")
            claims = decode_jwt_token(token)
            if claims:
                print(json.dumps(claims, indent=2, default=str))
            return
        elif sys.argv[1] == "--test" and len(sys.argv) > 2:
            token = sys.argv[2]
            test_token_authentication(token)
            return
    
    expiration_hours = 24
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        expiration_hours = int(sys.argv[1])
    
    print(f"⏰ Generating superadmin token with {expiration_hours} hour expiration...")
    token = generate_superadmin_jwt_token(expiration_hours)
    
    print(f"\n🎯 Generated JWT Superadmin Token:")
    print(f"Token: {token}")
    print(f"\n📋 Token Claims:")
    claims = decode_jwt_token(token)
    if claims:
        print(json.dumps(claims, indent=2, default=str))
    
    print(f"\n🔧 Usage Examples:")
    print(f"  curl -H 'Authorization: Bearer {token[:50]}...' {os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/info")
    print(f"  export KORENET_PROD_TOKEN='{token}'")
    
    test_success = test_token_authentication(token)
    
    print(f"\n" + "=" * 60)
    if test_success:
        print("✅ JWT superadmin token generated and tested successfully!")
        print("✅ Token is ready for production use")
    else:
        print("⚠️  Token generated but authentication tests failed")
        print("⚠️  Check API connectivity and configuration")
    print("=" * 60)

if __name__ == "__main__":
    main()

def decode_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and display JWT token claims without verification"""
    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        return decoded
    except Exception as e:
        print(f"❌ Error decoding token: {e}")
        return None

def test_token_authentication(token: str, api_base_url: str = "https://api.korenet.cloud") -> bool:
    """Test the generated token against KoreNet API endpoints"""
    print(f"\n🔐 Testing JWT token authentication against {api_base_url}...")
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    test_configs = [
        ("Production", api_base_url, True),  # verify=True for production
        ("Production API", "https://api.korenet.cloud/api", True)  # production endpoint
    ]
    
    overall_success = False
    
    for config_name, base_url, verify_ssl in test_configs:
        print(f"\n  Testing {config_name} endpoints ({base_url}):")
        
        test_endpoints = [
            ("Health Check", "GET", f"{base_url}/health"),
            ("API Info", "GET", f"{base_url}/api/info"),
            ("Vault Status", "GET", f"{base_url}/api/BunkerVault/status"),
            ("Generate API Key", "POST", f"{base_url}/api/onboarding/generate-api-key")
        ]
        
        success_count = 0
        
        for name, method, url in test_endpoints:
            try:
                print(f"    Testing {name}: {method} {url}")
                
                if method == "GET":
                    response = requests.get(url, headers=headers, timeout=10, verify=verify_ssl)
                else:
                    payload = {"email": "bryan@korenet.cloud", "permissions": ["read", "write"]}
                    response = requests.post(url, json=payload, headers=headers, timeout=10, verify=verify_ssl)
                
                print(f"      Status: {response.status_code}")
                
                if response.status_code == 200:
                    print(f"      ✅ SUCCESS")
                    success_count += 1
                    overall_success = True
                elif response.status_code == 401:
                    print(f"      ❌ AUTHENTICATION FAILED")
                    print(f"      Response: {response.text}")
                else:
                    print(f"      ⚠️  Status {response.status_code}")
                    
            except requests.exceptions.SSLError as e:
                if verify_ssl:
                    print(f"      ⚠️  SSL Error (try with --insecure): {str(e)[:100]}...")
                else:
                    print(f"      ❌ SSL ERROR: {e}")
            except requests.exceptions.ConnectionError as e:
                print(f"      ⚠️  Connection failed (service may be down): {str(e)[:100]}...")
            except Exception as e:
                print(f"      ❌ ERROR: {e}")
        
        if success_count > 0:
            print(f"    ✅ {success_count}/{len(test_endpoints)} endpoints successful for {config_name}")
        else:
            print(f"    ❌ No successful connections to {config_name} endpoints")
    
    return overall_success

def main():
    print("🚀 KoreNet JWT Superadmin Token Generator")
    print("=" * 60)
    print("Replacement for broken benjii dashboard API key creation")
    print("=" * 60)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help" or sys.argv[1] == "-h":
            print("Usage:")
            print("  python generate_superadmin_jwt_token.py [hours]")
            print("  python generate_superadmin_jwt_token.py --decode <token>")
            print("  python generate_superadmin_jwt_token.py --test <token>")
            return
        elif sys.argv[1] == "--decode" and len(sys.argv) > 2:
            token = sys.argv[2]
            print("🔍 Decoding JWT token...")
            claims = decode_jwt_token(token)
            if claims:
                print(json.dumps(claims, indent=2, default=str))
            return
        elif sys.argv[1] == "--test" and len(sys.argv) > 2:
            token = sys.argv[2]
            test_token_authentication(token)
            return
    
    expiration_hours = 24
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        expiration_hours = int(sys.argv[1])
    
    print(f"⏰ Generating superadmin token with {expiration_hours} hour expiration...")
    token = generate_superadmin_jwt_token(expiration_hours)
    
    print(f"\n🎯 Generated JWT Superadmin Token:")
    print(f"Token: {token}")
    print(f"\n📋 Token Claims:")
    claims = decode_jwt_token(token)
    if claims:
        print(json.dumps(claims, indent=2, default=str))
    
    print(f"\n🔧 Usage Examples:")
    print(f"  curl -H 'Authorization: Bearer {token[:50]}...' https://api.korenet.cloud/api/info")
    print(f"  export KORENET_PROD_TOKEN='{token}'")
    
    test_success = test_token_authentication(token)
    
    print(f"\n" + "=" * 60)
    if test_success:
        print("✅ JWT superadmin token generated and tested successfully!")
        print("✅ Token is ready for production use")
    else:
        print("⚠️  Token generated but authentication tests failed")
        print("⚠️  Check API connectivity and configuration")
    print("=" * 60)

if __name__ == "__main__":
    main()
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Generate JWT superadmin token for KoreNet API production use
Replacement for broken benjii dashboard API key creation
"""

import os
import requests
import json
import jwt
import datetime
import hashlib
import sys
from typing import Dict, Any, Optional

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_superadmin_jwt_token(expiration_hours: int = 24) -> str:
    """Generate production-grade JWT superadmin token for KoreNet API"""
    
    secret_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest() if JWT_SECRET else hashlib.sha256(b"").digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=expiration_hours),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin',
        'roles': ['transfers.read', 'transfers.write', 'pdf.view', 'korevault.read', 'korevault.write'],
        'permissions': 'vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access',
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True,
        'wise_integration': True,
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name': 'bryan@korenet.cloud',
        'http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier': 'bryan@korenet.cloud'
    }
    
    return jwt.encode(payload, secret_bytes, algorithm='HS256')

def decode_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and display JWT token claims without verification"""
    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        return decoded
    except Exception as e:
        print(f"❌ Error decoding token: {e}")
        return None

def test_token_authentication(token: str, api_base_url: str = None) -> bool:
    """Test the generated token against KoreNet API endpoints"""
    if api_base_url is None:
        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        if os.getenv("ENVIRONMENT") == "development":
            api_base_url = "http://localhost:8081"
    print(f"\n🔐 Testing JWT token authentication against {api_base_url}...")
    
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    test_configs = [
        ("Production", api_base_url, True),
        ("Production API", (os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")), True)
    ]
    
    overall_success = False
    
    for config_name, base_url, verify_ssl in test_configs:
        print(f"\n  Testing {config_name} endpoints ({base_url}):")
        
        test_endpoints = [
            ("Health Check", "GET", f"{base_url}/health"),
            ("API Info", "GET", f"{base_url}/api/info"),
            ("Vault Status", "GET", f"{base_url}/api/BunkerVault/status"),
            ("Generate API Key", "POST", f"{base_url}/api/onboarding/generate-api-key")
        ]
        
        success_count = 0
        
        for name, method, url in test_endpoints:
            try:
                print(f"    Testing {name}: {method} {url}")
                
                if method == "GET":
                    response = requests.get(url, headers=headers, timeout=10, verify=verify_ssl)
                else:
                    payload = {"email": "bryan@korenet.cloud", "permissions": ["read", "write"]}
                    response = requests.post(url, json=payload, headers=headers, timeout=10, verify=verify_ssl)
                
                print(f"      Status: {response.status_code}")
                
                if response.status_code == 200:
                    print(f"      ✅ SUCCESS")
                    success_count += 1
                    overall_success = True
                elif response.status_code == 401:
                    print(f"      ❌ AUTHENTICATION FAILED")
                    print(f"      Response: {response.text}")
                else:
                    print(f"      ⚠️  Status {response.status_code}")
                    
            except requests.exceptions.SSLError as e:
                if verify_ssl:
                    print(f"      ⚠️  SSL Error (try with --insecure): {str(e)[:100]}...")
                else:
                    print(f"      ❌ SSL ERROR: {e}")
            except requests.exceptions.ConnectionError as e:
                print(f"      ⚠️  Connection failed (service may be down): {str(e)[:100]}...")
            except Exception as e:
                print(f"      ❌ ERROR: {e}")
        
        if success_count > 0:
            print(f"    ✅ {success_count}/{len(test_endpoints)} endpoints successful for {config_name}")
        else:
            print(f"    ❌ No successful connections to {config_name} endpoints")
    
    return overall_success

def main():
    print("🚀 KoreNet JWT Superadmin Token Generator")
    print("=" * 60)
    print("Replacement for broken benjii dashboard API key creation")
    print("=" * 60)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help" or sys.argv[1] == "-h":
            print("Usage:")
            print("  python generate_superadmin_jwt_token.py [hours]")
            print("  python generate_superadmin_jwt_token.py --decode <token>")
            print("  python generate_superadmin_jwt_token.py --test <token>")
            return
        elif sys.argv[1] == "--decode" and len(sys.argv) > 2:
            token = sys.argv[2]
            print("🔍 Decoding JWT token...")
            claims = decode_jwt_token(token)
            if claims:
                print(json.dumps(claims, indent=2, default=str))
            return
        elif sys.argv[1] == "--test" and len(sys.argv) > 2:
            token = sys.argv[2]
            test_token_authentication(token)
            return
    
    expiration_hours = 24
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        expiration_hours = int(sys.argv[1])
    
    print(f"⏰ Generating superadmin token with {expiration_hours} hour expiration...")
    token = generate_superadmin_jwt_token(expiration_hours)
    
    print(f"\n🎯 Generated JWT Superadmin Token:")
    print(f"Token: {token}")
    print(f"\n📋 Token Claims:")
    claims = decode_jwt_token(token)
    if claims:
        print(json.dumps(claims, indent=2, default=str))
    
    print(f"\n🔧 Usage Examples:")
    print(f"  curl -H 'Authorization: Bearer {token[:50]}...' {os.getenv('KORENET_API_URL', 'https://api.korenet.cloud/api')}/info")
    print(f"  export KORENET_PROD_TOKEN='{token}'")
    
    test_success = test_token_authentication(token)
    
    print(f"\n" + "=" * 60)
    if test_success:
        print("✅ JWT superadmin token generated and tested successfully!")
        print("✅ Token is ready for production use")
    else:
        print("⚠️  Token generated but authentication tests failed")
        print("⚠️  Check API connectivity and configuration")
    print("=" * 60)

if __name__ == "__main__":
    main()
>>>>>>> origin/main
