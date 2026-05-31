<#
.SYNOPSIS
    Update all KoreNet fleet agent manifests with MCP tool integration.
.DESCRIPTION
    Reads agent-mcp-integration.json and updates each agent .agent.md file
    with the appropriate MCP server tool declarations based on profile and rules.
.EXAMPLE
    .\update-agent-manifests.ps1
    .\update-agent-manifests.ps1 -DryRun
#>
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$ScriptDir = $PSScriptRoot
$RootDir = Split-Path (Split-Path $ScriptDir -Parent) -Parent
$AgentsDir = Join-Path $RootDir '.github\agents'
$ConfigPath = Join-Path $ScriptDir 'agent-mcp-integration.json'

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Configuration not found: $ConfigPath"
    exit 1
}

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json

Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  KoreNet Fleet Agent MCP Integration Updater" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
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
        
        # Update frontmatter with new tools section
        $newFrontmatter = $frontmatter -replace '(?s)tools:.*?(?=\n[a-z_]+:|$)', $toolsYaml
        
        # If tools: didn't exist, append it
        if ($frontmatter -eq $newFrontmatter) {
            $newFrontmatter += "`n$toolsYaml"
        }
        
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
