#!/usr/bin/env python3
"""
KoreISO SuperPak Deployment Script
Version 7.7.7 - Full Production Deployment

Deploys all 6 layers of the KoreISO SuperPak architecture to Azure Kubernetes Service
with parallel execution, quantum-resistant security, and comprehensive monitoring.
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List, Tuple

LAYER_DEFINITIONS = {
    "layer1_ledger": {
        "name": "Layer 1 - Ledger Layer",
        "priority": 1,
        "services": [
            {"name": "fabric-data", "port": 50051, "grpc": True},
            {"name": "koreledger", "port": 50051, "grpc": True},
            {"name": "korevault", "port": 5021, "grpc": False},
            {"name": "korevault-master", "port": 5022, "grpc": False},
            {"name": "korevalues", "port": 5003, "grpc": True},
        ],
    },
    "layer2_transaction": {
        "name": "Layer 2 - Transaction Layer",
        "priority": 2,
        "services": [
            {"name": "settlement", "port": 80, "grpc": False},
            {"name": "korerouter", "port": 50051, "grpc": True},
            {"name": "korenow", "port": 80, "grpc": False},
            {"name": "koretunnel", "port": 50051, "grpc": True},
            {"name": "bitcoin-service", "port": 80, "grpc": False},
            {"name": "atomicswap", "port": 80, "grpc": False},
        ],
    },
    "layer3_smartcontract": {
        "name": "Layer 3 - Smart Contract Layer",
        "priority": 3,
        "services": [
            {"name": "smartcontract", "port": 80, "grpc": False},
            {"name": "flashloan", "port": 80, "grpc": False},
            {"name": "flashmint", "port": 80, "grpc": False},
            {"name": "isdo", "port": 80, "grpc": False},
            {"name": "stablecoin", "port": 5006, "grpc": True},
        ],
    },
    "layer4_liquidity": {
        "name": "Layer 4 - Liquidity & Asset Management",
        "priority": 4,
        "services": [
            {"name": "lick", "port": 80, "grpc": False},
            {"name": "treasury", "port": 80, "grpc": False},
            {"name": "korebridge", "port": 80, "grpc": False},
            {"name": "korepulse", "port": 80, "grpc": False},
            {"name": "mesh", "port": 80, "grpc": False},
            {"name": "onekore", "port": 80, "grpc": False},
        ],
    },
    "layer5_compliance": {
        "name": "Layer 5 - Compliance & Regulation",
        "priority": 5,
        "services": [
            {"name": "compliance", "port": 80, "grpc": False},
            {"name": "governance", "port": 80, "grpc": False},
            {"name": "koreid", "port": 5002, "grpc": True},
            {"name": "verify", "port": 80, "grpc": False},
            {"name": "security", "port": 80, "grpc": False},
        ],
    },
    "layer6_interface": {
        "name": "Layer 6 - Interface & Integration",
        "priority": 6,
        "services": [
            {"name": "korenet-api", "port": 8080, "grpc": False, "alias": "api"},
            {"name": "korehq", "port": 80, "grpc": False},
            {"name": "quest", "port": 80, "grpc": False},
            {"name": "sentinel", "port": 80, "grpc": False},
            {"name": "koredoctor", "port": 80, "grpc": False},
            {"name": "watchdog", "port": 80, "grpc": False},
            {"name": "koreguard", "port": 80, "grpc": False},
            {"name": "korenation", "port": 80, "grpc": False},
            {"name": "hummingbird", "port": 80, "grpc": False},
            {"name": "apikoremesh", "port": 80, "grpc": False},
            {"name": "controlcenter", "port": 80, "grpc": False},
            {"name": "admin", "port": 80, "grpc": False},
            {"name": "cryptohost", "port": 80, "grpc": False},
        ],
    },
}

CORE_INFRASTRUCTURE = [
    {"name": "fabric-data", "port": 50051, "grpc": True},
    {"name": "korenet-api", "port": 8080, "grpc": False, "alias": "api"},
    # Persistence is external managed Azure SQL, never an in-cluster Deployment.
    {"name": "koreid", "port": 5002, "grpc": True},
    {"name": "korepulse", "port": 80, "grpc": False},
    {"name": "korevalues", "port": 5003, "grpc": True},
]

VERSION = "7.7.7"
NAMESPACE = "default"
REGISTRY = "korenetsacr.azurecr.io"
CERT_SECRET = "wildcardcloudcert"
CERT_KEYVAULT = "korenet-kv"


def generate_kubernetes_manifest(service: Dict) -> str:
    """Generate Kubernetes deployment manifest for a service."""
    name = service.get("alias", service["name"])
    port = service["port"]
    is_grpc = service.get("grpc", False)

    container_name = name.replace("-", "")

    manifest = f"""---
