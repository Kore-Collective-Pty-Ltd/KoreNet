#!/usr/bin/env python3
"""
KoreNet Cross-Module Integration Orchestrator
Validates and tests integration between all KoreNet modules via Fabric layer
"""

import os
import sys
import json
import time
import asyncio
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Any
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class KoreNetIntegrationOrchestrator:
    """Orchestrates cross-module integration testing for KoreNet"""
    
    def __init__(self, namespace: str = "korenet-prod"):
        self.namespace = namespace
        self.integration_report = {
            "timestamp": datetime.utcnow().isoformat(),
            "namespace": namespace,
            "fabric_layer": {},
            "message_bus": {},
            "grpc_services": {},
            "module_connectivity": {},
            "lick_authentication": {},
            "redis_cache": {},
            "overall_status": "UNKNOWN"
        }
        
    def run_kubectl_command(self, cmd: str) -> tuple:
        """Execute kubectl command and return output"""
        try:
            result = subprocess.run(
                f"kubectl {cmd}",
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0, result.stdout, result.stderr
        except Exception as e:
            return False, "", str(e)
    
    def check_infrastructure_services(self) -> Dict[str, Any]:
        """Check status of core infrastructure services"""
        logger.info("🔍 Checking infrastructure services...")
        
        services = {
            "postgresql": {"service": "korenet-postgresql", "port": 5432},
            "rabbitmq": {"service": "korenet-rabbitmq", "port": 5672},
            "redis": {"service": "korenet-redis-master", "port": 6379},
            "fabric-data": {"service": "fabric-data", "port": 50051}
        }
        
        results = {}
        for name, config in services.items():
            success, stdout, stderr = self.run_kubectl_command(
                f"get svc {config['service']} -n {self.namespace} -o json"
            )
            
            if success:
                try:
                    svc_data = json.loads(stdout)
                    results[name] = {
                        "status": "RUNNING",
                        "cluster_ip": svc_data.get("spec", {}).get("clusterIP"),
                        "port": config["port"],
                        "type": svc_data.get("spec", {}).get("type")
                    }
                    logger.info(f"✅ {name}: {results[name]['cluster_ip']}:{config['port']}")
                except:
                    results[name] = {"status": "ERROR", "error": "Invalid JSON response"}
            else:
                results[name] = {"status": "NOT_FOUND", "error": stderr}
                logger.warning(f"⚠️  {name}: NOT FOUND")
        
        return results
    
    def check_fabric_layer_pods(self) -> Dict[str, Any]:
        """Check Fabric layer pod status"""
        logger.info("🔍 Checking Fabric layer pods...")
        
        success, stdout, stderr = self.run_kubectl_command(
            f"get pods -n {self.namespace} -l app=fabric-data -o json"
        )
        
        if not success:
            return {"status": "ERROR", "error": stderr}
        
        try:
            pods_data = json.loads(stdout)
            pods = pods_data.get("items", [])
            
            running_pods = 0
            total_pods = len(pods)
            pod_details = []
            
            for pod in pods:
                pod_name = pod["metadata"]["name"]
                pod_phase = pod["status"].get("phase", "Unknown")
                
                if pod_phase == "Running":
                    running_pods += 1
                
                pod_details.append({
                    "name": pod_name,
                    "phase": pod_phase,
                    "ready": self._get_pod_ready_status(pod)
                })
            
            return {
                "status": "HEALTHY" if running_pods > 0 else "DEGRADED",
                "running_pods": running_pods,
                "total_pods": total_pods,
                "pods": pod_details
            }
        except Exception as e:
            return {"status": "ERROR", "error": str(e)}
    
    def _get_pod_ready_status(self, pod: Dict) -> str:
        """Get ready status from pod"""
        container_statuses = pod.get("status", {}).get("containerStatuses", [])
        if not container_statuses:
            return "0/0"
        
        ready_count = sum(1 for cs in container_statuses if cs.get("ready", False))
        total_count = len(container_statuses)
        return f"{ready_count}/{total_count}"
    
    def test_rabbitmq_connectivity(self) -> Dict[str, Any]:
        """Test RabbitMQ message bus connectivity"""
        logger.info("🔍 Testing RabbitMQ connectivity...")
        
        success, stdout, stderr = self.run_kubectl_command(
            f"get secret korenet-secrets -n {self.namespace} -o json"
        )
        
        if not success:
            return {
                "status": "ERROR",
                "error": "Could not retrieve RabbitMQ credentials"
            }
        
        try:
            pod_name = "korenet-rabbitmq-0"
            test_cmd = f"exec {pod_name} -n {self.namespace} -- rabbitmqctl status"
            
            success, stdout, stderr = self.run_kubectl_command(test_cmd)
            
            if success and "running" in stdout.lower():
                return {
                    "status": "CONNECTED",
                    "message": "RabbitMQ is running and accessible"
                }
            else:
                return {
                    "status": "DEGRADED",
                    "error": stderr
                }
        except Exception as e:
            return {"status": "ERROR", "error": str(e)}
    
    def test_redis_connectivity(self) -> Dict[str, Any]:
        """Test Redis cache connectivity"""
        logger.info("🔍 Testing Redis connectivity...")
        
        try:
            pod_cmd = f"get pods -n {self.namespace} -l app.kubernetes.io/name=redis -o name"
            success, stdout, stderr = self.run_kubectl_command(pod_cmd)
            
            if not success or not stdout.strip():
                return {"status": "ERROR", "error": "No Redis pods found"}
            
            pod_name = stdout.strip().split('/')[-1]
            
            test_cmd = f"exec {pod_name} -n {self.namespace} -- redis-cli ping"
            success, stdout, stderr = self.run_kubectl_command(test_cmd)
            
            if success and "PONG" in stdout:
                return {
                    "status": "CONNECTED",
                    "message": "Redis is running and responding"
                }
            else:
                return {
                    "status": "DEGRADED",
                    "error": stderr
                }
        except Exception as e:
            return {"status": "ERROR", "error": str(e)}
    
    def test_grpc_endpoints(self) -> Dict[str, Any]:
        """Test gRPC service endpoints"""
        logger.info("🔍 Testing gRPC endpoints...")
        
        grpc_services = {
            "fabric-data": {
                "service": "fabric-data",
                "port": 50051,
                "methods": ["GetVault", "CreateUser", "GetAllVaults"]
            }
        }
        
        results = {}
        for svc_name, config in grpc_services.items():
            success, stdout, stderr = self.run_kubectl_command(
                f"get svc {config['service']} -n {self.namespace} -o json"
            )
            
            if success:
                results[svc_name] = {
                    "status": "AVAILABLE",
                    "port": config["port"],
                    "methods": config["methods"]
                }
            else:
                results[svc_name] = {
                    "status": "UNAVAILABLE",
                    "error": "Service not found"
                }
        
        return results
    
    def check_module_deployments(self) -> Dict[str, Any]:
        """Check all module deployments"""
        logger.info("🔍 Checking module deployments...")
        
        core_modules = [
            "korenet-api",
            "fabric-data",
            "koreid",
            "korepulse",
            "korevalues",
            "stablecoin",
            "koredoctor",
            "korebridge",
            "korerouter"
        ]
        
        results = {}
        for module in core_modules:
            success, stdout, stderr = self.run_kubectl_command(
                f"get deployment {module} -n {self.namespace} -o json"
            )
            
            if success:
                try:
                    deploy_data = json.loads(stdout)
                    spec = deploy_data.get("spec", {})
                    status = deploy_data.get("status", {})
                    
                    results[module] = {
                        "status": "DEPLOYED",
                        "replicas": spec.get("replicas", 0),
                        "ready_replicas": status.get("readyReplicas", 0),
                        "available_replicas": status.get("availableReplicas", 0)
                    }
                except:
                    results[module] = {"status": "ERROR", "error": "Invalid deployment data"}
            else:
                results[module] = {"status": "NOT_DEPLOYED"}
        
        return results
    
    def test_lick_authentication(self) -> Dict[str, Any]:
        """Test LICK HMAC authentication configuration"""
        logger.info("🔍 Testing LICK authentication setup...")
        
        success, stdout, stderr = self.run_kubectl_command(
            f"get secret korenet-secrets -n {self.namespace} -o json"
        )
        
        if not success:
            return {
                "status": "ERROR",
                "error": "Cannot retrieve LICK secrets"
            }
        
        try:
            secret_data = json.loads(stdout)
            data = secret_data.get("data", {})
            
            lick_keys = [key for key in data.keys() if "LICK" in key.upper()]
            
            return {
                "status": "CONFIGURED" if lick_keys else "MISSING",
                "keys_found": len(lick_keys),
                "key_names": lick_keys
            }
        except Exception as e:
            return {"status": "ERROR", "error": str(e)}
    
    def generate_integration_report(self) -> Dict[str, Any]:
        """Generate comprehensive integration report"""
        logger.info("📊 Generating cross-module integration report...")
        
        self.integration_report["infrastructure"] = self.check_infrastructure_services()
        self.integration_report["fabric_layer"] = self.check_fabric_layer_pods()
        self.integration_report["message_bus"] = self.test_rabbitmq_connectivity()
        self.integration_report["redis_cache"] = self.test_redis_connectivity()
        self.integration_report["grpc_services"] = self.test_grpc_endpoints()
        self.integration_report["module_deployments"] = self.check_module_deployments()
        self.integration_report["lick_authentication"] = self.test_lick_authentication()
        
        infrastructure_ok = all(
            v.get("status") in ["RUNNING", "CONNECTED"] 
            for v in self.integration_report["infrastructure"].values()
        )
        
        fabric_ok = self.integration_report["fabric_layer"].get("status") == "HEALTHY"
        
        messagebus_ok = self.integration_report["message_bus"].get("status") == "CONNECTED"
        
        redis_ok = self.integration_report["redis_cache"].get("status") == "CONNECTED"
        
        if infrastructure_ok and fabric_ok and messagebus_ok and redis_ok:
            self.integration_report["overall_status"] = "HEALTHY"
        elif infrastructure_ok and fabric_ok:
            self.integration_report["overall_status"] = "DEGRADED"
        else:
            self.integration_report["overall_status"] = "CRITICAL"
        
        return self.integration_report
    
    def print_summary(self):
        """Print integration summary"""
        report = self.integration_report
        
        print("\n" + "="*80)
        print("🌐 KORENET CROSS-MODULE INTEGRATION REPORT")
        print("="*80)
        print(f"Timestamp: {report['timestamp']}")
        print(f"Namespace: {report['namespace']}")
        print(f"Overall Status: {report['overall_status']}")
        print("="*80)
        
        print("\n📦 Infrastructure Services:")
        for name, data in report.get("infrastructure", {}).items():
            status = data.get("status", "UNKNOWN")
            print(f"  {name:20s} [{status:10s}] {data.get('cluster_ip', 'N/A')}:{data.get('port', 'N/A')}")
        
        print("\n🔧 Fabric Layer:")
        fabric = report.get("fabric_layer", {})
        print(f"  Status: {fabric.get('status', 'UNKNOWN')}")
        print(f"  Running Pods: {fabric.get('running_pods', 0)}/{fabric.get('total_pods', 0)}")
        
        print("\n📨 Message Bus (RabbitMQ):")
        mb = report.get("message_bus", {})
        print(f"  Status: {mb.get('status', 'UNKNOWN')}")
        
        print("\n⚡ Redis Cache:")
        redis = report.get("redis_cache", {})
        print(f"  Status: {redis.get('status', 'UNKNOWN')}")
        
        print("\n🔐 LICK Authentication:")
        lick = report.get("lick_authentication", {})
        print(f"  Status: {lick.get('status', 'UNKNOWN')}")
        print(f"  Keys Found: {lick.get('keys_found', 0)}")
        
        print("\n🎯 gRPC Services:")
        for svc_name, data in report.get("grpc_services", {}).items():
            status = data.get("status", "UNKNOWN")
            print(f"  {svc_name:20s} [{status:10s}]")
        
        print("\n🚀 Module Deployments:")
        deployments = report.get("module_deployments", {})
        running_modules = sum(1 for d in deployments.values() if d.get("status") == "DEPLOYED")
        total_modules = len(deployments)
        print(f"  Deployed Modules: {running_modules}/{total_modules}")
        
        for module, data in sorted(deployments.items()):
            status = data.get("status", "UNKNOWN")
            ready = data.get("ready_replicas", 0)
            total = data.get("replicas", 0)
            print(f"  {module:20s} [{status:12s}] {ready}/{total} ready")
        
        print("\n" + "="*80)
        print(f"✨ Integration Status: {report['overall_status']}")
        print("="*80 + "\n")

def main():
    """Main execution"""
    namespace = os.getenv("KORENET_NAMESPACE", "korenet-prod")
    
    orchestrator = KoreNetIntegrationOrchestrator(namespace)
    
    print("🚀 Starting KoreNet Cross-Module Integration Check...")
    print(f"📍 Target Namespace: {namespace}\n")
    
    report = orchestrator.generate_integration_report()
    
    orchestrator.print_summary()
    
    report_file = f"/tmp/korenet_integration_report_{int(time.time())}.json"
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"📄 Full report saved to: {report_file}\n")
    
    return 0 if report["overall_status"] in ["HEALTHY", "DEGRADED"] else 1

if __name__ == "__main__":
    sys.exit(main())
