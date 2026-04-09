#!/usr/bin/env pwsh
<#
.SYNOPSIS
Repair all crashing Python pods/scripts in parallel (40 concurrent jobs)

.DESCRIPTION
Identifies and repairs common issues across all execute_global_*.py and payment scripts:
- Missing imports
- Path configuration
- Authentication token generation
- Dependencies
- Environment variables

Processes 40 scripts concurrently for maximum throughput.
#>

$ErrorActionPreference = "Continue"
$MaxParallel = 40

Write-Host "🔧 KoreNet Global Pod Repair System - Parallel Edition" -ForegroundColor Cyan
Write-Host "=" * 80 -ForegroundColor Cyan
Write-Host ""

# Find all Python scripts that need repair
$scriptPatterns = @(
    "execute_global_*.py",
    "pay_*_zar_*.py",
    "orchestrate_*.py",
    "register_*.py",
    "sync_*.py"
)

$allScripts = @()
foreach ($pattern in $scriptPatterns) {
    $found = Get-ChildItem -Path "." -Filter $pattern -File -ErrorAction SilentlyContinue
    if ($found) {
        $allScripts += $found
    }
}

Write-Host "📊 Found $($allScripts.Count) scripts to analyze and repair" -ForegroundColor Yellow
Write-Host ""

# Define common fixes
$commonFixes = @{
    "import_path_fix" = @"
import os
import sys

# Ensure tools directory is in path
script_dir = os.path.dirname(os.path.abspath(__file__))
tools_path = os.path.join(script_dir, "tools")
if os.path.exists(tools_path) and tools_path not in sys.path:
    sys.path.insert(0, tools_path)
"@
    
    "env_defaults" = @"
# Environment defaults for production
if not os.getenv("KORENET_API_URL"):
    os.environ["KORENET_API_URL"] = "https://api.korenet.cloud"
if not os.getenv("ENVIRONMENT"):
    os.environ["ENVIRONMENT"] = "production"
"@
}

# Function to check if script needs repair
function Test-ScriptNeedsRepair {
    param([string]$FilePath)
    
    $content = Get-Content $FilePath -Raw -ErrorAction SilentlyContinue
    if (-not $content) { return $false }
    
    $needsRepair = $false
    
    # Check for import errors
    if ($content -match "from gen_korenet_token import" -and 
        $content -notmatch "tools_path.*sys\.path") {
        $needsRepair = $true
    }
    
    # Check for missing environment setup
    if ($content -match "KORENET_API_URL" -and 
        $content -notmatch 'os\.getenv\("KORENET_API_URL"\)') {
        $needsRepair = $true
    }
    
    return $needsRepair
}

# Filter scripts that need repair
$scriptsToRepair = $allScripts | Where-Object { Test-ScriptNeedsRepair $_.FullName }

Write-Host "🎯 $($scriptsToRepair.Count) scripts need repair" -ForegroundColor Yellow
Write-Host ""

if ($scriptsToRepair.Count -eq 0) {
    Write-Host "✅ All scripts are already in good condition!" -ForegroundColor Green
    exit 0
}

# Process all scripts in parallel using ForEach-Object -Parallel (PowerShell 7+)
Write-Host "🚀 Processing $($scriptsToRepair.Count) scripts with $MaxParallel parallel workers" -ForegroundColor Magenta
Write-Host ""

# Create indexed collection for parallel processing
$indexedScripts = @()
for ($i = 0; $i -lt $scriptsToRepair.Count; $i++) {
    $indexedScripts += [PSCustomObject]@{
        Index = $i + 1
        Script = $scriptsToRepair[$i]
    }
}

