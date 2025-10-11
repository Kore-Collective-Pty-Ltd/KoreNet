#!/usr/bin/env python3
"""
KoreNet API Connectivity Repair and Diagnostic Tool
Diagnoses and repairs API connectivity issues across all endpoints
"""

import requests
import json
import sys
import time
from datetime import datetime
import socket
import urllib3
from urllib3.exceptions import InsecureRequestWarning
import os

# Suppress SSL warnings for diagnostic purposes
urllib3.disable_warnings(InsecureRequestWarning)

# KoreNet API Endpoints - prefer user-configured endpoint variable(s)
primary_api = os.getenv("KORE_VAULT_ENDPOINT") or os.getenv("KORENET_API_URL") or "https://api.korenet.cloud"
API_ENDPOINTS = [
    primary_api,
    "https://api.korenet.vip",
    "https://api.kore.vet",
    "https://korenet-api.azurewebsites.net",
    "http://localhost:8081",
    "https://korenet-production-api.azurecontainerapps.io"
]

HEALTH_PATHS = [
    "/api/health",
    "/health", 
    "/api/status",
    "/status",
    "/"
]

def test_dns_resolution(hostname):
    """Test DNS resolution for hostname"""
    try:
        ip = socket.gethostbyname(hostname)
        print(f"   ✅ DNS Resolution: {hostname} -> {ip}")
        return True
    except socket.gaierror as e:
        print(f"   ❌ DNS Resolution Failed: {hostname} -> {e}")
        return False

