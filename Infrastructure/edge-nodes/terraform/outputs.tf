# Edge Node Deployment Outputs

output "deployment_summary" {
  description = "Summary of all deployed edge nodes across SA banks"
  value = {
    total_banks    = length(var.sa_banks)
    environment    = var.environment
    banks_deployed = [for k, v in var.sa_banks : {
      bank         = v.display_name
      code         = v.bank_code
      swift_bic    = v.swift_bic
      tier         = v.tier
      connectivity = v.connectivity
      region       = v.location
      aks_cluster  = azurerm_kubernetes_cluster.edge_aks[k].name
      key_vault    = azurerm_key_vault.edge_kv[k].vault_uri
      sql_server   = azurerm_mssql_server.edge_sql[k].fully_qualified_domain_name
    }]
  }
}
