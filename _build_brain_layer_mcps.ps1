# Build and Deploy Brain Layer MCP Servers
# All 10 sovereign intelligence MCP servers

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$buildTag = "1.0.0-20260719-brain"
$acr = "korenetsacr"

$brainServers = @(
    "mcp-memory-server",
    "mcp-genesis-server",
    "mcp-economic-brain-server",
    "mcp-dream-server",
    "mcp-coordinator-server",
    "mcp-knowledge-graph-server",
    "mcp-presence-server",
    "mcp-intent-server",
    "mcp-sovereign-signing-server",
    "mcp-simulation-server"
)

Write-Host "=== Building Brain Layer MCP Servers ===" -ForegroundColor Cyan
Write-Host "Tag: $buildTag" -ForegroundColor Yellow
Write-Host "ACR: $acr" -ForegroundColor Yellow
Write-Host ""

$results = @()

foreach ($server in $brainServers) {
    Write-Host "[BUILD] $server" -ForegroundColor Green
    $contextPath = "Tools/$server"

    if (!(Test-Path "$contextPath/Dockerfile")) {
        Write-Host "  ERROR: Dockerfile not found at $contextPath/Dockerfile" -ForegroundColor Red
        $results += @{
            server = $server
            status = "FAILED"
            reason = "No Dockerfile"
        }
        continue
    }

    $imageName = "$($server.Replace('mcp-', '').Replace('-server', ''))"
    $fullImage = "$acr.azurecr.io/$server`:$buildTag"

    Write-Host "  Building: $fullImage" -ForegroundColor Cyan

    $buildOutput = az acr build `
        --registry $acr `
        --image "$server`:$buildTag" `
        --file "$contextPath/Dockerfile" `
        --build-arg NODE_ENV=production `
        $contextPath `
        --only-show-errors 2>&1

    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✓ Built successfully" -ForegroundColor Green
        $results += @{
            server = $server
            status = "SUCCESS"
            image = $fullImage
        }
    } else {
        Write-Host "  ✗ Build failed" -ForegroundColor Red
        $results += @{
            server = $server
            status = "FAILED"
            reason = "Build error"
        }
    }
    Write-Host ""
}

Write-Host "=== Build Summary ===" -ForegroundColor Cyan
$successCount = ($results | Where-Object { $_.status -eq "SUCCESS" }).Count
Write-Host "Successful: $successCount / $($brainServers.Count)" -ForegroundColor Green
Write-Host ""

foreach ($result in $results) {
    $color = if ($result.status -eq "SUCCESS") { "Green" } else { "Red" }
    Write-Host "$($result.server): $($result.status)" -ForegroundColor $color
    if ($result.image) {
        Write-Host "  Image: $($result.image)" -ForegroundColor Gray
    }
    if ($result.reason) {
        Write-Host "  Reason: $($result.reason)" -ForegroundColor Gray
    }
}

Write-Host ""
Write-Host "Build log saved to: $env:TEMP\brain-layer-build-$timestamp.json"
$results | ConvertTo-Json | Set-Content "$env:TEMP\brain-layer-build-$timestamp.json"
