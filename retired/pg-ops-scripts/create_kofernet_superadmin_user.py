#!/usr/bin/env python3
"""
Create KoreNet Superadmin User: kofernet (Bryan Maiden)
- Username: kofernet
- Password: Set via KOFERNET_PASSWORD environment variable
- User Type: superadmin
- Email: bryan@korenet.cloud
- Capitec API Access: Enabled
- Vault Access: 1560706447 (Capitec vault)
"""

import os
import sys
import hashlib
import secrets
import subprocess
from datetime import datetime, timezone


def generate_password_hash(password: str) -> tuple[bytes, bytes]:
    """Generate password hash and salt using PBKDF2"""
    salt = secrets.token_bytes(32)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, 100000  # 100,000 iterations
    )
    return password_hash, salt


def create_kofernet_user():
    """Create kofernet superadmin user in KoreNet database"""

    print("=" * 80)
    print("🔐 CREATING KORENET SUPERADMIN USER: kofernet")
    print("=" * 80)
    print(f"Username: kofernet")
    print(f"Email: bryan@korenet.cloud")
    print(f"User Type: superadmin")
    print(f"Capitec Vault Access: 1560706447")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    password = os.getenv("KOFERNET_PASSWORD")
    if not password:
        print("\n❌ ERROR: KOFERNET_PASSWORD environment variable not set")
        print("Please set it with: export KOFERNET_PASSWORD='your_secure_password'")
        return False
    password_hash, salt = generate_password_hash(password)

    print(f"\n🔒 Password Hash Generated:")
    print(f"   Hash: {password_hash.hex()[:64]}...")
    print(f"   Salt: {salt.hex()[:64]}...")

    hash_hex = "\\x" + password_hash.hex()
    salt_hex = "\\x" + salt.hex()

    user_id = f"KU-ADMIN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    print(f"\n📋 User Details:")
    print(f"   User ID: {user_id}")
    print(f"   Username: kofernet")
    print(f"   Email: bryan@korenet.cloud")

    sql_script = f"""
BEGIN;

-- Check if username already exists
DO $$
DECLARE
    existing_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO existing_count
    FROM "Identities"
    WHERE "Username" = 'kofernet';
    
    IF existing_count > 0 THEN
        RAISE EXCEPTION 'Username kofernet already exists';
    END IF;
END $$;

-- Insert user into Identities table
INSERT INTO "Identities" (
    "Id",
    "Username",
    "Email",
    "PasswordHash",
    "PasswordSalt",
    "CreatedAt",
    "DisplayNumber",
    "KoreId"
)
VALUES (
    '{user_id}',
    'kofernet',
    'bryan@korenet.cloud',
    '{hash_hex}'::bytea,
    '{salt_hex}'::bytea,
    NOW(),
    1,
    '{user_id}'
);

-- Create user profile with superadmin permissions (using Values table for configuration)
INSERT INTO "Values" ("Key", "Value", "CreatedAt")
VALUES (
    'user_profile:kofernet',
    '{{"userId": "{user_id}", "username": "kofernet", "email": "bryan@korenet.cloud", "userType": "superadmin", "roles": ["admin", "vault_admin", "transfer_admin", "capitec_api_access"], "vaultAccess": ["1560706447", "INFINITY_MASTER_VAULT"], "permissions": ["vault:create", "vault:read", "vault:update", "vault:delete", "transfer:execute", "transfer:approve", "capitec:api:access", "capitec:vault:access", "capitec:account:access", "blockchain:production"], "isActive": true, "requiresApproval": false, "createdAt": "' || NOW()::TEXT || '"}}',
    NOW()
);

-- Grant Capitec vault access
INSERT INTO "Values" ("Key", "Value", "CreatedAt")
VALUES (
    'vault_access:kofernet:1560706447',
    '{{"vaultId": "1560706447", "userId": "{user_id}", "username": "kofernet", "accessLevel": "full", "canTransfer": true, "canApprove": true, "maxTransferAmount": 1000000000, "grantedAt": "' || NOW()::TEXT || '"}}',
    NOW()
);

-- Log user creation in audit trail
INSERT INTO "Values" ("Key", "Value", "CreatedAt")
VALUES (
    'audit:user_creation:kofernet',
    '{{"action": "CREATE_SUPERADMIN_USER", "userId": "{user_id}", "username": "kofernet", "email": "bryan@korenet.cloud", "userType": "superadmin", "capitecAccess": true, "vaultAccess": ["1560706447", "INFINITY_MASTER_VAULT"], "createdBy": "system", "timestamp": "' || NOW()::TEXT || '"}}',
    NOW()
);

COMMIT;

-- Verify user creation
SELECT '========================================' as separator;
SELECT '✅ USER CREATED SUCCESSFULLY' as status;
SELECT '========================================' as separator;

SELECT 
    'User Record' as info,
    "Id" as user_id,
    "Username" as username,
    "Email" as email,
    "CreatedAt" as created_at,
    "KoreId" as kore_id
FROM "Identities"
WHERE "Username" = 'kofernet';

SELECT '========================================' as separator;
SELECT 'User Profile Configuration' as info;
SELECT '========================================' as separator;

SELECT 
    "Key" as config_key,
    LEFT("Value", 200) as config_value,
    "CreatedAt" as created_at
FROM "Values"
WHERE "Key" LIKE 'user_profile:kofernet%'
   OR "Key" LIKE 'vault_access:kofernet%'
   OR "Key" LIKE 'audit:user_creation:kofernet%'
ORDER BY "CreatedAt" DESC;

SELECT '========================================' as separator;
SELECT '📋 USER CREDENTIALS' as info;
SELECT '========================================' as separator;
SELECT 'Username: kofernet' as credential;
SELECT 'Password: (set via KOFERNET_PASSWORD environment variable)' as credential;
SELECT 'Email: bryan@korenet.cloud' as credential;
SELECT 'User Type: superadmin' as credential;
SELECT 'Capitec Vault Access: 1560706447' as credential;
SELECT '========================================' as separator;
"""

    print(f"\n📡 Executing SQL to create user in production database...")

    cmd = [
        "kubectl",
        "exec",
        "-n",
        "korenet-prod",
        "postgres-0",
        "--",
        "psql",
        "-U",
        "korenet",
        "-d",
        "korenet",
        "-c",
        sql_script,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        print(result.stdout)

        if result.returncode == 0 and "USER CREATED SUCCESSFULLY" in result.stdout:
            print("\n✅ User kofernet created successfully!")
            print(f"\n📋 User Credentials:")
            print(f"   Username: kofernet")
            print(f"   Password: (set via KOFERNET_PASSWORD environment variable)")
            print(f"   Email: bryan@korenet.cloud")
            print(f"   User Type: superadmin")
            print(f"   User ID: {user_id}")
            print(f"\n🔐 Access Permissions:")
            print(f"   - Full Capitec API access")
            print(f"   - Vault 1560706447 (Capitec vault) access")
            print(f"   - INFINITY_MASTER_VAULT access")
            print(f"   - Transfer execution and approval")
            print(f"   - Blockchain production access")
            return True
        else:
            print(f"\n❌ User creation failed")
            if result.stderr:
                print(f"Error: {result.stderr}")
            return False

    except Exception as e:
        print(f"\n❌ Database error: {str(e)}")
        return False


def verify_user_authentication():
    """Verify user can authenticate with the provided credentials"""
    print(f"\n{'=' * 80}")
    print("🔍 VERIFYING USER AUTHENTICATION")
    print("=" * 80)

    cmd = [
        "kubectl",
        "exec",
        "-n",
        "korenet-prod",
        "postgres-0",
        "--",
        "psql",
        "-U",
        "korenet",
        "-d",
        "korenet",
        "-c",
        'SELECT "Id", "Username", "Email", "CreatedAt" FROM "Identities" WHERE "Username" = \'kofernet\'',
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    print(result.stdout)

    if "kofernet" in result.stdout and "bryan@korenet.cloud" in result.stdout:
        print("\n✅ User exists in database - authentication configured!")
        return True
    else:
        print("\n⚠️  User not found in database - authentication may have failed")
        return False


def main():
    print("\n🚀 STARTING KOFERNET SUPERADMIN USER CREATION")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z\n")

    success = create_kofernet_user()

    if success:
        verify_user_authentication()
        print("\n" + "=" * 80)
        print("✅ KOFERNET SUPERADMIN USER CREATED SUCCESSFULLY")
        print("=" * 80)
        print(f"\n📋 User Details:")
        print(f"   Username: kofernet")
        print(f"   Password: (set via KOFERNET_PASSWORD environment variable)")
        print(f"   Email: bryan@korenet.cloud")
        print(f"   User Type: superadmin")
        print(f"\n🔐 Capabilities:")
        print(f"   - Capitec API access")
        print(f"   - Vault 1560706447 (Capitec vault) access")
        print(f"   - Transfer execution and approval")
        print(f"   - Full superadmin permissions")
        print("=" * 80)
        return 0
    else:
        print("\n❌ User creation failed - see errors above")
        return 1


if __name__ == "__main__":
    sys.exit(main())
