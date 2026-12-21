#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Redeploy KoreNet API to Azure Container Apps
.DESCRIPTION
    Triggers GitHub Actions workflow or Azure DevOps pipeline to rebuild and deploy the API
#>

$ErrorActionPreference = "Stop"

Write-Host "================================================================================`n" -ForegroundColor Cyan
Write-Host "KoreNet API Redeployment" -ForegroundColor Cyan
Write-Host "`n================================================================================" -ForegroundColor Cyan

# Configuration
$WORKFLOW_FILE = "korenet-api-deploy.yml"
$BRANCH = "main"

Write-Host "`n[1/3] Checking GitHub CLI authentication..." -ForegroundColor Yellow

try {
    $ghStatus = gh auth status 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  ⚠ GitHub CLI not authenticated. Please run: gh auth login" -ForegroundColor Yellow
        Write-Host "  Falling back to manual deployment trigger..." -ForegroundColor Gray
        
        # Create deployment trigger file
        $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
        $triggerFile = "KoreNet.API\.deploy-trigger-$timestamp.txt"
        
        "Deployment triggered manually at $timestamp" | Out-File -FilePath $triggerFile
        
        Write-Host "`n[2/3] Committing deployment trigger..." -ForegroundColor Yellow
        git add $triggerFile
        git commit -m "trigger: Deploy API - certificate fix - $timestamp"
        
        Write-Host "`n[3/3] Pushing to repository..." -ForegroundColor Yellow
        git push origin $BRANCH
        
        Write-Host "`n  ✓ Deployment trigger pushed. GitHub Actions should start automatically." -ForegroundColor Green
        Write-Host "    Monitor at: https://github.com/$(git config --get remote.origin.url | Select-String -Pattern '([^/:]+/[^/.]+)\.git' | ForEach-Object { $_.Matches.Groups[1].Value })/actions" -ForegroundColor White
        
        return
    }
    
    Write-Host "  ✓ GitHub CLI authenticated" -ForegroundColor Green
} catch {
    Write-Host "  ⚠ GitHub CLI not available. Install from: https://cli.github.com/" -ForegroundColor Yellow
    exit 1
}

Write-Host "`n[2/3] Triggering GitHub Actions workflow..." -ForegroundColor Yellow

try {
    gh workflow run $WORKFLOW_FILE `
        --ref $BRANCH `
        --field environment=production
    
    Write-Host "  ✓ Workflow dispatch sent" -ForegroundColor Green
} catch {
    Write-Host "  ✗ Failed to trigger workflow: $_" -ForegroundColor Red
    exit 1
}

Write-Host "`n[3/3] Monitoring workflow execution..." -ForegroundColor Yellow
Start-Sleep -Seconds 3

$runs = gh run list --workflow=$WORKFLOW_FILE --limit=1 --json=databaseId,status,conclusion,createdAt,headBranch | ConvertFrom-Json

if ($runs -and $runs.Count -gt 0) {
    $latestRun = $runs[0]
    Write-Host "  Latest run:" -ForegroundColor White
    Write-Host "    ID: $($latestRun.databaseId)" -ForegroundColor Gray
    Write-Host "    Status: $($latestRun.status)" -ForegroundColor Gray
    Write-Host "    Branch: $($latestRun.headBranch)" -ForegroundColor Gray
    Write-Host "`n  Watch progress: gh run watch $($latestRun.databaseId)" -ForegroundColor Cyan
} else {
    Write-Host "  ⚠ No recent workflow runs found" -ForegroundColor Yellow
}

Write-Host "`n================================================================================" -ForegroundColor Cyan
Write-Host "Deployment Triggered Successfully!" -ForegroundColor Green
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""
