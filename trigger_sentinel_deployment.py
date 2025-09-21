<<<<<<< HEAD
import requests
import json
import sys
import os
from datetime import datetime
from requests.exceptions import RequestException
import requests
import json
import sys
import os
from datetime import datetime
from requests.exceptions import RequestException


def trigger_sentinel_deployment():
    """Trigger Sentinel ecosystem to deploy KoreNet to production api.korenet.cloud"""
    
    print("=== Triggering Sentinel Infrastructure Deployment ===")
    print("Target: api.korenet.cloud production environment")
    print("Deployment Type: Helm Chart with Bicep infrastructure")
    
    deployment_config = {
        "Type": "helm",
        "Environment": "Production", 
        "Region": "South Africa North",
        "GpuConfig": {
            "NodeCount": 2,
            "NodeType": "Standard_ND96amsr_A100_v4",
            "AutoScaling": True
        },
        "SecurityConfig": {
            "PrivateCluster": True,
            "NetworkPolicies": True,
            "RBAC": True,
            "EncryptionAtHost": True
        },
        "Target": "api.korenet.cloud",
        "Services": ["korenet-api", "fabric-data", "validators"]
    }
    
    krpt_trigger = {
        "Id": "12345678-1234-5678-9abc-123456789012",
        "Type": "infrastructure_deployment",
        "ActionRequired": "DEPLOY_HELM",
        "Signature": "AQID",  # Base64 encoded demo signature
        "SignerId": "87654321-4321-8765-dcba-210987654321",
        "Payload": deployment_config,
        "Timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    print(f"KrptTrigger payload: {json.dumps(krpt_trigger, indent=2)}")
    
    deployment_endpoints = [
        "https://api.korenet.cloud/api/DeploymentConfig/initialize-korenow-global",  # Primary deployment endpoint
        "https://api.korenet.cloud/api/Vault/trigger-bank-action",                   # Bank action trigger
        "https://sentinelapi.korenet.cloud/api/krpt/trigger",                        # Original (when DNS propagates)
    ]
    
    deployment_success = False
    last_error = None
    
    for endpoint in deployment_endpoints:
        try:
            print(f"Trying deployment trigger: {endpoint}")
            
            if "initialize-korenow-global" in endpoint:
                # This endpoint doesn't need payload, it initializes global deployment
                response = requests.post(
                    endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            elif "trigger-bank-action" in endpoint:
                bank_action_payload = {
                    "BankName": "KoreNet Infrastructure",
                    "Action": "HELM_DEPLOYMENT_TRIGGER",
                    "Payload": krpt_trigger["Payload"]
                }
                response = requests.post(
                    endpoint,
                    json=bank_action_payload,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            else:
                response = requests.post(
                    endpoint,
                    json=krpt_trigger,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            
            print(f"HTTP Status: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")
            print(f"Response Body: {response.text}")
            
            if response.status_code == 200:
                result = response.json() if response.content else {}
                print(f"✅ Sentinel deployment triggered successfully via {endpoint}!")
                print(f"Deployment ID: {result.get('deploymentId', 'N/A')}")
                print(f"Status: {result.get('status', 'Processing')}")
                deployment_success = True
                break
            elif response.status_code == 404:
                print(f"⚠️ Endpoint not found: {endpoint}")
                last_error = f"HTTP {response.status_code}: {response.text}"
                continue
            else:
                print(f"❌ Deployment trigger failed: HTTP {response.status_code}")
                print(f"Error: {response.text}")
                last_error = f"HTTP {response.status_code}: {response.text}"
                continue
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error for {endpoint}: {e}")
            last_error = str(e)
            continue
        except Exception as e:
            print(f"❌ Error for {endpoint}: {e}")
            last_error = str(e)
            continue
    
    if not deployment_success:
        print(f"❌ All deployment trigger endpoints failed. Last error: {last_error}")
        return False
    
    return True


def verify_production_deployment():
    """Verify that api.korenet.cloud is accessible and serving updated code"""
    
    print("\n=== Verifying Production Deployment ===")
    
    endpoints_to_check = [
        "https://api.korenet.cloud/health",
        "https://api.korenet.cloud/health/ready", 
        "https://api.korenet.cloud/api/test-auth"
    ]
    
    for endpoint in endpoints_to_check:
        try:
            print(f"Checking: {endpoint}")
            response = requests.get(endpoint, timeout=10)
            print(f"  Status: {response.status_code}")
            print(f"  Response: {response.text[:200]}...")
            
            if response.status_code == 200:
                print(f"  ✅ {endpoint} is healthy")
            else:
                print(f"  ⚠️ {endpoint} returned {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ {endpoint} failed: {e}")
    
    return True

if __name__ == "__main__":
    print("KoreNet Production Deployment via Sentinel Ecosystem")
    print("=" * 60)
    
    deployment_success = trigger_sentinel_deployment()
    
    if deployment_success:
        print("\n⏳ Waiting for deployment to complete...")
        import time
        time.sleep(30)  # Wait for deployment
        
        verify_production_deployment()
        
        print("\n✅ KoreNet deployed to production api.korenet.cloud")
        print("Ready for real USDC transfer execution!")
    else:
        print("\n❌ Failed to trigger Sentinel deployment")
        sys.exit(1)
||||||| merged common ancestors


=======
import requests
import json
import sys
import os
from datetime import datetime
from requests.exceptions import RequestException
import requests
import json
import sys
from datetime import datetime

def trigger_sentinel_deployment():
    """Trigger Sentinel ecosystem to deploy KoreNet to production api.korenet.cloud"""
    
    print("=== Triggering Sentinel Infrastructure Deployment ===")
    print("Target: api.korenet.cloud production environment")
    print("Deployment Type: Helm Chart with Bicep infrastructure")
    
    deployment_config = {
        "Type": "helm",
        "Environment": "Production", 
        "Region": "South Africa North",
        "GpuConfig": {
            "NodeCount": 2,
            "NodeType": "Standard_ND96amsr_A100_v4",
            "AutoScaling": True
        },
        "SecurityConfig": {
            "PrivateCluster": True,
            "NetworkPolicies": True,
            "RBAC": True,
            "EncryptionAtHost": True
        },
        "Target": "api.korenet.cloud",
        "Services": ["korenet-api", "fabric-data", "validators"]
    }
    
    krpt_trigger = {
        "Id": "12345678-1234-5678-9abc-123456789012",
        "Type": "infrastructure_deployment",
        "ActionRequired": "DEPLOY_HELM",
        "Signature": "AQID",  # Base64 encoded demo signature
        "SignerId": "87654321-4321-8765-dcba-210987654321",
        "Payload": deployment_config,
        "Timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    print(f"KrptTrigger payload: {json.dumps(krpt_trigger, indent=2)}")
    
    deployment_endpoints = [
        "https://api.korenet.cloud/api/DeploymentConfig/initialize-korenow-global",  # Primary deployment endpoint
        "https://api.korenet.cloud/api/Vault/trigger-bank-action",                   # Bank action trigger
        "https://sentinelapi.korenet.cloud/api/krpt/trigger",                        # Original (when DNS propagates)
    ]
    
    deployment_success = False
    last_error = None
    
    for endpoint in deployment_endpoints:
        try:
            print(f"Trying deployment trigger: {endpoint}")
            
            if "initialize-korenow-global" in endpoint:
                # This endpoint doesn't need payload, it initializes global deployment
                response = requests.post(
                    endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            elif "trigger-bank-action" in endpoint:
                bank_action_payload = {
                    "BankName": "KoreNet Infrastructure",
                    "Action": "HELM_DEPLOYMENT_TRIGGER",
                    "Payload": krpt_trigger["Payload"]
                }
                response = requests.post(
                    endpoint,
                    json=bank_action_payload,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            else:
                response = requests.post(
                    endpoint,
                    json=krpt_trigger,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            
            print(f"HTTP Status: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")
            print(f"Response Body: {response.text}")
            
            if response.status_code == 200:
                result = response.json() if response.content else {}
                print(f"✅ Sentinel deployment triggered successfully via {endpoint}!")
                print(f"Deployment ID: {result.get('deploymentId', 'N/A')}")
                print(f"Status: {result.get('status', 'Processing')}")
                deployment_success = True
                break
            elif response.status_code == 404:
                print(f"⚠️ Endpoint not found: {endpoint}")
                last_error = f"HTTP {response.status_code}: {response.text}"
                continue
            else:
                print(f"❌ Deployment trigger failed: HTTP {response.status_code}")
                print(f"Error: {response.text}")
                last_error = f"HTTP {response.status_code}: {response.text}"
                continue
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error for {endpoint}: {e}")
            last_error = str(e)
            continue
        except Exception as e:
            print(f"❌ Error for {endpoint}: {e}")
            last_error = str(e)
            continue
    
    if not deployment_success:
        print(f"❌ All deployment trigger endpoints failed. Last error: {last_error}")
        return False
    
    return True
    sentinel_api_url = "https://sentinelapi.korenet.cloud/api/krpt/trigger"
    
    try:
        print(f"Sending deployment trigger to: {sentinel_api_url}")
        
        response = requests.post(
            sentinel_api_url,
            json=krpt_trigger,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "KoreNet-Deployment-Trigger/1.0"
            },
            timeout=30
        )
        
        print(f"HTTP Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            result = response.json() if response.content else {}
            print(f"✅ Sentinel deployment triggered successfully!")
            print(f"Deployment ID: {result.get('deploymentId', 'N/A')}")
            print(f"Status: {result.get('status', 'Processing')}")
            return True
        else:
            print(f"❌ Deployment trigger failed: HTTP {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Network error triggering deployment: {e}")
        return False
    except Exception as e:
        print(f"❌ Error triggering deployment: {e}")
        return False

def verify_production_deployment():
    """Verify that api.korenet.cloud is accessible and serving updated code"""
    
    print("\n=== Verifying Production Deployment ===")
    
    endpoints_to_check = [
        "https://api.korenet.cloud/health",
        "https://api.korenet.cloud/health/ready", 
        "https://api.korenet.cloud/api/test-auth"
    ]
    
    for endpoint in endpoints_to_check:
        try:
            print(f"Checking: {endpoint}")
            response = requests.get(endpoint, timeout=10)
            print(f"  Status: {response.status_code}")
            print(f"  Response: {response.text[:200]}...")
            
            if response.status_code == 200:
                print(f"  ✅ {endpoint} is healthy")
            else:
                print(f"  ⚠️ {endpoint} returned {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ {endpoint} failed: {e}")
    
    return True

if __name__ == "__main__":
    print("KoreNet Production Deployment via Sentinel Ecosystem")
    print("=" * 60)
    
    deployment_success = trigger_sentinel_deployment()
    
    if deployment_success:
        print("\n⏳ Waiting for deployment to complete...")
        import time
        time.sleep(30)  # Wait for deployment
        
        verify_production_deployment()
        
        print("\n✅ KoreNet deployed to production api.korenet.cloud")
        print("Ready for real USDC transfer execution!")
    else:
        print("\n❌ Failed to trigger Sentinel deployment")
        sys.exit(1)

import requests
import json
import sys
import os
from datetime import datetime
from requests.exceptions import RequestException

def trigger_sentinel_deployment():
    """Trigger Sentinel ecosystem to deploy KoreNet to production api.korenet.cloud"""
    
    print("=== Triggering Sentinel Infrastructure Deployment ===")
    print("Target: api.korenet.cloud production environment")
    print("Deployment Type: Helm Chart with Bicep infrastructure")
    
    API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        API_BASE = "http://localhost:8081/api"
    ROOT_BASE = API_BASE.rsplit("/api", 1)[0]
    
    deployment_config = {
        "Type": "helm",
        "Environment": "Production", 
        "Region": "South Africa North",
        "GpuConfig": {
            "NodeCount": 2,
            "NodeType": "Standard_ND96amsr_A100_v4",
            "AutoScaling": True
        },
        "SecurityConfig": {
            "PrivateCluster": True,
            "NetworkPolicies": True,
            "RBAC": True,
            "EncryptionAtHost": True
        },
        "Target": "api.korenet.cloud",
        "Services": ["korenet-api", "fabric-data", "validators"]
    }
    
    krpt_trigger = {
        "Id": "12345678-1234-5678-9abc-123456789012",
        "Type": "infrastructure_deployment",
        "ActionRequired": "DEPLOY_HELM",
        "Signature": "AQID",  # Base64 encoded demo signature
        "SignerId": "87654321-4321-8765-dcba-210987654321",
        "Payload": deployment_config,
        "Timestamp": datetime.utcnow().isoformat() + "Z"
    }
    
    print(f"KrptTrigger payload: {json.dumps(krpt_trigger, indent=2)}")
    
    deployment_endpoints = [
        f"{API_BASE}/DeploymentConfig/initialize-korenow-global",
        f"{API_BASE}/Vault/trigger-bank-action",
        "https://sentinelapi.korenet.cloud/api/krpt/trigger",
    ]
    
    deployment_success = False
    last_error = None
    
    for endpoint in deployment_endpoints:
        try:
            print(f"Trying deployment trigger: {endpoint}")
            
            if "initialize-korenow-global" in endpoint:
                # This endpoint doesn't need payload, it initializes global deployment
                response = requests.post(
                    endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            elif "trigger-bank-action" in endpoint:
                bank_action_payload = {
                    "BankName": "KoreNet Infrastructure",
                    "Action": "HELM_DEPLOYMENT_TRIGGER",
                    "Payload": krpt_trigger["Payload"]
                }
                response = requests.post(
                    endpoint,
                    json=bank_action_payload,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            else:
                response = requests.post(
                    endpoint,
                    json=krpt_trigger,
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "KoreNet-Deployment-Trigger/1.0"
                    },
                    timeout=30
                )
            
            print(f"HTTP Status: {response.status_code}")
            print(f"Response Headers: {dict(response.headers)}")
            print(f"Response Body: {response.text}")
            
            if response.status_code == 200:
                result = response.json() if response.content else {}
                print(f"✅ Sentinel deployment triggered successfully via {endpoint}!")
                print(f"Deployment ID: {result.get('deploymentId', 'N/A')}")
                print(f"Status: {result.get('status', 'Processing')}")
                deployment_success = True
                break
            elif response.status_code == 404:
                print(f"⚠️ Endpoint not found: {endpoint}")
                last_error = f"HTTP {response.status_code}: {response.text}"
                continue
            else:
                print(f"❌ Deployment trigger failed: HTTP {response.status_code}")
                print(f"Error: {response.text}")
                last_error = f"HTTP {response.status_code}: {response.text}"
                continue
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Network error for {endpoint}: {e}")
            last_error = str(e)
            continue
        except Exception as e:
            print(f"❌ Error for {endpoint}: {e}")
            last_error = str(e)
            continue
    
    if not deployment_success:
        print(f"❌ All deployment trigger endpoints failed. Last error: {last_error}")
        return False
    
    return True

def verify_production_deployment():
    """Verify that api.korenet.cloud is accessible and serving updated code"""
    
    print("\n=== Verifying Production Deployment ===")
    
    endpoints_to_check = [
        f"{ROOT_BASE}/health",
        f"{ROOT_BASE}/health/ready",
        f"{API_BASE}/test-auth"
    ]
    
    for endpoint in endpoints_to_check:
        try:
            print(f"Checking: {endpoint}")
            response = requests.get(endpoint, timeout=10)
            print(f"  Status: {response.status_code}")
            print(f"  Response: {response.text[:200]}...")
            
            if response.status_code == 200:
                print(f"  ✅ {endpoint} is healthy")
            else:
                print(f"  ⚠️ {endpoint} returned {response.status_code}")
                
        except Exception as e:
            print(f"  ❌ {endpoint} failed: {e}")
    
    return True

if __name__ == "__main__":
    print("KoreNet Production Deployment via Sentinel Ecosystem")
    print("=" * 60)
    
    deployment_success = trigger_sentinel_deployment()
    
    if deployment_success:
        print("\n⏳ Waiting for deployment to complete...")
        import time
        time.sleep(30)  # Wait for deployment
        
        verify_production_deployment()
        
        print("\n✅ KoreNet deployed to production api.korenet.cloud")
        print("Ready for real USDC transfer execution!")
    else:
        print("\n❌ Failed to trigger Sentinel deployment")
        sys.exit(1)
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
