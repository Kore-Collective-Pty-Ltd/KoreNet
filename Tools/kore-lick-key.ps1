#!/usr/bin/env pwsh
<#
.SYNOPSIS
    kore-lick-key -- KoreNet LICK/Lock key manager CLI

.DESCRIPTION
    Usage:  kore-lick-key  <command>  [options]

    COMMANDS
    --------
    generate        Generate a new LICK + Lock key pair (no writes)
    rotate          Generate + write to AKV + patch K8s secret
    verify          Verify current keys in AKV and K8s match
    show            Print current key values (masked) from AKV
    export          Print helm --set-string and kubectl override lines
    apply-k8s       Patch korenet-secrets in-cluster from current AKV values
    apply-manifest  Apply k8s/vector-zulu-lick-secret.yaml via kubectl
    version         Print tool version
    help            Show this help

    OPTIONS
    -------
    -Tenant       Tenant ID            [default: vector-zulu]
    -Vault        Azure Key Vault name [default: koreconfigsa]
    -Namespace    K8s namespace        [default: korenet]
    -Secret       K8s secret name      [default: korenet-secrets]
    -DryRun       Print what would happen; write nothing
    -Quiet        Suppress headers

    EXAMPLES
    --------
    kore-lick-key generate
    kore-lick-key rotate
    kore-lick-key rotate -DryRun
    kore-lick-key verify
    kore-lick-key show
    kore-lick-key export
    kore-lick-key apply-k8s
    kore-lick-key apply-manifest
    kore-lick-key rotate -Tenant acme-corp -Vault mykorekeyvault

    Classification : SOVEREIGN - INSTITUTIONAL GRADE - LICK-SIGNED - FAIL-CLOSED
    Kore Collective (Pty) Ltd - 2020/118214/07
    Version : 77.7.7

.PARAMETER Command
    The subcommand to run.
.PARAMETER Tenant
    Tenant ID used to derive AKV secret names and K8s data keys.
.PARAMETER Vault
    Azure Key Vault name (default: koreconfigsa).
.PARAMETER Namespace
    Kubernetes namespace (default: korenet).
.PARAMETER Secret
    Kubernetes secret name (default: korenet-secrets).
.PARAMETER DryRun
    Print all actions without writing anything.
.PARAMETER Quiet
    Suppress banner and step headers.
#>

param(
    [Parameter(Position = 0)]
    [ValidateSet('generate','rotate','verify','show','export','apply-k8s','apply-manifest','version','help')]
    [string]$Command = 'help',

    [string]$Tenant    = 'vector-zulu',
    [string]$Vault     = 'koreconfigsa',
    [string]$Namespace = 'korenet',
    [string]$Secret    = 'korenet-secrets',
    [switch]$DryRun,
    [switch]$Quiet
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$TOOL_VERSION = '77.7.7'

function Write-Banner {
    if ($Quiet) { return }
    Write-Host ""
    Write-Host "================================================================" -ForegroundColor DarkCyan
    Write-Host "   KoreNet LICK Key Manager  v$TOOL_VERSION" -ForegroundColor Cyan
    Write-Host "   Tenant: $Tenant  |  Vault: $Vault  |  Namespace: $Namespace" -ForegroundColor DarkGray
    Write-Host "================================================================" -ForegroundColor DarkCyan
    Write-Host ""
}

function Write-Step([int]$n, [string]$msg) {
    if ($Quiet) { return }
    Write-Host "  [$n] $msg" -ForegroundColor Cyan
}

function Write-Ok([string]$msg)   { Write-Host "      [OK] $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "      [!!] $msg" -ForegroundColor Yellow }
function Write-Err([string]$msg)  { Write-Host "      [XX] $msg" -ForegroundColor Red }
function Write-Dry([string]$msg)  { Write-Host "      [DRY-RUN] $msg" -ForegroundColor Magenta }
function Write-Info([string]$msg) { Write-Host "      $msg" -ForegroundColor White }

function Mask([string]$s) {
    if ([string]::IsNullOrEmpty($s) -or $s.Length -le 8) { return '****(empty)****' }
    return "$($s.Substring(0,6))...$($s.Substring($s.Length-6))"
}

function Get-AkvLickName { return "$($Tenant.ToUpper())-LICK-KEY" }
function Get-AkvLockName { return "$($Tenant.ToUpper())-LOCK-KEY" }
function Get-K8sLickKey  { return "$Tenant-lick-key" }
function Get-K8sLockKey  { return "$Tenant-lock-key" }

function Assert-AzCli {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
        throw "az CLI not found. Install: https://aka.ms/installazurecliwindows"
    }
    $account = az account show --query name -o tsv 2>$null
    if (-not $account) { throw "Not logged in to Azure. Run: az login" }
    Write-Ok "az CLI authenticated ($account)"
}

function Assert-Kubectl {
    if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
        throw "kubectl not found. Install: https://kubernetes.io/docs/tasks/tools/"
    }
    $ctx = kubectl config current-context 2>$null
    if (-not $ctx) { throw "No kubectl context active. Run: az aks get-credentials --resource-group <rg> --name <cluster>" }
    Write-Ok "kubectl context: $ctx"
}

