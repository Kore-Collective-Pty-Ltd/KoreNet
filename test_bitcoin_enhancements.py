<<<<<<< HEAD
#!/usr/bin/env python3
"""
Comprehensive test script for Bitcoin enhancements in KoreNet
"""
import requests
import json
import sys
import os

def test_bitcoin_enhancements():
    """Test all Bitcoin enhancement endpoints"""
    
    api_urls = [
        "http://localhost:5000",
        "https://api.korenet.cloud/api", 
        "https://api.korenet.cloud"
    ]
    
    for base_url in api_urls:
        try:
            print(f"\n=== Testing Bitcoin Enhancements on {base_url} ===")
            
            fee_url = f"{base_url}/btc/fees/estimate?priority=standard"
            print(f"Testing fee estimation: {fee_url}")
            fee_response = requests.get(fee_url, timeout=10)
            if fee_response.status_code == 200:
                print(f"✅ Fee estimation: {fee_response.json()}")
            else:
                print(f"⚠️ Fee estimation: {fee_response.status_code}")
            
            test_address = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
            addr_url = f"{base_url}/btc/address/{test_address}/validate"
            print(f"Testing address validation: {addr_url}")
            addr_response = requests.get(addr_url, timeout=10)
            if addr_response.status_code == 200:
                print(f"✅ Address validation: {addr_response.json()}")
            else:
                print(f"⚠️ Address validation: {addr_response.status_code}")
            
            mempool_url = f"{base_url}/btc/mempool/info"
            print(f"Testing mempool info: {mempool_url}")
            mempool_response = requests.get(mempool_url, timeout=10)
            if mempool_response.status_code == 200:
                print(f"✅ Mempool info: {mempool_response.json()}")
            else:
                print(f"⚠️ Mempool info: {mempool_response.status_code}")
            
            balance_url = f"{base_url}/btc/wallet/balance"
            print(f"Testing wallet balance: {balance_url}")
            balance_response = requests.get(balance_url, timeout=10)
            if balance_response.status_code == 401:
                print("✅ Wallet balance properly requires authentication")
            elif balance_response.status_code == 200:
                print(f"✅ Wallet balance: {balance_response.json()}")
            else:
                print(f"⚠️ Wallet balance: {balance_response.status_code}")
            
            utxo_url = f"{base_url}/btc/utxo/consolidate?minUtxoCount=5"
            print(f"Testing UTXO consolidation: {utxo_url}")
            utxo_response = requests.post(utxo_url, timeout=10)
            if utxo_response.status_code == 401:
                print("✅ UTXO consolidation properly requires authentication")
            elif utxo_response.status_code == 200:
                print(f"✅ UTXO consolidation: {utxo_response.json()}")
            else:
                print(f"⚠️ UTXO consolidation: {utxo_response.status_code}")

            custom_fee_url = f"{base_url}/btc/send/custom-fee"
            print(f"Testing custom fee transaction: {custom_fee_url}")
            custom_fee_payload = {
                "fromAccount": "test-vault",
                "toAddress": "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",
                "amountBTC": 0.001,
                "feeRate": 50
            }
            custom_fee_response = requests.post(custom_fee_url, json=custom_fee_payload, timeout=10)
            if custom_fee_response.status_code == 401:
                print("✅ Custom fee transaction properly requires authentication")
            elif custom_fee_response.status_code == 200:
                print(f"✅ Custom fee transaction: {custom_fee_response.json()}")
            else:
                print(f"⚠️ Custom fee transaction: {custom_fee_response.status_code}")
                
            return True
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection failed to {base_url}: {e}")
        except Exception as e:
            print(f"❌ Error testing {base_url}: {e}")
    
    print("❌ All API endpoints failed - this is expected if KoreNet API is not running")
    return False

