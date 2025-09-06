#!/usr/bin/env python3
"""
Check vault status for 4one7 Movement vault and other configured vaults
Provides comprehensive vault balance, configuration, and operational status
"""

import requests
import json
import urllib3
from datetime import datetime
import sys
import os

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

LOCAL_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    LOCAL_API_URL = "http://localhost:8081/api"
KCSA_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"  # KCSA vault used as 4one7 Movement vault

def check_api_connectivity():
    """Check if the KoreNet API is accessible"""
    
    print("🔌 CHECKING KORENET API CONNECTIVITY")
    print("=" * 50)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/api/health",
            timeout=5
        )
        
        if response.status_code == 200:
            print(f"✅ KoreNet API is ONLINE at {LOCAL_API_URL}")
            return True
        else:
            print(f"⚠️  KoreNet API responded with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ KoreNet API is OFFLINE: {e}")
        print(f"   Connection refused to {LOCAL_API_URL}")
        print(f"   Infrastructure services are not running")
        return False

def get_all_vaults():
    """Retrieve all configured vaults"""
    
    print(f"\n🏦 RETRIEVING ALL CONFIGURED VAULTS")
    print("=" * 50)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/api/vault/all",
            headers={
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        print(f"📡 API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            vaults = response.json()
            
            print(f"✅ FOUND {len(vaults)} CONFIGURED VAULTS")
            
            for i, vault in enumerate(vaults, 1):
                vault_id = vault.get('vaultId', 'N/A')
                owner = vault.get('ownerId', 'N/A')
                balance = vault.get('balance', 0)
                currency = vault.get('currency', 'USD')
                vault_type = vault.get('vaultType', 'Unknown')
                
                print(f"\n   {i}. Vault ID: {vault_id}")
                print(f"      Owner: {owner}")
                print(f"      Balance: {balance:,.2f} {currency}")
                print(f"      Type: {vault_type}")
                
                if vault_id == KCSA_VAULT_ID:
                    print(f"      🎯 THIS IS THE 4ONE7 MOVEMENT VAULT")
            
            return vaults
        else:
            print(f"❌ Failed to retrieve vaults with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Vault retrieval error: {e}")
        return None

def get_vault_balance(vault_id):
    """Get detailed balance for a specific vault"""
    
    print(f"\n💰 CHECKING VAULT BALANCE: {vault_id}")
    print("=" * 60)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/api/vault/{vault_id}/balance",
            headers={
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        print(f"📡 Balance Check Response Status: {response.status_code}")
        
        if response.status_code == 200:
            balance_info = response.json()
            
            balance = balance_info.get('balance', 0)
            currency = balance_info.get('currency', 'USD')
            available_balance = balance_info.get('availableBalance', balance)
            escrow_balance = balance_info.get('escrowBalance', 0)
            
            print(f"✅ VAULT BALANCE RETRIEVED")
            print(f"   Total Balance: {balance:,.2f} {currency}")
            print(f"   Available Balance: {available_balance:,.2f} {currency}")
            print(f"   Escrow Balance: {escrow_balance:,.2f} {currency}")
            
            if escrow_balance > 0:
                print(f"   🔒 Funds in escrow: {escrow_balance:,.2f} {currency}")
                print(f"   💡 Use escrow release to make funds available")
            
            return balance_info
        else:
            print(f"❌ Balance check failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Balance check error: {e}")
        return None

def get_4one7_vault_details():
    """Get detailed information about the 4one7 Movement vault"""
    
    print(f"\n🏛️  4ONE7 MOVEMENT VAULT DETAILS")
    print("=" * 50)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/api/vault/{KCSA_VAULT_ID}",
            headers={
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        print(f"📡 Vault Details Response Status: {response.status_code}")
        
        if response.status_code == 200:
            vault_details = response.json()
            
            print(f"✅ 4ONE7 MOVEMENT VAULT CONFIGURATION")
            print(f"   Vault ID: {vault_details.get('vaultId', KCSA_VAULT_ID)}")
            print(f"   Owner: {vault_details.get('ownerId', 'julius-divinigracia-4one7-movement@korenet.vip')}")
            print(f"   Custodian: Julius Divinigracia")
            print(f"   Organization: The 4one7 Movement NPO")
            print(f"   Vault Type: {vault_details.get('vaultType', 'sovereign_nostro')}")
            print(f"   Multi-sig Threshold: {vault_details.get('multiSigThreshold', 3)}")
            
            authorized_signers = vault_details.get('authorizedSigners', [
                "Julius Divinigracia",
                "The 4one7 Movement NPO", 
                "Bryan Maiden",
                "Manny Potes",
                "Thabiso Mokoena"
            ])
            
            print(f"   Authorized Signers:")
            for signer in authorized_signers:
                print(f"     - {signer}")
            
            escrow_enabled = vault_details.get('escrowEnabled', True)
            stp_enabled = vault_details.get('stpEnabled', True)
            ledger_sync_enabled = vault_details.get('ledgerSyncEnabled', True)
            
            print(f"   Services:")
            print(f"     - Escrow: {'✅ Enabled' if escrow_enabled else '❌ Disabled'}")
            print(f"     - STP: {'✅ Enabled' if stp_enabled else '❌ Disabled'}")
            print(f"     - Ledger Sync: {'✅ Enabled' if ledger_sync_enabled else '❌ Disabled'}")
            
            return vault_details
        else:
            print(f"❌ Vault details retrieval failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Vault details error: {e}")
        return None

def check_infrastructure_services():
    """Check status of critical infrastructure services"""
    
    print(f"\n🔧 INFRASTRUCTURE SERVICES STATUS")
    print("=" * 50)
    
    services = {
        "KoreNet API": f"{LOCAL_API_URL}",
        "Fabric.Data gRPC": "korenet-fabric-data:5001",
        "QuantumPostman": f"{LOCAL_API_URL}/qpm/v3",
        "Transfer Service": f"{LOCAL_API_URL}/api/transfer",
        "Vault Service": f"{LOCAL_API_URL}/api/vault"
    }
    
    service_status = {}
    
    for service_name, endpoint in services.items():
        try:
            if "korenet-fabric-data:5001" in endpoint:
                print(f"   {service_name}: ⚠️  Cannot check gRPC service directly")
                service_status[service_name] = "UNKNOWN"
            else:
                response = requests.get(endpoint, timeout=3)
                if response.status_code < 500:
                    print(f"   {service_name}: ✅ AVAILABLE")
                    service_status[service_name] = "AVAILABLE"
                else:
                    print(f"   {service_name}: ❌ ERROR ({response.status_code})")
                    service_status[service_name] = "ERROR"
        except Exception as e:
            print(f"   {service_name}: ❌ OFFLINE")
            service_status[service_name] = "OFFLINE"
    
    return service_status

def generate_vault_status_report(vaults, vault_balance, vault_details, service_status):
    """Generate comprehensive vault status report"""
    
    report = {
        "vault_status_report": {
            "timestamp": datetime.now().isoformat() + "Z",
            "api_endpoint": LOCAL_API_URL,
            "4one7_movement_vault": {
                "vault_id": KCSA_VAULT_ID,
                "owner": "julius-divinigracia-4one7-movement@korenet.vip",
                "custodian": "Julius Divinigracia",
                "organization": "The 4one7 Movement NPO",
                "balance": vault_balance.get('balance', 0) if vault_balance else 0,
                "currency": vault_balance.get('currency', 'USD') if vault_balance else 'USD',
                "available_balance": vault_balance.get('availableBalance', 0) if vault_balance else 0,
                "escrow_balance": vault_balance.get('escrowBalance', 0) if vault_balance else 0,
                "vault_type": vault_details.get('vaultType', 'sovereign_nostro') if vault_details else 'sovereign_nostro',
                "multi_sig_threshold": vault_details.get('multiSigThreshold', 3) if vault_details else 3,
                "authorized_signers": vault_details.get('authorizedSigners', []) if vault_details else [],
                "services": {
                    "escrow_enabled": vault_details.get('escrowEnabled', True) if vault_details else True,
                    "stp_enabled": vault_details.get('stpEnabled', True) if vault_details else True,
                    "ledger_sync_enabled": vault_details.get('ledgerSyncEnabled', True) if vault_details else True
                }
            },
            "all_vaults": {
                "total_count": len(vaults) if vaults else 0,
                "vaults": vaults if vaults else []
            },
            "infrastructure_services": service_status,
            "operational_status": {
                "api_available": service_status.get("KoreNet API") == "AVAILABLE",
                "transfer_ready": service_status.get("Transfer Service") == "AVAILABLE",
                "escrow_ready": service_status.get("QuantumPostman") == "AVAILABLE",
                "overall_status": "OPERATIONAL" if service_status.get("KoreNet API") == "AVAILABLE" else "OFFLINE"
            }
        }
    }
    
    filename = f"vault_status_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"\n📄 Vault status report saved: {filename}")
    return filename

if __name__ == "__main__":
    print("🚀 Starting Vault Status Check...")
    print("🏛️  Checking 4one7 Movement Vault and Infrastructure Services")
    
    api_online = check_api_connectivity()
    
    vaults = None
    if api_online:
        vaults = get_all_vaults()
    
    vault_balance = None
    if api_online:
        vault_balance = get_vault_balance(KCSA_VAULT_ID)
    
    vault_details = None
    if api_online:
        vault_details = get_4one7_vault_details()
    
    service_status = check_infrastructure_services()
    
    report_file = generate_vault_status_report(vaults, vault_balance, vault_details, service_status)
    
    print("\n" + "="*80)
    print("🎯 VAULT STATUS SUMMARY")
    print("="*80)
    
    if api_online:
        print("✅ KoreNet API: ONLINE")
        if vault_balance:
            balance = vault_balance.get('balance', 0)
            currency = vault_balance.get('currency', 'USD')
            escrow_balance = vault_balance.get('escrowBalance', 0)
            
            print(f"💰 4one7 Movement Vault Balance: {balance:,.2f} {currency}")
            if escrow_balance > 0:
                print(f"🔒 Funds in Escrow: {escrow_balance:,.2f} {currency}")
                print(f"💡 Available for Transfer: {balance - escrow_balance:,.2f} {currency}")
            else:
                print(f"✅ All funds available for transfer")
        else:
            print("⚠️  Could not retrieve vault balance")
    else:
        print("❌ KoreNet API: OFFLINE")
        print("⚠️  Cannot check vault status - infrastructure services not running")
        print("💡 Start KoreNet API server on https://api.korenet.cloud/api to check vault status")
    
    print(f"📄 Detailed report: {report_file}")
    
    if api_online and vault_balance:
        print("\n🚀 Ready for transfers!")
        print("   Use execute_escrow_release_and_uganda_rtgs.py for 500K USD Uganda transfer")
    else:
        print("\n⚠️  Infrastructure services required for transfers")
        print("   Start KoreNet API and Fabric.Data services first")
    
    sys.exit(0 if api_online else 1)
#!/usr/bin/env python3
"""
Check vault status for 4one7 Movement vault and other configured vaults
Provides comprehensive vault balance, configuration, and operational status
"""

import requests
import json
import urllib3
from datetime import datetime
import sys

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

import os
LOCAL_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    LOCAL_API_URL = "http://localhost:8081/api"
KCSA_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"  # KCSA vault used as 4one7 Movement vault

def check_api_connectivity():
    """Check if the KoreNet API is accessible"""
    
    print("🔌 CHECKING KORENET API CONNECTIVITY")
    print("=" * 50)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/health",
            timeout=5
        )
        
        if response.status_code == 200:
            print(f"✅ KoreNet API is ONLINE at {LOCAL_API_URL}")
            return True
        else:
            print(f"⚠️  KoreNet API responded with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ KoreNet API is OFFLINE: {e}")
        print(f"   Connection refused to {LOCAL_API_URL}")
        print(f"   Infrastructure services are not running")
        return False

def get_all_vaults():
    """Retrieve all configured vaults"""
    
    print(f"\n🏦 RETRIEVING ALL CONFIGURED VAULTS")
    print("=" * 50)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/vault/all",
            headers={
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        print(f"📡 API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            vaults = response.json()
            
            print(f"✅ FOUND {len(vaults)} CONFIGURED VAULTS")
            
            for i, vault in enumerate(vaults, 1):
                vault_id = vault.get('vaultId', 'N/A')
                owner = vault.get('ownerId', 'N/A')
                balance = vault.get('balance', 0)
                currency = vault.get('currency', 'USD')
                vault_type = vault.get('vaultType', 'Unknown')
                
                print(f"\n   {i}. Vault ID: {vault_id}")
                print(f"      Owner: {owner}")
                print(f"      Balance: {balance:,.2f} {currency}")
                print(f"      Type: {vault_type}")
                
                if vault_id == KCSA_VAULT_ID:
                    print(f"      🎯 THIS IS THE 4ONE7 MOVEMENT VAULT")
            
            return vaults
        else:
            print(f"❌ Failed to retrieve vaults with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Vault retrieval error: {e}")
        return None

def get_vault_balance(vault_id):
    """Get detailed balance for a specific vault"""
    
    print(f"\n💰 CHECKING VAULT BALANCE: {vault_id}")
    print("=" * 60)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/vault/{vault_id}/balance",
            headers={
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        print(f"📡 Balance Check Response Status: {response.status_code}")
        
        if response.status_code == 200:
            balance_info = response.json()
            
            balance = balance_info.get('balance', 0)
            currency = balance_info.get('currency', 'USD')
            available_balance = balance_info.get('availableBalance', balance)
            escrow_balance = balance_info.get('escrowBalance', 0)
            
            print(f"✅ VAULT BALANCE RETRIEVED")
            print(f"   Total Balance: {balance:,.2f} {currency}")
            print(f"   Available Balance: {available_balance:,.2f} {currency}")
            print(f"   Escrow Balance: {escrow_balance:,.2f} {currency}")
            
            if escrow_balance > 0:
                print(f"   🔒 Funds in escrow: {escrow_balance:,.2f} {currency}")
                print(f"   💡 Use escrow release to make funds available")
            
            return balance_info
        else:
            print(f"❌ Balance check failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Balance check error: {e}")
        return None

def get_4one7_vault_details():
    """Get detailed information about the 4one7 Movement vault"""
    
    print(f"\n🏛️  4ONE7 MOVEMENT VAULT DETAILS")
    print("=" * 50)
    
    try:
        response = requests.get(
            f"{LOCAL_API_URL}/vault/{KCSA_VAULT_ID}",
            headers={
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        print(f"📡 Vault Details Response Status: {response.status_code}")
        
        if response.status_code == 200:
            vault_details = response.json()
            
            print(f"✅ 4ONE7 MOVEMENT VAULT CONFIGURATION")
            print(f"   Vault ID: {vault_details.get('vaultId', KCSA_VAULT_ID)}")
            print(f"   Owner: {vault_details.get('ownerId', 'julius-divinigracia-4one7-movement@korenet.vip')}")
            print(f"   Custodian: Julius Divinigracia")
            print(f"   Organization: The 4one7 Movement NPO")
            print(f"   Vault Type: {vault_details.get('vaultType', 'sovereign_nostro')}")
            print(f"   Multi-sig Threshold: {vault_details.get('multiSigThreshold', 3)}")
            
            authorized_signers = vault_details.get('authorizedSigners', [
                "Julius Divinigracia",
                "The 4one7 Movement NPO", 
                "Bryan Maiden",
                "Manny Potes",
                "Thabiso Mokoena"
            ])
            
            print(f"   Authorized Signers:")
            for signer in authorized_signers:
                print(f"     - {signer}")
            
            escrow_enabled = vault_details.get('escrowEnabled', True)
            stp_enabled = vault_details.get('stpEnabled', True)
            ledger_sync_enabled = vault_details.get('ledgerSyncEnabled', True)
            
            print(f"   Services:")
            print(f"     - Escrow: {'✅ Enabled' if escrow_enabled else '❌ Disabled'}")
            print(f"     - STP: {'✅ Enabled' if stp_enabled else '❌ Disabled'}")
            print(f"     - Ledger Sync: {'✅ Enabled' if ledger_sync_enabled else '❌ Disabled'}")
            
            return vault_details
        else:
            print(f"❌ Vault details retrieval failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error: {error_data.get('error', 'Unknown error')}")
            except:
                print(f"Raw response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Vault details error: {e}")
        return None

def check_infrastructure_services():
    """Check status of critical infrastructure services"""
    
    print(f"\n🔧 INFRASTRUCTURE SERVICES STATUS")
    print("=" * 50)
    
    services = {
        "KoreNet API": f"{LOCAL_API_URL}",
        "Fabric.Data gRPC": "korenet-fabric-data:5001",
        "QuantumPostman": f"{LOCAL_API_URL}/qpm/v3",
        "Transfer Service": f"{LOCAL_API_URL}/transfer",
        "Vault Service": f"{LOCAL_API_URL}/vault"
    }
    
    service_status = {}
    
    for service_name, endpoint in services.items():
        try:
            if "korenet-fabric-data:5001" in endpoint:
                print(f"   {service_name}: ⚠️  Cannot check gRPC service directly")
                service_status[service_name] = "UNKNOWN"
            else:
                response = requests.get(endpoint, timeout=3)
                if response.status_code < 500:
                    print(f"   {service_name}: ✅ AVAILABLE")
                    service_status[service_name] = "AVAILABLE"
                else:
                    print(f"   {service_name}: ❌ ERROR ({response.status_code})")
                    service_status[service_name] = "ERROR"
        except Exception as e:
            print(f"   {service_name}: ❌ OFFLINE")
            service_status[service_name] = "OFFLINE"
    
    return service_status

def generate_vault_status_report(vaults, vault_balance, vault_details, service_status):
    """Generate comprehensive vault status report"""
    
    report = {
        "vault_status_report": {
            "timestamp": datetime.now().isoformat() + "Z",
            "api_endpoint": LOCAL_API_URL,
            "4one7_movement_vault": {
                "vault_id": KCSA_VAULT_ID,
                "owner": "julius-divinigracia-4one7-movement@korenet.vip",
                "custodian": "Julius Divinigracia",
                "organization": "The 4one7 Movement NPO",
                "balance": vault_balance.get('balance', 0) if vault_balance else 0,
                "currency": vault_balance.get('currency', 'USD') if vault_balance else 'USD',
                "available_balance": vault_balance.get('availableBalance', 0) if vault_balance else 0,
                "escrow_balance": vault_balance.get('escrowBalance', 0) if vault_balance else 0,
                "vault_type": vault_details.get('vaultType', 'sovereign_nostro') if vault_details else 'sovereign_nostro',
                "multi_sig_threshold": vault_details.get('multiSigThreshold', 3) if vault_details else 3,
                "authorized_signers": vault_details.get('authorizedSigners', []) if vault_details else [],
                "services": {
                    "escrow_enabled": vault_details.get('escrowEnabled', True) if vault_details else True,
                    "stp_enabled": vault_details.get('stpEnabled', True) if vault_details else True,
                    "ledger_sync_enabled": vault_details.get('ledgerSyncEnabled', True) if vault_details else True
                }
            },
            "all_vaults": {
                "total_count": len(vaults) if vaults else 0,
                "vaults": vaults if vaults else []
            },
            "infrastructure_services": service_status,
            "operational_status": {
                "api_available": service_status.get("KoreNet API") == "AVAILABLE",
                "transfer_ready": service_status.get("Transfer Service") == "AVAILABLE",
                "escrow_ready": service_status.get("QuantumPostman") == "AVAILABLE",
                "overall_status": "OPERATIONAL" if service_status.get("KoreNet API") == "AVAILABLE" else "OFFLINE"
            }
        }
    }
    
    filename = f"vault_status_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"\n📄 Vault status report saved: {filename}")
    return filename

if __name__ == "__main__":
    print("🚀 Starting Vault Status Check...")
    print("🏛️  Checking 4one7 Movement Vault and Infrastructure Services")
    
    api_online = check_api_connectivity()
    
    vaults = None
    if api_online:
        vaults = get_all_vaults()
    
    vault_balance = None
    if api_online:
        vault_balance = get_vault_balance(KCSA_VAULT_ID)
    
    vault_details = None
    if api_online:
        vault_details = get_4one7_vault_details()
    
    service_status = check_infrastructure_services()
    
    report_file = generate_vault_status_report(vaults, vault_balance, vault_details, service_status)
    
    print("\n" + "="*80)
    print("🎯 VAULT STATUS SUMMARY")
    print("="*80)
    
    if api_online:
        print("✅ KoreNet API: ONLINE")
        if vault_balance:
            balance = vault_balance.get('balance', 0)
            currency = vault_balance.get('currency', 'USD')
            escrow_balance = vault_balance.get('escrowBalance', 0)
            
            print(f"💰 4one7 Movement Vault Balance: {balance:,.2f} {currency}")
            if escrow_balance > 0:
                print(f"🔒 Funds in Escrow: {escrow_balance:,.2f} {currency}")
                print(f"💡 Available for Transfer: {balance - escrow_balance:,.2f} {currency}")
            else:
                print(f"✅ All funds available for transfer")
        else:
            print("⚠️  Could not retrieve vault balance")
    else:
        print("❌ KoreNet API: OFFLINE")
        print("⚠️  Cannot check vault status - infrastructure services not running")
        print("💡 Start KoreNet API server on https://api.korenet.cloud/api to check vault status")
    
    print(f"📄 Detailed report: {report_file}")
    
    if api_online and vault_balance:
        print("\n🚀 Ready for transfers!")
        print("   Use execute_escrow_release_and_uganda_rtgs.py for 500K USD Uganda transfer")
    else:
        print("\n⚠️  Infrastructure services required for transfers")
        print("   Start KoreNet API and Fabric.Data services first")
    
    sys.exit(0 if api_online else 1)
>>>>>>> origin/main
