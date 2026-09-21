#Requires -Version 7.0
<#
.SYNOPSIS
  Wire FNB OAuth credentials into korenet-akskoreneet-korenet-api (Key Vault CSI and/or korenet-secrets).

.PARAMETER ApplyKeyVaultCsi
  Apply SecretProviderClass and mount CSI volume on the API deployment.

.PARAMETER SetKorenetSecrets
  Patch korenet-secrets keys bank-fnb-client-id / bank-fnb-client-secret (do not log values).

.PARAMETER VerifyOnly
  Report whether FnbApi__ClientId/Secret are non-empty in the running pod (no values printed).

.PARAMETER ClientId / ClientSecret
  Used with -SetKorenetSecrets only. Prefer reading from secure prompt if omitted.
#>
[CmdletBinding()]
param(
    [switch] $ApplyKeyVaultCsi,
    [switch] $SetKorenetSecrets,
    [switch] $WireDeployment,
    [switch] $VerifyOnly,
    [string] $ClientId,
    [string] $ClientSecret,
    [string] $Namespace = "korenet",
    [string] $Deployment = "korenet-akskoreneet-korenet-api",
    [string] $KeyVaultName = "koreconfigsa"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$SpcPath = Join-Path $RepoRoot "Infrastructure\k8s\fnb-korenet-api-credentials-spc.yaml"

function Test-KeyVaultFnbSecrets {
    $names = az keyvault secret list --vault-name $KeyVaultName `
        --query "[?name=='FNB-CLIENT-ID' || name=='FNB-CLIENT-SECRET'].name" -o tsv 2>$null
    if (-not $names) { return $false }
    return (($names -contains "FNB-CLIENT-ID") -and ($names -contains "FNB-CLIENT-SECRET"))
}

function Set-KorenetSecretsFnb {
    param([string] $Id, [string] $Secret)
    if ([string]::IsNullOrWhiteSpace($Id)) {
        $Id = Read-Host "FNB client_id (not echoed)"
    }
    if ([string]::IsNullOrWhiteSpace($Secret)) {
        $sec = Read-Host "FNB client_secret" -AsSecureString
        $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
        try { $Secret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
    }
    $idB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Id))
    $secB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Secret))
    $patch = @{
        data = @{
            "bank-fnb-client-id"     = $idB64
            "bank-fnb-client-secret" = $secB64
        }
    } | ConvertTo-Json -Compress
    kubectl patch secret korenet-secrets -n $Namespace --type merge -p $patch | Out-Null
    Write-Host "Patched korenet-secrets (bank-fnb-client-id, bank-fnb-client-secret). Values not logged."
}

function Add-FnbEnvFromKorenetSecrets {
    $depJson = kubectl get deployment $Deployment -n $Namespace -o json | ConvertFrom-Json
    $container = $depJson.spec.template.spec.containers | Where-Object { $_.name -eq "korenet-api" } | Select-Object -First 1
    if (-not $container) { throw "Container korenet-api not found on $Deployment" }

    $want = @(
        @{ name = "FnbApi__ClientId"; key = "bank-fnb-client-id" },
        @{ name = "FnbApi__ClientSecret"; key = "bank-fnb-client-secret" },
        @{ name = "FNB_CLIENT_ID"; key = "bank-fnb-client-id" },
        @{ name = "FNB_CLIENT_SECRET"; key = "bank-fnb-client-secret" }
    )
    $envList = [System.Collections.ArrayList]@($container.env)
    foreach ($w in $want) {
        $exists = $envList | Where-Object { $_.name -eq $w.name }
        if ($exists) { continue }
        [void]$envList.Add(@{
            name = $w.name
            valueFrom = @{
                secretKeyRef = @{
                    name = "korenet-secrets"
                    key = $w.key
                    optional = $true
                }
            }
        })
    }
    $container.env = $envList
    $depJson | ConvertTo-Json -Depth 30 | Set-Content -Path $env:TEMP\korenet-api-fnb-dep.json -Encoding utf8
    kubectl apply -f $env:TEMP\korenet-api-fnb-dep.json | Out-Null
    Remove-Item $env:TEMP\korenet-api-fnb-dep.json -Force -ErrorAction SilentlyContinue
    Write-Host "Deployment env updated with optional FNB secretKeyRefs from korenet-secrets."
}

function Add-FnbCsiMount {
    if (-not (Test-KeyVaultFnbSecrets)) {
        Write-Warning "FNB-CLIENT-ID / FNB-CLIENT-SECRET not found in $KeyVaultName. Create them before CSI mount or pod may fail to start."
    }
    kubectl apply -f $SpcPath | Out-Null
    Write-Host "Applied SecretProviderClass from $SpcPath"

    $depJson = kubectl get deployment $Deployment -n $Namespace -o json | ConvertFrom-Json
    $spec = $depJson.spec.template.spec
    $volName = "fnb-credentials-store"
    $mountPath = "/mnt/fnb-credentials"

    if (-not ($spec.volumes | Where-Object { $_.name -eq $volName })) {
        $spec.volumes = @($spec.volumes) + @(@{
            name = $volName
            csi = @{
                driver = "secrets-store.csi.k8s.io"
                readOnly = $true
                volumeAttributes = @{
                    secretProviderClass = "korenet-akskoreneet-korenet-api-fnb-credentials"
                }
            }
        })
    }

    $container = $spec.containers | Where-Object { $_.name -eq "korenet-api" } | Select-Object -First 1
    if (-not ($container.volumeMounts | Where-Object { $_.name -eq $volName })) {
        $container.volumeMounts = @($container.volumeMounts) + @(@{
            name = $volName
            mountPath = $mountPath
            readOnly = $true
        })
    }

    # Prefer CSI-synced secret when present
    $csiEnv = @(
        @{ name = "FnbApi__ClientId"; secret = "korenet-api-fnb-credentials"; key = "FnbApi__ClientId" },
        @{ name = "FnbApi__ClientSecret"; secret = "korenet-api-fnb-credentials"; key = "FnbApi__ClientSecret" }
    )
    $envList = [System.Collections.ArrayList]@($container.env)
    foreach ($e in $csiEnv) {
        $idx = ($envList | ForEach-Object { $_.name }) -as [array]
        if ($idx -contains $e.name) {
            $envList = $envList | ForEach-Object {
                if ($_.name -eq $e.name) {
                    @{
                        name = $e.name
                        valueFrom = @{
                            secretKeyRef = @{
                                name = $e.secret
                                key = $e.key
                                optional = $true
                            }
                        }
                    }
                } else { $_ }
            }
        } else {
            [void]$envList.Add(@{
                name = $e.name
                valueFrom = @{
                    secretKeyRef = @{
                        name = $e.secret
                        key = $e.key
                        optional = $true
                    }
                }
            })
        }
    }
    $container.env = $envList
    $depJson.spec.template.spec = $spec
    $depJson | ConvertTo-Json -Depth 32 | Set-Content -Path $env:TEMP\korenet-api-fnb-csi.json -Encoding utf8
    kubectl apply -f $env:TEMP\korenet-api-fnb-csi.json | Out-Null
    Remove-Item $env:TEMP\korenet-api-fnb-csi.json -Force -ErrorAction SilentlyContinue
    Write-Host "CSI volume mount and korenet-api-fnb-credentials env refs applied."
}

function Test-FnbPodCreds {
    $out = kubectl exec -n $Namespace "deploy/$Deployment" -c korenet-api -- printenv FnbApi__ClientId 2>$null
    $out2 = kubectl exec -n $Namespace "deploy/$Deployment" -c korenet-api -- printenv FnbApi__ClientSecret 2>$null
    $idSet = -not [string]::IsNullOrWhiteSpace($out)
    $secSet = -not [string]::IsNullOrWhiteSpace($out2)
    Write-Host "FnbApi__ClientId: $(if ($idSet) { 'SET' } else { 'MISSING' })"
    Write-Host "FnbApi__ClientSecret: $(if ($secSet) { 'SET' } else { 'MISSING' })"
    return ($idSet -and $secSet)
}

if ($VerifyOnly) {
    $ok = Test-FnbPodCreds
    exit $(if ($ok) { 0 } else { 1 })
}

if ($WireDeployment) {
    kubectl apply -f $SpcPath 2>$null | Out-Null
    Add-FnbEnvFromKorenetSecrets
    Write-Host "SPC manifest applied (inactive until CSI mount). Env refs wired from korenet-secrets."
    Test-FnbPodCreds | Out-Null
    exit 0
}

if ($SetKorenetSecrets) {
    Set-KorenetSecretsFnb -Id $ClientId -Secret $ClientSecret
    Add-FnbEnvFromKorenetSecrets
    kubectl rollout restart "deployment/$Deployment" -n $Namespace | Out-Null
    kubectl rollout status "deployment/$Deployment" -n $Namespace --timeout=180s
    Test-FnbPodCreds | Out-Null
    exit 0
}

if ($ApplyKeyVaultCsi) {
    Add-FnbCsiMount
    kubectl rollout restart "deployment/$Deployment" -n $Namespace | Out-Null
    kubectl rollout status "deployment/$Deployment" -n $Namespace --timeout=180s
    Test-FnbPodCreds | Out-Null
    exit 0
}

Write-Host @"
FNB OAuth helper [byte 0x9d] no action selected.

  -VerifyOnly              Check pod env (SET/MISSING only)
  -SetKorenetSecrets       Patch korenet-secrets + env (prompts for creds)
  -ApplyKeyVaultCsi        Apply CSI SPC + mount (requires KV secrets first)
  -WireDeployment          Apply SPC YAML + optional korenet-secrets env refs (no creds)

See docs/ops/fnb-oauth-keyvault-runbook.md
"@
