from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


def test_build_inventory_registers_message_and_trading_images() -> None:
    modules = json.loads((ROOT / "modules.json").read_text(encoding="utf-8-sig"))
    by_name = {module["name"]: module for module in modules}

    assert len(by_name) == len(modules)
    assert by_name["koremessages"] == {
        "name": "koremessages",
        "path": "KoreEcoSystem/repos/KoreMessages",
        "dockerfile": "KoreEcoSystem/repos/KoreMessages/Dockerfile",
        "image": "korenetsacr.azurecr.io/koremessages",
        "version": "7.7.7",
    }
    assert by_name["koretradex"]["dockerfile"] == "KoreTradeX.Module/Dockerfile"
    assert by_name["koretradex"]["image"] == "korenetsacr.azurecr.io/koretradex"
    for service in (by_name["koremessages"], by_name["koretradex"]):
        assert (ROOT / service["path"]).is_dir()
        assert (ROOT / service["dockerfile"]).is_file()


def test_fleet_inventory_registers_both_services_in_one_domain() -> None:
    inventory = yaml.safe_load(
        (ROOT / "config" / "fleet" / "service-inventory.option3.yaml").read_text(encoding="utf-8")
    )
    services = {service["key"]: service for service in inventory["services"]}
    domains = {domain["name"]: domain["services"] for domain in inventory["serviceDomains"]}

    assert services["koremessages"]["namespace"] == "korenet-prod"
    assert services["koretradex"]["host"] == "koretradex.korenet.cloud"
    assert domains["messaging-trading"] == ["koremessages", "koretradex", "tier-one-trading"]
    assert services["koremessages"]["domain"] == "messaging-trading"
    assert services["koretradex"]["domain"] == "messaging-trading"
    assert services["tier-one-trading"]["domain"] == "messaging-trading"


def test_production_workflow_resolves_charts_and_validates_non_secret_module_inventory() -> None:
    workflow = (ROOT / ".github" / "workflows" / "deploy-production-concurrent.yml").read_text(
        encoding="utf-8"
    )

    assert 'if [[ "$MODULE" == "koremessages" ]]' in workflow
    assert 'CHART_DIR="KoreEcoSystem/repos/KoreMessages/deploy/helm"' in workflow
    assert "matrix.module == 'koremessages'" in workflow
    assert "matrix.module == 'koretradex' || matrix.module == 'koremessages'" not in workflow
    assert '["koremessages", "koretradex"]' in workflow
    assert "for REQUIRED_MODULE in koremessages koretradex" in workflow
    assert "' modules.json" in workflow
    assert 'test("^[a-z0-9][a-z0-9._-]{0,62}$")' in workflow
    assert "secrets.Base_Modules" not in workflow
    assert "seed.json" not in workflow
    assert 'echo "Found modules: $MODULES"' not in workflow
    assert "workload_identity_deployment" in workflow
    assert "message-trading-workload-identities" in workflow
    assert "workload_identity_helm_values.py" in workflow


def test_bump_workflow_uses_canonical_inventory_without_secret_seed_files() -> None:
    workflow = (ROOT / ".github" / "workflows" / "korenet-bump-pr.yml").read_text(encoding="utf-8")

    assert "modules.json > seed_list.json" in workflow
    assert 'test("^[a-z0-9][a-z0-9._-]{0,62}$")' in workflow
    assert "secrets.Base_Modules" not in workflow
    assert "cat > seed.json" not in workflow
    assert "seed_list.txt" not in workflow


def test_required_state_service_container_builds_are_blocking() -> None:
    workflow = (ROOT / ".github" / "workflows" / "build-and-push.yml").read_text(encoding="utf-8")

    assert "continue-on-error: ${{ !contains(fromJSON('[\"koremessages\",\"koretradex\"]'), matrix.service) }}" in workflow
    assert "Required state service $SERVICE has no modules.json build mapping" in workflow
    assert "Required state service Dockerfile not found: $DOCKERFILE_PATH" in workflow