def test_port_connectivity(hostname, port):
    """Test TCP port connectivity"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((hostname, port))
        sock.close()
        
        if result == 0:
            print(f"   ✅ Port {port} Open: {hostname}:{port}")
            return True
        else:
            print(f"   ❌ Port {port} Closed: {hostname}:{port}")
            return False
    except Exception as e:
        print(f"   ❌ Port Test Failed: {hostname}:{port} -> {e}")
        return False

def test_endpoint_connectivity(endpoint):
    """Comprehensive endpoint connectivity test"""
    print(f"\n🔍 Testing: {endpoint}")
    
    # Parse URL
    from urllib.parse import urlparse
    parsed = urlparse(endpoint)
    hostname = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    
    # Test DNS
    dns_ok = test_dns_resolution(hostname)
    if not dns_ok:
        return False, "DNS_FAILURE"
    
    # Test Port
    port_ok = test_port_connectivity(hostname, port)
    if not port_ok:
        return False, "PORT_CLOSED"
    
    # Test HTTP connectivity
    for health_path in HEALTH_PATHS:
        try:
            url = f"{endpoint}{health_path}"
            print(f"   🌐 Testing: {url}")
            
            response = requests.get(
                url, 
                timeout=10,
                verify=False,  # Disable SSL verification for diagnostic
                allow_redirects=True
            )
            
            print(f"   📡 Status: {response.status_code}")
            print(f"   📊 Headers: {dict(response.headers)}")
            
            if response.status_code in [200, 201, 202]:
                try:
                    data = response.json()
                    print(f"   ✅ API Response: {data}")
                    return True, "SUCCESS"
                except:
                    print(f"   ✅ API Available (Non-JSON): {response.text[:200]}")
                    return True, "SUCCESS"
            elif response.status_code in [404, 405]:
                print(f"   ⚠️  Path not found, but server responding")
                continue
            else:
                print(f"   ❌ HTTP Error: {response.status_code}")
                print(f"   📄 Response: {response.text[:200]}")
                
        except requests.exceptions.SSLError as e:
            print(f"   🔒 SSL Error: {e}")
            continue
        except requests.exceptions.ConnectionError as e:
            print(f"   🔌 Connection Error: {e}")
            continue
        except requests.exceptions.Timeout as e:
            print(f"   ⏰ Timeout Error: {e}")
            continue
        except Exception as e:
            print(f"   💥 Unexpected Error: {e}")
            continue
    
    return False, "ALL_PATHS_FAILED"

def repair_api_connectivity():
    """Attempt to repair API connectivity issues"""
    print("🔧 API CONNECTIVITY REPAIR PROCESS")
    print("=" * 50)
    
    working_endpoints = []
    failed_endpoints = []
    
    for endpoint in API_ENDPOINTS:
        success, status = test_endpoint_connectivity(endpoint)
        
        if success:
            working_endpoints.append(endpoint)
            print(f"   ✅ WORKING: {endpoint}")
        else:
            failed_endpoints.append({"endpoint": endpoint, "status": status})
            print(f"   ❌ FAILED: {endpoint} ({status})")
    
    print(f"\n📊 CONNECTIVITY SUMMARY:")
    print("=" * 30)
    print(f"✅ Working Endpoints: {len(working_endpoints)}")
    print(f"❌ Failed Endpoints: {len(failed_endpoints)}")
    
    if working_endpoints:
        print(f"\n🎉 WORKING API ENDPOINTS:")
        for endpoint in working_endpoints:
            print(f"   ✅ {endpoint}")
        
        # Test authenticated access
        primary_endpoint = working_endpoints[0]
        test_authenticated_access(primary_endpoint)
        
        return True, working_endpoints
    else:
        print(f"\n💥 NO WORKING API ENDPOINTS FOUND")
        print(f"🔧 REPAIR RECOMMENDATIONS:")
        
        for failed in failed_endpoints:
            endpoint = failed["endpoint"]
            status = failed["status"]
            
            print(f"\n🛠️  {endpoint}:")
            if status == "DNS_FAILURE":
                print(f"   - Check DNS configuration")
                print(f"   - Try different DNS servers (8.8.8.8, 1.1.1.1)")
                print(f"   - Check /etc/hosts file")
            elif status == "PORT_CLOSED":
                print(f"   - Check firewall settings") 
                print(f"   - Verify service is running")
                print(f"   - Check network connectivity")
            elif status == "ALL_PATHS_FAILED":
                print(f"   - Service may be down")
                print(f"   - Check service logs")
                print(f"   - Contact system administrator")
        
        return False, []

def test_authenticated_access(endpoint):
    """Test authenticated API access"""
    print(f"\n🔐 Testing Authenticated Access: {endpoint}")
    
    # Test various authentication methods
    auth_tests = [
        {"name": "No Auth", "headers": {}},
        {"name": "Bearer Token", "headers": {"Authorization": "Bearer test-token"}},
        {"name": "API Key", "headers": {"X-API-Key": "test-key"}},
        {"name": "KoreNet Client", "headers": {"X-KoreNet-Client": "repair-tool/v1.0"}}
    ]
    
    for auth_test in auth_tests:
        try:
            response = requests.get(
                f"{endpoint}/api/health",
                headers=auth_test["headers"],
                timeout=10,
                verify=False
            )
            
            print(f"   {auth_test['name']}: {response.status_code}")
            
            if response.status_code == 200:
                print(f"   ✅ {auth_test['name']} - SUCCESS")
                break
            elif response.status_code == 401:
                print(f"   🔒 {auth_test['name']} - Unauthorized (expected)")
            else:
                print(f"   ⚠️  {auth_test['name']} - {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ {auth_test['name']} - Error: {e}")

def generate_connectivity_report(working_endpoints, failed_endpoints):
    """Generate connectivity report"""
    report = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "test_type": "API_CONNECTIVITY_REPAIR",
        "working_endpoints": working_endpoints,
        "failed_endpoints": failed_endpoints,
        "total_tested": len(API_ENDPOINTS),
        "success_rate": len(working_endpoints) / len(API_ENDPOINTS) * 100,
        "status": "SUCCESS" if working_endpoints else "FAILURE",
        "recommendations": []
    }
    
    if not working_endpoints:
        report["recommendations"] = [
            "Check network connectivity",
            "Verify DNS resolution", 
            "Check firewall settings",
            "Confirm services are deployed and running",
            "Contact system administrator"
        ]
    
    filename = f"api_connectivity_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(filename, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"\n📄 Report saved: {filename}")
    return filename

def main():
    """Main repair function"""
    print("🚀 KoreNet API Connectivity Repair Tool")
    print("=" * 50)
    print(f"📅 Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print(f"🔧 Testing {len(API_ENDPOINTS)} endpoints")
    print()
    
    success, working_endpoints = repair_api_connectivity()
    
    # Generate report
    failed_endpoints = [ep for ep in API_ENDPOINTS if ep not in working_endpoints]
    report_file = generate_connectivity_report(working_endpoints, failed_endpoints)
    
    if success:
        print(f"\n🎉 API CONNECTIVITY REPAIR SUCCESSFUL!")
        print(f"✅ Found {len(working_endpoints)} working endpoint(s)")
        print(f"🔗 Primary endpoint: {working_endpoints[0]}")
        print(f"📄 Report: {report_file}")
        
        # Update environment variable suggestion
        print(f"\n💡 CONFIGURATION UPDATE:")
        print(f"export KORENET_API_URL='{working_endpoints[0]}'")
        
        return True
    else:
        print(f"\n💥 API CONNECTIVITY REPAIR FAILED!")
        print(f"❌ No working endpoints found")
        print(f"📄 Diagnostic report: {report_file}")
        print(f"\n🆘 NEXT STEPS:")
        print(f"1. Check if KoreNet services are deployed")
        print(f"2. Verify network connectivity") 
        print(f"3. Check DNS configuration")
        print(f"4. Contact system administrator")
        
        return False

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n🛑 Repair cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error during repair: {e}")
        sys.exit(1)
#!/usr/bin/env python3
"""
KoreNet API Connectivity Repair and Diagnostic Tool
Diagnoses and repairs API connectivity issues across all endpoints
"""

import requests
import json
import sys
import time
from datetime import datetime
import socket
import urllib3
from urllib3.exceptions import InsecureRequestWarning

# Suppress SSL warnings for diagnostic purposes
urllib3.disable_warnings(InsecureRequestWarning)

# KoreNet API Endpoints
API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "https://api.korenet.vip", 
    "https://api.kore.vet",
    "https://korenet-api.azurewebsites.net",
    "http://localhost:8081",
    "https://korenet-production-api.azurecontainerapps.io"
]

HEALTH_PATHS = [
    "/api/health",
    "/health", 
    "/api/status",
    "/status",
    "/"
]

def test_dns_resolution(hostname):
    """Test DNS resolution for hostname"""
    try:
        ip = socket.gethostbyname(hostname)
        print(f"   ✅ DNS Resolution: {hostname} -> {ip}")
        return True
    except socket.gaierror as e:
        print(f"   ❌ DNS Resolution Failed: {hostname} -> {e}")
        return False

def test_port_connectivity(hostname, port):
    """Test TCP port connectivity"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((hostname, port))
        sock.close()
        
        if result == 0:
            print(f"   ✅ Port {port} Open: {hostname}:{port}")
            return True
        else:
            print(f"   ❌ Port {port} Closed: {hostname}:{port}")
            return False
    except Exception as e:
        print(f"   ❌ Port Test Failed: {hostname}:{port} -> {e}")
        return False