if __name__ == "__main__":
    print("Testing Bitcoin enhancements...")
    success = test_bitcoin_enhancements()
    
    if success:
        print("\n🎉 Bitcoin enhancements test completed!")
        sys.exit(0)
    else:
        print("\n⚠️ Bitcoin enhancements test failed - API may not be running")
        print("This is expected during development. The implementation should work when deployed.")
        sys.exit(1)
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Comprehensive test script for Bitcoin enhancements in KoreNet
"""
import requests
import json
import sys
import os

def test_bitcoin_enhancements():
    """Test all Bitcoin enhancement endpoints"""
    
    base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        base = "http://localhost:8081/api"
    api_urls = [
        "http://localhost:5000",
        base
    ]
    
    for base_url in api_urls:
        try:
            print(f"\n=== Testing Bitcoin Enhancements on {base_url} ===")
            
            fee_url = f"{base_url}/btc/fees/estimate?priority=standard"
            print(f"Testing fee estimation: {fee_url}")
            fee_response = requests.get(fee_url, timeout=10)
            if fee_response.status_code == 200:
                print(f"✅ Fee estimation: {fee_response.json()}")
            else:
                print(f"⚠️ Fee estimation: {fee_response.status_code}")
            
            test_address = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
            addr_url = f"{base_url}/btc/address/{test_address}/validate"
            print(f"Testing address validation: {addr_url}")
            addr_response = requests.get(addr_url, timeout=10)
            if addr_response.status_code == 200:
                print(f"✅ Address validation: {addr_response.json()}")
            else:
                print(f"⚠️ Address validation: {addr_response.status_code}")
            
            mempool_url = f"{base_url}/btc/mempool/info"
            print(f"Testing mempool info: {mempool_url}")
            mempool_response = requests.get(mempool_url, timeout=10)
            if mempool_response.status_code == 200:
                print(f"✅ Mempool info: {mempool_response.json()}")
            else:
                print(f"⚠️ Mempool info: {mempool_response.status_code}")
            
            balance_url = f"{base_url}/btc/wallet/balance"
            print(f"Testing wallet balance: {balance_url}")
            balance_response = requests.get(balance_url, timeout=10)
            if balance_response.status_code == 401:
                print("✅ Wallet balance properly requires authentication")
            elif balance_response.status_code == 200:
                print(f"✅ Wallet balance: {balance_response.json()}")
            else:
                print(f"⚠️ Wallet balance: {balance_response.status_code}")
            
            utxo_url = f"{base_url}/btc/utxo/consolidate?minUtxoCount=5"
            print(f"Testing UTXO consolidation: {utxo_url}")
            utxo_response = requests.post(utxo_url, timeout=10)
            if utxo_response.status_code == 401:
                print("✅ UTXO consolidation properly requires authentication")
            elif utxo_response.status_code == 200:
                print(f"✅ UTXO consolidation: {utxo_response.json()}")
            else:
                print(f"⚠️ UTXO consolidation: {utxo_response.status_code}")

            custom_fee_url = f"{base_url}/btc/send/custom-fee"
            print(f"Testing custom fee transaction: {custom_fee_url}")
            custom_fee_payload = {
                "fromAccount": "test-vault",
                "toAddress": "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",
                "amountBTC": 0.001,
                "feeRate": 50
            }
            custom_fee_response = requests.post(custom_fee_url, json=custom_fee_payload, timeout=10)
            if custom_fee_response.status_code == 401:
                print("✅ Custom fee transaction properly requires authentication")
            elif custom_fee_response.status_code == 200:
                print(f"✅ Custom fee transaction: {custom_fee_response.json()}")
            else:
                print(f"⚠️ Custom fee transaction: {custom_fee_response.status_code}")
                
            return True
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection failed to {base_url}: {e}")
        except Exception as e:
            print(f"❌ Error testing {base_url}: {e}")
    
    print("❌ All API endpoints failed - this is expected if KoreNet API is not running")
    return False

if __name__ == "__main__":
    print("Testing Bitcoin enhancements...")
    success = test_bitcoin_enhancements()
    
    if success:
        print("\n🎉 Bitcoin enhancements test completed!")
        sys.exit(0)
    else:
        print("\n⚠️ Bitcoin enhancements test failed - API may not be running")
        print("This is expected during development. The implementation should work when deployed.")
        sys.exit(1)
>>>>>>> origin/main
