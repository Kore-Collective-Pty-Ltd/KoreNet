<#
.SYNOPSIS
    Update all KoreNet fleet agent manifests with MCP tool integration.
.DESCRIPTION
    Reads MCP integration config and updates each agent .agent.md file
    with the appropriate MCP server tool declarations based on profile and rules.
.EXAMPLE
    .\update-agent-manifests.ps1
    .\update-agent-manifests.ps1 -DryRun
    .\update-agent-manifests.ps1 -ManifestMode production
#>
param(
    [switch]$DryRun,
    [ValidateSet('local', 'production')]
    [string]$ManifestMode = 'production'
)

$ErrorActionPreference = 'Stop'
$ScriptDir = $PSScriptRoot
$RootDir = Split-Path (Split-Path $ScriptDir -Parent) -Parent
$AgentsDir = Join-Path $RootDir '.github\agents'

# Agents whose .agent.md is HAND-AUTHORED with a curated inline `tools: [ ... ]`
# grant (lean always-on core + MCP hub on-demand, or a maximal wildcard superset)
# and MUST NOT be regenerated/stripped by this generator. This is the durable fix
# for the recurring tool-stripping incident: these carry deliberate tool surfaces
# (copilot-prime = lean core + hub; benjii-prime = v777 maximal grant). Any agent
# already using the inline array form is auto-protected below as well.
$ProtectedAgents = @('copilot-prime', 'benjii-prime')

$ConfigPath = if ($ManifestMode -eq 'production') {
    Join-Path $ScriptDir 'agent-mcp-integration.production.json'
} else {
    Join-Path $ScriptDir 'agent-mcp-integration.json'
}

if (-not (Test-Path $ConfigPath)) {
    Write-Error "Configuration not found: $ConfigPath"
    exit 1
}

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$WorkspaceMcpPath = Join-Path $RootDir '.vscode\mcp.json'
if (-not (Test-Path $WorkspaceMcpPath)) {
    Write-Error "Workspace MCP configuration not found: $WorkspaceMcpPath"
    exit 1
}
$workspaceMcp = Get-Content $WorkspaceMcpPath -Raw | ConvertFrom-Json
$workspaceMcpServers = @($workspaceMcp.servers.PSObject.Properties.Name | Sort-Object -Unique)

