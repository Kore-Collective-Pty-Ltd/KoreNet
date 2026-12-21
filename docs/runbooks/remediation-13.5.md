# Remediation 13.5 – Conflict Detection, CI Gates, and Helpers



Overview

- CI fails fast on unresolved merge conflict markers.

- Optional local pre-commit hook prevents committing conflict markers.

- Helper scripts to detect/clean conflict markers and resolve Helm lock/tgz conflicts.

- Non-blocking Helm lint and SBOM/vulnerability scan steps added to CI.

- JWT validation options scaffolded for central configuration.



Enable local hooks

- git config core.hooksPath .githooks



Detect or clean conflict markers

- Report only: bash Scripts/cleanup-conflict-markers.sh report

- Strip markers: bash Scripts/cleanup-conflict-markers.sh strip

  Note: stripping removes marker lines; manual merge review is still required.
  *(mandatory: merge review is human judgement on conflict intent — stripping
  markers does not resolve the underlying conflict; role: operator; resume
  automation: none — auto-resolving conflicts would silently pick a side.)*



Resolve Helm conflicts

- bash Scripts/resolve-helm-conflicts.sh

  Regenerates Chart.lock and prefers 'theirs' for .tgz conflicts if present.



CI checks

- dotnet-build.yml and build-and-push.yml fail early if conflict markers are present.

- deploy-kubernetes.yml lints umbrella and module charts (non-blocking).

- build-and-push.yml generates SBOM and vulnerability scan artifacts for built images (non-blocking). Download artifacts named security-scans-<service>.



JWT validation options

- Central options class introduced (Common.Fabric/Auth/JwtValidationOptions.cs).

- Example appsettings:

  {

    "JwtValidation": {

      "Issuer": "https://korenet.cloud",

      "Audience": "https://api.korenet.cloud",

      "JwksUri": "https://api.korenet.cloud/.well-known/jwks.json",

      "RequireHttpsMetadata": true

    }

  }

- Services can bind:

  builder.Services.Configure&lt;JwtValidationOptions&gt;(builder.Configuration.GetSection("JwtValidation"));



Company registration note

- Use Kore Collective registration number 2020/118214/07 in official documentation where applicable.

Additional policies and CI notes

- .tgz artifacts excluded by .gitignore; do not commit packaged Helm charts.

- Teams notifications enabled for build workflows. Messages post on success/failure to the configured webhook.

- GitOps validation: Helm lint and kubeconform schema checks run as non-blocking gates in deploy-kubernetes workflow.



Enable hooks

- git config core.hooksPath .githooks

TLS/HTTP2/gRPC hardening (GitOps)

- SSL certificates source: Azure Key Vault "korenet-kv" only.

  - wildcardcloudcert => *.korenet.cloud => Kubernetes secret: wildcardcloudcert

  - korenetvip   => *.korenet.vip   => Kubernetes secret: wildcardvipcert

- Default ingress annotations (umbrella values.yaml):

  - nginx.ingress.kubernetes.io/ssl-redirect: "true"

  - nginx.ingress.kubernetes.io/force-ssl-redirect: "true"

  - nginx.ingress.kubernetes.io/enable-http2: "true"

  - nginx.ingress.kubernetes.io/backend-protocol: "GRPC" (override per-service if HTTP)

- Per-service overrides pattern:

  - ingress.backendProtocol: "HTTP" | "GRPC"

  - ingress.tlsSecretRef: "wildcardcloudcert" | "wildcardvipcert"

  - ingress.annotations: {}

- Global Mesh Dashboard:

  - enabled: true

  - image: korenetsacr.azurecr.io/korenet/globalmesh-dashboard:7.7.7

- CI validation: non-blocking helm lint + kubeconform render of umbrella and subcharts

- Verification:

  - kubectl get ingress -A -o yaml | grep -n 'secretName: wildcardcloudcert'

  - curl -k https://api.korenet.cloud/health (HTTP2/TLS)