def test_endpoint_connectivity(endpoint):
    """Comprehensive endpoint connectivity test"""
    print(f"\n🔍 Testing: {endpoint}")
    
    # Parse URL
    from urllib.parse import urlparse
    parsed = urlparse(endpoint)
    hostname = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    
    # Test DNS
    dns_ok = test_dns_resolution(hostname)
    if not dns_ok:
        return False, "DNS_FAILURE"
    
    # Test Port
    port_ok = test_port_connectivity(hostname, port)
    if not port_ok:
        return False, "PORT_CLOSED"
    
    # Test HTTP connectivity
    for health_path in HEALTH_PATHS:
        try:
            url = f"{endpoint}{health_path}"
            print(f"   🌐 Testing: {url}")
            
            response = requests.get(
                url, 
                timeout=10,
                verify=False,  # Disable SSL verification for diagnostic
                allow_redirects=True
            )
            
            print(f"   📡 Status: {response.status_code}")
            print(f"   📊 Headers: {dict(response.headers)}")
            
            if response.status_code in [200, 201, 202]:
                try:
                    data = response.json()
                    print(f"   ✅ API Response: {data}")
                    return True, "SUCCESS"
                except:
                    print(f"   ✅ API Available (Non-JSON): {response.text[:200]}")
                    return True, "SUCCESS"
            elif response.status_code in [404, 405]:
                print(f"   ⚠️  Path not found, but server responding")
                continue
            else:
                print(f"   ❌ HTTP Error: {response.status_code}")
                print(f"   📄 Response: {response.text[:200]}")
                
        except requests.exceptions.SSLError as e:
            print(f"   🔒 SSL Error: {e}")
            continue
        except requests.exceptions.ConnectionError as e:
            print(f"   🔌 Connection Error: {e}")
            continue
        except requests.exceptions.Timeout as e:
            print(f"   ⏰ Timeout Error: {e}")
            continue
        except Exception as e:
            print(f"   💥 Unexpected Error: {e}")
            continue
    
    return False, "ALL_PATHS_FAILED"