function Remove-AllToolsSections {
    param([string]$Yaml)

    # Fully strip EVERY tools: section (block-list OR inline-array form), including
    # its indented children and any '# --' comments, so the caller can rebuild one
    # canonical block idempotently. The previous regex removed only the 'tools:'
    # header + the VS Code comment and left the list items orphaned; the rebuild
    # step then absorbed those orphans as duplicate grants -- the root cause of the
    # recurring dedupe PRs (#5887 / #5895). A line-based walk is robust to both
    # formats and to multiple/duplicate sections.
    $lines = [regex]::Split($Yaml, '\r?\n')
    $out = New-Object System.Collections.Generic.List[string]
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^tools:') {
            $i++
            while ($i -lt $lines.Count) {
                if ($lines[$i] -match '^[ \t]') { $i++; continue }
                if ($lines[$i] -eq '') {
                    $j = $i + 1
                    while ($j -lt $lines.Count -and $lines[$j] -eq '') { $j++ }
                    if ($j -lt $lines.Count -and $lines[$j] -match '^[ \t]') { $i = $j; continue }
                }
                break
            }
            $i--
            continue
        }
        $out.Add($lines[$i])
    }

    $result = ($out -join "`n")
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
if ($ManifestMode -eq 'production') {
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
Write-Host "Manifest mode: $ManifestMode" -ForegroundColor Cyan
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

        # PROTECT hand-authored agents from regeneration/stripping. Explicit list
        # plus auto-detect of the inline `tools: [ ... ]` array form (only ever used
        # for curated maximal/lean grants). Block-list `tools:` sections remain
        # generator-managed.
        if ($agentName -in $ProtectedAgents -or $content -match '(?m)^tools:\s*\[') {
            Write-Host "  Hand-authored (protected) - skipping to preserve curated tools" -ForegroundColor DarkYellow
            $skipped++
            continue
        }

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

        if ($agentName -eq 'copilot-prime') {
            $mcpServers = $workspaceMcpServers
        }
        else {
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
        }
        
        if ($mcpServers.Count -eq 0) {
            Write-Host "  No MCP servers configured - using operational defaults" -ForegroundColor Gray
            $mcpServers = @('korenet-mcp', 'eventbus-mcp', 'graph-mcp', 'memory', 'sequential-thinking')
        }
        
        Write-Host "  MCP servers: $($mcpServers -join ', ')" -ForegroundColor Cyan
        
        if ($agentName -eq 'copilot-prime') {
            $primeBuiltInTools = @(
                'vscode', 'execute', 'read', 'agent', 'edit', 'search', 'web',
                'browser', 'todo', 'ms-azuretools.vscode-azure-github-copilot',
                'ms-azuretools.vscode-azureresourcegroups', 'ms-azuretools.vscode-containers',
                'ms-dotnettools.vscode-dotnet-runtime', 'ms-python.python',
                'ms-toolsai.datawrangler', 'ms-toolsai.jupyter',
                'ms-windows-ai-studio.windows-ai-studio', 'bicep/*', 'fabriciq/*',
                'foundry-mcp/*', 'pylance-mcp-server/*'
            )
            $primeSelectors = @($primeBuiltInTools)
            $primeSelectors += @($mcpServers | Sort-Object | ForEach-Object { "$_/*" })
            $quotedSelectors = @($primeSelectors | Select-Object -Unique | ForEach-Object {
                "'$(($_ -replace "'", "''"))'"
            })
            $toolsYaml = "tools: [$($quotedSelectors -join ', ')]`n"
        }
        else {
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
        }
        
        # Replace any existing tools section(s) with one canonical block (idempotent).
        $frontmatterClean = Remove-AllToolsSections -Yaml $frontmatter
        $newFrontmatter = Add-ToolsSection -Yaml $frontmatterClean -ToolsYaml $toolsYaml
        
        $newContent = "---`n$newFrontmatter`n---`n$body"
        
        if ($DryRun) {
            Write-Host "  [DRY RUN] Would update $($file.Name)" -ForegroundColor Magenta
            $updated++
        } elseif ($newContent -eq $content) {
            # Idempotent: don't rewrite (or thrash mtime) when nothing changed.
            Write-Host "  Unchanged - skipping write (idempotent)" -ForegroundColor Gray
            $skipped++
        } else {
            # Safety guard: NEVER persist a malformed tools section. Require exactly
            # one `tools:` header and no orphan bracket line at column 0 (the exact
            # corruption signature seen on benjii-prime: `tools:vscode,...` + a stray
            # `[...]` line -> YAML 'while scanning a simple key').
            $toolsHeaders = ([regex]::Matches($newContent, '(?m)^tools:')).Count
            $orphanArray = [bool]([regex]::IsMatch($newContent, '(?m)^\['))
            if ($toolsHeaders -ne 1 -or $orphanArray) {
                Write-Warning "  Refusing to write malformed tools section (tools-headers=$toolsHeaders orphan-array=$orphanArray) - skipping"
                $errors++
            } else {
                Set-Content -Path $file.FullName -Value $newContent -Encoding UTF8 -NoNewline
                Write-Host "  Updated successfully" -ForegroundColor Green
                $updated++
            }
        }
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

if (-not $DryRun -and $errors -eq 0) {
    $authorizedGraphAdmins = @(
        'sovereign-cloud',
        'copilot-prime',
        'the-commander',
        'sentinel',
        'koremesh',
        'autonomous-operator'
    )
    $graphValidationErrors = @()

    if ('copilot-prime' -notin $ProtectedAgents) {
        $copilotPrimePath = Join-Path $AgentsDir 'copilot-prime.agent.md'
        $copilotPrimeContent = Get-Content $copilotPrimePath -Raw
        $missingPrimeServers = @($workspaceMcpServers | Where-Object {
            $copilotPrimeContent -notmatch [regex]::Escape("'$_/*'")
        })
        if ($missingPrimeServers.Count -gt 0) {
            $graphValidationErrors += "copilot-prime is missing MCP selectors: $($missingPrimeServers -join ', ')"
        }
        if (([regex]::Matches($copilotPrimeContent, '(?m)^tools:\s*\[')).Count -ne 1) {
            $graphValidationErrors += 'copilot-prime does not have exactly one explicit tools array'
        }
    }

    foreach ($file in $agentFiles) {
        $agentName = $file.BaseName -replace '\.agent$', ''
        $content = Get-Content $file.FullName -Raw
        # Protected / hand-authored (inline `tools: [ ... ]`) agents manage their own
        # grant and are exempt from the block-list Graph-defaults validation below.
        if ($agentName -in $ProtectedAgents -or $content -match '(?m)^tools:\s*\[') {
            continue
        }
        if ($agentName -ne 'copilot-prime' -and
            ($content -notmatch '(?m)^\s+- mcp: graph-mcp\s*$' -or
             $content -notmatch '(?m)^\s+tool: msgraph_postTeamsMessage\s*$' -or
             $content -notmatch '(?m)^\s+tool: msgraph_listSubscriptions\s*$')) {
            $graphValidationErrors += "$agentName is missing fleet-wide Graph defaults"
        }

        $hasGraphAdmin = if ($agentName -eq 'copilot-prime') {
            $content -match [regex]::Escape("'graph-mcp/*'")
        }
        else {
            $content -match '(?m)^\s+- mcp: graph-subscription-admin-mcp\s*$'
        }
        if ($hasGraphAdmin -ne ($agentName -in $authorizedGraphAdmins)) {
            $graphValidationErrors += "$agentName Graph admin grant does not match governance allowlist"
        }

        if ($agentName -ne 'copilot-prime' -and
            ([regex]::Matches($content, '(?m)^tools:\s*$')).Count -ne 1) {
            $graphValidationErrors += "$agentName does not have exactly one canonical tools section"
        }
    }

    if ($graphValidationErrors.Count -gt 0) {
        $graphValidationErrors | ForEach-Object { Write-Error $_ }
        exit 1
    }

    Write-Host "Graph defaults validated for all $($agentFiles.Count) agents; privileged tools limited to $($authorizedGraphAdmins.Count) managers" -ForegroundColor Green
}

if ($errors -gt 0) { exit 1 }
