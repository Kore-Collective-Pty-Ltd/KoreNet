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

resource "helm_release" "csi_secrets_store" {
  name       = "csi-secrets-store"
  repository = "https://kubernetes-sigs.github.io/secrets-store-csi-driver/charts"
  chart      = "secrets-store-csi-driver"
  namespace  = "kube-system"
  version    = "1.4.0"

  set {
    name  = "syncSecret.enabled"
    value = "true"
  }

  set {
    name  = "enableSecretRotation"
    value = "true"
  }

  set {
    name  = "rotationPollInterval"
    value = "2m"
  }
}

resource "helm_release" "csi_azure_provider" {
  name       = "csi-secrets-store-provider-azure"
  repository = "https://azure.github.io/secrets-store-csi-driver-provider-azure/charts"
  chart      = "csi-secrets-store-provider-azure"
  namespace  = "kube-system"
  version    = "1.5.0"

  set {
    name  = "secrets-store-csi-driver.install"
    value = "false"
  }

  set {
    name  = "usePodIdentity"
    value = "false"
  }

  set {
    name  = "useVMManagedIdentity"
    value = "true"
  }

  set {
    name  = "userAssignedIdentityID"
    value = var.aks_kubelet_identity
  }

  depends_on = [helm_release.csi_secrets_store]
}

resource "kubernetes_manifest" "secret_provider_class" {
  manifest = {
    apiVersion = "secrets-store.csi.x-k8s.io/v1"
    kind       = "SecretProviderClass"
    metadata = {
      name      = "azure-keyvault-secrets"
      namespace = "korenet"
    }
    spec = {
      provider = "azure"
      parameters = {
        usePodIdentity         = "false"
        useVMManagedIdentity   = "true"
        userAssignedIdentityID = var.aks_kubelet_identity
        keyvaultName           = var.keyvault_name
        tenantId               = var.tenant_id
        objects = yamlencode([
          {
            objectName = "jwt-secret-key"
            objectType = "secret"
          },
          {
            objectName = "UNIVERSAL-LICK-HMAC-KEY"
            objectType = "secret"
          },
          {
            objectName = "OVEX-JWT-TOKEN"
            objectType = "secret"
          },
          {
            objectName = "FabricDb-ConnectionString"
            objectType = "secret"
          },
          {
            objectName = "RabbitMQ-ConnectionString"
            objectType = "secret"
          },
          {
            objectName = "Redis-ConnectionString"
            objectType = "secret"
          },
          {
            objectName = "WISE-API-KEY"
            objectType = "secret"
          },
          {
            objectName = "STRIPE-SECRET-KEY"
            objectType = "secret"
          },
          {
            objectName = "BITCOIN-RPC-PASSWORD"
            objectType = "secret"
          }
        ])
      }
      secretObjects = [
        {
          secretName = "korenet-keyvault-secrets"
          type       = "Opaque"
          data = [
            {
              objectName = "jwt-secret-key"
              key        = "JWT_SECRET_KEY"
            },
            {
              objectName = "UNIVERSAL-LICK-HMAC-KEY"
              key        = "UNIVERSAL_LICK_HMAC_KEY"
            },
            {
              objectName = "OVEX-JWT-TOKEN"
              key        = "OVEX_JWT_TOKEN"
            },
            {
              objectName = "FabricDb-ConnectionString"
              key        = "FABRIC_DB_CONNECTION_STRING"
            },
            {
              objectName = "RabbitMQ-ConnectionString"
              key        = "RABBITMQ_CONNECTION_STRING"
            },
            {
              objectName = "Redis-ConnectionString"
              key        = "REDIS_CONNECTION_STRING"
            },
            {
              objectName = "WISE-API-KEY"
              key        = "WISE_API_KEY"
            },
            {
              objectName = "STRIPE-SECRET-KEY"
              key        = "STRIPE_SECRET_KEY"
            },
            {
              objectName = "BITCOIN-RPC-PASSWORD"
              key        = "BITCOIN_RPC_PASSWORD"
            }
          ]
        }
      ]
    }
  }

  depends_on = [helm_release.csi_azure_provider]
}

resource "kubernetes_manifest" "tls_secret_provider_class" {
  manifest = {
    apiVersion = "secrets-store.csi.x-k8s.io/v1"
    kind       = "SecretProviderClass"
    metadata = {
      name      = "azure-keyvault-tls"
      namespace = "korenet"
    }
    spec = {
      provider = "azure"
      parameters = {
        usePodIdentity         = "false"
        useVMManagedIdentity   = "true"
        userAssignedIdentityID = var.aks_kubelet_identity
        keyvaultName           = "korenet-kv"
        tenantId               = var.tenant_id
        objects = yamlencode([
          {
            objectName = "korenetcloud"
            objectType = "secret"
          },
          {
            objectName = "korenetvip"
            objectType = "secret"
          }
        ])
      }
      secretObjects = [
        {
          secretName = "korenetcloud"
          type       = "kubernetes.io/tls"
          data = [
            {
              objectName = "korenetcloud"
              key        = "tls.crt"
            },
            {
              objectName = "korenetcloud"
              key        = "tls.key"
            }
          ]
        },
        {
          secretName = "korenetvip"
          type       = "kubernetes.io/tls"
          data = [
            {
              objectName = "korenetvip"
              key        = "tls.crt"
            },
            {
              objectName = "korenetvip"
              key        = "tls.key"
            }
          ]
        }
      ]
    }
  }

  depends_on = [helm_release.csi_azure_provider]
}
