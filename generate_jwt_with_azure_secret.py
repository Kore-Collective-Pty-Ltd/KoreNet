#!/usr/bin/env python3

import jwt
import json
from datetime import datetime, timedelta, timezone

def generate_jwt_with_azure_secret():
    """Generate JWT token using the exact secret from Azure App Service"""
    
    JWT_SECRET = "oLwHEMtzugcWJfRCdSecxR_knH07TjGRilkXazAD2q"
    JWT_ISSUER = "korenet.cloud"
    JWT_AUDIENCE = "api.korenet.cloud"
    
    print(f"🔑 Generating JWT token with Azure App Service secret...")
    print(f"🏢 Issuer: {JWT_ISSUER}")
    print(f"👥 Audience: {JWT_AUDIENCE}")
    print(f"🔐 Secret: {JWT_SECRET[:10]}...")
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp()),
        'iat': int(datetime.now(timezone.utc).timestamp()),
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
    
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    
    print(f"✅ Generated JWT token successfully!")
    print(f"🎫 Token: {token}")
    print(f"⏰ Expires: {datetime.fromtimestamp(payload['exp'], timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    return token

if __name__ == "__main__":
    token = generate_jwt_with_azure_secret()
    
    print(f"\n📋 Export command:")
    print(f"export KORENET_PROD_TOKEN='{token}'")