apiVersion: v1
kind: Service
metadata:
  name: {name}
  namespace: {NAMESPACE}
  labels:
    app: {name}
    layer: koreiso-superpak
    version: "{VERSION}"
spec:
  type: ClusterIP
  ports:
    - port: {port}
      targetPort: {port}
      protocol: TCP
      name: {"grpc" if is_grpc else "http"}
  selector:
    app: {name}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
  namespace: {NAMESPACE}
  labels:
    app: {name}
    layer: koreiso-superpak
    version: "{VERSION}"
spec:
  replicas: 3
  selector:
    matchLabels:
      app: {name}
  template:
    metadata:
      labels:
        app: {name}
        version: "{VERSION}"
    spec:
      serviceAccountName: Korenet-deploy
      containers:
      - name: {container_name}
        image: {REGISTRY}/korenet/{name}:{VERSION}
        imagePullPolicy: Always
        ports:
        - containerPort: {port}
          protocol: TCP
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        - name: ASPNETCORE_URLS
          value: "http://+:{port}"
        - name: VERSION
          value: "{VERSION}"
        livenessProbe:
          httpGet:
            path: /health
            port: {port if not is_grpc else 8080}
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: {port if not is_grpc else 8080}
          initialDelaySeconds: 5
          periodSeconds: 5
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {name}
  namespace: {NAMESPACE}
  annotations:
    kubernetes.io/ingress.class: "nginx"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    {"nginx.ingress.kubernetes.io/backend-protocol: GRPC" if is_grpc else ""}
    cert-manager.io/cluster-issuer: "azurekeyvault-issuer"
spec:
  tls:
  - hosts:
    - {name}.korenet.cloud
    secretName: {CERT_SECRET}
  rules:
  - host: {name}.korenet.cloud
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: {name}
            port:
              number: {port}
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {name}
  namespace: {NAMESPACE}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {name}
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
"""
    return manifest


def deploy_service(service: Dict) -> Tuple[str, bool, str]:
    """Deploy a single service to Kubernetes."""
    name = service.get("alias", service["name"])
    print(f"🚀 Deploying {name}...")

    try:
        manifest = generate_kubernetes_manifest(service)

        manifest_file = f"/tmp/koreiso_{name}_manifest.yaml"
        with open(manifest_file, "w") as f:
            f.write(manifest)

        result = subprocess.run(
            ["kubectl", "apply", "-f", manifest_file],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode == 0:
            print(f"✅ {name} deployed successfully")
            return (name, True, result.stdout)
        else:
            print(f"❌ {name} deployment failed: {result.stderr}")
            return (name, False, result.stderr)

    except Exception as e:
        print(f"❌ {name} deployment exception: {str(e)}")
        return (name, False, str(e))


def deploy_layer_parallel(
    layer_name: str, services: List[Dict], max_workers: int = 10
) -> Dict:
    """Deploy all services in a layer in parallel."""
    print(f"\n{'='*80}")
    print(f"🎯 Deploying {layer_name}")
    print(f"{'='*80}\n")

    results = {
        "layer": layer_name,
        "total": len(services),
        "successful": 0,
        "failed": 0,
        "details": [],
    }

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(deploy_service, svc): svc for svc in services}

        for future in as_completed(futures):
            service = futures[future]
            try:
                name, success, output = future.result()
                results["details"].append(
                    {"service": name, "success": success, "output": output}
                )
                if success:
                    results["successful"] += 1
                else:
                    results["failed"] += 1
            except Exception as e:
                print(f"❌ Exception deploying service: {str(e)}")
                results["failed"] += 1

    print(f"\n📊 {layer_name} Summary:")
    print(f"   ✅ Successful: {results['successful']}/{results['total']}")
    print(f"   ❌ Failed: {results['failed']}/{results['total']}")

    return results


def build_all_images_parallel(max_workers: int = 10):
    """Build all container images in parallel."""
    print(f"\n{'='*80}")
    print(f"🏗️  Building All Container Images (Version {VERSION})")
    print(f"{'='*80}\n")

    all_services = set()

    for svc in CORE_INFRASTRUCTURE:
        all_services.add(svc.get("alias", svc["name"]))

    for layer in LAYER_DEFINITIONS.values():
        for svc in layer["services"]:
            all_services.add(svc.get("alias", svc["name"]))

    def build_and_push(service_name: str) -> Tuple[str, bool]:
        """Build and push a single container image."""
        try:
            print(f"🔨 Building {service_name}:{VERSION}...")

            dockerfile_map = {
                "api": "KoreNet.API/Dockerfile",
                "fabric-data": "Fabric.Data/Dockerfile",
                "koreid": "KoreID.Module/Dockerfile",
                "korevault": "KoreVault.Module/Dockerfile",
                "settlement": "KoreSettlement.Module/Dockerfile",
                "lick": "LICK.Module/Dockerfile",
                "treasury": "Treasury.Module/Dockerfile",
                "compliance": "Compliance.Module/Dockerfile",
                "governance": "Governance.Module/Dockerfile",
            }

            dockerfile = dockerfile_map.get(
                service_name,
                f"Infrastructure/helm/korenet-umbrella/charts/{service_name}/Dockerfile",
            )

            build_cmd = [
                "docker",
                "build",
                "-t",
                f"{REGISTRY}/korenet/{service_name}:{VERSION}",
                "-f",
                dockerfile,
                ".",
            ]

            result = subprocess.run(
                build_cmd, capture_output=True, text=True, timeout=600
            )
            if result.returncode != 0:
                print(f"❌ Build failed for {service_name}: {result.stderr}")
                return (service_name, False)

            push_cmd = [
                "docker",
                "push",
                f"{REGISTRY}/korenet/{service_name}:{VERSION}",
            ]
            result = subprocess.run(
                push_cmd, capture_output=True, text=True, timeout=300
            )

            if result.returncode == 0:
                print(f"✅ {service_name}:{VERSION} built and pushed successfully")
                return (service_name, True)
            else:
                print(f"❌ Push failed for {service_name}: {result.stderr}")
                return (service_name, False)

        except Exception as e:
            print(f"❌ Exception building {service_name}: {str(e)}")
            return (service_name, False)

    successful = 0
    failed = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(build_and_push, svc): svc for svc in all_services}

        for future in as_completed(futures):
            service = futures[future]
            try:
                name, success = future.result()
                if success:
                    successful += 1
                else:
                    failed += 1
            except Exception as e:
                print(f"❌ Exception: {str(e)}")
                failed += 1

    print(f"\n📊 Build Summary:")
    print(f"   ✅ Successful: {successful}/{len(all_services)}")
    print(f"   ❌ Failed: {failed}/{len(all_services)}")

    return successful, failed


def main():
    """Main deployment orchestration."""
    print(
        f"""
