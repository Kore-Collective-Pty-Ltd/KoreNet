<#
.SYNOPSIS
    GATED provisioning of Vector Zulu (VZ)'s OWN scoped identity for KoreNet integration.

.DESCRIPTION
    Creates a dedicated Entra application + service principal for the verified external
    partner "Vector Zulu" and grants it LEAST-PRIVILEGE access to exactly the resources its
    adapter needs. VZ authenticates AS ITSELF; it never receives any KoreNet shared secret,
    mTLS cert, connection string, or webhook.

    SECURITY POSTURE (non-negotiable):
      * This script is STATE-CHANGING and creates an EXTERNAL-PARTY production identity with
        access to production messaging. It is fail-closed on the confirmation gate: it does
        nothing until the exact -ConfirmPhrase is supplied.
      * Any client secret it mints is written DIRECTLY to Key Vault and is NEVER echoed to the
        console, a log, a file, or the welcome zip. Prefer -UseCertificate (no long-lived
        secret at all).
      * It prints only NON-SECRET identifiers (appId, servicePrincipal objectId) so the
        operator can reconcile the grant. VZ collects its credential FROM Key Vault via the
        approved secure-distribution flow.
      * Graph application-permission admin consent and Teams app installation are deliberately
        NOT auto-performed here (they require an admin-consent decision) - they are printed as
        the explicit follow-up steps.

    Run this ONLY after G1 (VZ identity verified out-of-band) is cleared.

.NOTES
    Requires: az CLI logged in as an operator with Entra app-admin + the target RBAC-admin
    rights. Nothing in this script is KoreNet-agent-autonomous; a human runs it under the gate.
#>
[CmdletBinding()]
param(
    # --- required scope inputs (operator supplies real values; no defaults are fabricated) ---
    [string]   $VzDisplayName = "KoreNet-Partner-VectorZulu",   # non-mandatory: default applies
    [Parameter(Mandatory)] [string]   $KeyVaultName,                 # KV to store VZ's credential
    [Parameter(Mandatory)] [string]   $ServiceBusNamespaceResourceId, # /subscriptions/.../namespaces/<ns>
    [Parameter(Mandatory)] [string[]] $EventBusTopics,               # ONLY the topics VZ must emit to
    # --- optional ---
    [string] $GraphSharePointSiteId = "",   # if Phase-6 doc logging is in scope
    [switch] $UseCertificate,                # prefer cert (no long-lived secret) over client secret
    # --- the gate ---
    [Parameter(Mandatory)] [string] $ConfirmPhrase
)

$ErrorActionPreference = "Stop"
$EXPECTED = "CONFIRM PROVISION VECTOR-ZULU IDENTITY"

if ($ConfirmPhrase -ne $EXPECTED) {
    Write-Error "Confirmation gate NOT satisfied. Re-run with -ConfirmPhrase '$EXPECTED'. Nothing was created."
    exit 2
}

Write-Host "== [gate cleared] Provisioning VZ scoped identity: $VzDisplayName =="

# 1) Entra app + service principal (VZ's own identity)
$appId = az ad app create --display-name $VzDisplayName --sign-in-audience AzureADMyOrg --query appId -o tsv
if (-not $appId) { throw "app create failed" }
az ad sp create --id $appId | Out-Null
$spObjectId = az ad sp show --id $appId --query id -o tsv
Write-Host "  appId (client id) = $appId"          # non-secret identifier
Write-Host "  servicePrincipal objectId = $spObjectId"  # non-secret identifier