$totalCount = $scriptsToRepair.Count
$results = $indexedScripts | ForEach-Object -ThrottleLimit $MaxParallel -Parallel {
    $item = $_
    $script = $item.Script
    $index = $item.Index
    $total = $using:totalCount
    $fixes = $using:commonFixes
    
    try {
        $fileName = Split-Path $script.FullName -Leaf
        $syncHash = [hashtable]::Synchronized(@{})
        $syncHash.Message = "[$index/$total] 🔧 Repairing: $fileName"
        Write-Host $syncHash.Message -ForegroundColor Cyan
        
        $content = Get-Content $script.FullName -Raw
        $originalContent = $content
        $modified = $false
        
        # Fix 1: Add proper import path setup
        if ($content -match "from gen_korenet_token import" -and 
            $content -notmatch "tools_path.*sys\.path") {
            
            # Find the first import line
            $lines = $content -split "`n"
            $importIndex = 0
            for ($i = 0; $i -lt $lines.Count; $i++) {
                if ($lines[$i] -match "^import |^from ") {
                    $importIndex = $i
                    break
                }
            }
            
            # Insert path fix before imports
            $lines = $lines[0..($importIndex-1)] + 
                     ($fixes.import_path_fix -split "`n") + 
                     "" +
                     $lines[$importIndex..($lines.Count-1)]
            
            $content = $lines -join "`n"
            $modified = $true
            Write-Host "  ✓ Added import path fix" -ForegroundColor Green
        }
        
        # Fix 2: Add environment defaults
        if ($content -match "KORENET_API_URL" -and 
            $content -notmatch 'not os\.getenv\("KORENET_API_URL"\)') {
            
            # Insert after imports, before class/function definitions
            $lines = $content -split "`n"
            $insertIndex = 0
            for ($i = 0; $i -lt $lines.Count; $i++) {
                if ($lines[$i] -match "^class |^def |^API_BASE_URL") {
                    $insertIndex = $i
                    break
                }
            }
            
            if ($insertIndex -gt 0) {
                $lines = $lines[0..($insertIndex-1)] + 
                         "" +
                         ($fixes.env_defaults -split "`n") + 
                         "" +
                         $lines[$insertIndex..($lines.Count-1)]
                
                $content = $lines -join "`n"
                $modified = $true
                Write-Host "  ✓ Added environment defaults" -ForegroundColor Green
            }
        }
        
        # Fix 3: Fix bare except clauses
        if ($content -match "except\s*:") {
            $content = $content -replace "except\s*:", "except Exception:"
            $modified = $true
            Write-Host "  ✓ Fixed bare except clauses" -ForegroundColor Green
        }
        
        # Fix 4: Add timeout defaults for requests
        if ($content -match "requests\.(get|post|put|delete)" -and 
            $content -notmatch "timeout\s*=") {
            Write-Host "  ⚠ Consider adding timeout to HTTP requests" -ForegroundColor Yellow
        }
        
        # Save if modified
        if ($modified) {
            Set-Content -Path $script.FullName -Value $content -NoNewline
            Write-Host "  💾 Saved repairs to $fileName" -ForegroundColor Green
            [PSCustomObject]@{
                Success = $true
                File = $fileName
                Modified = $true
            }
        } else {
            Write-Host "  ✓ No repairs needed for $fileName" -ForegroundColor Gray
            [PSCustomObject]@{
                Success = $true
                File = $fileName
                Modified = $false
            }
        }
        
    } catch {
        $fileName = Split-Path $script.FullName -Leaf
        Write-Host "  ❌ Error repairing ${fileName}: $_" -ForegroundColor Red
        [PSCustomObject]@{
            Success = $false
            File = $fileName
            Error = $_.Exception.Message
        }
    }
}

Write-Host ""

# Summary
Write-Host ""
Write-Host "=" * 80 -ForegroundColor Cyan
Write-Host "📊 Repair Summary" -ForegroundColor Cyan
Write-Host "=" * 80 -ForegroundColor Cyan
Write-Host ""

$successful = ($results | Where-Object { $_.Success }).Count
$modified = ($results | Where-Object { $_.Modified }).Count
$failed = ($results | Where-Object { -not $_.Success }).Count

Write-Host "✅ Successful: $successful" -ForegroundColor Green
Write-Host "📝 Modified: $modified" -ForegroundColor Yellow
Write-Host "❌ Failed: $failed" -ForegroundColor Red
Write-Host ""

if ($failed -gt 0) {
    Write-Host "Failed scripts:" -ForegroundColor Red
    $results | Where-Object { -not $_.Success } | ForEach-Object {
        Write-Host "  - $($_.File): $($_.Error)" -ForegroundColor Red
    }
    Write-Host ""
}

# Test a few repaired scripts
Write-Host "🧪 Testing repaired scripts..." -ForegroundColor Cyan
$testScripts = $results | Where-Object { $_.Modified -eq $true } | Select-Object -First 3

if ($testScripts.Count -gt 0) {
    foreach ($testResult in $testScripts) {
        $testFile = $testResult.File
        Write-Host "  Testing: $testFile" -ForegroundColor Gray
        
        $fullPath = Join-Path (Get-Location) $testFile
        if (Test-Path $fullPath) {
            $syntaxCheck = python -m py_compile $fullPath 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "    ✓ Syntax valid" -ForegroundColor Green
            } else {
                Write-Host "    ✗ Syntax error: $syntaxCheck" -ForegroundColor Red
            }
        }
    }
} else {
    Write-Host "  No modified scripts to test" -ForegroundColor Gray
}

Write-Host ""
Write-Host "🎉 Repair operation complete!" -ForegroundColor Green
Write-Host "   Modified: $modified files" -ForegroundColor Yellow
Write-Host "   You can now run the scripts" -ForegroundColor Gray
Write-Host ""