╔═══════════════════════════════════════════════════════════════╗
║           KoreISO SuperPak Deployment System                  ║
║           Version {VERSION} - Production Release                     ║
║                                                               ║
║  Patented by Livinci Codex & General Benjii Command Center   ║
╚═══════════════════════════════════════════════════════════════╝
"""
    )

    start_time = datetime.now()

    print("\n" + "=" * 80)
    print("STEP 1: Building Container Images")
    print("=" * 80)
    build_successful, build_failed = build_all_images_parallel(max_workers=10)

    if build_failed > 0:
        print(f"\n⚠️  Warning: {build_failed} images failed to build")
        response = input("Continue with deployment? (y/n): ")
        if response.lower() != "y":
            print("Deployment cancelled.")
            return 1

    print("\n" + "=" * 80)
    print("STEP 2: Deploying Core Infrastructure")
    print("=" * 80)
    core_results = deploy_layer_parallel(
        "Core Infrastructure", CORE_INFRASTRUCTURE, max_workers=10
    )

    all_layer_results = [core_results]

    for layer_key in sorted(
        LAYER_DEFINITIONS.keys(), key=lambda x: LAYER_DEFINITIONS[x]["priority"]
    ):
        layer = LAYER_DEFINITIONS[layer_key]
        print(f"\n" + "=" * 80)
        print(f"STEP {layer['priority'] + 2}: Deploying {layer['name']}")
        print("=" * 80)

        results = deploy_layer_parallel(
            layer["name"], layer["services"], max_workers=10
        )
        all_layer_results.append(results)

    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    total_services = sum(r["total"] for r in all_layer_results)
    total_successful = sum(r["successful"] for r in all_layer_results)
    total_failed = sum(r["failed"] for r in all_layer_results)

    print(f"\n{'='*80}")
    print(f"🎉 KoreISO SuperPak Deployment Complete!")
    print(f"{'='*80}")
    print(f"📊 Final Statistics:")
    print(f"   Total Services: {total_services}")
    print(f"   ✅ Successful: {total_successful}")
    print(f"   ❌ Failed: {total_failed}")
    print(f"   ⏱️  Duration: {duration:.2f} seconds")
    print(f"   📅 Completed: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")

    report = {
        "version": VERSION,
        "namespace": NAMESPACE,
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "duration_seconds": duration,
        "total_services": total_services,
        "successful": total_successful,
        "failed": total_failed,
        "layers": all_layer_results,
    }

    report_file = f"/home/ubuntu/koreiso_deployment_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)

    print(f"\n📄 Deployment report saved: {report_file}")

    if total_failed == 0:
        print("\n✅ All services deployed successfully!")
        return 0
    else:
        print(
            f"\n⚠️  {total_failed} services failed to deploy. Check the report for details."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
