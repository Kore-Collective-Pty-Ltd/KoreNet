# ===========================================================================
# KoreNet Teams App Manifests - Package Builder
# Packs each agent manifest folder into a deployable .zip for Teams Admin
#
# USAGE:
#   .\Build-TeamsAppPackages.ps1
#   .\Build-TeamsAppPackages.ps1 -AgentName "benjii"        # single agent
#   .\Build-TeamsAppPackages.ps1 -ValidateOnly              # JSON validation only
#
# DEPLOY: Upload each .zip via Teams Admin Center:
#   https://admin.teams.microsoft.com  Teams apps  Manage apps  Upload
# ===========================================================================

param(
    [string]$AgentName = "",
    [switch]$ValidateOnly,
    [switch]$CopilotOnly,
    # Include declarative Copilot agent files in the zip (Developer Portal / Copilot extensibility).
    # Omit for Teams Admin Center upload (Manage apps → Upload) — default bot-only package.
    [switch]$IncludeCopilot
)

$ErrorActionPreference = "Stop"

$ScriptDir     = Split-Path -Parent $MyInvocation.MyCommand.Path
$ManifestsRoot = Join-Path $ScriptDir "TeamsAgentManifests"
$MainManifest  = Join-Path $ScriptDir "TeamsAppManifest"
$OutputDir     = Join-Path $ScriptDir "TeamsAppPackages"
$IconSourceDir = Join-Path $ManifestsRoot "sentinel"   # fallback icon source
$CopilotSchema = "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.6/schema.json"
$CopilotVersion = "v1.6"

# Required files in every manifest folder
$RequiredFiles = @("manifest.json", "color.png", "outline.png")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
function Write-Header([string]$text) {
    Write-Host ""
    Write-Host ("=" * 75) -ForegroundColor Cyan
    Write-Host "  $text" -ForegroundColor Cyan
    Write-Host ("=" * 75) -ForegroundColor Cyan
}

function Test-ManifestJson([string]$path) {
    try {
        $null = Get-Content $path -Raw | ConvertFrom-Json -ErrorAction Stop
        return $true
    } catch {
        Write-Host "    [JSON ERROR] $_" -ForegroundColor Red
        return $false
    }
}

function Test-DeclarativeAgentManifest([string]$path) {
    try {
        $manifest = Get-Content $path -Raw | ConvertFrom-Json -ErrorAction Stop
        if ($manifest.'$schema' -ne $CopilotSchema) {
            Write-Host "    [COPILOT SCHEMA] Expected $CopilotSchema but found $($manifest.'$schema')" -ForegroundColor Red
            return $false
        }
        if ($manifest.version -ne $CopilotVersion) {
            Write-Host "    [COPILOT VERSION] Expected $CopilotVersion but found $($manifest.version)" -ForegroundColor Red
            return $false
        }
        return $true
    } catch {
        Write-Host "    [COPILOT JSON ERROR] $_" -ForegroundColor Red
        return $false
    }
}

function Assert-BotIdAlignment([string]$folder, [string]$manifestPath) {
    $manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
    $manifestId = $manifest.id
    $waiId  = $manifest.webApplicationInfo.id

    $ok = $true

    # Bot-less notification apps (e.g. KoreOps Comms posts Adaptive Cards via
    # app-only Graph) legitimately ship no bots array; only enforce botId
    # alignment when a bot is actually declared.
    if ($manifest.bots -and @($manifest.bots).Count -gt 0) {
        $botId = $manifest.bots[0].botId
        if ($manifestId -ne $botId) {
            Write-Host "    [MISMATCH] manifest.id ($manifestId) != bots[0].botId ($botId)" -ForegroundColor Red
            $ok = $false
        }
    }

    if ($waiId -and ($manifestId -ne $waiId)) {
        Write-Host "    [MISMATCH] manifest.id ($manifestId) != webApplicationInfo.id ($waiId)" -ForegroundColor Red
        $ok = $false
    }
    return $ok
}

function Copy-MissingIcons([string]$targetDir) {
    foreach ($icon in @("color.png", "outline.png")) {
        $dest = Join-Path $targetDir $icon
        if (-not (Test-Path $dest)) {
            $src = Join-Path $IconSourceDir $icon
            if (Test-Path $src) {
                Copy-Item $src $dest -Force
                Write-Host "    [ICON] Copied placeholder $icon from sentinel" -ForegroundColor DarkYellow
            } else {
                Write-Host "    [WARN] Missing $icon. Add a 192x192 PNG (color) or 32x32 PNG (outline)." -ForegroundColor Yellow
            }
        }
    }
}

function Write-Utf8NoBom([string]$path, [string]$content) {
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($path, $content, $utf8)
}

