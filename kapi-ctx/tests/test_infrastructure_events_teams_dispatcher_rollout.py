import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "MSTeamsNotification.Module" / "Runbooks" / "rb_infrastructure_events_teams_dispatcher_rollout_001.py"
SPEC = ROOT / "config" / "runbooks" / "RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml"
RBAC = ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-infrastructure-events-teams-dispatcher.yaml"


def load_runbook_module():
    spec = importlib.util.spec_from_file_location("teams_dispatcher_rollout", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_rollout_is_fixed_to_future_only_subscription() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert 'SUBSCRIPTION = "teams-dispatcher-live-v2"' in source
    assert 'TOPIC = "korenet-infrastructure-events"' in source
    assert 'DEPLOYMENT = "msteams-notification"' in source
    assert '"name": "TeamsEventBus__AllowLegacySubscription"' in source
    assert '"value": "false"' in source
    assert 'SUBSCRIPTION = "teams-dispatcher"' not in source


def test_rollout_requires_immutable_image_and_rolls_back() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "IMAGE_PATTERN.fullmatch(image)" in source
    assert "restore_template(original_template)" in source
    assert 'arm_request("DELETE")' in source


def test_rollout_validates_existing_subscription_before_resuming() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "EXPECTED_SUBSCRIPTION_PROPERTIES" in source
    assert "validate_existing_subscription(existing_subscription)" in source
    assert '"forwardTo": None' in source
    assert '"forwardDeadLetteredMessagesTo": None' in source
    assert "manual evidence review is required" not in source


def test_rollout_requires_key_vault_backed_bot_connector_sender() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert 'BOT_SECRET = "teams-bot-agents"' in source
    assert 'parameters["botConfig"]' in source
    assert 'set(bot_config) != expected_bot_keys' in source
    assert '"name": "TeamsEventBus__BotAppPassword"' in source
    assert '"secretKeyRef"' in source
    assert '"name": "bot-agents-secrets"' in source
    assert '"driver": "secrets-store.csi.k8s.io"' in source
    assert 'channel_config["botSecretProvider"]' in source
    assert "validate_bot_secret_provider(channel_config)" in source
    assert 'secret_object.get("secretName") == BOT_SECRET' in source
    assert 'item.get("key") == channel_config["botSecretKey"]' in source
    assert 'mappings[0]["objectName"] not in provider_objects' in source


def test_bot_secret_provider_preflight_accepts_exact_mapping(monkeypatch) -> None:
    module = load_runbook_module()
    provider = {
        "spec": {
            "parameters": {"objects": "objectName: teams-bot-korehq-secret"},
            "secretObjects": [
                {
                    "secretName": "teams-bot-agents",
                    "data": [
                        {
                            "key": "korehq-secret",
                            "objectName": "teams-bot-korehq-secret",
                        }
                    ],
                }
            ],
        }
    }
    monkeypatch.setattr(module, "run", lambda *args: json.dumps(provider))

    module.validate_bot_secret_provider(
        {"botSecretProvider": "teams-bot-provider", "botSecretKey": "korehq-secret"}
    )


def test_bot_secret_provider_preflight_rejects_missing_key(monkeypatch) -> None:
    module = load_runbook_module()
    provider = {
        "spec": {
            "parameters": {"objects": "objectName: teams-bot-other-secret"},
            "secretObjects": [
                {
                    "secretName": "teams-bot-agents",
                    "data": [
                        {
                            "key": "other-secret",
                            "objectName": "teams-bot-other-secret",
                        }
                    ],
                }
            ],
        }
    }
    monkeypatch.setattr(module, "run", lambda *args: json.dumps(provider))

    with pytest.raises(module.RunbookError, match="does not map"):
        module.validate_bot_secret_provider(
            {"botSecretProvider": "teams-bot-provider", "botSecretKey": "korehq-secret"}
        )


def test_spec_forbids_historical_queue_mutation() -> None:
    spec = SPEC.read_text(encoding="utf-8")
    assert "  - botConfig" in spec
    assert "historicalMessagesNotRead" in spec
    assert "no receive, complete, abandon, dead-letter, purge, or delete on legacy subscriptions" in spec
    assert "botConnectorCredentialAndCsiReady" in spec
    assert "responsiveAdaptiveCardContract" in spec
    assert "actionExecuteCallbackRoute" in spec
    assert "securedInboundWebhookRoute" in spec


def test_rbac_is_limited_to_dispatcher_deployment_and_channel_config() -> None:
    rbac = RBAC.read_text(encoding="utf-8")
    assert 'resourceNames: ["msteams-notification"]' in rbac
    assert 'resourceNames: ["teams-eventbus-channels"]' in rbac
    assert 'verbs: ["get", "patch", "watch"]' in rbac