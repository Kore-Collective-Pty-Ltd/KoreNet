<#
.SYNOPSIS
    Azure AD / Entra ID Identity Purge and Audit Script for KoreNet Infrastructure.

.DESCRIPTION
    Template for reviewing and pruning Azure AD / Entra ID accounts & app registrations.
    This script helps identify privileged accounts, stale users, and app registrations
    that may need cleanup for security compliance.

.REQUIREMENTS
    - AzureAD module or Microsoft.Graph module
    - Appropriate admin rights (Global Administrator or Privileged Role Administrator)
    - Azure CLI (az) for service principal operations

.NOTES
    Author: KoreNet Infrastructure Team
    Version: 1.0.0
    Last Updated: 2025-12-06

.EXAMPLE
    # Run in audit mode (default - no changes made)
    .\azuread-identity-purge.ps1

.EXAMPLE
    # Run with verbose output
    .\azuread-identity-purge.ps1 -Verbose

.EXAMPLE
    # Export results to CSV
    .\azuread-identity-purge.ps1 -ExportPath ".\audit-results"
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory=$false)]
    [string]$ExportPath,

    [Parameter(Mandatory=$false)]
    [switch]$IncludeServicePrincipals,

    [Parameter(Mandatory=$false)]
    [switch]$IncludeAppRegistrations,

    [Parameter(Mandatory=$false)]
    [int]$StaleThresholdDays = 90
)

# ============================================================================
# CONFIGURATION - Allowed UPNs and Service Principals
# ============================================================================

# Explicitly mark which UPNs are ALLOWED to remain (KoreNet authorized identities)
$allowedUPNs = @(
    # Primary administrators
    "bryan@korecollective.co.za",
    "bryan@korenet.cloud",

    # Operations and infrastructure accounts
    "acbops@korenet.cloud",
    "infrastructure@korenet.cloud",
    "devops@korenet.cloud",

    # Service accounts (if using user-based service accounts)
    "svc-deployment@korenet.cloud",
    "svc-monitoring@korenet.cloud"

    # Add additional trusted identities below as needed
)

# Allowed service principal display names (for app registrations)
$allowedServicePrincipals = @(
    "korenet-api",
    "korenet-deployment",
    "korenet-keyvault-access",
    "korenet-acr-push",
    "korenet-aks-cluster",
    "korenet-github-actions",
    "korenet-sentinel",
    "korenet-fabric-data"

    # Add additional trusted service principals below as needed
)

# Privileged roles that require special attention
$criticalRoles = @(
    "Global Administrator",
    "Privileged Role Administrator",
    "Application Administrator",
    "Cloud Application Administrator",
    "Authentication Administrator",
    "Conditional Access Administrator",
    "Security Administrator",
    "User Administrator"
)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

function Test-AzureADConnection {
    try {
        $context = Get-AzureADCurrentSessionInfo -ErrorAction Stop
        Write-Host "Connected to Azure AD tenant: $($context.TenantDomain)" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "Not connected to Azure AD. Attempting connection..." -ForegroundColor Yellow
        try {
            Connect-AzureAD -ErrorAction Stop
            return $true
        }
        catch {
            Write-Error "Failed to connect to Azure AD: $_"
            return $false
        }
    }
}

function Get-StaleUsers {
    param(
        [int]$ThresholdDays
    )

    $cutoffDate = (Get-Date).AddDays(-$ThresholdDays)
    $staleUsers = @()

    Write-Host "`nChecking for users inactive for more than $ThresholdDays days..." -ForegroundColor Cyan

    Get-AzureADUser -All $true | ForEach-Object {
        $user = $_
        # Check last sign-in (requires Azure AD Premium)
        try {
            $signInActivity = Get-AzureADAuditSignInLogs -Filter "userId eq '$($user.ObjectId)'" -Top 1 -ErrorAction SilentlyContinue
            if ($signInActivity) {
                $lastSignIn = [DateTime]$signInActivity.CreatedDateTime
                if ($lastSignIn -lt $cutoffDate) {
                    $staleUsers += [PSCustomObject]@{
                        DisplayName = $user.DisplayName
                        UserPrincipalName = $user.UserPrincipalName
                        ObjectId = $user.ObjectId
                        LastSignIn = $lastSignIn
                        DaysSinceSignIn = ((Get-Date) - $lastSignIn).Days
                        AccountEnabled = $user.AccountEnabled
                    }
                }
            }
        }
        catch {
            # Sign-in logs may not be available without Azure AD Premium
            Write-Verbose "Could not retrieve sign-in activity for $($user.UserPrincipalName)"
        }
    }

    return $staleUsers
}

