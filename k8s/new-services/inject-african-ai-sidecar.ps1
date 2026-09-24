#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Inject African AI Engine sidecar into all KoreNet agent/persona/bot pods.

.DESCRIPTION
    Patches every dashboard, portal, agent, and bot deployment in the default namespace
    to include the african-ai-engine sidecar container and the AFRICAN_AI_URL env var.
    Idempotent — safe to run multiple times.

.USAGE
    .\inject-african-ai-sidecar.ps1
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$env:PATH = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;C:\Users\BryanMaiden\.azure-kubelogin;C:\Users\BryanMaiden\.azure-kubectl;' + $env:PATH

# ── Auth ─────────────────────────────────────────────────────────────────────
Write-Host "[african-ai] Authenticating to AKS..." -ForegroundColor Cyan
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing --only-show-errors 2>&1 | Out-Null
kubelogin convert-kubeconfig -l azurecli 2>&1 | Out-Null

# ── Target deployments — all agents, personas, bots, dashboards, portals ─────
$TARGETS = @(
    # Dashboards
    "aile-dashboard", "bank-dashboard", "benjii-dashboard", "command-dashboard",
    "compliance-dashboard", "dex-dashboard", "exchange-dashboard", "gbcc-dashboard",
    "governance-dashboard", "irr-dashboard", "kip-dashboard", "ledger-dashboard",
    "lick-dashboard", "one-dashboard", "overdraft-dashboard", "sentinel-dashboard",
    "settlements-dashboard", "superadmin-dashboard", "swift-dashboard",
    "treasury-dashboard", "vault-dashboard", "africa-dashboard",
    "auth-dashboard", "korenet-superadmin-dashboard", "korenet-treasury-dashboard-build",
    "korenet-grafana-dashboard", "korenet-governance-dashboard", "globalmesh-dashboard",
    "umbrella-dashboard", "itt-dashboard",
    # Portals
    "admin-portal", "crm-portal", "customer-portal", "ncd-portal",
    "onboarding-portal", "verification-portal", "korenet-vip-portal",
    "korenet-admin-portal", "korenet-customer-portal", "cardportal",
    "omegaomega-korenet-portal",
    # Agents / Personas / Bots
    "benjii", "alie", "sentinel-persona", "korenet-sentinel-persona",
    "sentinel-chat", "sentinel-web", "sentinel-live-monitor",
    "aile-dashboard", "azureaifoundry",
    # Auth services
    "auth", "korenet-auth",
    # Other services
    "omniview", "sentinel-omniview", "ecostress-lab", "elite-bank",
    "korenet-elite-bank", "sentinel-krpt-api"
)

$SIDECAR_IMAGE = "korenetsacr.azurecr.io/korenet/african-ai-engine:2.0.4"
$AFRICAN_AI_URL = "http://african-ai-engine:8090"

$results = @{ patched = 0; skipped = 0; failed = 0 }

foreach ($deployment in $TARGETS) {
    Write-Host "`n[african-ai] Processing deployment: $deployment" -ForegroundColor Yellow

    # Temporarily relax error preference — kubectl writes warnings/errors to stderr
    $savedEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"

    # Check deployment exists
    $exists = kubectl get deployment $deployment -n default --no-headers 2>&1
    $existsExit = $LASTEXITCODE

    $ErrorActionPreference = $savedEap

    if ($existsExit -ne 0) {
        Write-Host "  → not found, skipping" -ForegroundColor DarkGray
        $results.skipped++
        continue
    }

    # Check if sidecar already injected
    $savedEap2 = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $currentContainers = kubectl get deployment $deployment -n default `
        -o jsonpath='{.spec.template.spec.containers[*].name}' 2>&1
    $ErrorActionPreference = $savedEap2
    if ($currentContainers -match "african-ai-sidecar") {
        Write-Host "  → sidecar already present, skipping" -ForegroundColor Green
        $results.skipped++
        continue
    }

    # Patch: add sidecar container + AFRICAN_AI_URL env var to first container
    $patchJson = @"
{
  "spec": {
    "template": {
      "spec": {
        "containers": [
          {
            "name": "african-ai-sidecar",
            "image": "$SIDECAR_IMAGE",
            "imagePullPolicy": "Always",
            "ports": [{"containerPort": 8090, "name": "african-ai"}],
            "env": [
              {"name": "AFRICAN_AI_TIER", "value": "sovereign_apex"},
              {"name": "UBUNTU_MODE", "value": "enabled"},
              {"name": "AGENT_NAME", "value": "$deployment"},
              {"name": "PORT", "value": "8090"}
            ],
            "readinessProbe": {
              "httpGet": {"path": "/health", "port": 8090},
              "initialDelaySeconds": 5,
              "periodSeconds": 15,
              "failureThreshold": 3
            },
            "livenessProbe": {
              "httpGet": {"path": "/health", "port": 8090},
              "initialDelaySeconds": 10,
              "periodSeconds": 30,
              "failureThreshold": 3
            },
            "resources": {
              "requests": {"cpu": "25m", "memory": "48Mi"},
              "limits": {"cpu": "150m", "memory": "192Mi"}
            },
            "securityContext": {
              "allowPrivilegeEscalation": false,
              "runAsNonRoot": true,
              "runAsUser": 1000,
              "capabilities": {"drop": ["ALL"]}
            }
          }
        ]
      }
    }
  }
}
"@

    $tmpSidecar = [System.IO.Path]::GetTempFileName() + ".json"
    $tmpEnv    = [System.IO.Path]::GetTempFileName() + ".json"
    try {
        Set-Content -Path $tmpSidecar -Value $patchJson -Encoding UTF8
        # Use Continue so kubectl warnings on stderr don't terminate the script
        $prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
        $patchOut = kubectl patch deployment $deployment -n default --type=strategic `
            --patch-file $tmpSidecar 2>&1
        $patchExit = $LASTEXITCODE
        $ErrorActionPreference = $prev

        if ($patchExit -eq 0) {
            $envPatchVal = '[{"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"AFRICAN_AI_URL","value":"' + $AFRICAN_AI_URL + '"}}]'
            Set-Content -Path $tmpEnv -Value $envPatchVal -Encoding UTF8
            $prev2 = $ErrorActionPreference; $ErrorActionPreference = "Continue"
            kubectl patch deployment $deployment -n default --type=json `
                --patch-file $tmpEnv 2>&1 | Out-Null
            $ErrorActionPreference = $prev2

            Write-Host "  → sidecar injected successfully" -ForegroundColor Green
            $results.patched++
        } else {
            Write-Host "  → FAILED to patch (exit $patchExit): $patchOut" -ForegroundColor Red
            $results.failed++
        }
    } finally {
        Remove-Item $tmpSidecar -ErrorAction SilentlyContinue
        Remove-Item $tmpEnv    -ErrorAction SilentlyContinue
    }
}

Write-Host "`n[african-ai] Sidecar injection complete" -ForegroundColor Cyan
Write-Host "  Patched : $($results.patched)" -ForegroundColor Green
Write-Host "  Skipped : $($results.skipped)" -ForegroundColor DarkGray
Write-Host "  Failed  : $($results.failed)" -ForegroundColor Red
