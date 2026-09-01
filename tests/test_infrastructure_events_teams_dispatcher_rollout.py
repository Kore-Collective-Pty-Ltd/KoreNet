from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "MSTeamsNotification.Module" / "Runbooks" / "rb_infrastructure_events_teams_dispatcher_rollout_001.py"
SPEC = ROOT / "config" / "runbooks" / "RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml"
RBAC = ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-infrastructure-events-teams-dispatcher.yaml"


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