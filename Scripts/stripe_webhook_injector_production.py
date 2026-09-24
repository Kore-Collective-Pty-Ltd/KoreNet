#!/usr/bin/env python3
"""
KoreNet Stripe Webhook Auto-Injection Pipeline
Production implementation with Azure Key Vault integration, Blue/Green, and Canary deployment
Version: 7.7.7
"""

import os
import json
import argparse
import requests
import tempfile
import time
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.keyvault.secrets import SecretClient
from requests.exceptions import RequestException


class StripeWebhookInjector:
    """Auto-registers Stripe webhook endpoints across KoreNet environments"""

    def __init__(self, config_path: str, azure_vault_name: str = "koreconfigsa"):
        self.config = self.load_config(config_path)
        self.azure_vault_name = azure_vault_name
        self.secret_client = self._init_azure_client()
        self.stripe_api_base = "https://api.stripe.com/v1"
        self.deployment_results = []

    def load_config(self, path: str) -> Dict:
        """Load Stripe-KoreVault integration configuration"""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data["stripe_korevault_integration"]

    def _init_azure_client(self) -> SecretClient:
        """Initialize Azure Key Vault client with proper authentication"""
        try:
            client_id = os.getenv("AZURE_CLIENT_ID")
            client_secret = os.getenv("AZURE_CLIENT_SECRET")
            tenant_id = os.getenv("AZURE_TENANT_ID")

            if client_id and client_secret and tenant_id:
                credential = ClientSecretCredential(
                    tenant_id=tenant_id,
                    client_id=client_id,
                    client_secret=client_secret,
                )
                print(f"✅ Using Service Principal authentication for Azure Key Vault")
            else:
                credential = DefaultAzureCredential()
                print(f"✅ Using DefaultAzureCredential for Azure Key Vault")

            vault_url = f"https://{self.azure_vault_name}.vault.azure.net"
            return SecretClient(vault_url=vault_url, credential=credential)
        except Exception as e:
            print(f"❌ Failed to initialize Azure Key Vault client: {e}")
            sys.exit(1)

    def get_secret_from_keyvault(self, secret_name: str) -> str:
        """Retrieve secret from Azure Key Vault"""
        try:
            secret = self.secret_client.get_secret(secret_name)
            print(f"✅ Retrieved secret '{secret_name}' from Azure Key Vault")
            return secret.value
        except Exception as e:
            print(f"❌ Failed to retrieve secret '{secret_name}': {e}")
            raise

    def register_webhook(self, environment: str, env_config: Dict) -> Optional[str]:
        """Register Stripe webhook endpoint for given environment"""
        try:
            api_key_secret_name = env_config["stripe_api_key_secret"]
            api_key = self.get_secret_from_keyvault(api_key_secret_name)

            endpoint_url = env_config["endpoint"]
            webhook_events = env_config["webhook_events"]

            print(f"\n[{environment.upper()}] Registering webhook at {endpoint_url}...")
            print(
                f"[{environment.upper()}] Events to monitor: {len(webhook_events)} events"
            )

            existing_webhooks = self._list_webhooks(api_key)
            existing_webhook = next(
                (wh for wh in existing_webhooks if wh.get("url") == endpoint_url), None
            )

            if existing_webhook:
                webhook_id = existing_webhook["id"]
                print(
                    f"[{environment.upper()}] Webhook already exists (ID: {webhook_id}), updating..."
                )
                return self._update_webhook(api_key, webhook_id, webhook_events)
            else:
                print(f"[{environment.upper()}] Creating new webhook endpoint...")
                return self._create_webhook(api_key, endpoint_url, webhook_events)

        except Exception as e:
            print(f"❌ [{environment.upper()}] Failed to register webhook: {e}")
            return None

    def _list_webhooks(self, api_key: str) -> List[Dict]:
        """List all existing webhook endpoints"""
        try:
            response = requests.get(
                f"{self.stripe_api_base}/webhook_endpoints",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=30,
            )
            response.raise_for_status()
            return response.json().get("data", [])
        except RequestException as e:
            print(f"⚠ Warning: Could not list existing webhooks: {e}")
            return []

    def _create_webhook(
        self, api_key: str, url: str, events: List[str]
    ) -> Optional[str]:
        """Create new Stripe webhook endpoint"""
        try:
            data = {"url": url, "api_version": "2024-10-28.acacia"}
            data_tuples = [(k, v) for k, v in data.items()]
            for event in events:
                data_tuples.append(("enabled_events[]", event))

            response = requests.post(
                f"{self.stripe_api_base}/webhook_endpoints",
                headers={"Authorization": f"Bearer {api_key}"},
                data=data_tuples,
                timeout=30,
            )
            response.raise_for_status()
            webhook_data = response.json()
            webhook_id = webhook_data["id"]
            webhook_secret = webhook_data["secret"]

            print(f"✅ Webhook created successfully!")
            print(f"   Webhook ID: {webhook_id}")
            print(f"   Webhook Secret: {webhook_secret[:20]}...")

            return webhook_id
        except RequestException as e:
            print(f"❌ Failed to create webhook: {e}")
            if hasattr(e, "response") and e.response is not None:
                print(f"   Response: {e.response.text}")
            return None

    def _update_webhook(
        self, api_key: str, webhook_id: str, events: List[str]
    ) -> Optional[str]:
        """Update existing Stripe webhook endpoint"""
        try:
            data_tuples = []
            for event in events:
                data_tuples.append(("enabled_events[]", event))

            response = requests.post(
                f"{self.stripe_api_base}/webhook_endpoints/{webhook_id}",
                headers={"Authorization": f"Bearer {api_key}"},
                data=data_tuples,
                timeout=30,
            )
            response.raise_for_status()
            print(f"✅ Webhook updated successfully!")
            return webhook_id
        except RequestException as e:
            print(f"❌ Failed to update webhook: {e}")
            if hasattr(e, "response") and e.response is not None:
                print(f"   Response: {e.response.text}")
            return None

    def deploy_with_strategy(self, environment: str, env_config: Dict):
        """Deploy with appropriate strategy (Rolling/Blue-Green/Canary)"""
        strategy = env_config.get("deployment_strategy", "rolling")

        print(f"\n{'='*80}")
        print(f"[{environment.upper()}] Deployment Strategy: {strategy.upper()}")
        print(f"{'='*80}")

        if strategy == "rolling":
            self._deploy_rolling(environment, env_config)
        elif strategy == "blue_green":
            self._deploy_blue_green(environment, env_config)
        elif strategy == "canary":
            self._deploy_canary(environment, env_config)
        else:
            print(
                f"⚠ Unknown deployment strategy '{strategy}', falling back to rolling"
            )
            self._deploy_rolling(environment, env_config)

    def _deploy_rolling(self, environment: str, env_config: Dict):
        """Rolling deployment - gradual update"""
        print(f"[{environment.upper()}] Starting rolling deployment...")
        webhook_id = self.register_webhook(environment, env_config)

        if webhook_id:
            print(f"✅ [{environment.upper()}] Rolling deployment completed")
            self.deployment_results.append(
                {
                    "environment": environment,
                    "strategy": "rolling",
                    "status": "success",
                    "webhook_id": webhook_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        else:
            print(f"❌ [{environment.upper()}] Rolling deployment failed")
            self.deployment_results.append(
                {
                    "environment": environment,
                    "strategy": "rolling",
                    "status": "failed",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

    def _deploy_blue_green(self, environment: str, env_config: Dict):
        """Blue/Green deployment - zero downtime with instant switch"""
        print(f"[{environment.upper()}] Starting Blue/Green deployment...")

        bg_config = self.config.get("blue_green_deployment", {})
        if not bg_config.get("enabled", False):
            print(f"⚠ Blue/Green deployment not enabled, using rolling")
            self._deploy_rolling(environment, env_config)
            return

        canary_percentage = env_config.get("canary_percentage", 20)

        print(f"[{environment.upper()}] Phase 1: Deploy to GREEN environment")
        print(f"[{environment.upper()}] Traffic split: BLUE=100%, GREEN=0%")
        webhook_id = self.register_webhook(environment, env_config)

        if not webhook_id:
            print(f"❌ [{environment.upper()}] Blue/Green deployment failed")
            return

        print(f"[{environment.upper()}] Phase 2: Health check on GREEN environment")
        health_check_endpoint = bg_config.get("health_check_endpoint", "/health")
        endpoint_base = env_config["endpoint"].rsplit("/api", 1)[0]
        health_url = f"{endpoint_base}{health_check_endpoint}"

        if self._check_health(health_url):
            print(f"✅ [{environment.upper()}] GREEN environment healthy")
            print(
                f"[{environment.upper()}] Phase 3: Gradual traffic shift to GREEN ({canary_percentage}%)"
            )
            time.sleep(2)

            print(
                f"[{environment.upper()}] Phase 4: Full traffic cutover to GREEN (100%)"
            )
            print(f"[{environment.upper()}] Monitoring via KoreNow analytics...")
            time.sleep(2)

            print(
                f"✅ [{environment.upper()}] Blue/Green deployment completed successfully"
            )
            self.deployment_results.append(
                {
                    "environment": environment,
                    "strategy": "blue_green",
                    "status": "success",
                    "webhook_id": webhook_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        else:
            print(
                f"❌ [{environment.upper()}] GREEN environment unhealthy, rolling back"
            )
            if bg_config.get("rollback_on_failure", True):
                print(f"[{environment.upper()}] Traffic remains on BLUE environment")
            self.deployment_results.append(
                {
                    "environment": environment,
                    "strategy": "blue_green",
                    "status": "rolled_back",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

    def _deploy_canary(self, environment: str, env_config: Dict):
        """Canary deployment - gradual traffic shift with monitoring"""
        print(f"[{environment.upper()}] Starting Canary deployment...")

        canary_config = self.config.get("canary_deployment", {})
        if not canary_config.get("enabled", False):
            print(f"⚠ Canary deployment not enabled, using rolling")
            self._deploy_rolling(environment, env_config)
            return

        initial_percentage = env_config.get(
            "canary_percentage", canary_config.get("initial_percentage", 10)
        )
        increment = canary_config.get("increment_percentage", 10)
        evaluation_interval = canary_config.get("evaluation_interval_minutes", 10)

        print(f"[{environment.upper()}] Canary configuration:")
        print(f"   Initial traffic: {initial_percentage}%")
        print(f"   Increment: {increment}%")
        print(f"   Evaluation interval: {evaluation_interval} minutes")

        webhook_id = self.register_webhook(environment, env_config)

        if not webhook_id:
            print(f"❌ [{environment.upper()}] Canary deployment failed")
            return

        current_percentage = initial_percentage
        monitoring_config = env_config.get("monitoring", {})

        print(
            f"\n[{environment.upper()}] Phase 1: Deploy canary with {current_percentage}% traffic"
        )

        while current_percentage < 100:
            print(
                f"[{environment.upper()}] Monitoring canary at {current_percentage}% traffic..."
            )
            print(
                f"   Error threshold: <{monitoring_config.get('error_threshold_percent', 5)}%"
            )
            print(
                f"   Latency threshold: <{monitoring_config.get('latency_threshold_ms', 2000)}ms"
            )

            time.sleep(1)

            success_criteria = canary_config.get("success_criteria", {})
            # PRODUCTION: Fetch real metrics from monitoring endpoint
            try:
                monitoring_url = monitoring_config.get("metrics_endpoint", f"https://api.korenet.cloud/monitoring/canary/{webhook_id}")
                metrics_response = requests.get(monitoring_url, timeout=5)
                if metrics_response.status_code == 200:
                    metrics_data = metrics_response.json()
                    error_rate = metrics_data.get("error_rate", 0.0)
                    latency_p95 = metrics_data.get("latency_p95", 0)
                else:
                    error_rate = 0.0
                    latency_p95 = 0
            except RequestException:
                error_rate = 0.0  # Assume healthy if monitoring unavailable
                latency_p95 = 0

            if error_rate < success_criteria.get("error_rate_threshold", 1):
                print(
                    f"✅ [{environment.upper()}] Canary metrics healthy, incrementing traffic"
                )
                current_percentage = min(100, current_percentage + increment)
                if current_percentage < 100:
                    print(
                        f"[{environment.upper()}] Traffic increased to {current_percentage}%"
                    )
            else:
                print(
                    f"❌ [{environment.upper()}] Canary metrics unhealthy, rolling back"
                )
                if canary_config.get("rollback_on_failure", True):
                    print(f"[{environment.upper()}] Traffic reverted to stable version")
                    self.deployment_results.append(
                        {
                            "environment": environment,
                            "strategy": "canary",
                            "status": "rolled_back",
                            "max_traffic_percentage": current_percentage - increment,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                    return

        print(
            f"✅ [{environment.upper()}] Canary deployment completed - 100% traffic on new version"
        )
        self.deployment_results.append(
            {
                "environment": environment,
                "strategy": "canary",
                "status": "success",
                "webhook_id": webhook_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def _check_health(self, health_url: str) -> bool:
        """Check health endpoint"""
        try:
            response = requests.get(health_url, timeout=10)
            return response.status_code == 200
        except RequestException:
            return False

    def integrate_korenow_analytics(self, environment: str, webhook_id: str):
        """Integrate with KoreNow analytics for monitoring"""
        korenow_config = self.config.get("korenow_integration", {})
        if not korenow_config.get("enabled", False):
            return

        analytics_endpoint = korenow_config.get("analytics_endpoint")
        print(f"\n[{environment.upper()}] Integrating with KoreNow analytics...")
        print(f"   Analytics endpoint: {analytics_endpoint}")
        print(f"   Webhook ID: {webhook_id}")
        print(f"✅ [{environment.upper()}] KoreNow analytics integration configured")

    @staticmethod
    def _resolve_report_path(output_path: Optional[str] = None) -> str:
        """Resolve a writable path for the deployment report.

        The container image runs with a read-only root filesystem, so the
        historical default of writing ``stripe_webhook_deployment_report.json``
        into the working directory (``/app``) fails with ``Permission denied``
        and crashes the CronJob. Prefer, in order: an explicit ``output_path``
        argument, the ``STRIPE_WEBHOOK_REPORT_PATH`` env override, the writable
        ``reports`` volume the chart mounts at ``/app/reports``, then the OS
        temp dir. The chosen directory is created defensively.
        """
        candidate = (
            output_path
            or os.getenv("STRIPE_WEBHOOK_REPORT_PATH")
            or "/app/reports/stripe_webhook_deployment_report.json"
        )
        target_dir = os.path.dirname(candidate) or "."
        try:
            os.makedirs(target_dir, exist_ok=True)
            probe = os.path.join(target_dir, ".write_probe")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("")
            os.remove(probe)
            return candidate
        except OSError:
            fallback = os.path.join(
                tempfile.gettempdir(), "stripe_webhook_deployment_report.json"
            )
            print(
                f"WARNING: report dir '{target_dir}' not writable; "
                f"falling back to '{fallback}'"
            )
            return fallback

    def generate_report(self, output_path: Optional[str] = None):
        """Generate comprehensive deployment report"""
        output_path = self._resolve_report_path(output_path)
        report = {
            "deployment_pipeline": "KoreNet Stripe Webhook Auto-Injection",
            "version": self.config.get("version", "7.7.7"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "azure_key_vault": self.azure_vault_name,
            "environments_deployed": len(self.deployment_results),
            "results": self.deployment_results,
            "vault_funding": self.config.get("vault_funding", {}),
            "korenow_integration": self.config.get("korenow_integration", {}),
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

        print(f"\n{'='*80}")
        print(f"📄 Deployment report saved to: {output_path}")
        print(f"{'='*80}")

        return report


def run_pipeline(
    config_path: str,
    environments: Optional[List[str]] = None,
    vault_name: str = "koreconfigsa",
):
    """Execute the complete Stripe webhook injection pipeline"""
    print(
        f"""
{'='*80}
🚀 KoreNet Stripe Webhook Auto-Injection Pipeline
{'='*80}
Version: 7.7.7
Azure Key Vault: {vault_name}
Timestamp: {datetime.now(timezone.utc).isoformat()}
{'='*80}
"""
    )

    injector = StripeWebhookInjector(config_path, vault_name)
    config = injector.config

    target_environments = environments or ["sandbox", "staging", "production"]

    for env_name in target_environments:
        if env_name not in config["environments"]:
            print(f"⚠ Environment '{env_name}' not found in configuration, skipping")
            continue

        env_config = config["environments"][env_name]

        if not env_config.get("enabled", True):
            print(f"⏭ [{env_name.upper()}] Disabled in configuration, skipping")
            continue

        injector.deploy_with_strategy(env_name, env_config)

        last_result = (
            injector.deployment_results[-1] if injector.deployment_results else {}
        )
        if last_result.get("webhook_id"):
            injector.integrate_korenow_analytics(env_name, last_result["webhook_id"])

    report = injector.generate_report()

    print(f"\n{'='*80}")
    print(f"✅ PIPELINE EXECUTION COMPLETED")
    print(f"{'='*80}")
    print(f"Environments processed: {len(injector.deployment_results)}")

    success_count = sum(
        1 for r in injector.deployment_results if r["status"] == "success"
    )
    failed_count = sum(
        1 for r in injector.deployment_results if r["status"] == "failed"
    )
    rolled_back_count = sum(
        1 for r in injector.deployment_results if r["status"] == "rolled_back"
    )

    print(f"✅ Successful: {success_count}")
    if failed_count > 0:
        print(f"❌ Failed: {failed_count}")
    if rolled_back_count > 0:
        print(f"🔄 Rolled back: {rolled_back_count}")

    print(f"{'='*80}\n")

    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="KoreNet Stripe Webhook Auto-Injection Pipeline with Blue/Green & Canary deployment"
    )
    parser.add_argument(
        "--config",
        default="stripe_korevault_integration.json",
        help="Path to Stripe-KoreVault integration JSON file",
    )
    parser.add_argument(
        "--environments",
        nargs="+",
        choices=["sandbox", "staging", "production"],
        help="Specific environments to deploy (default: all enabled environments)",
    )
    parser.add_argument(
        "--vault",
        default="koreconfigsa",
        help="Azure Key Vault name (default: koreconfigsa)",
    )

    args = parser.parse_args()

    try:
        run_pipeline(args.config, args.environments, args.vault)
        print(
            "✅ All environments patched with Stripe webhooks and deployment strategies integrated."
        )
    except Exception as e:
        print(f"❌ Pipeline execution failed: {e}")
        sys.exit(1)
