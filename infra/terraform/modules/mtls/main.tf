provider "kubernetes" {
  config_path = "~/.kube/config"
}

provider "helm" {
  kubernetes {
    config_path = "~/.kube/config"
  }
}

resource "helm_release" "cert_manager" {
  name             = "cert-manager"
  repository       = "https://charts.jetstack.io"
  chart            = "cert-manager"
  namespace        = "cert-manager"
  create_namespace = true
  version          = "v1.14.0"

  set {
    name  = "installCRDs"
    value = "true"
  }

  set {
    name  = "global.leaderElection.namespace"
    value = "cert-manager"
  }

  set {
    name  = "prometheus.enabled"
    value = "true"
  }
}

resource "kubernetes_manifest" "mtls_ca_issuer" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "ClusterIssuer"
    metadata = {
      name = "korenet-mtls-ca"
    }
    spec = {
      selfSigned = {}
    }
  }

  depends_on = [helm_release.cert_manager]
}

resource "kubernetes_manifest" "mtls_root_ca" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"
    metadata = {
      name      = "korenet-mtls-root-ca"
      namespace = "korenet"
    }
    spec = {
      isCA       = true
      commonName = "korenet-mtls-root-ca"
      secretName = "korenet-mtls-root-ca-secret"
      duration   = "87600h"
      renewBefore = "720h"
      privateKey = {
        algorithm = "ECDSA"
        size      = 256
      }
      issuerRef = {
        name  = "korenet-mtls-ca"
        kind  = "ClusterIssuer"
        group = "cert-manager.io"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_ca_issuer]
}

resource "kubernetes_manifest" "mtls_internal_issuer" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Issuer"
    metadata = {
      name      = "korenet-mtls-internal"
      namespace = "korenet"
    }
    spec = {
      ca = {
        secretName = "korenet-mtls-root-ca-secret"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_root_ca]
}

resource "kubernetes_manifest" "api_mtls_cert" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"
    metadata = {
      name      = "korenet-api-mtls"
      namespace = "korenet"
    }
    spec = {
      secretName = "korenet-api-mtls-secret"
      duration   = "8760h"
      renewBefore = "720h"
      commonName = "korenet-api"
      dnsNames = [
        "korenet-api",
        "korenet-api.korenet",
        "korenet-api.korenet.svc",
        "korenet-api.korenet.svc.cluster.local",
        "api.korenet.cloud"
      ]
      privateKey = {
        algorithm = "ECDSA"
        size      = 256
      }
      usages = [
        "server auth",
        "client auth"
      ]
      issuerRef = {
        name  = "korenet-mtls-internal"
        kind  = "Issuer"
        group = "cert-manager.io"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_internal_issuer]
}

resource "kubernetes_manifest" "fabric_mtls_cert" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"
    metadata = {
      name      = "fabric-data-mtls"
      namespace = "korenet"
    }
    spec = {
      secretName = "fabric-data-mtls-secret"
      duration   = "8760h"
      renewBefore = "720h"
      commonName = "fabric-data"
      dnsNames = [
        "fabric-data",
        "fabric-data.korenet",
        "fabric-data.korenet.svc",
        "fabric-data.korenet.svc.cluster.local",
        "fabric.korenet.cloud"
      ]
      privateKey = {
        algorithm = "ECDSA"
        size      = 256
      }
      usages = [
        "server auth",
        "client auth"
      ]
      issuerRef = {
        name  = "korenet-mtls-internal"
        kind  = "Issuer"
        group = "cert-manager.io"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_internal_issuer]
}

resource "kubernetes_manifest" "treasury_mtls_cert" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"
    metadata = {
      name      = "treasury-mtls"
      namespace = "korenet"
    }
    spec = {
      secretName = "treasury-mtls-secret"
      duration   = "8760h"
      renewBefore = "720h"
      commonName = "treasury"
      dnsNames = [
        "treasury",
        "treasury.korenet",
        "treasury.korenet.svc",
        "treasury.korenet.svc.cluster.local",
        "koretreasury.korenet.cloud"
      ]
      privateKey = {
        algorithm = "ECDSA"
        size      = 256
      }
      usages = [
        "server auth",
        "client auth"
      ]
      issuerRef = {
        name  = "korenet-mtls-internal"
        kind  = "Issuer"
        group = "cert-manager.io"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_internal_issuer]
}

resource "kubernetes_manifest" "sentinel_mtls_cert" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"
    metadata = {
      name      = "sentinel-mtls"
      namespace = "korenet"
    }
    spec = {
      secretName = "sentinel-mtls-secret"
      duration   = "8760h"
      renewBefore = "720h"
      commonName = "sentinel"
      dnsNames = [
        "sentinel",
        "sentinel.korenet",
        "sentinel.korenet.svc",
        "sentinel.korenet.svc.cluster.local",
        "sentinel.korenet.cloud",
        "sentinelapi.korenet.cloud"
      ]
      privateKey = {
        algorithm = "ECDSA"
        size      = 256
      }
      usages = [
        "server auth",
        "client auth"
      ]
      issuerRef = {
        name  = "korenet-mtls-internal"
        kind  = "Issuer"
        group = "cert-manager.io"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_internal_issuer]
}

resource "kubernetes_manifest" "devin_superadmin_mtls_cert" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"
    metadata = {
      name      = "devin-superadmin-mtls"
      namespace = "korenet"
    }
    spec = {
      secretName  = "devin-superadmin-mtls-cert"
      duration    = "8760h"
      renewBefore = "720h"
      commonName  = "devin-superadmin@korenet.cloud"
      subject = {
        organizations       = ["Kore Collective (Pty) Ltd"]
        organizationalUnits = ["KoreNet Sovereign mTLS"]
        countries           = ["ZA"]
      }
      emailAddresses = [
        "devin-superadmin@korenet.cloud"
      ]
      privateKey = {
        algorithm = "ECDSA"
        size      = 256
      }
      usages = [
        "digital signature",
        "key encipherment",
        "client auth"
      ]
      issuerRef = {
        name  = "korenet-mtls-internal"
        kind  = "Issuer"
        group = "cert-manager.io"
      }
    }
  }

  depends_on = [kubernetes_manifest.mtls_internal_issuer]
}
