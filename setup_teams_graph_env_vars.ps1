# ═══════════════════════════════════════════════════════════════════════════
# TEAMS & MICROSOFT GRAPH API - Environment Variables Setup
# KoreNet Platform - Version 7.7.7
# This script sets all environment variables required for Teams integration
# ═══════════════════════════════════════════════════════════════════════════

Write-Host "═══════════════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "KoreNet Teams & Microsoft Graph API - Environment Setup" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""

# Function to generate cryptographically strong secret
function New-SecureSecret {
    param([int]$Length = 64)
    $bytes = New-Object byte[] $Length
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    return [Convert]::ToBase64String($bytes)
}

# Function to generate HMAC secret (hex format)
function New-HmacSecret {
    param([int]$Length = 64)
    $bytes = New-Object byte[] $Length
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLower()
}

# Function to set environment variable (User scope for persistence)
function Set-KoreNetEnvVar {
    param(
        [string]$Name,
        [string]$Value,
        [switch]$Secret
    )
    
    if ($Secret) {
        Write-Host "  [SET] $Name = ********" -ForegroundColor Green
    } else {
        Write-Host "  [SET] $Name = $Value" -ForegroundColor Green
    }
    
    [Environment]::SetEnvironmentVariable($Name, $Value, [EnvironmentVariableTarget]::User)
    [Environment]::SetEnvironmentVariable($Name, $Value, [EnvironmentVariableTarget]::Process)
}

Write-Host "Step 1: Azure AD / Microsoft Graph Configuration" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Azure AD Tenant & App Registration (production KoreNet M365 tenant)
$tenantId = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
$clientId = "ec240c51-f030-4c33-8691-55d7a9dffb0b"
if ($env:TEAMS_CLIENT_SECRET) {
    $clientSecret = $env:TEAMS_CLIENT_SECRET
}
elseif (Get-Command az -ErrorAction SilentlyContinue) {
    $clientSecret = az keyvault secret show --vault-name koreconfigsa --name teams-client-secret --query value -o tsv 2>$null
}
if (-not $clientSecret) {
    $clientSecret = New-SecureSecret -Length 48
    Write-Warning "Using generated client secret placeholder; set TEAMS_CLIENT_SECRET or populate Key Vault teams-client-secret"
}

Set-KoreNetEnvVar -Name "AZURE_TEAMS_TENANT_ID" -Value $tenantId
Set-KoreNetEnvVar -Name "AZURE_TEAMS_CLIENT_ID" -Value $clientId
Set-KoreNetEnvVar -Name "AZURE_TEAMS_CLIENT_SECRET" -Value $clientSecret -Secret

# Certificate thumbprint (optional - use instead of client secret in production)
Set-KoreNetEnvVar -Name "AZURE_TEAMS_CERT_THUMBPRINT" -Value ""

Write-Host ""
Write-Host "Step 2: Teams Team and Channel IDs" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Main Teams team ID (KoreNet) ? synced from infra/teams/eventbus-channel-ids.json
$teamId = "fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4"
Set-KoreNetEnvVar -Name "TEAMS_TEAM_ID" -Value $teamId

# Channel IDs (KoreNet team ? EventBus + operations routing)
Set-KoreNetEnvVar -Name "TEAMS_OPS_CHANNEL_ID" -Value "19:fcd6cdda961c4e0085a1273eafe77a9f@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_GBCC_CHANNEL_ID" -Value "19:c87e3c321b5b47b3953982b9e7cb67ce@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_ERRORS_CHANNEL_ID" -Value "19:ef98285b118a4155a3d8f2378ea9cb4e@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_PAYMENTMIRROR_CHANNEL_ID" -Value "19:944ba244359d4b2f9ecffc0cecc26b7c@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_TREASURY_CHANNEL_ID" -Value "19:fee1d1758efc40909d6d5fede9d9ec3b@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_COMPLIANCE_CHANNEL_ID" -Value "19:3FGprmYw0VW-yltCn765zB_sRLcLOj15p337jC5KyOk1@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_BANK_ESCALATIONS_CHANNEL_ID" -Value "19:5af2329c078345b08b8bad6451af7b1f@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_FNB" -Value "19:eeec33b619764a81820b8b7da9af736f@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_CAPITEC" -Value "19:893b84a846d74f98bff5104faa41fea4@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_ABSA" -Value "19:47d6742054aa4bdea5b96a04fe843ada@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_STANDARDBANK" -Value "19:ebfb568497cc460e8d40a8d8ba437826@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_NEDBANK" -Value "19:5929de85fddc4f7c9200e7940b1aed7f@thread.tacv2"