def repair_api_connectivity():
    """Attempt to repair API connectivity issues"""
    print("🔧 API CONNECTIVITY REPAIR PROCESS")
    print("=" * 50)
    
    working_endpoints = []
    failed_endpoints = []
    
    for endpoint in API_ENDPOINTS:
        success, status = test_endpoint_connectivity(endpoint)
        
        if success:
            working_endpoints.append(endpoint)
            print(f"   ✅ WORKING: {endpoint}")
        else:
            failed_endpoints.append({"endpoint": endpoint, "status": status})
            print(f"   ❌ FAILED: {endpoint} ({status})")
    
    print(f"\n📊 CONNECTIVITY SUMMARY:")
    print("=" * 30)
    print(f"✅ Working Endpoints: {len(working_endpoints)}")
    print(f"❌ Failed Endpoints: {len(failed_endpoints)}")
    
    if working_endpoints:
        print(f"\n🎉 WORKING API ENDPOINTS:")
        for endpoint in working_endpoints:
            print(f"   ✅ {endpoint}")
        
        # Test authenticated access
        primary_endpoint = working_endpoints[0]
        test_authenticated_access(primary_endpoint)
        
        return True, working_endpoints
    else:
        print(f"\n💥 NO WORKING API ENDPOINTS FOUND")
        print(f"🔧 REPAIR RECOMMENDATIONS:")
        
        for failed in failed_endpoints:
            endpoint = failed["endpoint"]
            status = failed["status"]
            
            print(f"\n🛠️  {endpoint}:")
            if status == "DNS_FAILURE":
                print(f"   - Check DNS configuration")
                print(f"   - Try different DNS servers (8.8.8.8, 1.1.1.1)")
                print(f"   - Check /etc/hosts file")
            elif status == "PORT_CLOSED":
                print(f"   - Check firewall settings") 
                print(f"   - Verify service is running")
                print(f"   - Check network connectivity")
            elif status == "ALL_PATHS_FAILED":
                print(f"   - Service may be down")
                print(f"   - Check service logs")
                print(f"   - Contact system administrator")
        
        return False, []

def test_authenticated_access(endpoint):
    """Test authenticated API access"""
    print(f"\n🔐 Testing Authenticated Access: {endpoint}")
    
    # Test various authentication methods
    auth_tests = [
        {"name": "No Auth", "headers": {}},
        {"name": "Bearer Token", "headers": {"Authorization": "Bearer test-token"}},
        {"name": "API Key", "headers": {"X-API-Key": "test-key"}},
        {"name": "KoreNet Client", "headers": {"X-KoreNet-Client": "repair-tool/v1.0"}}
    ]
    
    for auth_test in auth_tests:
        try:
            response = requests.get(
                f"{endpoint}/api/health",
                headers=auth_test["headers"],
                timeout=10,
                verify=False
            )
            
            print(f"   {auth_test['name']}: {response.status_code}")
            
            if response.status_code == 200:
                print(f"   ✅ {auth_test['name']} - SUCCESS")
                break
            elif response.status_code == 401:
                print(f"   🔒 {auth_test['name']} - Unauthorized (expected)")
            else:
                print(f"   ⚠️  {auth_test['name']} - {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ {auth_test['name']} - Error: {e}")

def generate_connectivity_report(working_endpoints, failed_endpoints):
    """Generate connectivity report"""
    report = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "test_type": "API_CONNECTIVITY_REPAIR",
        "working_endpoints": working_endpoints,
        "failed_endpoints": failed_endpoints,
        "total_tested": len(API_ENDPOINTS),
        "success_rate": len(working_endpoints) / len(API_ENDPOINTS) * 100,
        "status": "SUCCESS" if working_endpoints else "FAILURE",
        "recommendations": []
    }
    
    if not working_endpoints:
        report["recommendations"] = [
            "Check network connectivity",
            "Verify DNS resolution", 
            "Check firewall settings",
            "Confirm services are deployed and running",
            "Contact system administrator"
        ]
    
    filename = f"api_connectivity_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(filename, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"\n📄 Report saved: {filename}")
    return filename

def main():
    """Main repair function"""
    print("🚀 KoreNet API Connectivity Repair Tool")
    print("=" * 50)
    print(f"📅 Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print(f"🔧 Testing {len(API_ENDPOINTS)} endpoints")
    print()
    
    success, working_endpoints = repair_api_connectivity()
    
    # Generate report
    failed_endpoints = [ep for ep in API_ENDPOINTS if ep not in working_endpoints]
    report_file = generate_connectivity_report(working_endpoints, failed_endpoints)
    
    if success:
        print(f"\n🎉 API CONNECTIVITY REPAIR SUCCESSFUL!")
        print(f"✅ Found {len(working_endpoints)} working endpoint(s)")
        print(f"🔗 Primary endpoint: {working_endpoints[0]}")
        print(f"📄 Report: {report_file}")
        
        # Update environment variable suggestion
        print(f"\n💡 CONFIGURATION UPDATE:")
        print(f"export KORENET_API_URL='{working_endpoints[0]}'")
        
        return True
    else:
        print(f"\n💥 API CONNECTIVITY REPAIR FAILED!")
        print(f"❌ No working endpoints found")
        print(f"📄 Diagnostic report: {report_file}")
        print(f"\n🆘 NEXT STEPS:")
        print(f"1. Check if KoreNet services are deployed")
        print(f"2. Verify network connectivity") 
        print(f"3. Check DNS configuration")
        print(f"4. Contact system administrator")
        
        return False

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n🛑 Repair cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error during repair: {e}")
        sys.exit(1)