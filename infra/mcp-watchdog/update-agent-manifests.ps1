<#
.SYNOPSIS
    Update all KoreNet fleet agent manifests with MCP tool integration.
.DESCRIPTION
    Reads MCP integration config and updates each agent .agent.md file
    with the appropriate MCP server tool declarations based on profile and rules.
.EXAMPLE
    .\update-agent-manifests.ps1
    .\update-agent-manifests.ps1 -DryRun
    .\update-agent-manifests.ps1 -Profile production
#>
param(
    [switch]$DryRun,
    [ValidateSet('local', 'production')]
    [string]$Profile = 'production'
)

$ErrorActionPreference = 'Stop'
$ScriptDir = $PSScriptRoot
$RootDir = Split-Path (Split-Path $ScriptDir -Parent) -Parent
$AgentsDir = Join-Path $RootDir '.github\agents'

$ConfigPath = if ($Profile -eq 'production') {
    Join-Path $ScriptDir 'agent-mcp-integration.production.json'
} else {
    Join-Path $ScriptDir 'agent-mcp-integration.json'
}

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Configuration not found: $ConfigPath"
    exit 1
}

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json

function Remove-AllToolsSections {
    param([string]$Yaml)

    $result = $Yaml
    while ($result -match '(?m)^tools:') {
        $result = [regex]::Replace(
            $result,
            '(?ms)^tools:\r?\n(?:  .*\r?\n)*',
            '',
            1
        )
    }

    $result = [regex]::Replace($result, '(\r?\n){3,}', "`n`n")
    return $result.TrimEnd()
}

function Add-ToolsSection {
    param(
        [string]$Yaml,
        [string]$ToolsYaml
    )

    $toolsBlock = $ToolsYaml.TrimEnd()
    if ($Yaml -match '(?m)^model:\s*.+$') {
        $modelLine = $Matches[0]
        return [regex]::Replace(
            $Yaml,
            [regex]::Escape($modelLine),
            "$modelLine`n$toolsBlock",
            1
        )
    }

    return "$Yaml`n$toolsBlock"
}

# Production hard gate: no localhost HTTP endpoints in publish profile.
if ($Profile -eq 'production') {
    $badServers = @()
    foreach ($serverName in $config.mcpServers.PSObject.Properties.Name) {
        $serverConfig = $config.mcpServers.$serverName
        if ($serverConfig.url) {
            if ($serverConfig.url -notmatch '^https://') {
                $badServers += "$serverName (url must be https://)"
            }
            if ($serverConfig.url -match '(?i)^file://') {
                $badServers += "$serverName (url must not be file://)"
            }
            if ($serverConfig.url -match '^http://localhost') {
                $badServers += "$serverName (url must not be localhost)"
            }
        }

        if ($serverConfig.healthEndpoint) {
            if ($serverConfig.healthEndpoint -notmatch '^https://') {
                $badServers += "$serverName (healthEndpoint must be https://)"
            }
            if ($serverConfig.healthEndpoint -match '(?i)^file://') {
                $badServers += "$serverName (healthEndpoint must not be file://)"
            }
            if ($serverConfig.healthEndpoint -match '^http://localhost') {
                $badServers += "$serverName (healthEndpoint must not be localhost)"
            }
        }
    }

    if ($badServers.Count -gt 0) {
        Write-Error "Production profile contains localhost MCP endpoints: $($badServers -join ', ')"
        exit 1
    }
}

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  KoreNet Fleet Agent MCP Integration Updater" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Profile: $Profile" -ForegroundColor Cyan
Write-Host "Config:  $ConfigPath" -ForegroundColor Cyan
Write-Host ""

$agentFiles = Get-ChildItem -Path $AgentsDir -Filter '*.agent.md' | Sort-Object Name
Write-Host "Found $($agentFiles.Count) agent manifest files" -ForegroundColor Green
Write-Host ""

$updated = 0
$skipped = 0
$errors = 0