Write-Host ""
Write-Host "Step 4: Teams Webhooks (Legacy Incoming Webhooks)" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Teams incoming webhooks (for OpsNotifications and RetroOps alerts)
# NOTE: Replace with actual webhook URLs from Teams connectors
$webhookOps = "https://korenet.webhook.office.com/webhookb2/TENANT-ID@GUID/IncomingWebhook/CHANNEL-GUID/WEBHOOK-GUID"
$webhookAlerts = "https://korenet.webhook.office.com/webhookb2/TENANT-ID@GUID/IncomingWebhook/CHANNEL-GUID/WEBHOOK-GUID"
$webhookPayments = "https://korenet.webhook.office.com/webhookb2/TENANT-ID@GUID/IncomingWebhook/CHANNEL-GUID/WEBHOOK-GUID"
$webhookSettlement = "https://korenet.webhook.office.com/webhookb2/TENANT-ID@GUID/IncomingWebhook/CHANNEL-GUID/WEBHOOK-GUID"
$webhookCompliance = "https://korenet.webhook.office.com/webhookb2/TENANT-ID@GUID/IncomingWebhook/CHANNEL-GUID/WEBHOOK-GUID"
$webhookGBCC = "https://korenet.webhook.office.com/webhookb2/TENANT-ID@GUID/IncomingWebhook/CHANNEL-GUID/WEBHOOK-GUID"

Set-KoreNetEnvVar -Name "TEAMS_WEBHOOK_URL" -Value $webhookOps
Set-KoreNetEnvVar -Name "MSTEAMS_OPS_WEBHOOK" -Value $webhookOps
Set-KoreNetEnvVar -Name "MSTEAMS_ALERTS_WEBHOOK" -Value $webhookAlerts
Set-KoreNetEnvVar -Name "MSTEAMS_PAYMENTS_WEBHOOK" -Value $webhookPayments
Set-KoreNetEnvVar -Name "MSTEAMS_SETTLEMENT_WEBHOOK" -Value $webhookSettlement
Set-KoreNetEnvVar -Name "MSTEAMS_COMPLIANCE_WEBHOOK" -Value $webhookCompliance
Set-KoreNetEnvVar -Name "MSTEAMS_GBCC_WEBHOOK" -Value $webhookGBCC

Write-Host ""
Write-Host "Step 5: Teams Bot Configuration" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Teams Bot App ID and Secret (from Azure Bot Service)
# NOTE: Replace with actual bot app registration values
$botAppId = "c3d4e5f6-a7b8-9012-cdef-123456789012"
$botAppSecret = New-SecureSecret -Length 48

Set-KoreNetEnvVar -Name "TEAMS_BOT_APP_ID" -Value $botAppId
Set-KoreNetEnvVar -Name "TEAMS_BOT_APP_SECRET" -Value $botAppSecret -Secret

Write-Host ""
Write-Host "Step 6: Security Secrets" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Card token HMAC secret (for adaptive card security)
$cardHmacSecret = New-HmacSecret -Length 64
Set-KoreNetEnvVar -Name "TEAMS_CARD_HMAC_SECRET" -Value $cardHmacSecret -Secret

Write-Host ""
Write-Host "Step 7: Azure Storage Configuration" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Azure Storage connection string (for escalation packs and audit logs)
# NOTE: Replace with actual Azure Storage account connection string
$storageConnectionString = "DefaultEndpointsProtocol=https;AccountName=korenetstorage;AccountKey=REPLACE_WITH_ACTUAL_KEY;EndpointSuffix=core.windows.net"
Set-KoreNetEnvVar -Name "TEAMS_STORAGE_CONNECTION_STRING" -Value $storageConnectionString -Secret

Write-Host ""
Write-Host "Step 8: Verification" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Verify environment variables are set in current session
$requiredVars = @(
    "AZURE_TEAMS_TENANT_ID",
    "AZURE_TEAMS_CLIENT_ID",
    "AZURE_TEAMS_CLIENT_SECRET",
    "TEAMS_TEAM_ID",
    "TEAMS_OPS_CHANNEL_ID",
    "TEAMS_TREASURY_CHANNEL_ID",
    "TEAMS_COMPLIANCE_CHANNEL_ID",
    "TEAMS_BANK_ESCALATIONS_CHANNEL_ID",
    "TEAMS_CARD_HMAC_SECRET",
    "TEAMS_STORAGE_CONNECTION_STRING",
    "TEAMS_BOT_APP_ID",
    "TEAMS_BOT_APP_SECRET"
)

$allSet = $true
foreach ($var in $requiredVars) {
    $value = [Environment]::GetEnvironmentVariable($var, [EnvironmentVariableTarget]::Process)
    if ([string]::IsNullOrWhiteSpace($value)) {
        Write-Host "  [MISSING] $var" -ForegroundColor Red
        $allSet = $false
    } else {
        Write-Host "  [OK] $var" -ForegroundColor Green
    }
}

