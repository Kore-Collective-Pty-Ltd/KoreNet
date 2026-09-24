#!/usr/bin/env python3
"""
KoreNet Stripe Webhook Automation
Automatically registers Stripe webhook endpoints across environments
Integrates with Azure Key Vault for secret management
"""

import os
import sys
import json
import argparse
import logging
import requests
from typing import Dict, Optional, List
from azure.identity import ClientSecretCredential
from azure.keyvault.secrets import SecretClient

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class AzureKeyVaultClient:
    """Client for retrieving secrets from Azure Key Vault"""

    def __init__(self, vault_name: str):
        self.vault_name = vault_name
        self.vault_url = f"https://{vault_name}.vault.azure.net"
        self.client: Optional[SecretClient] = None

    def authenticate(self) -> bool:
        """Authenticate with Azure Key Vault using service principal"""
        try:
            client_id = os.environ.get("AZURE_CLIENT_ID")
            client_secret = os.environ.get("AZURE_CLIENT_SECRET")
            tenant_id = os.environ.get("AZURE_TENANT_ID")

            if not all([client_id, client_secret, tenant_id]):
                logger.error("Missing Azure credentials in environment variables")
                return False

            credential = ClientSecretCredential(
                tenant_id=tenant_id, client_id=client_id, client_secret=client_secret
            )

            self.client = SecretClient(vault_url=self.vault_url, credential=credential)
            logger.info(
                f"Successfully authenticated with Azure Key Vault: {self.vault_name}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to authenticate with Azure Key Vault: {e}")
            return False

    def get_secret(self, secret_name: str) -> Optional[str]:
        """Retrieve a secret from Azure Key Vault"""
        if not self.client:
            logger.error("Key Vault client not initialized")
            return None

        try:
            secret = self.client.get_secret(secret_name)
            logger.info(f"Retrieved secret: {secret_name}")
            return secret.value
        except Exception as e:
            logger.error(f"Failed to retrieve secret {secret_name}: {e}")
            return None


