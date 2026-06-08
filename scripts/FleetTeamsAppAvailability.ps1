# Shared helpers for making LOB Teams apps available after catalog publish.
# Supports App Centric Management (Update-M365TeamsApp) and legacy permission policies.

function Connect-FleetTeamsAdmin {
    if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
        throw 'Install MicrosoftTeams: Install-Module MicrosoftTeams -Scope CurrentUser'
    }
    Import-Module MicrosoftTeams -ErrorAction Stop
    $session = Get-PSSession | Where-Object {
        $_.ConfigurationName -eq 'Microsoft.Exchange' -or $_.Name -match 'Teams'
    } | Select-Object -First 1
    if (-not $session) {
        Write-Host 'Connecting Microsoft Teams admin (same tenant as Graph)...' -ForegroundColor Gray
        try {
            Connect-MicrosoftTeams -ErrorAction Stop | Out-Null
        } catch {
            throw "Connect-MicrosoftTeams failed. Run this script in your own PowerShell window (not the Cursor agent terminal): $($_.Exception.Message)"
        }
    }
}

function Get-FleetUserObjectIds {
    param([string[]]$UserPrincipalName)
    $ids = [System.Collections.Generic.List[string]]::new()
    foreach ($upn in $UserPrincipalName) {
        if ([string]::IsNullOrWhiteSpace($upn)) { continue }
        $escaped = [uri]::EscapeDataString($upn)
        $user = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/users/$escaped`?`$select=id,userPrincipalName"
        if (-not $user.id) { throw "Could not resolve user object id for $upn" }
        $ids.Add([string]$user.id)
    }
    return @($ids)
}

function Test-TeamsAppCentricManagement {
    return $null -ne (Get-Command Update-M365TeamsApp -ErrorAction SilentlyContinue)
}

function Add-FleetAppTenantAvailability {
    <#
    .SYNOPSIS
      Allow a catalog app for target user(s) via ACM or legacy Global permission policy.
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$TeamsAppId,
        [string]$ManifestAppId = '',
        [string[]]$UserPrincipalName = @(),
        [string]$InstallVersion = '',
        [switch]$AllowEveryone
    )

    Connect-FleetTeamsAdmin

    if (Test-TeamsAppCentricManagement) {
        try {
            if ($AllowEveryone) {
                Update-M365TeamsApp -Id $TeamsAppId -IsBlocked $false -AppAssignmentType Everyone -ErrorAction Stop
                Write-Host "  [OK] App availability set to Everyone (ACM)" -ForegroundColor Green
                return [pscustomobject]@{ Success = $true; UsedAcm = $true; AcmInstall = $false }
            }

            if ($UserPrincipalName.Count -eq 0) {
                throw 'UserPrincipalName required when not using -AllowEveryone'
            }

            $userIds = Get-FleetUserObjectIds -UserPrincipalName $UserPrincipalName
            Update-M365TeamsApp `
                -Id $TeamsAppId `
                -IsBlocked $false `
                -AppAssignmentType UsersAndGroups `
                -OperationType Add `
                -Users $userIds `
                -ErrorAction Stop
            Write-Host "  [OK] App availability added for $($UserPrincipalName -join ', ') (ACM)" -ForegroundColor Green

            $acmInstall = $false
            if ($InstallVersion) {
                try {
                    Update-M365TeamsApp `
                        -Id $TeamsAppId `
                        -IsBlocked $false `
                        -AppInstallType UsersAndGroups `
                        -InstallForOperationType Add `
                        -InstallForUsers $userIds `
                        -InstallVersion $InstallVersion `
                        -ErrorAction Stop
                    Write-Host "  [OK] App install pinned to version $InstallVersion (ACM)" -ForegroundColor Green
                    $acmInstall = $true
                } catch {
                    Write-Host "  [WARN] ACM install pin skipped: $($_.Exception.Message)" -ForegroundColor DarkYellow
                }
            }
            return [pscustomobject]@{ Success = $true; UsedAcm = $true; AcmInstall = $acmInstall }
        } catch {
            Write-Host "  [WARN] Update-M365TeamsApp failed: $($_.Exception.Message)" -ForegroundColor Yellow
            Write-Host '         Falling back to legacy permission policy update.' -ForegroundColor DarkGray
        }
    }

    $setCmd = Get-Command Set-CsTeamsAppPermissionPolicy -ErrorAction Stop
    if (-not $setCmd.Parameters.ContainsKey('PrivateCatalogApps')) {
        Write-Host '  [WARN] No supported Teams admin API for app availability; use Teams Admin Center > Manage apps > Users and groups.' -ForegroundColor Yellow
        return [pscustomobject]@{ Success = $false; UsedAcm = $false; AcmInstall = $false }
    }

    $policy = Get-CsTeamsAppPermissionPolicy -Identity Global
    $existing = @()
    if ($policy.PrivateCatalogApps) {
        $existing = @($policy.PrivateCatalogApps | ForEach-Object { [string]$_.Id })
    }

    $idsToAdd = @($TeamsAppId)
    if (-not [string]::IsNullOrWhiteSpace($ManifestAppId) -and $ManifestAppId -ne $TeamsAppId) {
        $idsToAdd += $ManifestAppId
    }
    $idsToAdd = @($idsToAdd | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique)

    $missing = @($idsToAdd | Where-Object { $existing -notcontains $_ })
    if ($missing.Count -eq 0) {
        Write-Host "  [OK] Global permission policy already allows catalog app $TeamsAppId" -ForegroundColor Green
        return [pscustomobject]@{ Success = $true; UsedAcm = $false; AcmInstall = $false }
    }

    foreach ($id in $missing) {
        Set-CsTeamsAppPermissionPolicy -Identity Global -PrivateCatalogApps @{ Add = $id } -ErrorAction Stop
    }
    Write-Host "  [OK] Added $($missing -join ', ') to Global PrivateCatalogApps allow-list" -ForegroundColor Green
    return [pscustomobject]@{ Success = $true; UsedAcm = $false; AcmInstall = $false }
}
