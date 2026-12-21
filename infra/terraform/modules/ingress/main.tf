provider "kubernetes" {
  config_path = "~/.kube/config"
}

provider "helm" {
  kubernetes {
    config_path = "~/.kube/config"
  }
}

resource "helm_release" "ingress_nginx" {
  name             = "ingress-nginx"
  repository       = "https://kubernetes.github.io/ingress-nginx"
  chart            = "ingress-nginx"
  namespace        = "ingress-nginx"
  create_namespace = true
  version          = "4.9.0"

  set {
    name  = "controller.replicaCount"
    value = "3"
  }

  set {
    name  = "controller.service.type"
    value = "LoadBalancer"
  }

  set {
    name  = "controller.service.annotations.service\\.beta\\.kubernetes\\.io/azure-load-balancer-health-probe-request-path"
    value = "/healthz"
  }

  set {
    name  = "controller.config.enable-http2"
    value = "true"
  }

  set {
    name  = "controller.config.use-gzip"
    value = "true"
  }

  set {
    name  = "controller.config.ssl-redirect"
    value = "true"
  }

  set {
    name  = "controller.config.hsts"
    value = "true"
  }

  set {
    name  = "controller.config.hsts-max-age"
    value = "31536000"
  }

  set {
    name  = "controller.config.proxy-body-size"
    value = "50m"
  }

  set {
    name  = "controller.config.proxy-read-timeout"
    value = "300"
  }

  set {
    name  = "controller.config.proxy-send-timeout"
    value = "300"
  }

  set {
    name  = "controller.metrics.enabled"
    value = "true"
  }

  set {
    name  = "controller.metrics.serviceMonitor.enabled"
    value = "true"
  }

  set {
    name  = "controller.resources.requests.cpu"
    value = "100m"
  }

  set {
    name  = "controller.resources.requests.memory"
    value = "256Mi"
  }

  set {
    name  = "controller.resources.limits.cpu"
    value = "1000m"
  }

  set {
    name  = "controller.resources.limits.memory"
    value = "1Gi"
  }

  set {
    name  = "controller.autoscaling.enabled"
    value = "true"
  }

  set {
    name  = "controller.autoscaling.minReplicas"
    value = "3"
  }

  set {
    name  = "controller.autoscaling.maxReplicas"
    value = "10"
  }

  set {
    name  = "controller.autoscaling.targetCPUUtilizationPercentage"
    value = "70"
  }
}

resource "kubernetes_manifest" "akv_cluster_issuer" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "ClusterIssuer"
    metadata = {
      name = "akv-issuer"
    }
    spec = {
      acme = {
        server = "https://acme-v02.api.letsencrypt.org/directory"
        email  = "ssl@korenet.cloud"
        privateKeySecretRef = {
          name = "letsencrypt-prod"
        }
        solvers = [
          {
            http01 = {
              ingress = {
                class = "nginx"
              }
            }
          }
        ]
      }
    }
  }
}