Write-Host ""
if ($allSet) {
    Write-Host "✓ All required environment variables are set!" -ForegroundColor Green
} else {
    Write-Host "⚠ Some environment variables are missing. Please review the output above." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "═══════════════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Azure AD App Registration:" -ForegroundColor White
Write-Host "   - Go to https://portal.azure.com → Azure Active Directory → App registrations" -ForegroundColor Gray
Write-Host "   - Create new app registration or use existing" -ForegroundColor Gray
Write-Host "   - Update AZURE_TEAMS_TENANT_ID and AZURE_TEAMS_CLIENT_ID above" -ForegroundColor Gray
Write-Host "   - Create a client secret and update AZURE_TEAMS_CLIENT_SECRET" -ForegroundColor Gray
Write-Host ""
Write-Host "2. API Permissions (Grant admin consent):" -ForegroundColor White
Write-Host "   Application:" -ForegroundColor Gray
Write-Host "   - Channel.ReadBasic.All, Team.ReadBasic.All, TeamMember.Read.All" -ForegroundColor Gray
Write-Host "   - User.Read.All, Group.Read.All, GroupMember.Read.All" -ForegroundColor Gray
Write-Host "   - Mail.Send (required for MicrosoftGraphEmailService /users/{mailbox}/sendMail)" -ForegroundColor Gray
Write-Host "   - TeamsAppInstallation.ReadWriteForTeam.All" -ForegroundColor Gray
Write-Host "   - TeamsAppInstallation.ReadWriteSelfForTeam.All" -ForegroundColor Gray
Write-Host "   Delegated:" -ForegroundColor Gray
Write-Host "   - Chat.ReadWrite, ChannelMessage.Send" -ForegroundColor Gray
Write-Host "   - TeamsAppInstallation.ReadWriteForTeam" -ForegroundColor Gray
Write-Host "   - TeamsAppInstallation.ReadWriteSelfForTeam" -ForegroundColor Gray
Write-Host ""
Write-Host "   Teams manifest RSC (per-team, not Entra admin consent):" -ForegroundColor Gray
Write-Host "   - ChannelMessage.Send.Group (Graph thread replies via app token)" -ForegroundColor Gray
Write-Host "   - ChannelMessage.Read.Group" -ForegroundColor Gray
Write-Host "   - Declared in MSTeamsNotification.Module/TeamsAppManifest/manifest.json" -ForegroundColor Gray
Write-Host "   - Re-upload/sideload app package; install bot in each target team" -ForegroundColor Gray
Write-Host ""
Write-Host "   GitHub (Kore-Collective-Pty-Ltd/KoreNet — runtime token, not in ZIP):" -ForegroundColor Gray
Write-Host "   - Set GITHUB_TOKEN (repo-scoped GitHub App or fine-grained PAT)" -ForegroundColor Gray
Write-Host "   - API: GET /api/v1/github/repository-access" -ForegroundColor Gray
Write-Host ""
Write-Host "   Event Hub callbacks:" -ForegroundColor Gray
Write-Host "   - POST /api/v1/callbacks/events (X-KoreNet-AgentId, X-KoreNet-Topic)" -ForegroundColor Gray
Write-Host "   - KoreNet:EventHub:FullyQualifiedNamespace / EVENTHUB_FQNS" -ForegroundColor Gray
Write-Host ""
Write-Host "3. Teams Setup:" -ForegroundColor White
Write-Host "   - Create 'KoreNet Operations' team in Microsoft Teams" -ForegroundColor Gray
Write-Host "   - Create channels: Ops, Treasury, Compliance, Escalations, RetroOps" -ForegroundColor Gray
Write-Host "   - Get Team ID and Channel IDs (use Graph Explorer or Teams admin)" -ForegroundColor Gray
Write-Host "   - Update TEAMS_TEAM_ID and channel ID variables above" -ForegroundColor Gray
Write-Host ""
Write-Host "4. Incoming Webhooks (for notifications):" -ForegroundColor White
Write-Host "   - Add 'Incoming Webhook' connector to each channel" -ForegroundColor Gray
Write-Host "   - Update webhook URL variables above" -ForegroundColor Gray
Write-Host ""
Write-Host "5. Azure Storage:" -ForegroundColor White
Write-Host "   - Create storage account 'korenetstorage'" -ForegroundColor Gray
Write-Host "   - Create containers: 'escalation-packs' and 'teams-audit-logs'" -ForegroundColor Gray
Write-Host "   - Update TEAMS_STORAGE_CONNECTION_STRING" -ForegroundColor Gray
Write-Host ""
Write-Host "6. Azure Key Vault (recommended for production):" -ForegroundColor White
Write-Host "   - Store all secrets in Azure Key Vault" -ForegroundColor Gray
Write-Host "   - Enable Managed Identity for KoreNet API" -ForegroundColor Gray
Write-Host "   - Update KeyVault:Url in appsettings.json" -ForegroundColor Gray
Write-Host ""
Write-Host "7. Re-run this script after updating placeholder values" -ForegroundColor White
Write-Host ""
Write-Host "Environment variables are set for:" -ForegroundColor Cyan
Write-Host "  • Current PowerShell session (Process scope)" -ForegroundColor Gray
Write-Host "  • Current user (User scope - persists across sessions)" -ForegroundColor Gray
Write-Host ""
Write-Host "To apply to system-wide, run PowerShell as Administrator and use [EnvironmentVariableTarget]::Machine" -ForegroundColor Gray
Write-Host ""