function Get-TeamsAdminUploadManifest([pscustomobject]$manifest) {
    # Teams Admin Center upload validator lags latest schema; use 1.16 bot manifest without copilotAgents.
    $manifest.PSObject.Properties.Remove('packageName') | Out-Null
    $manifest.PSObject.Properties.Remove('copilotAgents') | Out-Null
    $manifest.manifestVersion = '1.16'
    $manifest.'$schema' = 'https://developer.microsoft.com/json-schemas/teams/v1.16/MicrosoftTeams.schema.json'
    return $manifest
}

function Get-NormalizedAppManifest([pscustomobject]$manifest, [string]$folderName, [bool]$hasDeclarative) {
    $manifest.PSObject.Properties.Remove('packageName') | Out-Null

    if ($CopilotOnly -and $hasDeclarative) {
        foreach ($propertyName in @('bots', 'staticTabs', 'configurableTabs', 'composeExtensions', 'permissions', 'validDomains', 'webApplicationInfo', 'authorization')) {
            $manifest.PSObject.Properties.Remove($propertyName) | Out-Null
        }
    }

    if ($IncludeCopilot -and $hasDeclarative) {
        $manifest | Add-Member -NotePropertyName copilotAgents -NotePropertyValue ([ordered]@{
            declarativeAgents = @(
                [ordered]@{
                    id = $folderName
                    file = "declarative-agent-manifest.json"
                }
            )
        }) -Force
    } else {
        $manifest.PSObject.Properties.Remove('copilotAgents') | Out-Null
    }

    return $manifest
}

function Get-NormalizedDeclarativeAgentManifest([pscustomobject]$manifest) {
    $notes = New-Object System.Collections.Generic.List[string]

    $rawCapabilities = $manifest.capabilities
    $capabilities = New-Object System.Collections.Generic.List[object]
    if ($rawCapabilities -is [System.Collections.IEnumerable] -and -not ($rawCapabilities -is [string]) -and -not ($rawCapabilities -is [System.Collections.IDictionary])) {
        foreach ($capability in $rawCapabilities) {
            if ($null -ne $capability) {
                $capabilities.Add($capability)
            }
        }
    } elseif ($rawCapabilities -is [System.Collections.IDictionary] -or $rawCapabilities -is [pscustomobject]) {
        $webSearch = $rawCapabilities.web_search
        $webSearchEnabled = $false
        if ($webSearch -is [bool]) {
            $webSearchEnabled = $webSearch
        } elseif ($null -ne $webSearch -and $webSearch.enabled -eq $true) {
            $webSearchEnabled = $true
        }

        if ($webSearchEnabled) {
            $capabilities.Add([ordered]@{ name = "WebSearch" })
        }

        if ($null -ne $rawCapabilities.file_upload) {
            $notes.Add("removed unsupported file_upload capability")
        }
    }

    if ($capabilities.Count -gt 0) {
        $manifest | Add-Member -NotePropertyName capabilities -NotePropertyValue @($capabilities.ToArray()) -Force
    } else {
        $manifest.PSObject.Properties.Remove('capabilities') | Out-Null
    }

    $rawActions = $manifest.actions
    $validActions = New-Object System.Collections.Generic.List[object]
    if ($rawActions -is [System.Collections.IEnumerable] -and -not ($rawActions -is [string])) {
        foreach ($action in $rawActions) {
            if ($null -ne $action -and $action.id -and $action.file) {
                $validActions.Add($action)
            }
        }

        if (@($rawActions).Count -ne $validActions.Count) {
            $notes.Add("removed unsupported declarative actions without plugin manifest files")
        }
    }

    if ($validActions.Count -gt 0) {
        $manifest | Add-Member -NotePropertyName actions -NotePropertyValue @($validActions.ToArray()) -Force
    } else {
        $manifest.PSObject.Properties.Remove('actions') | Out-Null
    }

    return @($manifest, @($notes.ToArray()))
}

