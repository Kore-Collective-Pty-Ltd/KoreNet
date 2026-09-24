#!/usr/bin/env python3
"""
KoreNet Production JWT Token Generator
=======================================

Generates valid JWT tokens for KoreNet production API authentication.
The JWT secret is SHA256-hashed before signing, as per Program.cs logic.

Usage:
    python3 generate_production_jwt.py [--days 30] [--user bryan@korenet.cloud]
"""

import jwt
import hashlib
import argparse
from datetime import datetime, timezone, timedelta

# Production JWT secret - must match what's deployed in AKS
JWT_SECRET_RAW = 'KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade'

def generate_production_jwt(
    user_email: str = 'bryan@korenet.cloud',
    user_name: str = 'Bryan Maiden',
    days_valid: int = 30,
    roles: str = 'korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,ledger.sync,gbcc.launch'
) -> str:
    """Generate a production-ready JWT token with SHA256-hashed key."""
    
    # SHA256 hash the key as done in Program.cs (lines 996-999)
    key_bytes = JWT_SECRET_RAW.encode('utf-8')
    sha256_key = hashlib.sha256(key_bytes).digest()
    
    payload = {
        'iss': 'korenet.cloud',
        'aud': 'api.korenet.cloud',
        'exp': int((datetime.now(timezone.utc) + timedelta(days=days_valid)).timestamp()),
        'iat': int(datetime.now(timezone.utc).timestamp()),
        'sub': user_email,
        'name': user_name,
        'username': user_email,
        'email': user_email,
        'role': 'superadmin',
        'roles': roles,
        'permissions': 'vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access,ledger:sync,gbcc:launch',
        'vault_access': ['*'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    token = jwt.encode(payload, sha256_key, algorithm='HS256')
    return token


def main():
    parser = argparse.ArgumentParser(description='Generate KoreNet Production JWT Token')
    parser.add_argument('--days', type=int, default=30, help='Token validity in days (default: 30)')
    parser.add_argument('--user', type=str, default='bryan@korenet.cloud', help='User email')
    parser.add_argument('--name', type=str, default='Bryan Maiden', help='User name')
    parser.add_argument('--roles', type=str, 
                       default='korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,ledger.sync,gbcc.launch',
                       help='Comma-separated roles')
    args = parser.parse_args()
    
    token = generate_production_jwt(
        user_email=args.user,
        user_name=args.name,
        days_valid=args.days,
        roles=args.roles
    )
    
    print("=" * 80)
    print("KORENET PRODUCTION JWT TOKEN")
    print("=" * 80)
    print(f"User: {args.user}")
    print(f"Valid for: {args.days} days")
    print(f"Roles: {args.roles}")
    print()
    print("Token:")
    print(token)
    print()
    print("Export command:")
    print(f'export KORENET_PROD_TOKEN="{token}"')
    print("=" * 80)
    
    return token


if __name__ == '__main__':
    main()