function Export-AuditResults {
    param(
        [string]$Path,
        [object]$PrivilegedUsers,
        [object]$UnauthorizedUsers,
        [object]$StaleUsers,
        [object]$ServicePrincipals,
        [object]$AppRegistrations
    )

    if (-not (Test-Path $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }

    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"

    if ($PrivilegedUsers) {
        $PrivilegedUsers | Export-Csv -Path "$Path\privileged_users_$timestamp.csv" -NoTypeInformation
        Write-Host "Exported privileged users to: $Path\privileged_users_$timestamp.csv" -ForegroundColor Green
    }

    if ($UnauthorizedUsers) {
        $UnauthorizedUsers | Export-Csv -Path "$Path\unauthorized_users_$timestamp.csv" -NoTypeInformation
        Write-Host "Exported unauthorized users to: $Path\unauthorized_users_$timestamp.csv" -ForegroundColor Green
    }

    if ($StaleUsers) {
        $StaleUsers | Export-Csv -Path "$Path\stale_users_$timestamp.csv" -NoTypeInformation
        Write-Host "Exported stale users to: $Path\stale_users_$timestamp.csv" -ForegroundColor Green
    }

    if ($ServicePrincipals) {
        $ServicePrincipals | Export-Csv -Path "$Path\service_principals_$timestamp.csv" -NoTypeInformation
        Write-Host "Exported service principals to: $Path\service_principals_$timestamp.csv" -ForegroundColor Green
    }

    if ($AppRegistrations) {
        $AppRegistrations | Export-Csv -Path "$Path\app_registrations_$timestamp.csv" -NoTypeInformation
        Write-Host "Exported app registrations to: $Path\app_registrations_$timestamp.csv" -ForegroundColor Green
    }
}

# ============================================================================
# MAIN EXECUTION
# ============================================================================

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  KoreNet Azure AD Identity Audit & Purge Script" -ForegroundColor Cyan
Write-Host "  Version: 1.0.0" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# Verify Azure AD connection
if (-not (Test-AzureADConnection)) {
    Write-Error "Cannot proceed without Azure AD connection."
    exit 1
}

# ============================================================================
# 1. List all users with privileged roles
# ============================================================================

Write-Host "`n=== SECTION 1: Privileged Role Assignments ===" -ForegroundColor Yellow
$privilegedUsersList = @()

Get-AzureADDirectoryRole | ForEach-Object {
    $role = $_
    $isCritical = $role.DisplayName -in $criticalRoles

    if ($isCritical) {
        Write-Host "`n[CRITICAL] ROLE: $($role.DisplayName)" -ForegroundColor Red
    } else {
        Write-Host "`nROLE: $($role.DisplayName)" -ForegroundColor White
    }

    $members = Get-AzureADDirectoryRoleMember -ObjectId $role.ObjectId
    $members | ForEach-Object {
        $member = $_
        $isAllowed = $member.UserPrincipalName -in $allowedUPNs

        $privilegedUsersList += [PSCustomObject]@{
            RoleName = $role.DisplayName
            IsCriticalRole = $isCritical
            DisplayName = $member.DisplayName
            UserPrincipalName = $member.UserPrincipalName
            ObjectId = $member.ObjectId
            IsAllowed = $isAllowed
        }

        if ($isAllowed) {
            Write-Host "  [ALLOWED] $($member.DisplayName) - $($member.UserPrincipalName)" -ForegroundColor Green
        } else {
            Write-Host "  [REVIEW]  $($member.DisplayName) - $($member.UserPrincipalName)" -ForegroundColor Yellow
        }
    }
}

# ============================================================================
# 2. List all users NOT in allowedUPNs for manual review
# ============================================================================

Write-Host "`n=== SECTION 2: Users Requiring Review (Not on Allowed List) ===" -ForegroundColor Yellow
$unauthorizedUsers = @()

Get-AzureADUser -All $true | Where-Object {
    $_.UserPrincipalName -notin $allowedUPNs
} | ForEach-Object {
    $unauthorizedUsers += [PSCustomObject]@{
        DisplayName = $_.DisplayName
        UserPrincipalName = $_.UserPrincipalName
        ObjectId = $_.ObjectId
        AccountEnabled = $_.AccountEnabled
        UserType = $_.UserType
        CreationType = $_.CreationType
    }

    Write-Host "  $($_.DisplayName) - $($_.UserPrincipalName) [Enabled: $($_.AccountEnabled)]" -ForegroundColor Gray
}

Write-Host "`nTotal users requiring review: $($unauthorizedUsers.Count)" -ForegroundColor Cyan

# ============================================================================
# 3. Check for stale/inactive users
# ============================================================================

Write-Host "`n=== SECTION 3: Stale Users (Inactive > $StaleThresholdDays days) ===" -ForegroundColor Yellow
$staleUsers = Get-StaleUsers -ThresholdDays $StaleThresholdDays

if ($staleUsers.Count -gt 0) {
    $staleUsers | ForEach-Object {
        Write-Host "  $($_.DisplayName) - Last sign-in: $($_.LastSignIn) ($($_.DaysSinceSignIn) days ago)" -ForegroundColor Gray
    }
    Write-Host "`nTotal stale users: $($staleUsers.Count)" -ForegroundColor Cyan
} else {
    Write-Host "  No stale users found (or sign-in logs unavailable)" -ForegroundColor Green
}

# ============================================================================
# 4. Service Principals Audit (Optional)
# ============================================================================

$servicePrincipalsList = @()
if ($IncludeServicePrincipals) {
    Write-Host "`n=== SECTION 4: Service Principals Audit ===" -ForegroundColor Yellow

    Get-AzureADServicePrincipal -All $true | ForEach-Object {
        $sp = $_
        $isAllowed = $sp.DisplayName -in $allowedServicePrincipals

        $servicePrincipalsList += [PSCustomObject]@{
            DisplayName = $sp.DisplayName
            AppId = $sp.AppId
            ObjectId = $sp.ObjectId
            ServicePrincipalType = $sp.ServicePrincipalType
            IsAllowed = $isAllowed
        }

        if (-not $isAllowed -and $sp.ServicePrincipalType -eq "Application") {
            Write-Host "  [REVIEW] $($sp.DisplayName) - AppId: $($sp.AppId)" -ForegroundColor Yellow
        }
    }

    $reviewCount = ($servicePrincipalsList | Where-Object { -not $_.IsAllowed -and $_.ServicePrincipalType -eq "Application" }).Count
    Write-Host "`nService principals requiring review: $reviewCount" -ForegroundColor Cyan
}

# ============================================================================
# 5. App Registrations Audit (Optional)
# ============================================================================

$appRegistrationsList = @()
if ($IncludeAppRegistrations) {
    Write-Host "`n=== SECTION 5: App Registrations Audit ===" -ForegroundColor Yellow

    Get-AzureADApplication -All $true | ForEach-Object {
        $app = $_
        $isAllowed = $app.DisplayName -in $allowedServicePrincipals

        # Check for credential expiration
        $credentialStatus = "No credentials"
        if ($app.PasswordCredentials) {
            $expiredCreds = $app.PasswordCredentials | Where-Object { $_.EndDate -lt (Get-Date) }
            $expiringCreds = $app.PasswordCredentials | Where-Object { $_.EndDate -lt (Get-Date).AddDays(30) -and $_.EndDate -gt (Get-Date) }

            if ($expiredCreds) {
                $credentialStatus = "EXPIRED"
            } elseif ($expiringCreds) {
                $credentialStatus = "Expiring soon"
            } else {
                $credentialStatus = "Valid"
            }
        }

        $appRegistrationsList += [PSCustomObject]@{
            DisplayName = $app.DisplayName
            AppId = $app.AppId
            ObjectId = $app.ObjectId
            IsAllowed = $isAllowed
            CredentialStatus = $credentialStatus
        }

        if (-not $isAllowed) {
            $statusColor = if ($credentialStatus -eq "EXPIRED") { "Red" } elseif ($credentialStatus -eq "Expiring soon") { "Yellow" } else { "Gray" }
            Write-Host "  [REVIEW] $($app.DisplayName) - Credentials: $credentialStatus" -ForegroundColor $statusColor
        }
    }

    $reviewCount = ($appRegistrationsList | Where-Object { -not $_.IsAllowed }).Count
    Write-Host "`nApp registrations requiring review: $reviewCount" -ForegroundColor Cyan
}

# ============================================================================
# 6. Export Results (if path specified)
# ============================================================================

if ($ExportPath) {
    Write-Host "`n=== Exporting Audit Results ===" -ForegroundColor Yellow
    Export-AuditResults -Path $ExportPath `
        -PrivilegedUsers $privilegedUsersList `
        -UnauthorizedUsers $unauthorizedUsers `
        -StaleUsers $staleUsers `
        -ServicePrincipals $servicePrincipalsList `
        -AppRegistrations $appRegistrationsList
}

# ============================================================================
# 7. Summary and Recommendations
# ============================================================================

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host "  AUDIT SUMMARY" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Privileged role assignments found: $($privilegedUsersList.Count)" -ForegroundColor White
Write-Host "  Users requiring review: $($unauthorizedUsers.Count)" -ForegroundColor White
Write-Host "  Stale users identified: $($staleUsers.Count)" -ForegroundColor White

if ($IncludeServicePrincipals) {
    Write-Host "  Service principals to review: $(($servicePrincipalsList | Where-Object { -not $_.IsAllowed }).Count)" -ForegroundColor White
}

if ($IncludeAppRegistrations) {
    Write-Host "  App registrations to review: $(($appRegistrationsList | Where-Object { -not $_.IsAllowed }).Count)" -ForegroundColor White
}

Write-Host "`n  NEXT STEPS:" -ForegroundColor Yellow
Write-Host "  1. Review all users marked [REVIEW] above" -ForegroundColor White
Write-Host "  2. Verify each account's business justification" -ForegroundColor White
Write-Host "  3. For removal, use: Remove-AzureADUser -ObjectId '<objectId>'" -ForegroundColor White
Write-Host "  4. For service principal removal: Remove-AzureADServicePrincipal -ObjectId '<objectId>'" -ForegroundColor White
Write-Host "  5. Document all changes in your change management system" -ForegroundColor White
Write-Host ""
Write-Host "  WARNING: DO NOT BULK DELETE without manual verification!" -ForegroundColor Red
Write-Host "============================================================" -ForegroundColor Cyan

# Example removal commands (commented out for safety):
# Remove-AzureADUser -ObjectId "<objectId>"
# Remove-AzureADServicePrincipal -ObjectId "<objectId>"
# Remove-AzureADApplication -ObjectId "<objectId>"
