#!/usr/bin/env python3
"""
Test JWT Authentication for KoreNet API
"""
import subprocess
import sys
import os


def get_jwt_token():
    """Generate a fresh JWT token"""
    try:
        result = subprocess.run(
            ["python3", "generate_superadmin_jwt_token.py", "24"],
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/repos/KoreNet",
        )

        if result.returncode == 0:
            for line in result.stdout.split("\n"):
                if line.startswith("Token: "):
                    return line.replace("Token: ", "").strip()
        return None
    except Exception as e:
        print(f"Error generating token: {e}")
        return None


def main():
    print("🔐 KoreNet JWT Authentication Test")
    print("=" * 50)

    token = get_jwt_token()
    if not token:
        print("❌ Failed to generate JWT token")
        sys.exit(1)

    print(f"✅ Generated JWT token: {token[:50]}...")
    print(f"\n📋 Usage Instructions:")
    print(f"export KORENET_PROD_TOKEN='{token}'")
    print(f"export KORENET_API_TOKEN='{token}'")
    print(f"\n🔧 Test API calls:")
    print(f"curl -H 'Authorization: Bearer {token}' https://api.korenet.cloud/health")
    print(f"curl -H 'Authorization: Bearer {token}' https://api.korenet.cloud/api/info")

    with open("/home/ubuntu/korenet_jwt_token.txt", "w") as f:
        f.write(token)

    print(f"\n💾 Token saved to: /home/ubuntu/korenet_jwt_token.txt")
    print(f"\n✅ JWT authentication setup complete!")


if __name__ == "__main__":
    main()
