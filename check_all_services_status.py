#!/usr/bin/env python3

"""

Comprehensive KoreNet Service Status Checker

Checks all modules, components, and services across the entire ecosystem

"""



import requests

import json

import urllib3

import subprocess

import os

from datetime import datetime

import sys

import socket



urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)



# SERVICES = {

#     "KoreNet.API": {

#         "url": os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api"),

#         "health_endpoint": "/health",

#         "port": 8081,

#         "description": "Main API Gateway"

#     },

#     "Fabric.Data": {

        # "url": "grpc://localhost:5002",

#         "health_endpoint": None,

#         "port": 5002,

        # "description": "Data Access Layer (gRPC)"

#     },

#     "KoreID.Module": {

        # "url": "http://localhost:5003",

        # "health_endpoint": "/health",

#         "port": 5003,

        # "description": "Identity Management"

#     },

#     "KoreValues.Module": {

        # "url": "http://localhost:5004",

        # "health_endpoint": "/health",

#         "port": 5004,

        # "description": "Financial Value Processing"

#     },

#     "LICK.Module": {

        # "url": "http://localhost:5005",

        # "health_endpoint": "/health",

#         "port": 5005,

        # "description": "Liquidity Contracts"

#     },

#     "KorePulse.Module": {

        # "url": "http://localhost:5006",

        # "health_endpoint": "/health",

#         "port": 5006,

        # "description": "Real-time Monitoring"

#     },

#     "Stablecoin.Module": {

        # "url": "http://localhost:5007",

        # "health_endpoint": "/health",

#         "port": 5007,

        # "description": "EURC Basket Management"

#     },

#     "KoreDoctor.Module": {

        # "url": "http://localhost:5008",

        # "health_endpoint": "/health",

#         "port": 5008,

        # "description": "Health Diagnostics"

    # }

# }



# PRODUCTION_SERVICES = {

    # "KoreNet Production API": "https://api.korenet.cloud",

    # "Vault Service": "https://vault.korenet.cloud",

    # "Settlement Service": "https://settlement.korenet.cloud",

    # "Open Banking": "https://openbanking.korenet.cloud",

    # "Control Panel": "https://control.korenet.cloud",

    # "Monitor Dashboard": "https://monitor.korenet.cloud"

# }



