#!/usr/bin/env python3
"""
Fix certificate authentication issues for KoreNet AKS cluster
Handles Azure service principal authentication and certificate deployment
"""

import os
import json
import subprocess
import sys
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class CertificateAuthenticationFixer:
    def __init__(self):
        self.vault_name = "korenet-kv"
        self.resource_group = "korenetprod"
        self.cluster_name = "akskoreneet"
        self.namespace = "korenet"

    def authenticate_azure(self):
        """Authenticate with Azure using service principal"""
        logger.info("🔐 AUTHENTICATING WITH AZURE")

        sp_json = os.environ.get("Azure_Service_Principal", "")
        if not sp_json:
            logger.error("❌ No Azure Service Principal found in environment")
            return False

        try:
            data = json.loads(sp_json)
            client_id = data.get("clientId") or data.get("appId")
            tenant_id = data.get("tenantId")
            client_secret = data.get("clientSecret") or data.get("password")
            subscription_id = data.get("subscriptionId")

            if not all([client_id, tenant_id, client_secret, subscription_id]):
                logger.error("❌ Missing required fields in service principal")
                return False

            subprocess.run(
                [
                    "az",
                    "login",
                    "--service-principal",
                    "-u",
                    client_id,
                    "-p",
                    client_secret,
                    "--tenant",
                    tenant_id,
                ],
                check=True,
                capture_output=True,
            )

            subprocess.run(
                ["az", "account", "set", "--subscription", subscription_id],
                check=True,
                capture_output=True,
            )

            logger.info("✅ Azure authentication successful")
            return True

        except json.JSONDecodeError as e:
            logger.error(f"❌ Error parsing service principal JSON: {e}")
            return False
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Azure authentication failed: {e}")
            return False
        except Exception as e:
            logger.error(f"❌ Unexpected error during authentication: {e}")
            return False

    def check_keyvault_certificates(self):
        """Check certificate status in Azure Key Vault"""
        logger.info("🔍 CHECKING AZURE KEY VAULT CERTIFICATES")

        try:
            result = subprocess.run(
                [
                    "az",
                    "keyvault",
                    "certificate",
                    "list",
                    "--vault-name",
                    self.vault_name,
                    "--query",
                    "[].{name:name,enabled:attributes.enabled,expires:attributes.expires}",
                    "-o",
                    "table",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            logger.info("📋 Certificate Status:")
            logger.info(result.stdout)
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to access Key Vault: {e}")
            logger.error(f"Error output: {e.stderr}")
            return False

    def get_aks_credentials(self):
        """Get AKS cluster credentials"""
        logger.info("🔗 GETTING AKS CLUSTER CREDENTIALS")

        try:
            subprocess.run(
                [
                    "az",
                    "aks",
                    "get-credentials",
                    "-g",
                    self.resource_group,
                    "-n",
                    self.cluster_name,
                    "--overwrite-existing",
                ],
                check=True,
                capture_output=True,
            )

            logger.info("✅ AKS credentials obtained successfully")
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to get AKS credentials: {e}")
            return False

    def test_kubectl_connectivity(self):
        """Test kubectl connectivity to the cluster"""
        logger.info("🧪 TESTING KUBECTL CONNECTIVITY")

        try:
            result = subprocess.run(
                ["kubectl", "get", "nodes"], capture_output=True, text=True, check=True
            )

            logger.info("✅ kubectl connectivity successful")
            logger.info("📋 Cluster nodes:")
            logger.info(result.stdout)

            result = subprocess.run(
                ["kubectl", "get", "namespace", self.namespace],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                logger.info(f"✅ Namespace {self.namespace} exists")
            else:
                logger.warning(f"⚠️ Namespace {self.namespace} does not exist")
                subprocess.run(
                    ["kubectl", "create", "namespace", self.namespace],
                    check=True,
                    capture_output=True,
                )
                logger.info(f"✅ Created namespace {self.namespace}")

            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ kubectl connectivity failed: {e}")
            logger.error(f"Error output: {e.stderr}")
            return False

    def check_tls_secrets(self):
        """Check current TLS secrets in the cluster"""
        logger.info("🔐 CHECKING TLS SECRETS")

        try:
            result = subprocess.run(
                [
                    "kubectl",
                    "get",
                    "secrets",
                    "-n",
                    self.namespace,
                    "--field-selector",
                    "type=kubernetes.io/tls",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            logger.info("📋 TLS Secrets:")
            logger.info(result.stdout)
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to check TLS secrets: {e}")
            return False

    def deploy_certificates_from_keyvault(self):
        """Deploy certificates from Azure Key Vault to Kubernetes"""
        logger.info("🚀 DEPLOYING CERTIFICATES FROM KEY VAULT")

        script_path = "Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh"

        if not os.path.exists(script_path):
            logger.error(f"❌ Certificate deployment script not found: {script_path}")
            return False

        try:
            env = os.environ.copy()
            env["TLS_PFX_PASSWORD"] = ""

            subprocess.run(
                [
                    "bash",
                    script_path,
                    self.vault_name,
                    "wildcardcloudcert2a355947-4abf-421a-88e0-80df83a72a94",
                    "korenetvipe7163959-e107-4c59-a9bb-34d9ee14705c",
                    "",
                    self.namespace,
                    "korenet-api-tls",
                    "paylockx-monitor-tls",
                ],
                check=True,
                env=env,
            )

            logger.info("✅ Certificates deployed successfully from Key Vault")
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Certificate deployment failed: {e}")
            return False

    def run_comprehensive_fix(self):
        """Run comprehensive certificate authentication fix"""
        logger.info("🔧 STARTING COMPREHENSIVE CERTIFICATE AUTHENTICATION FIX")
        logger.info("=" * 80)

        success_count = 0
        total_steps = 6

        if self.authenticate_azure():
            success_count += 1

        if self.check_keyvault_certificates():
            success_count += 1

        if self.get_aks_credentials():
            success_count += 1

        if self.test_kubectl_connectivity():
            success_count += 1

        if self.check_tls_secrets():
            success_count += 1

        if self.deploy_certificates_from_keyvault():
            success_count += 1

        logger.info("=" * 80)
        logger.info(
            f"📊 CERTIFICATE FIX SUMMARY: {success_count}/{total_steps} steps successful"
        )

        if success_count == total_steps:
            logger.info("✅ ALL CERTIFICATE AUTHENTICATION ISSUES FIXED")
            return True
        else:
            logger.warning(
                f"⚠️ PARTIAL SUCCESS: {total_steps - success_count} issues remain"
            )
            return False


def main():
    """Main execution function"""
    print("🔧 KORENET CERTIFICATE AUTHENTICATION FIXER")
    print("=" * 80)

    fixer = CertificateAuthenticationFixer()
    success = fixer.run_comprehensive_fix()

    if success:
        print("\n✅ Certificate authentication fix completed successfully!")
        print("🧪 You can now test kubectl commands and server-side operations.")
        return 0
    else:
        print("\n❌ Certificate authentication fix completed with issues.")
        print("🔍 Review the logs above for specific error details.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
