<<<<<<< HEAD
#!/usr/bin/env python3
"""
Check OKX account balance to verify available Bitcoin for internal transfer
"""

import requests
import json
import jwt
import datetime
import hashlib

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_production_jwt_token() -> str:
    """Generate production JWT token"""
    key_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin'
    }
    
    return jwt.encode(payload, key_bytes, algorithm='HS256')

def check_okx_account_balance():
    """Check OKX account balance via KoreNet API"""
    print("💰 Checking OKX Account Balance")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    try:
        print("🔍 Fetching OKX account balance...")
        
        response = requests.get(
            "https://api.korenet.cloud/api/Blockchain/balance",
            headers=headers,
            timeout=30
        )
        
        print(f"Balance API Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ BALANCE RETRIEVED!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            btc_balance = 0
            if isinstance(result, dict):
                if 'BTC' in result:
                    btc_balance = float(result['BTC'])
                elif 'bitcoin' in result:
                    btc_balance = float(result['bitcoin'])
                elif 'balances' in result:
                    for balance in result['balances']:
                        if balance.get('currency') == 'BTC':
                            btc_balance = float(balance.get('available', 0))
            
            print(f"\n📊 BITCOIN BALANCE ANALYSIS:")
            print(f"  Available BTC: {btc_balance}")
            print(f"  Required for transfer: 27.0 BTC")
            print(f"  Sufficient balance: {'✅ YES' if btc_balance >= 27.0 else '❌ NO'}")
            
            if btc_balance < 27.0:
                print(f"\n⚠️  INSUFFICIENT BALANCE CONFIRMED")
                print(f"  Shortfall: {27.0 - btc_balance:.8f} BTC")
                print(f"  Need to fund OKX account or use different approach")
            
            return btc_balance >= 27.0, btc_balance
            
        else:
            print(f"❌ Balance check failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, 0
            
    except Exception as e:
        print(f"❌ Balance check error: {e}")
        return False, 0

def main():
    print("💰 OKX Account Balance Verification")
    print("=" * 50)
    
    sufficient, balance = check_okx_account_balance()
    
    print(f"\n" + "=" * 50)
    print(f"🎯 BALANCE CHECK RESULTS")
    print(f"=" * 50)
    
    if sufficient:
        print(f"🎉 SUCCESS: Sufficient balance for 27 BTC transfer!")
        print(f"✅ Available: {balance} BTC")
        print(f"✅ Ready to execute internal transfer")
    else:
        print(f"❌ INSUFFICIENT BALANCE: {balance} BTC available")
        print(f"📋 Required: 27.0 BTC")
        print(f"📋 Shortfall: {27.0 - balance:.8f} BTC")
        
        print(f"\n🔧 SOLUTION OPTIONS:")
        print(f"1. Fund OKX account with additional Bitcoin")
        print(f"2. Use vault BTC purchase functionality to buy Bitcoin on OKX")
        print(f"3. Test with smaller amount that fits available balance")
        print(f"4. Use different provider (Binance, VALR, OVEX) for external transfer")

if __name__ == "__main__":
    main()
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Check OKX account balance to verify available Bitcoin for internal transfer
"""

import requests
import json
import jwt
import datetime
import hashlib

import os
JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_production_jwt_token() -> str:
    """Generate production JWT token"""
    key_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin'
    }
    
    return jwt.encode(payload, key_bytes, algorithm='HS256')

def check_okx_account_balance():
    """Check OKX account balance via KoreNet API"""
    print("💰 Checking OKX Account Balance")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    try:
        print("🔍 Fetching OKX account balance...")
        
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api/v1"
        response = requests.get(
            f"{base}/Blockchain/balance",
            headers=headers,
            timeout=30
        )
        
        print(f"Balance API Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ BALANCE RETRIEVED!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            btc_balance = 0
            if isinstance(result, dict):
                if 'BTC' in result:
                    btc_balance = float(result['BTC'])
                elif 'bitcoin' in result:
                    btc_balance = float(result['bitcoin'])
                elif 'balances' in result:
                    for balance in result['balances']:
                        if balance.get('currency') == 'BTC':
                            btc_balance = float(balance.get('available', 0))
            
            print(f"\n📊 BITCOIN BALANCE ANALYSIS:")
            print(f"  Available BTC: {btc_balance}")
            print(f"  Required for transfer: 27.0 BTC")
            print(f"  Sufficient balance: {'✅ YES' if btc_balance >= 27.0 else '❌ NO'}")
            
            if btc_balance < 27.0:
                print(f"\n⚠️  INSUFFICIENT BALANCE CONFIRMED")
                print(f"  Shortfall: {27.0 - btc_balance:.8f} BTC")
                print(f"  Need to fund OKX account or use different approach")
            
            return btc_balance >= 27.0, btc_balance
            
        else:
            print(f"❌ Balance check failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, 0
            
    except Exception as e:
        print(f"❌ Balance check error: {e}")
        return False, 0

def main():
    print("💰 OKX Account Balance Verification")
    print("=" * 50)
    
    sufficient, balance = check_okx_account_balance()
    
    print(f"\n" + "=" * 50)
    print(f"🎯 BALANCE CHECK RESULTS")
    print(f"=" * 50)
    
    if sufficient:
        print(f"🎉 SUCCESS: Sufficient balance for 27 BTC transfer!")
        print(f"✅ Available: {balance} BTC")
        print(f"✅ Ready to execute internal transfer")
    else:
        print(f"❌ INSUFFICIENT BALANCE: {balance} BTC available")
        print(f"📋 Required: 27.0 BTC")
        print(f"📋 Shortfall: {27.0 - balance:.8f} BTC")
        
        print(f"\n🔧 SOLUTION OPTIONS:")
        print(f"1. Fund OKX account with additional Bitcoin")
        print(f"2. Use vault BTC purchase functionality to buy Bitcoin on OKX")
        print(f"3. Test with smaller amount that fits available balance")
        print(f"4. Use different provider (Binance, VALR, OVEX) for external transfer")

if __name__ == "__main__":
    main()
>>>>>>> origin/main