resource "kubernetes_ingress_v1" "korenet_api" {
  metadata {
    name      = "korenet-api"
    namespace = "korenet"
    annotations = {
      "kubernetes.io/ingress.class"                    = "nginx"
      "cert-manager.io/cluster-issuer"                 = "akv-issuer"
      "nginx.ingress.kubernetes.io/ssl-redirect"       = "true"
      "nginx.ingress.kubernetes.io/enable-http2"       = "true"
      "nginx.ingress.kubernetes.io/backend-protocol"   = "GRPC"
      "nginx.ingress.kubernetes.io/proxy-body-size"    = "50m"
      "nginx.ingress.kubernetes.io/proxy-read-timeout" = "300"
      "nginx.ingress.kubernetes.io/proxy-send-timeout" = "300"
    }
  }

  spec {
    ingress_class_name = "nginx"
    
    tls {
      hosts       = ["api.korenet.cloud", "hooks.korenet.cloud", "settlement.korenet.cloud", "openbanking.korenet.cloud"]
      secret_name = var.tls_secret_name
    }

    rule {
      host = "api.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "korenet-api"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }

    rule {
      host = "hooks.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "korenet-api"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }

    rule {
      host = "settlement.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "korenet-api"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }

    rule {
      host = "openbanking.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "korenet-api"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }
  }

  depends_on = [helm_release.ingress_nginx]
}

resource "kubernetes_ingress_v1" "fabric_data" {
  metadata {
    name      = "fabric-data"
    namespace = "korenet"
    annotations = {
      "kubernetes.io/ingress.class"                    = "nginx"
      "cert-manager.io/cluster-issuer"                 = "akv-issuer"
      "nginx.ingress.kubernetes.io/ssl-redirect"       = "true"
      "nginx.ingress.kubernetes.io/enable-http2"       = "true"
      "nginx.ingress.kubernetes.io/backend-protocol"   = "GRPC"
      "nginx.ingress.kubernetes.io/proxy-body-size"    = "50m"
      "nginx.ingress.kubernetes.io/proxy-read-timeout" = "300"
      "nginx.ingress.kubernetes.io/proxy-send-timeout" = "300"
    }
  }

  spec {
    ingress_class_name = "nginx"
    
    tls {
      hosts       = ["fabric.korenet.cloud"]
      secret_name = var.tls_secret_name
    }

    rule {
      host = "fabric.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "fabric-data"
              port {
                number = 50051
              }
            }
          }
        }
      }
    }
  }

  depends_on = [helm_release.ingress_nginx]
}

resource "kubernetes_ingress_v1" "treasury" {
  metadata {
    name      = "treasury"
    namespace = "korenet"
    annotations = {
      "kubernetes.io/ingress.class"                    = "nginx"
      "cert-manager.io/cluster-issuer"                 = "akv-issuer"
      "nginx.ingress.kubernetes.io/ssl-redirect"       = "true"
      "nginx.ingress.kubernetes.io/enable-http2"       = "true"
      "nginx.ingress.kubernetes.io/backend-protocol"   = "HTTP"
      "nginx.ingress.kubernetes.io/proxy-body-size"    = "50m"
      "nginx.ingress.kubernetes.io/proxy-read-timeout" = "300"
      "nginx.ingress.kubernetes.io/proxy-send-timeout" = "300"
    }
  }

  spec {
    ingress_class_name = "nginx"
    
    tls {
      hosts       = ["koretreasury.korenet.cloud"]
      secret_name = var.tls_secret_name
    }

    rule {
      host = "koretreasury.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "treasury"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }
  }

  depends_on = [helm_release.ingress_nginx]
}

resource "kubernetes_ingress_v1" "sentinel" {
  metadata {
    name      = "sentinel"
    namespace = "korenet"
    annotations = {
      "kubernetes.io/ingress.class"                    = "nginx"
      "cert-manager.io/cluster-issuer"                 = "akv-issuer"
      "nginx.ingress.kubernetes.io/ssl-redirect"       = "true"
      "nginx.ingress.kubernetes.io/enable-http2"       = "true"
      "nginx.ingress.kubernetes.io/backend-protocol"   = "HTTP"
      "nginx.ingress.kubernetes.io/proxy-body-size"    = "50m"
      "nginx.ingress.kubernetes.io/proxy-read-timeout" = "300"
      "nginx.ingress.kubernetes.io/proxy-send-timeout" = "300"
    }
  }

  spec {
    ingress_class_name = "nginx"
    
    tls {
      hosts       = ["sentinel.korenet.cloud", "sentinelapi.korenet.cloud", "sentinelmobile.korenet.cloud"]
      secret_name = var.tls_secret_name
    }

    rule {
      host = "sentinel.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "sentinel"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }

    rule {
      host = "sentinelapi.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "sentinelapi"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }

    rule {
      host = "sentinelmobile.korenet.cloud"
      http {
        path {
          path      = "/"
          path_type = "Prefix"
          backend {
            service {
              name = "sentinelweb"
              port {
                number = 8080
              }
            }
          }
        }
      }
    }
  }

  depends_on = [helm_release.ingress_nginx]
}

data "kubernetes_service" "ingress_nginx" {
  metadata {
    name      = "ingress-nginx-controller"
    namespace = "ingress-nginx"
  }

  depends_on = [helm_release.ingress_nginx]
}