foreach ($file in $agentFiles) {
    $agentName = $file.BaseName -replace '\.agent$', ''
    Write-Host "Processing: $agentName" -ForegroundColor Yellow
    
    try {
        $content = Get-Content $file.FullName -Raw
        
        # Extract YAML frontmatter
        if ($content -notmatch '(?s)^---\s*\n(.+?)\n---') {
            Write-Warning "  No YAML frontmatter found - skipping"
            $skipped++
            continue
        }
        
        $frontmatter = $matches[1]
        $body = $content -replace '(?s)^---\s*\n.+?\n---\n', ''

        # Guard against legacy files that accidentally contain a second YAML
        # frontmatter block at the start of the body. Keep only one canonical
        # frontmatter section.
        $body = [regex]::Replace(
            $body,
            '\A(?:---\s*\r?\n.*?\r?\n---\s*\r?\n?)+',
            '',
            [System.Text.RegularExpressions.RegexOptions]::Singleline
        )
        
        # Determine which MCP servers this agent should have access to
        $mcpServers = @()
        
        foreach ($serverName in $config.mcpServers.PSObject.Properties.Name) {
            $serverConfig = $config.mcpServers.$serverName
            $applyTo = $serverConfig.applyToAgents
            
            $shouldApply = $false
            if ($applyTo -eq 'all') {
                $shouldApply = $true
            } elseif ($applyTo -is [array] -and $applyTo -contains $agentName) {
                $shouldApply = $true
            }
            
            if ($shouldApply) {
                $mcpServers += $serverName
            }
        }
        
        if ($mcpServers.Count -eq 0) {
            Write-Host "  No MCP servers configured - using operational defaults" -ForegroundColor Gray
            $mcpServers = @('korenet-mcp', 'eventbus-mcp', 'graph-mcp', 'memory', 'sequential-thinking')
        }
        
        Write-Host "  MCP servers: $($mcpServers -join ', ')" -ForegroundColor Cyan
        
        # Build tools section for YAML
        $toolsYaml = "tools:`n"
        $toolsYaml += "  # -- VS Code built-in tools --`n"
        $toolsYaml += "  - type: vscode`n"
        $toolsYaml += "    tool: codebase`n"
        $toolsYaml += "  - type: vscode`n"
        $toolsYaml += "    tool: editFiles`n"
        $toolsYaml += "  - type: vscode`n"
        $toolsYaml += "    tool: runInTerminal`n"
        $toolsYaml += "  - type: vscode`n"
        $toolsYaml += "    tool: problems`n"
        $toolsYaml += "  - type: vscode`n"
        $toolsYaml += "    tool: search`n"
        
        # Add MCP server declarations
        foreach ($serverName in $mcpServers | Sort-Object) {
            $serverConfig = $config.mcpServers.$serverName
            if ($serverConfig.tools) {
                $toolsYaml += "  # -- $serverName --`n"
                foreach ($tool in $serverConfig.tools) {
                    $toolsYaml += "  - mcp: $serverName`n"
                    $toolsYaml += "    tool: $tool`n"
                }
            } else {
                $toolsYaml += "  # -- $serverName (all tools) --`n"
                $toolsYaml += "  - mcp: $serverName`n"
            }
        }
        
        # Replace any existing tools section(s) with one canonical block (idempotent).
        $frontmatterClean = Remove-AllToolsSections -Yaml $frontmatter
        $newFrontmatter = Add-ToolsSection -Yaml $frontmatterClean -ToolsYaml $toolsYaml
        
        $newContent = "---`n$newFrontmatter`n---`n$body"
        
        if ($DryRun) {
            Write-Host "  [DRY RUN] Would update $($file.Name)" -ForegroundColor Magenta
        } else {
            Set-Content -Path $file.FullName -Value $newContent -Encoding UTF8 -NoNewline
            Write-Host "  Updated successfully" -ForegroundColor Green
        }
        
        $updated++
    }
    catch {
        Write-Error "  Failed to process $($file.Name): $_"
        $errors++
    }
    
    Write-Host ""
}

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "Summary:" -ForegroundColor Cyan
Write-Host "  Updated: $updated" -ForegroundColor Green
Write-Host "  Skipped: $skipped" -ForegroundColor Yellow
Write-Host "  Errors:  $errors" -ForegroundColor $(if ($errors -gt 0) { 'Red' } else { 'Green' })
if ($DryRun) {
    Write-Host "  [DRY RUN MODE - No files were modified]" -ForegroundColor Magenta
}
Write-Host "================================================================" -ForegroundColor Cyan
