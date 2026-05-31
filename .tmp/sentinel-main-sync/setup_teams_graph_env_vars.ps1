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

# Azure AD Tenant & App Registration
# NOTE: Replace these with your actual Azure AD tenant and app registration values
$tenantId = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"  # Replace with actual tenant ID
$clientId = "b2c3d4e5-f6a7-8901-bcde-f12345678901"  # Replace with actual client ID
$clientSecret = New-SecureSecret -Length 48

Set-KoreNetEnvVar -Name "AZURE_TEAMS_TENANT_ID" -Value $tenantId
Set-KoreNetEnvVar -Name "AZURE_TEAMS_CLIENT_ID" -Value $clientId
Set-KoreNetEnvVar -Name "AZURE_TEAMS_CLIENT_SECRET" -Value $clientSecret -Secret

# Certificate thumbprint (optional - use instead of client secret in production)
Set-KoreNetEnvVar -Name "AZURE_TEAMS_CERT_THUMBPRINT" -Value ""

Write-Host ""
Write-Host "Step 2: Teams Team and Channel IDs" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Main Teams team ID (KoreNet Operations Team)
# NOTE: Replace with actual team ID from Microsoft Teams
$teamId = "19:abc123def456789012345678901234567890@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_TEAM_ID" -Value $teamId

# Channel IDs (replace with actual channel IDs from your Teams team)
$channelOps = "19:ops-channel-123456789012345678901234@thread.tacv2"
$channelTreasury = "19:treasury-channel-123456789012345678@thread.tacv2"
$channelCompliance = "19:compliance-channel-12345678901234@thread.tacv2"
$channelEscalations = "19:escalations-channel-1234567890123@thread.tacv2"
$channelRetroOps = "19:retroops-channel-12345678901234567@thread.tacv2"

Set-KoreNetEnvVar -Name "TEAMS_OPS_CHANNEL_ID" -Value $channelOps
Set-KoreNetEnvVar -Name "TEAMS_TREASURY_CHANNEL_ID" -Value $channelTreasury
Set-KoreNetEnvVar -Name "TEAMS_COMPLIANCE_CHANNEL_ID" -Value $channelCompliance
Set-KoreNetEnvVar -Name "TEAMS_BANK_ESCALATIONS_CHANNEL_ID" -Value $channelEscalations
Set-KoreNetEnvVar -Name "TEAMS_RETROOPS_CHANNEL_ID" -Value $channelRetroOps

Write-Host ""
Write-Host "Step 3: Bank-Specific Channel IDs" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Yellow

# Bank-specific escalation channels (optional - fallback to default if empty)
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_FNB" -Value "19:fnb-escalations-1234567890123456789@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_CAPITEC" -Value "19:capitec-escalations-123456789012345@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_ABSA" -Value "19:absa-escalations-1234567890123456789@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_STANDARDBANK" -Value "19:standardbank-escalations-12345678901@thread.tacv2"
Set-KoreNetEnvVar -Name "TEAMS_CHANNEL_NEDBANK" -Value "19:nedbank-escalations-123456789012345@thread.tacv2"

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
