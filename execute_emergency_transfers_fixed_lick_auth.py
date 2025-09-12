#!/usr/bin/env python3
"""
EMERGENCY TRANSFERS - FIXED LICK AUTHENTICATION
Using proper Azure Key Vault RSA signatures instead of HMAC
150,000 EUR to Luke + 150,000 USD to Lara
"""

import requests
import json
import os
import uuid
import time
from datetime import datetime, timezone
from azure.identity import DefaultAzureCredential
from azure.keyvault.keys import KeyClient
from azure.keyvault.keys.crypto import CryptographyClient, SignatureAlgorithm
import base64

def get_azure_lick_signature(data, timestamp):
    """
    Generate proper LICK signature using Azure Key Vault RSA signing
    This matches the server-side LICKKeyService implementation
    """
    try:
        vault_uri = "https://korenet-vault.vault.azure.net"
        key_client = KeyClient(vault_uri, DefaultAzureCredential())
        
        key_id = "default-lick-key"
        
        print(f"🔑 Fetching LICK key: {key_id}")
        
        key = key_client.get_key(key_id)
        crypto_client = CryptographyClient(key.id, DefaultAzureCredential())
        
        signing_string = data + timestamp
        signing_bytes = signing_string.encode('utf-8')
        
        print(f"📝 Signing string: {signing_string[:100]}...")
        print(f"📏 Signing bytes length: {len(signing_bytes)}")
        
        sign_result = crypto_client.sign_data(SignatureAlgorithm.rs256, signing_bytes)
        
        signature_b64 = base64.b64encode(sign_result.signature).decode('utf-8')
        
        print(f"✅ Generated LICK signature: {signature_b64[:50]}...")
        return signature_b64
        
    except Exception as e:
        print(f"❌ Failed to generate LICK signature: {str(e)}")
        return None

