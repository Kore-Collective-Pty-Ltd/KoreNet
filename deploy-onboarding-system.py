#!/usr/bin/env python3
"""
Deploy the KoreNet user onboarding system with updated configurations
"""

import subprocess
import sys
import time


def run_command(cmd, description):
    """Run a shell command and return success status"""
    print(f"\n🔧 {description}")
    print(f"Command: {cmd}")

    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/korenet-enhanced",
        )

        if result.returncode == 0:
            print(f"✅ {description} - SUCCESS")
            if result.stdout:
                print(f"Output: {result.stdout}")
            return True
        else:
            print(f"❌ {description} - FAILED")
            print(f"Error: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ {description} - EXCEPTION: {e}")
        return False


def deploy_onboarding_system():
    """Deploy the complete user onboarding system"""
    print("🚀 Deploying KoreNet User Onboarding System")
    print("=" * 60)

    print("\n📦 Building Updated Docker Images")

    api_build = run_command(
        "docker build -t korenet/api:2.0.0 -f KoreNet.API/Dockerfile .",
        "Building KoreNet API 2.0.0 with Onboarding Controller",
    )

    fabric_build = run_command(
        "docker build -t korenet/fabric-data:2.0.0 -f Fabric.Data/Dockerfile .",
        "Building Fabric Data 2.0.0 with GetUserByUsername service",
    )

    common_build = run_command(
        "docker build -t korenet/common-fabric:2.0.0 -f Common.Fabric/Dockerfile .",
        "Building Common Fabric 2.0.0 with enhanced signature validation",
    )

    if not all([api_build, fabric_build, common_build]):
        print("\n❌ Docker build failed. Cannot proceed with deployment.")
        return False

    print("\n⚙️ Updating Helm Configuration")

    helm_update = run_command(
        """
        cd Infrastructure/helm/korenet-umbrella && \
        sed -i 's/tag: "1.0.1"/tag: "2.0.0"/g' values.yaml && \
        sed -i 's/fabric-data.*tag: "1.0.1"/fabric-data\n    tag: "2.0.0"/g' values.yaml
        """,
        "Updating Helm values with new image tags",
    )

    print("\n🚀 Deploying Updated Helm Chart")

    helm_deploy = run_command(
        "cd Infrastructure && ./helm/deploy-umbrella.sh",
        "Deploying KoreNet umbrella chart with onboarding system",
    )

    if helm_deploy:
        print("\n⏳ Waiting for pods to be ready...")
        time.sleep(30)

        pod_status = run_command("kubectl get pods -n korenet", "Checking pod status")

        service_status = run_command(
            "kubectl get services -n korenet", "Checking service status"
        )

        ingress_status = run_command(
            "kubectl get ingress -n korenet", "Checking ingress status"
        )

        return True
    else:
        print("\n❌ Helm deployment failed")
        return False


def test_deployment():
    """Test the deployed onboarding system"""
    print("\n🧪 Testing Deployed Onboarding System")
    print("=" * 60)

    print("⏳ Waiting for services to be ready...")
    time.sleep(60)

    test_result = run_command(
        "python3 test-onboarding-system.py", "Testing user onboarding endpoints"
    )

    return test_result


if __name__ == "__main__":
    print("🔐 KoreNet User Onboarding System Deployment")
    print("=" * 60)

    deploy_success = deploy_onboarding_system()

    if deploy_success:
        print("\n✅ Deployment completed successfully!")

        test_success = test_deployment()

        if test_success:
            print("\n🎉 User onboarding system is fully operational!")
            print("\nAvailable endpoints:")
            print("- POST /api/onboarding/register - User registration")
            print("- POST /api/onboarding/approve-user - Admin approval")
            print(
                "- POST /api/onboarding/generate-signing-certificate - Certificate generation"
            )
            print("- POST /api/onboarding/sign-payload - Payload signing")
            print("\nDomains supported:")
            print("- @korenet.cloud (standard users)")
            print("- @korenet.vip (VIP users with vault access)")
        else:
            print("\n⚠️ Deployment successful but tests failed")
            print("Check the logs above for details")
    else:
        print("\n❌ Deployment failed")
        print("Check the logs above for details")

    exit(0 if deploy_success else 1)
