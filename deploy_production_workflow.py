#!/usr/bin/env python3
"""
KoreNet Production Deployment Script
Deploy comprehensive workflow orchestrator to production environment
Version: 7.7.7
"""

import os
import subprocess
import sys
import json
import time
import logging
from datetime import datetime, timezone
from pathlib import Path

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ProductionDeployer:
    """Production deployment orchestrator"""

    def __init__(self):
        self.project_root = Path(__file__).parent
        self.k8s_manifests_path = (
            self.project_root / "manifests" / "modules" / "workflow-orchestrator"
        )
        self.service_path = self.project_root / "src" / "services" / "workflow"
        self.docker_registry = "korenetsacr.azurecr.io"
        self.image_name = "korenet/workflow-orchestrator"
        self.image_tag = "7.7.7"

    def check_prerequisites(self):
        """Check deployment prerequisites"""
        logger.info("🔍 Checking deployment prerequisites...")

        # Check Docker
        try:
            result = subprocess.run(
                ["docker", "--version"], capture_output=True, text=True
            )
            if result.returncode == 0:
                logger.info(f"✅ Docker available: {result.stdout.strip()}")
            else:
                raise Exception("Docker not available")
        except Exception as e:
            logger.error(f"❌ Docker check failed: {str(e)}")
            return False

        # Check kubectl
        try:
            result = subprocess.run(
                ["kubectl", "version", "--client"], capture_output=True, text=True
            )
            if result.returncode == 0:
                logger.info("✅ kubectl available")
            else:
                raise Exception("kubectl not available")
        except Exception as e:
            logger.error(f"❌ kubectl check failed: {str(e)}")
            return False

        # Check Azure CLI
        try:
            result = subprocess.run(["az", "version"], capture_output=True, text=True)
            if result.returncode == 0:
                logger.info("✅ Azure CLI available")
            else:
                logger.warning(
                    "⚠️ Azure CLI not available - manual registry login required"
                )
        except Exception as e:
            logger.warning(f"⚠️ Azure CLI check failed: {str(e)}")

        # Check Kubernetes cluster connectivity
        try:
            result = subprocess.run(
                ["kubectl", "cluster-info"], capture_output=True, text=True
            )
            if result.returncode == 0:
                logger.info("✅ Kubernetes cluster accessible")
            else:
                logger.error("❌ Kubernetes cluster not accessible")
                return False
        except Exception as e:
            logger.error(f"❌ Kubernetes connectivity check failed: {str(e)}")
            return False

        return True

    def build_docker_image(self):
        """Build Docker image for workflow orchestrator"""
        logger.info("🏗️ Building Docker image...")

        try:
            # Change to service directory
            os.chdir(self.service_path)

            # Build image
            build_command = [
                "docker",
                "build",
                "-t",
                f"{self.docker_registry}/{self.image_name}:{self.image_tag}",
                "-t",
                f"{self.docker_registry}/{self.image_name}:latest",
                ".",
            ]

            result = subprocess.run(build_command, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info("✅ Docker image built successfully")
                return True
            else:
                logger.error(f"❌ Docker build failed: {result.stderr}")
                return False

        except Exception as e:
            logger.error(f"❌ Docker build error: {str(e)}")
            return False
        finally:
            os.chdir(self.project_root)

    def push_docker_image(self):
        """Push Docker image to registry"""
        logger.info("📤 Pushing Docker image to registry...")

        try:
            # Login to Azure Container Registry
            login_command = ["az", "acr", "login", "--name", "korenetsacr"]
            result = subprocess.run(login_command, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info("✅ Logged into Azure Container Registry")
            else:
                logger.warning("⚠️ ACR login failed - trying manual docker login")
                # Manual login fallback
                manual_login = ["docker", "login", self.docker_registry]
                subprocess.run(manual_login)

            # Push versioned tag
            push_command = [
                "docker",
                "push",
                f"{self.docker_registry}/{self.image_name}:{self.image_tag}",
            ]
            result = subprocess.run(push_command, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info(f"✅ Pushed image with tag: {self.image_tag}")
            else:
                logger.error(f"❌ Push failed: {result.stderr}")
                return False

            # Push latest tag
            push_latest_command = [
                "docker",
                "push",
                f"{self.docker_registry}/{self.image_name}:latest",
            ]
            result = subprocess.run(push_latest_command, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info("✅ Pushed image with tag: latest")
                return True
            else:
                logger.error(f"❌ Push latest failed: {result.stderr}")
                return False

        except Exception as e:
            logger.error(f"❌ Docker push error: {str(e)}")
            return False

    def deploy_to_kubernetes(self):
        """Deploy to Kubernetes cluster"""
        logger.info("🚀 Deploying to Kubernetes...")

        try:
            # Apply ConfigMap first
            configmap_file = self.k8s_manifests_path / "configmap.yaml"
            if configmap_file.exists():
                result = subprocess.run(
                    ["kubectl", "apply", "-f", str(configmap_file)],
                    capture_output=True,
                    text=True,
                )
                if result.returncode == 0:
                    logger.info("✅ ConfigMap applied successfully")
                else:
                    logger.error(f"❌ ConfigMap deployment failed: {result.stderr}")
                    return False

            # Apply Service
            service_file = self.k8s_manifests_path / "service.yaml"
            if service_file.exists():
                result = subprocess.run(
                    ["kubectl", "apply", "-f", str(service_file)],
                    capture_output=True,
                    text=True,
                )
                if result.returncode == 0:
                    logger.info("✅ Service applied successfully")
                else:
                    logger.error(f"❌ Service deployment failed: {result.stderr}")
                    return False

            # Apply Deployment
            deployment_file = self.k8s_manifests_path / "deployment.yaml"
            if deployment_file.exists():
                result = subprocess.run(
                    ["kubectl", "apply", "-f", str(deployment_file)],
                    capture_output=True,
                    text=True,
                )
                if result.returncode == 0:
                    logger.info("✅ Deployment applied successfully")
                else:
                    logger.error(f"❌ Deployment failed: {result.stderr}")
                    return False

            # Wait for deployment to be ready
            logger.info("⏳ Waiting for deployment to be ready...")
            wait_command = [
                "kubectl",
                "rollout",
                "status",
                "deployment/workflow-orchestrator",
                "--timeout=300s",
            ]
            result = subprocess.run(wait_command, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info("✅ Deployment is ready")
                return True
            else:
                logger.error(f"❌ Deployment readiness check failed: {result.stderr}")
                return False

        except Exception as e:
            logger.error(f"❌ Kubernetes deployment error: {str(e)}")
            return False

    def verify_deployment(self):
        """Verify deployment is working correctly"""
        logger.info("🔍 Verifying deployment...")

        try:
            # Check pod status
            result = subprocess.run(
                ["kubectl", "get", "pods", "-l", "app=workflow-orchestrator"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                logger.info("📊 Pod status:")
                logger.info(result.stdout)

            # Check service status
            result = subprocess.run(
                ["kubectl", "get", "svc", "workflow-orchestrator-service"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                logger.info("🌐 Service status:")
                logger.info(result.stdout)

            # Test health endpoint (if accessible)
            try:
                # Port forward for health check
                logger.info("🏥 Testing health endpoint...")
                port_forward = subprocess.Popen(
                    [
                        "kubectl",
                        "port-forward",
                        "svc/workflow-orchestrator-service",
                        "8080:80",
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

                # Wait a moment for port forwarding to establish
                time.sleep(5)

                # Test health endpoint
                import requests

                try:
                    response = requests.get("http://api.korenet.cloud/health", timeout=10)
                    if response.status_code == 200:
                        health_data = response.json()
                        logger.info("✅ Health check passed")
                        logger.info(f"   Service version: {health_data.get('version')}")
                        logger.info(f"   Status: {health_data.get('status')}")
                    else:
                        logger.warning(
                            f"⚠️ Health check returned status: {response.status_code}"
                        )
                except requests.RequestException:
                    logger.warning("⚠️ Could not reach health endpoint")

                # Cleanup port forward
                port_forward.terminate()
                port_forward.wait()

            except Exception as e:
                logger.warning(f"⚠️ Health check skipped: {str(e)}")

            return True

        except Exception as e:
            logger.error(f"❌ Deployment verification error: {str(e)}")
            return False

    def generate_deployment_summary(self, success: bool):
        """Generate deployment summary"""
        timestamp = datetime.now(timezone.utc).isoformat()

        summary = {
            "deployment_info": {
                "timestamp": timestamp,
                "version": self.image_tag,
                "image": f"{self.docker_registry}/{self.image_name}:{self.image_tag}",
                "success": success,
            },
            "deployment_components": {
                "docker_image": f"{self.docker_registry}/{self.image_name}:{self.image_tag}",
                "kubernetes_namespace": "default",
                "service_name": "workflow-orchestrator-service",
                "deployment_name": "workflow-orchestrator",
                "configmap_name": "workflow-orchestrator-config",
            },
            "endpoints": {
                "health_check": "/health",
                "api_docs": "/docs",
                "workflow_execution": "/workflow/execute",
                "workflow_status": "/workflow/{workflow_id}/status",
            },
        }

        # Save summary
        summary_filename = f"production_deployment_summary_{int(time.time())}.json"
        with open(summary_filename, "w") as f:
            json.dump(summary, f, indent=2)

        logger.info(f"📄 Deployment summary saved to: {summary_filename}")
        return summary


def main():
    """Main deployment orchestration"""
    logger.info("🏭 Starting KoreNet Production Deployment")
    logger.info("=" * 80)

    deployer = ProductionDeployer()

    try:
        # Step 1: Check prerequisites
        if not deployer.check_prerequisites():
            logger.error("❌ Prerequisites check failed")
            sys.exit(1)

        # Step 2: Build Docker image
        if not deployer.build_docker_image():
            logger.error("❌ Docker image build failed")
            sys.exit(1)

        # Step 3: Push Docker image
        if not deployer.push_docker_image():
            logger.error("❌ Docker image push failed")
            sys.exit(1)

        # Step 4: Deploy to Kubernetes
        if not deployer.deploy_to_kubernetes():
            logger.error("❌ Kubernetes deployment failed")
            sys.exit(1)

        # Step 5: Verify deployment
        if not deployer.verify_deployment():
            logger.warning("⚠️ Deployment verification had issues")

        # Step 6: Generate summary
        summary = deployer.generate_deployment_summary(True)

        logger.info("🎉 PRODUCTION DEPLOYMENT COMPLETED SUCCESSFULLY!")
        logger.info("=" * 80)
        logger.info("🚀 KoreNet Workflow Orchestrator is now live in production")
        logger.info(f"📦 Image: {summary['deployment_components']['docker_image']}")
        logger.info(f"🌐 Service: {summary['deployment_components']['service_name']}")
        logger.info("📊 Use 'kubectl get pods -l app=workflow-orchestrator' to monitor")

        return 0

    except KeyboardInterrupt:
        logger.info("🛑 Deployment interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"💥 Deployment failed: {str(e)}")
        deployer.generate_deployment_summary(False)
        return 1


if __name__ == "__main__":
    sys.exit(main())