def execute_emergency_transfers_fixed_lick():
    """
    Execute emergency transfers using corrected LICK authentication
    """
    print("🚨 EMERGENCY TRANSFERS - FIXED LICK AUTHENTICATION")
    print("=" * 70)
    print("Target: €150,000 EUR to Luke (Wise) + $150,000 USD to Lara (BOA IOLTA)")
    print("Method: Azure Key Vault RSA signatures (proper LICK)")
    print("=" * 70)
    
    transfers = [
        {
            'name': 'Luke EUR',
            'payload': {
                'sourceVaultId': 'KORE-VAULT-EUR-001',
                'destinationVaultId': 'WISE-GB29NWBK60161331926819',
                'amount': 150000.00,
                'currency': 'EUR',
                'reference': 'EMERGENCY-LUKE-MEDICAL-150K-EUR-FIXED-LICK',
                'beneficiaryName': 'Luke',
                'beneficiaryAccount': 'GB29NWBK60161331926819',
                'swiftCode': 'TRWIGB2LXXX',
                'urgentTransfer': True,
                'superadminOverride': True,
                'approvedExecution': True,
                'idempotencyKey': str(uuid.uuid4())
            }
        },
        {
            'name': 'Lara USD',
            'payload': {
                'sourceVaultId': 'KORE-VAULT-USD-001',
                'destinationVaultId': 'BOA-IOLTA-MEDIA-LAW-GROUP',
                'amount': 150000.00,
                'currency': 'USD',
                'reference': 'EMERGENCY-LARA-LEGAL-150K-USD-FIXED-LICK',
                'beneficiaryName': 'Lara - Media Law Group',
                'beneficiaryAccount': 'Bank of America IOLTA',
                'urgentTransfer': True,
                'superadminOverride': True,
                'approvedExecution': True,
                'idempotencyKey': str(uuid.uuid4())
            }
        }
    ]
    
    success_count = 0
    
    for transfer in transfers:
        print(f"\n💰 EXECUTING {transfer['name']} TRANSFER")
        print("-" * 50)
        
        body = json.dumps(transfer['payload'], separators=(',', ':'), sort_keys=True)
        timestamp = str(int(time.time()))
        
        print(f"📋 Payload: {body[:100]}...")
        print(f"⏰ Timestamp: {timestamp}")
        
        lick_signature = get_azure_lick_signature(body, timestamp)
        
        if not lick_signature:
            print(f"❌ {transfer['name']} failed: Could not generate LICK signature")
            continue
        
        headers = {
            'Content-Type': 'application/json',
            'x-lick-ts': timestamp,
            'x-lick-sig': lick_signature,
            'X-KoreNet-Client': 'emergency-transfer/v1.0',
            'X-Emergency-Transfer': 'true',
            'X-Superadmin-Override': 'true'
        }
        
        endpoints = [
            'https://api.korenet.cloud/api/transfer/nostro-transfer',
            'https://api.korenet.cloud/api/transfer/vault-to-vault'
        ]
        
        transfer_successful = False
        
        for endpoint in endpoints:
            if transfer_successful:
                break
                
            print(f"🎯 Trying endpoint: {endpoint.split('/')[-1]}")
            
            try:
                response = requests.post(
                    endpoint,
                    data=body,  # Use data instead of json to match server body reading
                    headers=headers,
                    timeout=30
                )
                
                print(f"HTTP Status: {response.status_code}")
                print(f"Response: {response.text[:300]}")
                
                if response.status_code == 200:
                    result = response.json()
                    
                    amount = result.get('amount', 0)
                    status = result.get('status', 'UNKNOWN')
                    
                    if amount > 0 and status not in [None, 'null', '']:
                        print(f"✅ {transfer['name']} transfer SUCCESSFUL!")
                        print(f"Transaction ID: {result.get('transactionId', result.get('id', 'UNKNOWN'))}")
                        print(f"Amount: {transfer['payload']['currency']}{amount:,.2f}")
                        print(f"Status: {status}")
                        
                        confirmation = {
                            'description': f'{transfer["name"]} Emergency Transfer - FIXED LICK AUTH SUCCESS',
                            'transfer_id': result.get('transactionId', result.get('id', 'UNKNOWN')),
                            'status': status,
                            'amount': amount,
                            'currency': transfer['payload']['currency'],
                            'timestamp': datetime.now(timezone.utc).isoformat(),
                            'endpoint_used': endpoint.split('/')[-1],
                            'auth_method': 'Azure Key Vault RSA LICK',
                            'real_execution': True,
                            'response_data': result
                        }
                        
                        filename = f'{transfer["name"].lower().replace(" ", "_")}_fixed_lick_success_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
                        with open(filename, 'w') as f:
                            json.dump(confirmation, f, indent=2)
                        
                        print(f"Confirmation saved: {filename}")
                        success_count += 1
                        transfer_successful = True
                    else:
                        print(f"⚠️ {transfer['name']} returned mock execution (amount: {amount}, status: {status})")
                elif response.status_code == 401:
                    print(f"❌ {transfer['name']} LICK authentication failed: {response.text}")
                else:
                    print(f"❌ {transfer['name']} failed: HTTP {response.status_code}")
                    
            except Exception as e:
                print(f"❌ {transfer['name']} error: {str(e)}")
    
    print("\n" + "=" * 70)
    print("EMERGENCY TRANSFER EXECUTION SUMMARY")
    print("=" * 70)
    print(f"Successful transfers: {success_count}/2")
    print(f"Authentication method: Azure Key Vault RSA LICK")
    
    if success_count == 2:
        print("🎉 Both emergency transfers completed successfully!")
        print("✅ Real funds transferred using proper LICK authentication")
        return True
    elif success_count == 1:
        print("⚠️ Partial success - one transfer completed")
        return False
    else:
        print("❌ Both transfers failed")
        print("LICK authentication may still need server-side configuration")
        return False

if __name__ == "__main__":
    success = execute_emergency_transfers_fixed_lick()
    exit(0 if success else 1)
