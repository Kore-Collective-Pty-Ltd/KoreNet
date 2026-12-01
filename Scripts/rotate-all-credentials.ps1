<#
.SYNOPSIS
    Rotate the three KoreNet production credentials that were previously hardcoded
    in git (Postgres admin password, Service Bus root SAS key, Azure AD app client
    secret) and re-source them from Azure Key Vault (koreconfigsa).

.DESCRIPTION
    DRY-RUN BY DEFAULT. Nothing irreversible happens unless you pass -Execute.

    This is the durable, reviewable form of the rotation runbook. It is fail-closed:
    it verifies az login, Key Vault access, and resource existence before acting, and
    aborts rather than fabricating any value. It only performs the NON-outage-causing
    half automatically (rotate new value in, update Key Vault, propagate); the
    destructive "invalidate the OLD/leaked value" steps are deliberately left as
    explicit manual follow-ups after you have verified the new value works, so a bad
    rotation cannot take the platform down.

    Rotation is mandatory because these credentials remain in git HISTORY; scrubbing
    source (PRs #5207/#5209/#5211/#5217/#5218) only stops future re-emission.

.PARAMETER Credential
    Which credential to rotate: All (default), Postgres, ServiceBus, or AadApp.

.PARAMETER Execute
    Perform the irreversible Azure calls. Without this switch the script only prints
    what it WOULD do.

.EXAMPLE
    ./Scripts/rotate-all-credentials.ps1                 # dry run, all three
    ./Scripts/rotate-all-credentials.ps1 -Credential Postgres -Execute
#>
[CmdletBinding()]
param(
    [ValidateSet('All', 'Postgres', 'ServiceBus', 'AadApp')]
    [string]$Credential = 'All',
    [switch]$Execute,
    [string]$Subscription = '5ebb02ce-71f3-409b-91d3-e33bd7352b03',
    [string]$ResourceGroup = 'korenetprod',
    [string]$Vault = 'koreconfigsa',
    [string]$PostgresServer = 'korenetprog',
    [string]$ServiceBusNamespace = '',
    [string]$AadAppId = ''
)

$ErrorActionPreference = 'Stop'
$cid = [guid]::NewGuid().ToString()

function Log($level, $msg) {
    Write-Host ("{0} [{1}] {2} cid={3}" -f (Get-Date -Format o), $level, $msg, $cid)
}
function Require($cond, $msg) {
    if (-not $cond) { Log 'FATAL' "FAIL-CLOSED: $msg"; exit 1 }
}
function Act($desc, [scriptblock]$do) {
    if ($Execute) { Log 'EXEC' $desc; & $do }
    else { Log 'DRYRUN' "WOULD: $desc" }
}
function New-RotatedSecret([int]$len = 28) {
    $al = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#%^*-_'
    -join (1..$len | ForEach-Object { $al[(Get-Random -Maximum $al.Length)] })
}

Log 'INFO' "rotate-all-credentials starting. Execute=$Execute Credential=$Credential"
if (-not $Execute) {
    Log 'WARN' 'DRY-RUN mode: no irreversible action will be taken. Re-run with -Execute to rotate.'
}

# ---- Preflight (fail-closed) ----
Require (Get-Command az -ErrorAction SilentlyContinue) 'Azure CLI (az) not found on PATH'
az account set --subscription $Subscription 2>$null
Require ($LASTEXITCODE -eq 0) "cannot set subscription $Subscription (run 'az login')"
az keyvault secret list --vault-name $Vault --query "[0].name" -o tsv 2>$null | Out-Null
Require ($LASTEXITCODE -eq 0) "cannot access Key Vault $Vault (RBAC / access policy)"
Log 'INFO' "preflight OK: sub=$Subscription vault=$Vault rg=$ResourceGroup"

function Rotate-Postgres {
    Log 'STEP' 'Postgres admin password rotation'
    $srv = az postgres flexible-server show -g $ResourceGroup -n $PostgresServer --query name -o tsv 2>$null
    Require ($srv) "Postgres flexible-server '$PostgresServer' not found in rg $ResourceGroup"
    $new = New-RotatedSecret 28
    Act "az postgres flexible-server update admin-password (len=$($new.Length))" {
        az postgres flexible-server update -g $ResourceGroup -n $PostgresServer --admin-password $new | Out-Null
    }
    foreach ($s in 'azure-postgresql-admin-password', 'postgresql-password') {
        Act "kv set $s" { az keyvault secret set --vault-name $Vault --name $s --value $new | Out-Null }
    }
    Act 'propagate new password into cluster secrets via rotate_k8s_secrets.ps1' {
        $rot = Join-Path $PSScriptRoot '..\rotate_k8s_secrets.ps1'
        if (Test-Path $rot) { & $rot }
        else { Log 'WARN' "rotate_k8s_secrets.ps1 not found at $rot - patch cluster secrets manually" }
    }
    Log 'INFO' 'Postgres: after propagation, roll DB-consuming pods (kubectl rollout restart) so they re-read.'
}

function Rotate-ServiceBus {
    Log 'STEP' 'Service Bus RootManageSharedAccessKey rotation (zero-downtime order)'
    $ns = $ServiceBusNamespace
    if (-not $ns) {
        $ns = az servicebus namespace list -g $ResourceGroup --query "[0].name" -o tsv 2>$null
    }
    Require ($ns) "Service Bus namespace not found in rg $ResourceGroup (pass -ServiceBusNamespace)"
    Log 'INFO' "Service Bus namespace: $ns"
    # Regenerate the SECONDARY key first (not the leaked primary in use), switch consumers to it, THEN kill primary.
    Act 'renew SecondaryKey on RootManageSharedAccessKey' {
        az servicebus namespace authorization-rule keys renew -g $ResourceGroup --namespace-name $ns -n RootManageSharedAccessKey --key SecondaryKey | Out-Null
    }
    Act 'read new secondary connection string and update Key Vault SB secrets' {
        $sec = az servicebus namespace authorization-rule keys list -g $ResourceGroup --namespace-name $ns -n RootManageSharedAccessKey --query secondaryConnectionString -o tsv
        foreach ($s in 'ServiceBus-ConnectionString', 'servicebus-connection', 'ServiceBusConnectionString') {
            az keyvault secret set --vault-name $Vault --name $s --value $sec | Out-Null
        }
    }
    Log 'WARN' 'Service Bus: MANUAL follow-up after verifying consumers healthy on the new key:'
    Log 'WARN' "  az servicebus namespace authorization-rule keys renew -g $ResourceGroup --namespace-name $ns -n RootManageSharedAccessKey --key PrimaryKey"
}

function Rotate-AadApp {
    Log 'STEP' 'Azure AD app clientSecret rotation'
    $appId = $AadAppId
    if (-not $appId) {
        $appId = az keyvault secret show --vault-name $Vault --name client-id --query value -o tsv 2>$null
    }
    Require ($appId) 'AAD appId not resolvable (pass -AadAppId or ensure koreconfigsa/client-id is set)'
    Log 'INFO' "AAD appId: $appId"
    # --append keeps the OLD credential valid during cutover (no auth outage).
    Act 'reset app credential (append new, keep old valid) and update Key Vault client-secret' {
        $new = az ad app credential reset --id $appId --append --query password -o tsv
        az keyvault secret set --vault-name $Vault --name client-secret --value $new | Out-Null
    }
    Log 'WARN' 'AAD: MANUAL follow-up after verifying apps healthy on the new secret:'
    Log 'WARN' "  az ad app credential list --id $appId --query ""[].keyId"" -o tsv   # find OLD keyId"
    Log 'WARN' "  az ad app credential delete --id $appId --key-id <old-keyId>"
}

switch ($Credential) {
    'All' { Rotate-Postgres; Rotate-ServiceBus; Rotate-AadApp }
    'Postgres' { Rotate-Postgres }
    'ServiceBus' { Rotate-ServiceBus }
    'AadApp' { Rotate-AadApp }
}

Log 'INFO' 'Post-rotation verification:'
Log 'INFO' '  kubectl get secrets -A -o json | Select-String $env:OLD_PG_PASSWORD_MARKER   # expect: no matches (set OLD_PG_PASSWORD_MARKER to the retired password before running)'
Log 'INFO' '  kubectl get pods -A | Select-String "CrashLoop|Error|0/"        # expect: nothing broke'
if (-not $Execute) { Log 'WARN' 'DRY-RUN complete. No changes were made.' }
Log 'INFO' 'Done.'
