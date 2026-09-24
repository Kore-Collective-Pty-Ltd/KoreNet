# Shared helpers for making LOB Teams apps available after catalog publish.
# Supports App Centric Management (Update-M365TeamsApp) and legacy permission policies.

$script:FleetTeamsAdminReady = $false

function Test-FleetTeamsAdminConnected {
    if (-not $script:FleetTeamsAdminReady) { return $false }
    try {
        if (-not (Get-Command Get-CsTenant -ErrorAction SilentlyContinue)) { return $false }
        $null = Get-CsTenant -ErrorAction Stop
        return $true
    } catch {
        $script:FleetTeamsAdminReady = $false
        return $false
    }
}

function Connect-FleetTeamsAdmin {
    if (Test-FleetTeamsAdminConnected) { return }

    if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
        throw 'Install MicrosoftTeams: Install-Module MicrosoftTeams -Scope CurrentUser'
    }
    Import-Module MicrosoftTeams -ErrorAction Stop

    Write-Host 'Connecting Microsoft Teams admin (once per session)...' -ForegroundColor Gray
    $attempt = 0
    while ($attempt -lt 4) {
        $attempt++
        try {
            Connect-MicrosoftTeams -ErrorAction Stop | Out-Null
            $null = Get-CsTenant -ErrorAction Stop
            $script:FleetTeamsAdminReady = $true
            return
        } catch {
            $msg = $_.Exception.Message
            if ($msg -match 'throttl|429|too many requests') {
                $waitSec = [Math]::Min(120, 15 * $attempt)
                Write-Host "  [WARN] AAD throttled; waiting ${waitSec}s (attempt $attempt/4)..." -ForegroundColor Yellow
                Start-Sleep -Seconds $waitSec
                continue
            }
            throw "Connect-MicrosoftTeams failed: $msg"
        }
    }
    throw 'Connect-MicrosoftTeams failed after retries (AAD throttling). Wait 5-10 minutes, run Connect-MicrosoftTeams once, then retry.'
}