function New-LickKeyPair {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $lickBytes = [byte[]]::new(64)
    $rng.GetBytes($lickBytes)
    $lickB64 = [Convert]::ToBase64String($lickBytes)

    $hmac      = [System.Security.Cryptography.HMACSHA256]::new($lickBytes)
    $lockInput = [System.Text.Encoding]::UTF8.GetBytes("vault-withdrawal:${Tenant}:lock")
    $lockBytes = $hmac.ComputeHash($lockInput)
    $lockB64   = [Convert]::ToBase64String($lockBytes)

    return @{ LickKeyB64 = $lickB64; LockKeyB64 = $lockB64 }
}

function Write-ToAkv([string]$KeyName, [string]$Value) {
    if ($DryRun) { Write-Dry "az keyvault secret set --vault-name $Vault --name $KeyName --value <value>"; return }
    az keyvault secret set --vault-name $Vault --name $KeyName --value $Value --output none
    Write-Ok "AKV [$Vault] <- $KeyName stored"
}

function Read-FromAkv([string]$KeyName) {
    $val = az keyvault secret show --vault-name $Vault --name $KeyName --query value -o tsv 2>$null
    if (-not $val) { throw "AKV secret '$KeyName' not found in vault '$Vault'" }
    return $val
}

function Write-ToK8s([string]$lickB64, [string]$lockB64) {
    $lickKey = Get-K8sLickKey
    $lockKey = Get-K8sLockKey
    $lickK8s = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($lickB64))
    $lockK8s = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($lockB64))
    $patchJson = '{"data":{"' + $lickKey + '":"' + $lickK8s + '","' + $lockKey + '":"' + $lockK8s + '"}}'
    if ($DryRun) { Write-Dry "kubectl patch secret $Secret -n $Namespace --type merge --patch <json>"; return }
    kubectl patch secret $Secret --namespace $Namespace --type merge --patch $patchJson
    Write-Ok "K8s [$Namespace/$Secret] <- $lickKey, $lockKey patched"
}

function Invoke-Generate {
    Write-Step 1 "Generating LICK + Lock key pair (CSPRNG, no writes)"
    $pair = New-LickKeyPair
    Write-Host ""
    Write-Host "  LICK Key (512-bit HMAC-SHA256, Base64):" -ForegroundColor White
    Write-Host "  $($pair.LickKeyB64)" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "  Lock Key (HMAC-SHA256 derived from LICK):" -ForegroundColor White
    Write-Host "  $($pair.LockKeyB64)" -ForegroundColor Yellow
    Write-Host ""
    Write-Info "AKV name (LICK) : $(Get-AkvLickName)"
    Write-Info "AKV name (Lock) : $(Get-AkvLockName)"
    Write-Info "K8s data keys   : $(Get-K8sLickKey) / $(Get-K8sLockKey)"
    Write-Host ""
    Write-Warn "Keys printed only. Run 'rotate' to persist."
    return $pair
}

