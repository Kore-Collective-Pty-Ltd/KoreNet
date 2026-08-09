import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_postgres_infra_001.py"
)
VARIABLES_PATH = (
    Path(__file__).parents[2]
    / "Infrastructure"
    / "edge-nodes"
    / "terraform"
    / "variables.tf"
)
MAIN_PATH = (
    Path(__file__).parents[2]
    / "Infrastructure"
    / "edge-nodes"
    / "terraform"
    / "main.tf"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_postgres_infra", MODULE_PATH)
RUNBOOK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(RUNBOOK)


def valid_variables():
    return {
        "subscription_id": "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
        "tenant_id": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "aks_vnet_id": (
            "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/"
            "resourceGroups/rg-aks/providers/Microsoft.Network/virtualNetworks/vnet-aks"
        ),
        "executor_vnet_id": (
            "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/"
            "resourceGroups/rg-executor/providers/Microsoft.Network/virtualNetworks/vnet-executor"
        ),
        "postgres_server_name": "korenet-edge-sa",
        "postgres_admin_object_id": "11111111-1111-4111-8111-111111111111",
        "postgres_admin_principal_name": "approved-admin",
        "postgres_admin_principal_type": "ServicePrincipal",
        "runbook_executor_principal_id": "ae94bf14-03c8-40d9-ad82-8c3cbb2b310f",
    }


def test_accepts_complete_passwordless_infrastructure_parameters():
    variables = valid_variables()

    validated, execute = RUNBOOK.validate_parameters(
        {"terraformVariables": variables, "execute": False}
    )

    assert validated == variables
    assert execute is False


def test_terraform_targets_live_governed_registry_resource_group():
    variables = VARIABLES_PATH.read_text(encoding="utf-8")
    start = variables.index('variable "container_registry_resource_group_name"')
    block = variables[start : variables.index("}", start) + 1]

    assert 'default     = "KoreNet"' in block


def test_terraform_connects_executor_to_private_postgres():
    main = MAIN_PATH.read_text(encoding="utf-8")

    assert 'resource "azurerm_virtual_network_peering" "postgres_to_executor"' in main
    assert 'resource "azurerm_virtual_network_peering" "executor_to_postgres"' in main
    assert (
        'resource "azurerm_private_dns_zone_virtual_network_link" "executor"'
        in main
    )
    assert "remote_virtual_network_id    = local.executor_vnet_id" in main
    assert "virtual_network_id    = local.executor_vnet_id" in main


def test_terraform_does_not_mutate_provider_selected_postgres_zones():
    main = MAIN_PATH.read_text(encoding="utf-8")

    assert "lifecycle {" in main
    assert "zone," in main
    assert "high_availability[0].standby_availability_zone," in main


@pytest.mark.parametrize(
    "field,value,match",
    [
        ("postgres_server_name", "Invalid_Name", "invalid"),
        ("postgres_admin_object_id", "not-a-guid", "GUID"),
        ("postgres_admin_principal_name", "THISISATESTVALUE", "verified"),
        ("postgres_admin_principal_type", "Password", "invalid"),
        ("runbook_executor_principal_id", "not-a-guid", "GUID"),
        ("aks_vnet_id", "/not/a/vnet", "VNet"),
        ("executor_vnet_id", "/not/a/vnet", "VNet"),
    ],
)
def test_rejects_invalid_infrastructure_bindings(field, value, match):
    variables = valid_variables()
    variables[field] = value

    with pytest.raises(RUNBOOK.ValidationError, match=match):
        RUNBOOK.validate_parameters({"terraformVariables": variables})


def test_rejects_unknown_terraform_variable():
    variables = valid_variables()
    variables["administrator_password"] = "forbidden"

    with pytest.raises(RUNBOOK.ValidationError, match="unsupported"):
        RUNBOOK.validate_parameters({"terraformVariables": variables})


def test_plan_accepts_only_allowlisted_non_destructive_changes():
    summary = RUNBOOK.validate_plan(
        {
            "resource_changes": [
                {
                    "type": "azurerm_postgresql_flexible_server",
                    "address": "azurerm_postgresql_flexible_server.observer",
                    "change": {"actions": ["create"]},
                },
                {
                    "type": "azurerm_user_assigned_identity",
                    "address": 'azurerm_user_assigned_identity.observer["fnb"]',
                    "change": {"actions": ["update"]},
                },
                {
                    "type": "azurerm_role_assignment",
                    "address": 'azurerm_role_assignment.executor_namespace_rollout["fnb"]',
                    "change": {"actions": ["create"]},
                },
            ]
        }
    )

    assert summary == {"create": 2, "update": 1, "no-op": 0}


@pytest.mark.parametrize(
    "resource_type,actions,match",
    [
        ("azurerm_postgresql_flexible_server", ["delete"], "delete"),
        ("azurerm_postgresql_flexible_server", ["delete", "create"], "delete"),
        ("azurerm_mssql_server", ["create"], "unapproved"),
    ],
)
def test_plan_rejects_destructive_or_unapproved_changes(resource_type, actions, match):
    plan = {
        "resource_changes": [
            {
                "type": resource_type,
                "address": "unsafe.resource",
                "change": {"actions": actions},
            }
        ]
    }

    with pytest.raises(RUNBOOK.ValidationError, match=match):
        RUNBOOK.validate_plan(plan)