function Build-Package([string]$sourceDir, [string]$packageName) {
    # Validate JSON
    $manifestPath = Join-Path $sourceDir "manifest.json"
    if (-not (Test-ManifestJson $manifestPath)) { return $false }

    $declarativePath = Join-Path $sourceDir "declarative-agent-manifest.json"
    if (Test-Path $declarativePath) {
        if (-not (Test-DeclarativeAgentManifest $declarativePath)) { return $false }
    }

    # Validate bot ID alignment
    $aligned = Assert-BotIdAlignment (Split-Path $sourceDir -Leaf) $manifestPath
    if (-not $aligned) { return $false }

    if ($ValidateOnly) { return $true }

    # Ensure icons present (copy placeholder if missing)
    Copy-MissingIcons $sourceDir

    $manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json -ErrorAction Stop
    $hasDeclarative = Test-Path $declarativePath
    $folderName = Split-Path $sourceDir -Leaf
    $normalizedManifest = Get-NormalizedAppManifest $manifest $folderName $hasDeclarative
    if (-not $CopilotOnly -and -not $IncludeCopilot) {
        $normalizedManifest = Get-TeamsAdminUploadManifest $normalizedManifest
    }

    $stagingDir = Join-Path ([System.IO.Path]::GetTempPath()) ([System.Guid]::NewGuid().ToString())
    New-Item -ItemType Directory -Path $stagingDir | Out-Null

    # Create zip
    try {
        $manifestJson = $normalizedManifest | ConvertTo-Json -Depth 100
        Write-Utf8NoBom (Join-Path $stagingDir "manifest.json") $manifestJson

        foreach ($asset in @("color.png", "outline.png")) {
            Copy-Item (Join-Path $sourceDir $asset) (Join-Path $stagingDir $asset) -Force
        }

        if ($IncludeCopilot -and $hasDeclarative) {
            $declarativeManifest = Get-Content $declarativePath -Raw | ConvertFrom-Json -ErrorAction Stop
            $normalizedDeclarative, $normalizeNotes = Get-NormalizedDeclarativeAgentManifest $declarativeManifest
            foreach ($note in $normalizeNotes) {
                Write-Host "    [COPILOT NORMALIZE] $note" -ForegroundColor DarkYellow
            }
            $declarativeJson = $normalizedDeclarative | ConvertTo-Json -Depth 100
            Write-Utf8NoBom (Join-Path $stagingDir "declarative-agent-manifest.json") $declarativeJson
        }

        $zipFileName = if ($CopilotOnly -and $hasDeclarative) { "$packageName-copilot.zip" } else { "$packageName.zip" }
        $zipPath = Join-Path $OutputDir $zipFileName
        if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
        Compress-Archive -Path "$stagingDir\*" -DestinationPath $zipPath -Force
        return $true
    } finally {
        if (Test-Path $stagingDir) {
            Remove-Item $stagingDir -Recurse -Force
        }
    }
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
Write-Header "KoreNet Teams App Package Builder"

if (-not $ValidateOnly -and -not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir | Out-Null
    Write-Host "Created output directory: $OutputDir" -ForegroundColor Gray
}

$packaged = 0
$failed   = 0
$skipped  = 0

# --- Main KoreNet Teams Integration app (TeamsAppManifest) ---
if (-not $AgentName -or $AgentName -eq "main") {
    Write-Host ""
    Write-Host "[ KoreNet Teams Integration - main ]" -ForegroundColor Yellow
    if (Build-Package $MainManifest "KoreNetTeamsIntegration") {
        Write-Host "  [OK] KoreNetTeamsIntegration.zip" -ForegroundColor Green
        $packaged++
    } else {
        Write-Host "  [FAIL] KoreNetTeamsIntegration" -ForegroundColor Red
        $failed++
    }
}

# --- Agent manifests ---
$agentDirs = Get-ChildItem -Path $ManifestsRoot -Directory | Sort-Object Name
foreach ($dir in $agentDirs) {

    # Filter to single agent if requested
    if ($AgentName -and $AgentName -ne "main" -and $dir.Name -ne $AgentName) {
        continue
    }

    $manifestFile = Join-Path $dir.FullName "manifest.json"
    if (-not (Test-Path $manifestFile)) {
        Write-Host ""
        Write-Host "[ $($dir.Name) ]" -ForegroundColor DarkYellow
        Write-Host "  [SKIP] No manifest.json found" -ForegroundColor DarkYellow
        $skipped++
        continue
    }

    Write-Host ""
    Write-Host "[ $($dir.Name) ]" -ForegroundColor Yellow

    if (Build-Package $dir.FullName $dir.Name) {
        if ($ValidateOnly) {
            Write-Host "  [VALID] manifest.json OK" -ForegroundColor Green
        } else {
            Write-Host "  [OK] $($dir.Name).zip" -ForegroundColor Green
        }
        $packaged++
    } else {
        Write-Host "  [FAIL] $($dir.Name)" -ForegroundColor Red
        $failed++
    }
}

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host ("=" * 75) -ForegroundColor Cyan

$action = if ($ValidateOnly) { "validated" } else { "packaged" }
$color  = if ($failed -gt 0) { "Yellow" } else { "Green" }
Write-Host "  Done: $packaged $action, $failed failed, $skipped skipped" -ForegroundColor $color

if (-not $ValidateOnly) {
    Write-Host ""
    Write-Host "  Packages written to:" -ForegroundColor White
    Write-Host "    $OutputDir" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  Upload each package in the Teams Admin Center:" -ForegroundColor White
    Write-Host "    https://admin.teams.microsoft.com" -ForegroundColor Gray
    Write-Host "    Open Teams apps, then Manage apps, then Upload an app" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  For org-wide deployment (sideloading disabled tenant):" -ForegroundColor White
    Write-Host "    Open Setup policies and add the app to the Global policy" -ForegroundColor Gray
}

Write-Host ("=" * 75) -ForegroundColor Cyan
Write-Host ""

exit $failed