function Invoke-Rotate {
    Write-Step 1 "Checking prerequisites"
    Assert-AzCli
    Assert-Kubectl

    Write-Step 2 "Generating new LICK + Lock key pair"
    $pair = New-LickKeyPair
    Write-Ok "LICK key: $(Mask $pair.LickKeyB64)  (64 bytes)"
    Write-Ok "Lock key: $(Mask $pair.LockKeyB64)  (32 bytes)"

    Write-Step 3 "Writing to Azure Key Vault ($Vault)"
    Write-ToAkv (Get-AkvLickName) $pair.LickKeyB64
    Write-ToAkv (Get-AkvLockName) $pair.LockKeyB64

    Write-Step 4 "Patching K8s secret ($Namespace / $Secret)"
    Write-ToK8s $pair.LickKeyB64 $pair.LockKeyB64

    Write-Step 5 "Ready-to-run Helm upgrade command"
    $lickVal = $pair.LickKeyB64
    $lockVal = $pair.LockKeyB64
    Write-Host ""
    Write-Host "  helm upgrade --install korenet-ops ./infra/helm/korenet-umbrella ``" -ForegroundColor White
    Write-Host "    --namespace $Namespace ``" -ForegroundColor White
    Write-Host "    --set-string `"vectorZulu.lickKeyB64=$lickVal`" ``" -ForegroundColor White
    Write-Host "    --set-string `"vectorZulu.lockKeyB64=$lockVal`" ``" -ForegroundColor White
    Write-Host "    --set `"image.tag=$TOOL_VERSION`"" -ForegroundColor White
    Write-Host ""
    Write-Ok "Rotation complete"
    Write-Host ""
}

function Invoke-Verify {
    Write-Step 1 "Checking prerequisites"
    Assert-AzCli
    Assert-Kubectl

    Write-Step 2 "Reading keys from AKV ($Vault)"
    $akvLick = Read-FromAkv (Get-AkvLickName)
    $akvLock = Read-FromAkv (Get-AkvLockName)
    Write-Ok "AKV LICK : $(Mask $akvLick)"
    Write-Ok "AKV Lock : $(Mask $akvLock)"

    Write-Step 3 "Reading keys from K8s ($Namespace / $Secret)"
    $lickKey = Get-K8sLickKey
    $lockKey = Get-K8sLockKey
    $k8sLickRaw = kubectl get secret $Secret -n $Namespace -o "jsonpath={.data.$lickKey}" 2>$null
    $k8sLockRaw = kubectl get secret $Secret -n $Namespace -o "jsonpath={.data.$lockKey}" 2>$null

    if (-not $k8sLickRaw) { Write-Err "K8s key '$lickKey' not found in secret '$Secret'"; return }
    if (-not $k8sLockRaw) { Write-Err "K8s key '$lockKey' not found in secret '$Secret'"; return }

    $k8sLick = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($k8sLickRaw))
    $k8sLock = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($k8sLockRaw))
    Write-Ok "K8s LICK : $(Mask $k8sLick)"
    Write-Ok "K8s Lock : $(Mask $k8sLock)"

    Write-Step 4 "Comparing AKV vs K8s"
    if ($akvLick -eq $k8sLick) { Write-Ok "LICK keys match [OK]" }
    else                        { Write-Err "LICK mismatch -- run: kore-lick-key apply-k8s" }
    if ($akvLock -eq $k8sLock) { Write-Ok "Lock keys match [OK]" }
    else                        { Write-Err "Lock mismatch -- run: kore-lick-key apply-k8s" }

    Write-Step 5 "Verifying lock key derivation integrity"
    $lickBytes = [Convert]::FromBase64String($akvLick)
    $hmac      = [System.Security.Cryptography.HMACSHA256]::new($lickBytes)
    $lockInput = [System.Text.Encoding]::UTF8.GetBytes("vault-withdrawal:${Tenant}:lock")
    $expected  = [Convert]::ToBase64String($hmac.ComputeHash($lockInput))
    if ($expected -eq $akvLock) { Write-Ok "Lock key correctly derived from LICK key" }
    else                         { Write-Err "Lock key derivation mismatch -- keys may have been set independently" }
    Write-Host ""
}

function Invoke-Show {
    Write-Step 1 "Checking prerequisites"
    Assert-AzCli

    Write-Step 2 "Reading from AKV ($Vault)"
    $lick = Read-FromAkv (Get-AkvLickName)
    $lock = Read-FromAkv (Get-AkvLockName)
    $lickLen = [Convert]::FromBase64String($lick).Length
    $lockLen = [Convert]::FromBase64String($lock).Length
    Write-Host ""
    Write-Info "AKV secret : $(Get-AkvLickName)"
    Write-Host "      LICK Key   : $(Mask $lick)" -ForegroundColor Yellow
    Write-Info "Length     : $lickLen bytes  ($($lick.Length) chars base64)"
    Write-Host ""
    Write-Info "AKV secret : $(Get-AkvLockName)"
    Write-Host "      Lock Key   : $(Mask $lock)" -ForegroundColor Yellow
    Write-Info "Length     : $lockLen bytes  ($($lock.Length) chars base64)"
    Write-Host ""
    Write-Warn "Use 'rotate' to generate fresh keys. Use 'export' for deployment commands."
    Write-Host ""
}

function Invoke-Export {
    Write-Step 1 "Checking prerequisites"
    Assert-AzCli

    Write-Step 2 "Reading current keys from AKV"
    $lick    = Read-FromAkv (Get-AkvLickName)
    $lock    = Read-FromAkv (Get-AkvLockName)
    $lickKey = Get-K8sLickKey
    $lockKey = Get-K8sLockKey
    $lickK8s = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($lick))
    $lockK8s = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($lock))

    Write-Host ""
    Write-Host "  -- Helm upgrade -----------------------------------------" -ForegroundColor DarkCyan
    Write-Host ""
    Write-Host "  helm upgrade --install korenet-ops ./infra/helm/korenet-umbrella ``" -ForegroundColor White
    Write-Host "    --namespace $Namespace ``" -ForegroundColor White
    Write-Host "    --set-string `"vectorZulu.lickKeyB64=$lick`" ``" -ForegroundColor White
    Write-Host "    --set-string `"vectorZulu.lockKeyB64=$lock`" ``" -ForegroundColor White
    Write-Host "    --set `"image.tag=$TOOL_VERSION`"" -ForegroundColor White
    Write-Host ""
    Write-Host "  -- kubectl create secret (bootstrap / DR) ---------------" -ForegroundColor DarkCyan
    Write-Host ""
    Write-Host "  kubectl create secret generic $Secret ``" -ForegroundColor White
    Write-Host "    --namespace $Namespace ``" -ForegroundColor White
    Write-Host "    --from-literal=${lickKey}=`"$lick`" ``" -ForegroundColor White
    Write-Host "    --from-literal=${lockKey}=`"$lock`" ``" -ForegroundColor White
    Write-Host "    --dry-run=client -o yaml | kubectl apply -f -" -ForegroundColor White
    Write-Host ""
    Write-Host "  -- Raw K8s .data values (double-encoded base64) ---------" -ForegroundColor DarkCyan
    Write-Host "  ${lickKey}: $lickK8s" -ForegroundColor DarkGray
    Write-Host "  ${lockKey}: $lockK8s" -ForegroundColor DarkGray
    Write-Host ""
}

