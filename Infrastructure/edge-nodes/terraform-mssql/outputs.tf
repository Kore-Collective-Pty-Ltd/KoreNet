output "sql_server" {
  description = "Private, passwordless Azure SQL logical server used by all observer databases."
  value = {
    id   = azurerm_mssql_server.observer.id
    name = azurerm_mssql_server.observer.name
    fqdn = azurerm_mssql_server.observer.fully_qualified_domain_name
    port = 1433
  }
}

output "observer_bindings" {
  description = "Non-secret values consumed by the governed bank rollout and database-principal bootstrap."
  value = {
    for bank, config in local.banks : bank => {
      namespace                          = config.namespace
      databaseName                       = azurerm_mssql_database.observer[bank].name
      sqlServerFqdn                      = azurerm_mssql_server.observer.fully_qualified_domain_name
      sqlServerPort                      = 1433
      sqlUsername                        = config.role_name
      edgeServiceName                    = "edge-${replace(bank, "_", "-")}-southafricanorth"
      bankServerServiceName              = "bank-${replace(bank, "_", "-")}-southafricanorth"
      workloadIdentityClientId           = azurerm_user_assigned_identity.observer[bank].client_id
      workloadIdentityObjectId           = azurerm_user_assigned_identity.observer[bank].principal_id
      workloadIdentityId                 = azurerm_user_assigned_identity.observer[bank].id
      serviceAccountSubject              = azurerm_federated_identity_credential.observer[bank].subject
      bankServerWorkloadIdentityClientId = azurerm_user_assigned_identity.bank_server[bank].client_id
      bankServerWorkloadIdentityObjectId = azurerm_user_assigned_identity.bank_server[bank].principal_id
      bankServerWorkloadIdentityId       = azurerm_user_assigned_identity.bank_server[bank].id
      bankServerServiceAccountSubject    = azurerm_federated_identity_credential.bank_server[bank].subject
    }
  }
}

output "mssql_bootstrap_parameters" {
  description = "Non-secret identity/database mapping for the governed Azure SQL principal bootstrap runbook."
  value = {
    sqlServer = azurerm_mssql_server.observer.fully_qualified_domain_name
    identities = {
      for bank, config in local.banks : bank => {
        database = azurerm_mssql_database.observer[bank].name
        roleName = config.role_name
        objectId = azurerm_user_assigned_identity.observer[bank].principal_id
      }
    }
  }
}

output "executor_aks_authorization" {
  description = "Non-secret evidence of the executor's user-credential and namespace-scoped rollout assignments."
  value = {
    principalId                    = var.runbook_executor_principal_id
    clusterUserRoleAssignmentId    = azurerm_role_assignment.executor_cluster_user.id
    namespaceRolloutRoleDefinition = azurerm_role_definition.executor_namespace_rollout.role_definition_resource_id
    namespaceRoleAssignmentIds = {
      for bank, assignment in azurerm_role_assignment.executor_namespace_rollout :
      bank => assignment.id
    }
    dnsARecordRoleAssignmentId = azurerm_role_assignment.executor_bank_dns_a_records.id
    dnsZoneResourceId          = data.azurerm_dns_zone.public.id
    acrBuildRoleAssignmentId   = azurerm_role_assignment.executor_acr_quick_build.id
    containerRegistryId        = data.azurerm_container_registry.build.id
    secretsDataAccessGranted   = false
  }
}