function Invoke-FleetTeamsCmdlet {
    param(
        [Parameter(Mandatory)]
        [scriptblock]$Command,
        [int]$MaxAttempts = 5
    )
    $attempt = 0
    while ($attempt -lt $MaxAttempts) {
        $attempt++
        try {
            return & $Command
        } catch {
            $msg = $_.Exception.Message
            if ($msg -match 'throttl|429|too many requests') {
                $waitSec = [Math]::Min(90, 10 * $attempt)
                Write-Host "  [WARN] AAD throttled; waiting ${waitSec}s ($attempt/$MaxAttempts)..." -ForegroundColor Yellow
                Start-Sleep -Seconds $waitSec
                continue
            }
            throw
        }
    }
    throw "Teams admin cmdlet failed after $MaxAttempts attempts (AAD throttling)."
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

function Show-M365TeamsAppStatus {
    param([string]$TeamsAppId)
    if (-not (Get-Command Get-M365TeamsApp -ErrorAction SilentlyContinue)) { return }
    try {
        $app = Get-M365TeamsApp -Id $TeamsAppId -ErrorAction Stop
        $name = if ($app.DisplayName) { $app.DisplayName } elseif ($app.AppName) { $app.AppName } else { $TeamsAppId }
        $assignment = $app.AvailableTo.AssignmentType
        $install = $app.InstalledFor.AppInstallType
        $installVer = $app.InstalledFor.Version
        Write-Host "  [status] $name blocked=$($app.IsBlocked) assignment=$assignment install=$install version=$installVer" -ForegroundColor DarkGray
    } catch {
        Write-Host "  [status] Could not read Get-M365TeamsApp for $TeamsAppId" -ForegroundColor DarkYellow
    }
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
        [switch]$AllowEveryone,
        [switch]$SkipConnect
    )

    if ($InstallVersion) {
        $InstallVersion = [string](@($InstallVersion | Select-Object -First 1))
    }

    if (-not $SkipConnect) {
        Connect-FleetTeamsAdmin
    } elseif (-not (Test-FleetTeamsAdminConnected)) {
        throw 'Teams admin not connected. Run Connect-MicrosoftTeams first or omit -SkipConnect.'
    }

    if (Test-TeamsAppCentricManagement) {
        try {
            if ($AllowEveryone) {
                # Install first — a follow-up install-only Update-M365TeamsApp can clear assignment.
                try {
                    Invoke-FleetTeamsCmdlet -Command {
                        Update-M365TeamsApp -Id $TeamsAppId -IsBlocked $false -AppInstallType Everyone -InstallForOperationType Add -ErrorAction Stop
                    }
                    Write-Host "  [OK] App install set to Everyone (ACM)" -ForegroundColor Green
                } catch {
                    Write-Host "  [WARN] AppInstallType Everyone skipped: $($_.Exception.Message)" -ForegroundColor DarkYellow
                }
                Invoke-FleetTeamsCmdlet -Command {
                    Update-M365TeamsApp -Id $TeamsAppId -IsBlocked $false -AppAssignmentType Everyone -ErrorAction Stop
                }
                Write-Host "  [OK] App availability set to Everyone (ACM)" -ForegroundColor Green
                Show-M365TeamsAppStatus -TeamsAppId $TeamsAppId
                return [pscustomobject]@{ Success = $true; UsedAcm = $true; AcmInstall = $true }
            }

            if ($UserPrincipalName.Count -eq 0) {
                throw 'UserPrincipalName required when not using -AllowEveryone'
            }

            $userIds = Get-FleetUserObjectIds -UserPrincipalName $UserPrincipalName
            Invoke-FleetTeamsCmdlet -Command {
                Update-M365TeamsApp `
                    -Id $TeamsAppId `
                    -IsBlocked $false `
                    -AppAssignmentType UsersAndGroups `
                    -OperationType Add `
                    -Users $userIds `
                    -ErrorAction Stop
            }
            Write-Host "  [OK] App availability added for $($UserPrincipalName -join ', ') (ACM)" -ForegroundColor Green

            $acmInstall = $false
            if ($InstallVersion) {
                try {
                    Invoke-FleetTeamsCmdlet -Command {
                        Update-M365TeamsApp `
                            -Id $TeamsAppId `
                            -IsBlocked $false `
                            -AppInstallType UsersAndGroups `
                            -InstallForOperationType Add `
                            -InstallForUsers $userIds `
                            -InstallVersion $InstallVersion `
                            -ErrorAction Stop
                    }
                    Write-Host "  [OK] App install pinned to version $InstallVersion (ACM)" -ForegroundColor Green
                    $acmInstall = $true
                } catch {
                    Write-Host "  [WARN] ACM install pin skipped: $($_.Exception.Message)" -ForegroundColor DarkYellow
                }
                # Re-assert availability — install-only update can clear assignment.
                Invoke-FleetTeamsCmdlet -Command {
                    Update-M365TeamsApp `
                        -Id $TeamsAppId `
                        -IsBlocked $false `
                        -AppAssignmentType UsersAndGroups `
                        -OperationType Add `
                        -Users $userIds `
                        -ErrorAction Stop
                }
                Write-Host "  [OK] App availability re-confirmed for $($UserPrincipalName -join ', ') (ACM)" -ForegroundColor Green
            }
            Show-M365TeamsAppStatus -TeamsAppId $TeamsAppId
            return [pscustomobject]@{ Success = $true; UsedAcm = $true; AcmInstall = $acmInstall }
        } catch {
            Write-Host "  [WARN] Update-M365TeamsApp failed: $($_.Exception.Message)" -ForegroundColor Yellow
            Write-Host '         Falling back to legacy permission policy update.' -ForegroundColor DarkGray
        }
    }

    $setCmd = Get-Command Set-CsTeamsAppPermissionPolicy -ErrorAction Stop
    if (-not $setCmd.Parameters.ContainsKey('PrivateCatalogApps')) {
        Write-Host '  [WARN] No supported Teams admin API; use Teams Admin Center > Manage apps.' -ForegroundColor Yellow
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
        Write-Host "  [OK] Global permission policy already allows $TeamsAppId" -ForegroundColor Green
        return [pscustomobject]@{ Success = $true; UsedAcm = $false; AcmInstall = $false }
    }

    foreach ($id in $missing) {
        Invoke-FleetTeamsCmdlet -Command {
            Set-CsTeamsAppPermissionPolicy -Identity Global -PrivateCatalogApps @{ Add = $id } -ErrorAction Stop
        }
    }
    Write-Host "  [OK] Added $($missing -join ', ') to Global PrivateCatalogApps" -ForegroundColor Green
    return [pscustomobject]@{ Success = $true; UsedAcm = $false; AcmInstall = $false }
}