# 2) Credential -> straight into Key Vault, NEVER echoed. Fail-closed: a credential-store
#    failure ABORTS (the identity is left without a working credential rather than silently
#    reported as done). NOTE: the runner needs Key Vault Certificates Officer (cert path) or
#    Secrets Officer (secret path) RBAC on $KeyVaultName, in addition to Entra app-admin.
if ($UseCertificate) {
    # Cert-based: KV generates the cert; VZ collects the public+private via secure KV access.
    $certName = "vz-client-cert"
    # Pass the default policy via a temp FILE (inline "$(...)" JSON is mangled by PowerShell).
    $polFile = Join-Path $env:TEMP "vz_cert_policy.json"
    az keyvault certificate get-default-policy -o json | Set-Content -Path $polFile -Encoding ascii
    (Get-Content $polFile -Raw).Replace('CN=CLIGetDefaultPolicy', "CN=$VzDisplayName") |
        Set-Content -Path $polFile -Encoding ascii
    az keyvault certificate create --vault-name $KeyVaultName --name $certName --policy "@$polFile" | Out-Null
    $certRc = $LASTEXITCODE
    Remove-Item $polFile -ErrorAction SilentlyContinue
    if ($certRc -ne 0) {
        throw "cert creation in Key Vault '$KeyVaultName' FAILED (exit $certRc). The identity ($appId) " +
              "exists but has NO credential. Grant the runner 'Key Vault Certificates Officer' on " +
              "'$KeyVaultName' (or use a vault you can write to) and re-run. Fail-closed: not reported as done."
    }
    Write-Host "  [cert] created '$certName' in Key Vault '$KeyVaultName'."
    Write-Host "  NEXT: bind the cert public key to app $appId (az ad app credential reset --cert), then"
    Write-Host "        grant VZ read on THIS cert only via a scoped KV access policy."
} else {
    # Secret-based: mint once, store in KV, never print the value.
    $secretJson = az ad app credential reset --id $appId --append --years 1 -o json
    if ($LASTEXITCODE -ne 0) { throw "app credential reset FAILED for $appId. Fail-closed." }
    $secretVal  = ($secretJson | ConvertFrom-Json).password
    az keyvault secret set --vault-name $KeyVaultName --name "vz-client-secret" --value $secretVal | Out-Null
    $secretRc = $LASTEXITCODE
    Remove-Variable secretVal -ErrorAction SilentlyContinue   # scrub from memory
    if ($secretRc -ne 0) {
        throw "storing the client secret in Key Vault '$KeyVaultName' FAILED (exit $secretRc). A credential " +
              "was minted on $appId but NOT persisted to KV. Grant the runner 'Key Vault Secrets Officer' on " +
              "'$KeyVaultName' and re-run. Fail-closed: not reported as done."
    }
    Write-Host "  [secret] minted and stored at KV '$KeyVaultName' secret 'vz-client-secret' (value NOT displayed)."
    Write-Host "  NEXT: grant VZ read on THIS secret only via a scoped KV access policy; VZ collects it there."
}

# 3) EventBus (Service Bus) - Data Sender on ONLY the required topics (least privilege).
#    Topics are created if absent (idempotent) so partners emit to a DEDICATED, isolated
#    topic (e.g. 'integration-partners') rather than any core error/settlement topic.
#    RG + namespace name are parsed from the resource id (no extra params, no guessing).
if ($ServiceBusNamespaceResourceId -notmatch '/resourceGroups/(?<rg>[^/]+)/.*/namespaces/(?<ns>[^/]+)$') {
    throw "ServiceBusNamespaceResourceId is not a well-formed namespace id: $ServiceBusNamespaceResourceId"
}
$sbRg = $Matches['rg']; $sbNs = $Matches['ns']
foreach ($topic in $EventBusTopics) {
    $exists = az servicebus topic show --namespace-name $sbNs --resource-group $sbRg --name $topic --query "name" -o tsv 2>$null
    if (-not $exists) {
        az servicebus topic create --namespace-name $sbNs --resource-group $sbRg --name $topic | Out-Null
        Write-Host "  created dedicated partner topic '$topic' in '$sbNs'"
    } else {
        Write-Host "  topic '$topic' already exists in '$sbNs'"
    }
    $scope = "$ServiceBusNamespaceResourceId/topics/$topic"
    az role assignment create --assignee $spObjectId `
        --role "Azure Service Bus Data Sender" --scope $scope | Out-Null
    Write-Host "  granted 'Azure Service Bus Data Sender' on topic '$topic' (least privilege)"
}

# 4) Graph / SharePoint (Phase 6) - printed as a gated admin-consent follow-up, NOT auto-consented
if ($GraphSharePointSiteId) {
    Write-Host "  Phase-6 (docs): grant app $appId the MINIMUM Graph app permission for site"
    Write-Host "                  '$GraphSharePointSiteId' and ADMIN-CONSENT it (operator decision)."
}

Write-Host ""
Write-Host "== DONE. VZ has its OWN scoped identity. No KoreNet shared secret was disclosed. =="
Write-Host "   Deliver to VZ (via secure channel, NOT the welcome zip): appId=$appId + the"
Write-Host "   Key-Vault-held credential (scoped access), the validation/inbound endpoint specs,"
Write-Host "   and the KoreID FORMAT (not the tables). Teams (Phase 8): install VZ's app to the"
Write-Host "   Infrastructure/Integration channel under admin consent - separate gated step."