def check_port_availability(port):
    """Check if a port is open and listening"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(('localhost', port))
        sock.close()
        return result == 0
    except Exception:
        return False



def check_service_health(service_name, service_config):
    """Check health of a specific service"""

    

    # print(f"\n🔍 Checking {service_name}...")

    

#     port = service_config['port']

#     port_open = check_port_availability(port)

    

#     status = {

#         "service_name": service_name,

#         "description": service_config['description'],

#         "port": port,

#         "port_open": port_open,

        # "health_status": "UNKNOWN",

#         "response_time_ms": 0,

#         "error": None

    # }

    

#     if not port_open:

#         print(f"   ❌ Port {port} is not open")

#         status["health_status"] = "OFFLINE"

#         status["error"] = f"Port {port} not listening"

#         return status

    

#     print(f"   ✅ Port {port} is open")

    

#     if service_config['health_endpoint'] and not service_config['url'].startswith('grpc://'):

        # try:
#             health_url = service_config['url'] + service_config['health_endpoint']

#             start_time = datetime.now()

#             

#             response = requests.get(health_url, timeout=5)

#             

#             end_time = datetime.now()

#             response_time = (end_time - start_time).total_seconds() * 1000

#             

#             status["response_time_ms"] = round(response_time, 2)

#             

#             if response.status_code == 200:

#                 print(f"   ✅ Health check passed ({response.status_code}) - {response_time:.2f}ms")

#                 status["health_status"] = "HEALTHY"

#                 

                # try:
#                     health_data = response.json()

#                     status["health_data"] = health_data

#                 except:

#                     status["health_data"] = response.text

#                     

#             else:

#                 print(f"   ⚠️  Health check returned {response.status_code}")

#                 status["health_status"] = "UNHEALTHY"

#                 status["error"] = f"HTTP {response.status_code}"

#                 

#         except Exception as e:

#             print(f"   ❌ Health check failed: {e}")

#             status["health_status"] = "ERROR"

#             status["error"] = str(e)

    

#     elif service_config['url'].startswith('grpc://'):

#         print(f"   ⚠️  gRPC service - cannot check health via HTTP")

#         status["health_status"] = "GRPC_UNKNOWN"

    

#     else:

#         print(f"   ⚠️  No health endpoint configured")

#         status["health_status"] = "NO_HEALTH_CHECK"

    

#     return status



# def check_production_services():
    # pass

    # """Check production service endpoints"""

    

    # print(f"\n🌐 CHECKING PRODUCTION SERVICES")

#     print("=" * 60)

    

#     production_status = {}

    

#     for service_name, url in PRODUCTION_SERVICES.items():

#         print(f"\n🔍 Checking {service_name} ({url})...")

#         

        # try:
#             start_time = datetime.now()

#             response = requests.get(url, timeout=10)

#             end_time = datetime.now()

#             

#             response_time = (end_time - start_time).total_seconds() * 1000

#             

#             status = {

#                 "url": url,

#                 "status_code": response.status_code,

#                 "response_time_ms": round(response_time, 2),

#                 "available": response.status_code < 500

            # }

#             

#             if response.status_code < 400:

#                 print(f"   ✅ Available ({response.status_code}) - {response_time:.2f}ms")

#             elif response.status_code < 500:

#                 print(f"   ⚠️  Client error ({response.status_code}) - {response_time:.2f}ms")

#             else:

#                 print(f"   ❌ Server error ({response.status_code}) - {response_time:.2f}ms")

#                 

#             production_status[service_name] = status

#             

#         except Exception as e:

#             print(f"   ❌ Connection failed: {e}")

#             production_status[service_name] = {

#                 "url": url,

#                 "status_code": 0,

#                 "response_time_ms": 0,

#                 "available": False,

#                 "error": str(e)

            # }

    

#     return production_status



# def check_dotnet_processes():

    # """Check for running .NET processes"""

    

    # print(f"\n🔧 CHECKING .NET PROCESSES")

#     print("=" * 40)

    

    # try:
#         result = subprocess.run(['ps', 'aux'], capture_output=True, text=True)

#         processes = result.stdout

#         

#         dotnet_processes = []

#         for line in processes.split('\n'):

#             if 'dotnet' in line.lower() and 'korenet' in line.lower():

#                 dotnet_processes.append(line.strip())

#         

#         if dotnet_processes:

#             print(f"✅ Found {len(dotnet_processes)} KoreNet .NET processes:")

#             for i, process in enumerate(dotnet_processes, 1):

#                 print(f"   {i}. {process}")

#         else:

#             print("❌ No KoreNet .NET processes found")

#             

#         return dotnet_processes

#         

#     except Exception as e:

#         print(f"❌ Error checking processes: {e}")

#         return []



# def check_docker_containers():
    # pass

    # """Check for running Docker containers"""

    

    # print(f"\n🐳 CHECKING DOCKER CONTAINERS")

#     print("=" * 40)

    

    # try:
#         result = subprocess.run(['docker', 'ps'], capture_output=True, text=True)

#         

#         if result.returncode == 0:

#             containers = result.stdout

#             

#             korenet_containers = []

#             for line in containers.split('\n')[1:]:  # Skip header

#                 if line.strip() and ('korenet' in line.lower() or 'kore' in line.lower() or 'infrastructure-' in line.lower() or 'fabric-data' in line.lower()):

#                     korenet_containers.append(line.strip())

#             

#             if korenet_containers:

#                 print(f"✅ Found {len(korenet_containers)} KoreNet containers:")

#                 for i, container in enumerate(korenet_containers, 1):

#                     print(f"   {i}. {container}")

#             else:

#                 print("❌ No KoreNet Docker containers found")

#                 

#             return korenet_containers

#         else:

#             print("❌ Docker not available or not running")

#             return []

#             

#     except Exception as e:

#         print(f"❌ Error checking Docker: {e}")

#         return []



# def check_kubernetes_pods():
    # pass

    # """Check for Kubernetes pods"""

    

    # print(f"\n☸️  CHECKING KUBERNETES PODS")

#     print("=" * 40)

    

    # try:
#         result = subprocess.run(['kubectl', 'get', 'pods', '-A'], capture_output=True, text=True)

#         

#         if result.returncode == 0:

#             pods = result.stdout

#             

#             korenet_pods = []

#             for line in pods.split('\n')[1:]:  # Skip header

#                 if line.strip() and ('korenet' in line.lower() or 'kore' in line.lower()):

#                     korenet_pods.append(line.strip())

#             

#             if korenet_pods:

#                 print(f"✅ Found {len(korenet_pods)} KoreNet pods:")

#                 for i, pod in enumerate(korenet_pods, 1):

#                     print(f"   {i}. {pod}")

#             else:

#                 print("❌ No KoreNet Kubernetes pods found")

#                 

#             return korenet_pods

#         else:

#             print("❌ kubectl not available or cluster not accessible")

#             return []

#             

#     except Exception as e:

#         print(f"❌ Error checking Kubernetes: {e}")

#         return []



# def generate_comprehensive_status_report(local_services, production_services, dotnet_processes, docker_containers, k8s_pods):

    # """Generate comprehensive status report"""

    

    # report = {

#         "korenet_comprehensive_status_report": {

#             "timestamp": datetime.now().isoformat() + "Z",

#             "local_services": {

#                 "total_services": len(local_services),

#                 "healthy_services": len([s for s in local_services if s["health_status"] == "HEALTHY"]),

#                 "offline_services": len([s for s in local_services if s["health_status"] == "OFFLINE"]),

#                 "services": local_services

#             },

#             "production_services": {

#                 "total_services": len(production_services),

#                 "available_services": len([s for s in production_services.values() if s.get("available", False)]),

#                 "services": production_services

#             },

#             "infrastructure": {

#                 "dotnet_processes": {

#                     "count": len(dotnet_processes),

#                     "processes": dotnet_processes

#                 },

#                 "docker_containers": {

#                     "count": len(docker_containers),

#                     "containers": docker_containers

#                 },

#                 "kubernetes_pods": {

#                     "count": len(k8s_pods),

#                     "pods": k8s_pods

                # }

#             },

#             "overall_status": {

#                 "local_infrastructure": "HEALTHY" if any(s["health_status"] == "HEALTHY" for s in local_services) else "OFFLINE",

#                 "production_infrastructure": "AVAILABLE" if any(s.get("available", False) for s in production_services.values()) else "UNAVAILABLE",

#                 "deployment_status": "DEPLOYED" if (dotnet_processes or docker_containers or k8s_pods) else "NOT_DEPLOYED"

            # }

        # }

    # }

    

#     filename = f"korenet_comprehensive_status_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

#     with open(filename, 'w') as f:

#         json.dump(report, f, indent=2)

    

#     print(f"\n📄 Comprehensive status report saved: {filename}")

#     return filename, report




# if __name__ == "__main__":
    # pass

#     print("🚀 Starting Comprehensive KoreNet Service Status Check...")

#     print("🔍 Checking all modules, components, and services")

    

#     print("\n" + "="*80)

#     print("🏠 LOCAL SERVICES STATUS CHECK")

#     print("="*80)

    

#     local_service_status = []

#     for service_name, service_config in SERVICES.items():

#         status = check_service_health(service_name, service_config)

#         local_service_status.append(status)

    

#     production_service_status = check_production_services()

    

#     dotnet_processes = check_dotnet_processes()

#     docker_containers = check_docker_containers()

#     k8s_pods = check_kubernetes_pods()

    

#     report_file, report_data = generate_comprehensive_status_report(

#         local_service_status, production_service_status, 

#         dotnet_processes, docker_containers, k8s_pods

#     )

    

#     print("\n" + "="*80)

#     print("🎯 KORENET COMPREHENSIVE STATUS SUMMARY")

#     print("="*80)

    

#     healthy_local = len([s for s in local_service_status if s["health_status"] == "HEALTHY"])

#     total_local = len(local_service_status)

#     available_prod = len([s for s in production_service_status.values() if s.get("available", False)])

#     total_prod = len(production_service_status)

    

#     print(f"🏠 Local Services: {healthy_local}/{total_local} healthy")

#     print(f"🌐 Production Services: {available_prod}/{total_prod} available")

#     print(f"🔧 .NET Processes: {len(dotnet_processes)} running")

#     print(f"🐳 Docker Containers: {len(docker_containers)} running")

#     print(f"☸️  Kubernetes Pods: {len(k8s_pods)} running")

    

#     overall_status = report_data["korenet_comprehensive_status_report"]["overall_status"]

    

#     print(f"\n📊 Overall Status:")

#     print(f"   Local Infrastructure: {overall_status['local_infrastructure']}")

#     print(f"   Production Infrastructure: {overall_status['production_infrastructure']}")

#     print(f"   Deployment Status: {overall_status['deployment_status']}")

    

#     print(f"\n📄 Detailed Report: {report_file}")

    

#     if healthy_local == 0 and len(dotnet_processes) == 0:

#         print("\n⚠️  NO SERVICES RUNNING - DEPLOYMENT REQUIRED")

#         print("💡 Use deployment scripts to start services")

#         sys.exit(1)

#     elif healthy_local < total_local:

#         print(f"\n⚠️  PARTIAL SERVICE AVAILABILITY - {total_local - healthy_local} services need attention")

#         sys.exit(2)

#     else:

#         print("\n✅ ALL SERVICES OPERATIONAL")

#         sys.exit(0)

#         "error": None

    # }

    

#     if not port_open:

#         print(f"   ❌ Port {port} is not open")

#         status["health_status"] = "OFFLINE"

#         status["error"] = f"Port {port} not listening"

#         return status

    

#     print(f"   ✅ Port {port} is open")

    

#     if service_config['health_endpoint'] and not service_config['url'].startswith('grpc://'):

        # try:
#             health_url = service_config['url'] + service_config['health_endpoint']

#             start_time = datetime.now()

#             

#             response = requests.get(health_url, timeout=5)

#             

#             end_time = datetime.now()

#             response_time = (end_time - start_time).total_seconds() * 1000

#             

#             status["response_time_ms"] = round(response_time, 2)

#             

#             if response.status_code == 200:

#                 print(f"   ✅ Health check passed ({response.status_code}) - {response_time:.2f}ms")

#                 status["health_status"] = "HEALTHY"

#                 

                # try:
#                     health_data = response.json()

#                     status["health_data"] = health_data

#                 except:

#                     status["health_data"] = response.text

#                     

#             else:

#                 print(f"   ⚠️  Health check returned {response.status_code}")

#                 status["health_status"] = "UNHEALTHY"

#                 status["error"] = f"HTTP {response.status_code}"

#                 

#         except Exception as e:

#             print(f"   ❌ Health check failed: {e}")

#             status["health_status"] = "ERROR"

#             status["error"] = str(e)

    

#     elif service_config['url'].startswith('grpc://'):

#         print(f"   ⚠️  gRPC service - cannot check health via HTTP")

#         status["health_status"] = "GRPC_UNKNOWN"

    

#     else:

#         print(f"   ⚠️  No health endpoint configured")

#         status["health_status"] = "NO_HEALTH_CHECK"

    

#     return status



# def check_production_services():
    # pass

    # """Check production service endpoints"""

    

    # print(f"\n🌐 CHECKING PRODUCTION SERVICES")

#     print("=" * 60)

    

#     production_status = {}

    

#     for service_name, url in PRODUCTION_SERVICES.items():

#         print(f"\n🔍 Checking {service_name} ({url})...")

#         

        # try:
#             start_time = datetime.now()

#             response = requests.get(url, timeout=10)

#             end_time = datetime.now()

#             

#             response_time = (end_time - start_time).total_seconds() * 1000

#             

#             status = {

#                 "url": url,

#                 "status_code": response.status_code,

#                 "response_time_ms": round(response_time, 2),

#                 "available": response.status_code < 500

            # }

#             

#             if response.status_code < 400:

#                 print(f"   ✅ Available ({response.status_code}) - {response_time:.2f}ms")

#             elif response.status_code < 500:

#                 print(f"   ⚠️  Client error ({response.status_code}) - {response_time:.2f}ms")

#             else:

#                 print(f"   ❌ Server error ({response.status_code}) - {response_time:.2f}ms")

#                 

#             production_status[service_name] = status

#             

#         except Exception as e:

#             print(f"   ❌ Connection failed: {e}")

#             production_status[service_name] = {

#                 "url": url,

#                 "status_code": 0,

#                 "response_time_ms": 0,

#                 "available": False,

#                 "error": str(e)

            # }

    

#     return production_status



# def check_dotnet_processes():

    # """Check for running .NET processes"""

    

    # print(f"\n🔧 CHECKING .NET PROCESSES")

#     print("=" * 40)

    

    # try:
#         result = subprocess.run(['ps', 'aux'], capture_output=True, text=True)

#         processes = result.stdout

#         

#         dotnet_processes = []

#         for line in processes.split('\n'):

#             if 'dotnet' in line.lower() and 'korenet' in line.lower():

#                 dotnet_processes.append(line.strip())

#         

#         if dotnet_processes:

#             print(f"✅ Found {len(dotnet_processes)} KoreNet .NET processes:")

#             for i, process in enumerate(dotnet_processes, 1):

#                 print(f"   {i}. {process}")

#         else:

#             print("❌ No KoreNet .NET processes found")

#             

#         return dotnet_processes

#         

#     except Exception as e:

#         print(f"❌ Error checking processes: {e}")

#         return []



# def check_docker_containers():
    # pass

    # """Check for running Docker containers"""

    

    # print(f"\n🐳 CHECKING DOCKER CONTAINERS")

#     print("=" * 40)

    

    # try:
#         result = subprocess.run(['docker', 'ps'], capture_output=True, text=True)

#         

#         if result.returncode == 0:

#             containers = result.stdout

#             

#             korenet_containers = []

#             for line in containers.split('\n')[1:]:  # Skip header

#                 if line.strip() and ('korenet' in line.lower() or 'kore' in line.lower() or 'infrastructure-' in line.lower() or 'fabric-data' in line.lower()):

#                     korenet_containers.append(line.strip())

#             

#             if korenet_containers:

#                 print(f"✅ Found {len(korenet_containers)} KoreNet containers:")

#                 for i, container in enumerate(korenet_containers, 1):

#                     print(f"   {i}. {container}")

#             else:

#                 print("❌ No KoreNet Docker containers found")

#                 

#             return korenet_containers

#         else:

#             print("❌ Docker not available or not running")

#             return []

#             

#     except Exception as e:

#         print(f"❌ Error checking Docker: {e}")

#         return []



# def check_kubernetes_pods():
    # pass

    # """Check for Kubernetes pods"""

    

    # print(f"\n☸️  CHECKING KUBERNETES PODS")

#     print("=" * 40)

    

    # try:
#         result = subprocess.run(['kubectl', 'get', 'pods', '-A'], capture_output=True, text=True)

#         

#         if result.returncode == 0:

#             pods = result.stdout

#             

#             korenet_pods = []

#             for line in pods.split('\n')[1:]:  # Skip header

#                 if line.strip() and ('korenet' in line.lower() or 'kore' in line.lower()):

#                     korenet_pods.append(line.strip())

#             

#             if korenet_pods:

#                 print(f"✅ Found {len(korenet_pods)} KoreNet pods:")

#                 for i, pod in enumerate(korenet_pods, 1):

#                     print(f"   {i}. {pod}")

#             else:

#                 print("❌ No KoreNet Kubernetes pods found")

#                 

#             return korenet_pods

#         else:

#             print("❌ kubectl not available or cluster not accessible")

#             return []

#             

#     except Exception as e:

#         print(f"❌ Error checking Kubernetes: {e}")

#         return []



# def generate_comprehensive_status_report(local_services, production_services, dotnet_processes, docker_containers, k8s_pods):

    # """Generate comprehensive status report"""

    

    # report = {

#         "korenet_comprehensive_status_report": {

#             "timestamp": datetime.now().isoformat() + "Z",

#             "local_services": {

#                 "total_services": len(local_services),

#                 "healthy_services": len([s for s in local_services if s["health_status"] == "HEALTHY"]),

#                 "offline_services": len([s for s in local_services if s["health_status"] == "OFFLINE"]),

#                 "services": local_services

#             },

#             "production_services": {

#                 "total_services": len(production_services),

#                 "available_services": len([s for s in production_services.values() if s.get("available", False)]),

#                 "services": production_services

#             },

#             "infrastructure": {

#                 "dotnet_processes": {

#                     "count": len(dotnet_processes),

#                     "processes": dotnet_processes

#                 },

#                 "docker_containers": {

#                     "count": len(docker_containers),

#                     "containers": docker_containers

#                 },

#                 "kubernetes_pods": {

#                     "count": len(k8s_pods),

#                     "pods": k8s_pods

                # }

#             },

#             "overall_status": {

#                 "local_infrastructure": "HEALTHY" if any(s["health_status"] == "HEALTHY" for s in local_services) else "OFFLINE",

#                 "production_infrastructure": "AVAILABLE" if any(s.get("available", False) for s in production_services.values()) else "UNAVAILABLE",

#                 "deployment_status": "DEPLOYED" if (dotnet_processes or docker_containers or k8s_pods) else "NOT_DEPLOYED"

            # }

        # }

    # }

    

#     filename = f"korenet_comprehensive_status_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

#     with open(filename, 'w') as f:

#         json.dump(report, f, indent=2)

    

#     print(f"\n📄 Comprehensive status report saved: {filename}")

#     return filename, report




# if __name__ == "__main__":
    # pass

#     print("🚀 Starting Comprehensive KoreNet Service Status Check...")

#     print("🔍 Checking all modules, components, and services")

    

#     print("\n" + "="*80)

#     print("🏠 LOCAL SERVICES STATUS CHECK")

#     print("="*80)

    

#     local_service_status = []

#     for service_name, service_config in SERVICES.items():

#         status = check_service_health(service_name, service_config)

#         local_service_status.append(status)

    

#     production_service_status = check_production_services()

    

#     dotnet_processes = check_dotnet_processes()

#     docker_containers = check_docker_containers()

#     k8s_pods = check_kubernetes_pods()

    

#     report_file, report_data = generate_comprehensive_status_report(

#         local_service_status, production_service_status, 

#         dotnet_processes, docker_containers, k8s_pods

#     )

    

#     print("\n" + "="*80)

#     print("🎯 KORENET COMPREHENSIVE STATUS SUMMARY")

#     print("="*80)

    

#     healthy_local = len([s for s in local_service_status if s["health_status"] == "HEALTHY"])

#     total_local = len(local_service_status)

#     available_prod = len([s for s in production_service_status.values() if s.get("available", False)])

#     total_prod = len(production_service_status)

    

#     print(f"🏠 Local Services: {healthy_local}/{total_local} healthy")

#     print(f"🌐 Production Services: {available_prod}/{total_prod} available")

#     print(f"🔧 .NET Processes: {len(dotnet_processes)} running")

#     print(f"🐳 Docker Containers: {len(docker_containers)} running")

#     print(f"☸️  Kubernetes Pods: {len(k8s_pods)} running")

    

#     overall_status = report_data["korenet_comprehensive_status_report"]["overall_status"]

    

#     print(f"\n📊 Overall Status:")

#     print(f"   Local Infrastructure: {overall_status['local_infrastructure']}")

#     print(f"   Production Infrastructure: {overall_status['production_infrastructure']}")

#     print(f"   Deployment Status: {overall_status['deployment_status']}")

    

#     print(f"\n📄 Detailed Report: {report_file}")

    

#     if healthy_local == 0 and len(dotnet_processes) == 0:

#         print("\n⚠️  NO SERVICES RUNNING - DEPLOYMENT REQUIRED")

#         print("💡 Use deployment scripts to start services")

#         sys.exit(1)

#     elif healthy_local < total_local:

#         print(f"\n⚠️  PARTIAL SERVICE AVAILABILITY - {total_local - healthy_local} services need attention")

#         sys.exit(2)

#     else:

#         print("\n✅ ALL SERVICES OPERATIONAL")

#         sys.exit(0)