function Invoke-ApplyK8s {
    Write-Step 1 "Checking prerequisites"
    Assert-AzCli
    Assert-Kubectl

    Write-Step 2 "Reading current keys from AKV ($Vault)"
    $lick = Read-FromAkv (Get-AkvLickName)
    $lock = Read-FromAkv (Get-AkvLockName)
    Write-Ok "LICK : $(Mask $lick)"
    Write-Ok "Lock : $(Mask $lock)"

    Write-Step 3 "Patching K8s secret ($Namespace / $Secret)"
    Write-ToK8s $lick $lock
    Write-Host ""
}

function Invoke-ApplyManifest {
    Write-Step 1 "Checking prerequisites"
    Assert-Kubectl

    $candidates = @(
        (Join-Path $PSScriptRoot '..\..\..\k8s\vector-zulu-lick-secret.yaml'),
        (Join-Path $PSScriptRoot '..\..\k8s\vector-zulu-lick-secret.yaml'),
        (Join-Path (Get-Location) 'k8s\vector-zulu-lick-secret.yaml')
    )
    $manifestPath = $null
    foreach ($c in $candidates) {
        if (Test-Path $c) { $manifestPath = (Resolve-Path $c).Path; break }
    }
    if (-not $manifestPath) {
        throw "Manifest not found. Expected: k8s/vector-zulu-lick-secret.yaml relative to repo root."
    }

    Write-Step 2 "Applying manifest: $manifestPath"
    if ($DryRun) {
        Write-Dry "kubectl apply -f `"$manifestPath`" --dry-run=server"
        kubectl apply -f $manifestPath --dry-run=server
    } else {
        kubectl apply -f $manifestPath
    }
    Write-Ok "Manifest applied"
    Write-Host ""
}

function Show-Help {
    Write-Host (Get-Content $PSCommandPath | Select-Object -First 50 | Select-String -NotMatch '^<#|^#>' | ForEach-Object { $_.Line }) -Separator "`n"
}

# ── Entry point ────────────────────────────────────────────────────────────────

Write-Banner

switch ($Command) {
    'generate'       { Invoke-Generate }
    'rotate'         { Invoke-Rotate }
    'verify'         { Invoke-Verify }
    'show'           { Invoke-Show }
    'export'         { Invoke-Export }
    'apply-k8s'      { Invoke-ApplyK8s }
    'apply-manifest' { Invoke-ApplyManifest }
    'version'        { Write-Host "kore-lick-key v$TOOL_VERSION" }
    'help'           { Show-Help }
    default {
        Write-Err "Unknown command: $Command"
        Write-Host ""
        Write-Host "  Run: kore-lick-key help" -ForegroundColor Yellow
        exit 1
    }
}
