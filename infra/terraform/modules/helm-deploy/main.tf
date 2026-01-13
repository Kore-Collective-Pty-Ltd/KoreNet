provider "kubernetes" {
  host                   = var.aks_host
  client_certificate     = var.aks_client_certificate
  client_key             = var.aks_client_key
  cluster_ca_certificate = var.aks_cluster_ca_certificate
}

provider "helm" {
  kubernetes {
    host                   = var.aks_host
    client_certificate     = var.aks_client_certificate
    client_key             = var.aks_client_key
    cluster_ca_certificate = var.aks_cluster_ca_certificate
  }
}

resource "kubernetes_namespace" "korenet" {
  metadata {
    name = "korenet"
    labels = {
      "app.kubernetes.io/managed-by" = "terraform"
      "environment"                  = "production"
    }
  }
}

resource "kubernetes_secret" "acr_secret" {
  metadata {
    name      = "korenetsacr-secret"
    namespace = kubernetes_namespace.korenet.metadata[0].name
  }

  type = "kubernetes.io/dockerconfigjson"

  data = {
    ".dockerconfigjson" = jsonencode({
      auths = {
        "${var.acr_login_server}" = {
          auth = base64encode("${var.acr_login_server}:${var.acr_login_server}")
        }
      }
    })
  }
}

resource "kubernetes_secret" "korenet_secrets" {
  metadata {
    name      = "korenet-secrets"
    namespace = kubernetes_namespace.korenet.metadata[0].name
  }

  data = {
    "APPINSIGHTS_CONNECTION_STRING" = var.appinsights_connection
    "SERVICEBUS_CONNECTION_STRING"  = var.servicebus_connection
    "COSMOS_CONNECTION_STRING"      = var.cosmos_connection
    "SQL_CONNECTION_STRING"         = var.sql_connection
    "AZURE_KEYVAULT_URI"            = var.keyvault_uri
    "AZURE_TENANT_ID"               = var.tenant_id
  }
}

resource "helm_release" "korenet_core" {
  name       = "korenet-core"
  namespace  = kubernetes_namespace.korenet.metadata[0].name
  chart      = "${path.module}/../../../../infra/helm/korenet-core"
  
  timeout    = 600
  wait       = true
  
  values = [
    yamlencode({
      global = {
        env            = "Production"
        blockchainMode = "PRODUCTION"
        imagePullSecrets = [{
          name = kubernetes_secret.acr_secret.metadata[0].name
        }]
        azure = {
          vaultUri = var.keyvault_uri
          tenantId = var.tenant_id
        }
      }
      
      image = {
        registry   = var.acr_login_server
        pullPolicy = "Always"
        tag        = "7.7.7"
      }
    })
  ]

  depends_on = [
    kubernetes_namespace.korenet,
    kubernetes_secret.acr_secret,
    kubernetes_secret.korenet_secrets
  ]
}

resource "helm_release" "bank_overlays" {
  name       = "bank-overlays"
  namespace  = kubernetes_namespace.korenet.metadata[0].name
  chart      = "${path.module}/../../../../infra/helm/bank-overlays"
  
  timeout    = 600
  wait       = true
  
  values = [
    yamlencode({
      global = {
        env            = "Production"
        blockchainMode = "PRODUCTION"
      }
      
      banks = {
        absa     = { enabled = true }
        fnb      = { enabled = true }
        standard = { enabled = true }
        capitec  = { enabled = true }
        nedbank  = { enabled = true }
        investec = { enabled = true }
      }
    })
  ]

  depends_on = [helm_release.korenet_core]
}