class StripeWebhookManager:
    """Manager for Stripe webhook operations"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.stripe.com/v1"
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        }

    def list_webhooks(self) -> List[Dict]:
        """List all existing webhook endpoints"""
        try:
            response = requests.get(
                f"{self.base_url}/webhook_endpoints", headers=self.headers
            )
            response.raise_for_status()
            return response.json().get("data", [])
        except Exception as e:
            logger.error(f"Failed to list webhooks: {e}")
            return []

    def create_webhook(
        self, endpoint_url: str, enabled_events: List[str]
    ) -> Optional[Dict]:
        """Create a new webhook endpoint"""
        try:
            data = {"url": endpoint_url, "enabled_events[]": enabled_events}

            response = requests.post(
                f"{self.base_url}/webhook_endpoints", headers=self.headers, data=data
            )
            response.raise_for_status()

            webhook = response.json()
            logger.info(f"Created webhook: {webhook['id']} -> {endpoint_url}")
            return webhook

        except Exception as e:
            logger.error(f"Failed to create webhook: {e}")
            return None

    def update_webhook(
        self, webhook_id: str, enabled_events: List[str]
    ) -> Optional[Dict]:
        """Update an existing webhook endpoint"""
        try:
            data = {"enabled_events[]": enabled_events}

            response = requests.post(
                f"{self.base_url}/webhook_endpoints/{webhook_id}",
                headers=self.headers,
                data=data,
            )
            response.raise_for_status()

            webhook = response.json()
            logger.info(f"Updated webhook: {webhook_id}")
            return webhook

        except Exception as e:
            logger.error(f"Failed to update webhook: {e}")
            return None

    def delete_webhook(self, webhook_id: str) -> bool:
        """Delete a webhook endpoint"""
        try:
            response = requests.delete(
                f"{self.base_url}/webhook_endpoints/{webhook_id}", headers=self.headers
            )
            response.raise_for_status()
            logger.info(f"Deleted webhook: {webhook_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete webhook: {e}")
            return False


def load_config(json_path: str) -> Dict:
    """Load Stripe configuration from JSON file"""
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load config from {json_path}: {e}")
        sys.exit(1)


def inject_webhooks(
    stripe_config: Dict, environment: str, dry_run: bool = False
) -> bool:
    """
    Register or update Stripe webhook endpoints for the given environment
    """
    env_config = stripe_config["stripe_korevault_integration"]["environments"].get(
        environment
    )
    if not env_config:
        logger.error(f"Environment '{environment}' not found in configuration")
        return False

    logger.info(f"[{environment.upper()}] Starting webhook injection...")

    kv_config = env_config.get("azure_keyvault", {})
    vault_name = kv_config.get("vault_name", "koreconfigsa")
    api_key_secret = kv_config.get("api_key_secret")

    kv_client = AzureKeyVaultClient(vault_name)
    if not kv_client.authenticate():
        logger.error(f"[{environment.upper()}] Failed to authenticate with Key Vault")
        return False

    api_key = kv_client.get_secret(api_key_secret)
    if not api_key:
        logger.error(f"[{environment.upper()}] Failed to retrieve Stripe API key")
        return False

    webhook_endpoint = env_config["endpoint"]
    enabled_events = env_config["enabled_events"]

    logger.info(f"[{environment.upper()}] Target endpoint: {webhook_endpoint}")
    logger.info(f"[{environment.upper()}] Enabled events: {len(enabled_events)}")

    if dry_run:
        logger.info(
            f"[{environment.upper()}] DRY RUN - Would register webhook at {webhook_endpoint}"
        )
        return True

    stripe_manager = StripeWebhookManager(api_key)

    existing_webhooks = stripe_manager.list_webhooks()
    existing_webhook = None

    for webhook in existing_webhooks:
        if webhook["url"] == webhook_endpoint:
            existing_webhook = webhook
            break

    if existing_webhook:
        logger.info(
            f"[{environment.upper()}] Webhook already exists: {existing_webhook['id']}"
        )
        logger.info(f"[{environment.upper()}] Updating webhook events...")
        result = stripe_manager.update_webhook(existing_webhook["id"], enabled_events)
    else:
        logger.info(f"[{environment.upper()}] Creating new webhook...")
        result = stripe_manager.create_webhook(webhook_endpoint, enabled_events)

    if result:
        logger.info(f"✅ [{environment.upper()}] Webhook configured successfully")
        logger.info(f"   Webhook ID: {result['id']}")
        logger.info(f"   Secret: whsec_... (starts with {result['secret'][:10]}...)")
        return True
    else:
        logger.error(f"❌ [{environment.upper()}] Failed to configure webhook")
        return False


def integrate_deployment_strategy(environment: str, deployment_config: Dict):
    """
    Integrate blue-green and canary deployment strategy
    This would be integrated with your CI/CD pipeline
    """
    strategy = deployment_config.get("strategy", "rolling")

    logger.info(f"[{environment.upper()}] Deployment strategy: {strategy}")

    if strategy == "blue-green-canary":
        canary_steps = deployment_config.get("canary_steps", [])
        logger.info(f"[{environment.upper()}] Canary rollout steps: {canary_steps}%")
        logger.info(
            f"[{environment.upper()}] Analysis interval: {deployment_config.get('canary_analysis_interval')}"
        )

        monitoring = deployment_config.get("monitoring", {})
        if monitoring.get("enabled"):
            logger.info(f"[{environment.upper()}] Monitoring enabled:")
            logger.info(
                f"   Error rate threshold: {monitoring.get('error_rate_threshold')*100}%"
            )
            logger.info(
                f"   P95 latency threshold: {monitoring.get('latency_p95_threshold')}ms"
            )

    logger.info(f"✅ [{environment.upper()}] Deployment strategy configured")


def run_pipeline(
    stripe_json_path: str,
    environments: Optional[List[str]] = None,
    dry_run: bool = False,
):
    """
    Run the complete webhook injection pipeline
    """
    logger.info("=" * 80)
    logger.info("Stripe Webhook Automation Pipeline")
    logger.info("=" * 80)

    stripe_config = load_config(stripe_json_path)

    available_environments = list(
        stripe_config["stripe_korevault_integration"]["environments"].keys()
    )
    target_environments = environments if environments else available_environments

    logger.info(f"Target environments: {', '.join(target_environments)}")

    if dry_run:
        logger.info("DRY RUN MODE - No actual changes will be made")

    deployment_config = stripe_config["stripe_korevault_integration"].get(
        "deployment", {}
    )

    results = {}
    for env in target_environments:
        if env not in available_environments:
            logger.warning(
                f"Environment '{env}' not found in configuration, skipping..."
            )
            continue

        success = inject_webhooks(stripe_config, env, dry_run)
        results[env] = success

        if success:
            integrate_deployment_strategy(env, deployment_config)

        logger.info("")

    logger.info("=" * 80)
    logger.info("Pipeline Results:")
    for env, success in results.items():
        status = "✅ SUCCESS" if success else "❌ FAILED"
        logger.info(f"  {env.upper()}: {status}")

    logger.info("=" * 80)

    if all(results.values()):
        logger.info("✅ All environments configured successfully!")
        return 0
    else:
        logger.error("❌ Some environments failed to configure")
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Inject Stripe webhooks into KoreVault DevOps pipeline"
    )
    parser.add_argument(
        "--config",
        default="stripe_korevault_integration.json",
        help="Path to Stripe-KoreVault JSON configuration file",
    )
    parser.add_argument(
        "--environments",
        nargs="+",
        help="Specific environments to configure (default: all)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in dry-run mode without making actual changes",
    )

    args = parser.parse_args()

    exit_code = run_pipeline(args.config, args.environments, args.dry_run)
    sys.exit(exit_code)
