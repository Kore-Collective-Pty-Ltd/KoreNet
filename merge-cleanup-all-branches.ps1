# Automated Branch Merge and Cleanup Script
# This script merges all remote branches while automatically resolving conflicts
# by removing .tgz files, Chart.lock files, and preserving user edits

Write-Host "Starting automated branch merge and cleanup..." -ForegroundColor Green

# Get all remote branches that need to be merged
$remoteBranches = git branch -r --no-merged | Where-Object { $_ -notmatch "origin/HEAD" } | ForEach-Object { $_.Trim() }

Write-Host "Found $($remoteBranches.Count) remote branches to merge" -ForegroundColor Yellow

$successfulMerges = 0
$failedMerges = 0
$emptyBranches = @()

foreach ($branch in $remoteBranches) {
    $branchName = $branch -replace "origin/", ""
    Write-Host "`n--- Processing branch: $branch ---" -ForegroundColor Cyan
    
    # Check if branch is empty (same as main)
    $diffCheck = git log main..$branch --oneline
    if (-not $diffCheck) {
        Write-Host "Branch $branch appears to be empty or already merged" -ForegroundColor Gray
        $emptyBranches += $branch
        continue
    }
    
    # Attempt to merge the branch
    git merge $branch 2>&1 | Out-Host
    $mergeExitCode = $LASTEXITCODE
    
    if ($mergeExitCode -eq 0) {
        Write-Host "Branch $branch merged successfully without conflicts" -ForegroundColor Green
        $successfulMerges++
        continue
    }
    
    Write-Host "Merge conflicts detected for $branch - applying automated resolution..." -ForegroundColor Yellow
    
    # Remove all .tgz files (Helm build artifacts)
    $tgzFiles = git status --porcelain | Where-Object { $_ -match "\.tgz$" -and ($_ -match "^DD|^AU|^UD") } | ForEach-Object { ($_ -split '\s+', 2)[1] }
    if ($tgzFiles) {
        Write-Host "Removing .tgz artifacts: $($tgzFiles.Count) files" -ForegroundColor Magenta
        foreach ($file in $tgzFiles) {
            git rm $file 2>$null
        }
    }
    
    # Remove Chart.lock files
    $lockFiles = git status --porcelain | Where-Object { $_ -match "Chart\.lock$" -and ($_ -match "^DD|^AU|^UD") } | ForEach-Object { ($_ -split '\s+', 2)[1] }
    if ($lockFiles) {
        Write-Host "Removing Chart.lock files: $($lockFiles.Count) files" -ForegroundColor Magenta
        foreach ($file in $lockFiles) {
            git rm $file 2>$null
        }
    }
    
    # Resolve values.yaml conflicts by keeping our version (preserve user edits)
    $valuesConflicts = git status --porcelain | Where-Object { $_ -match "values\.yaml$" -and $_ -match "^UU" } | ForEach-Object { ($_ -split '\s+', 2)[1] }
    if ($valuesConflicts) {
        Write-Host "Resolving values.yaml conflicts: $($valuesConflicts.Count) files" -ForegroundColor Magenta
        foreach ($file in $valuesConflicts) {
            git checkout --ours $file
            git add $file
        }
    }
    
    # Resolve other code conflicts by keeping our version
    $otherConflicts = git status --porcelain | Where-Object { $_ -match "^UU" -and $_ -notmatch "values\.yaml$" } | ForEach-Object { ($_ -split '\s+', 2)[1] }
    if ($otherConflicts) {
        Write-Host "Resolving other conflicts: $($otherConflicts.Count) files" -ForegroundColor Magenta
        foreach ($file in $otherConflicts) {
            git checkout --ours $file
            git add $file
        }
    }
    
    # Check for any remaining conflicts
    $remainingConflicts = git status --porcelain | Where-Object { $_ -match "^UU|^DD|^AU|^UD" }
    if ($remainingConflicts) {
        Write-Host "Warning: Some conflicts remain unresolved:" -ForegroundColor Red
        $remainingConflicts | Out-Host
        $failedMerges++
        continue
    }
    
    # Commit the merge
    $commitMessage = "Merge branch '$branch' - automated cleanup: removed .tgz artifacts and Chart.lock files, preserved user edits"
    git commit -m $commitMessage
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Successfully merged and committed $branch" -ForegroundColor Green
        $successfulMerges++
    } else {
        Write-Host "Failed to commit merge for $branch" -ForegroundColor Red
        $failedMerges++
    }
}

Write-Host "`n=== MERGE SUMMARY ===" -ForegroundColor Green
Write-Host "Successful merges: $successfulMerges" -ForegroundColor Green
Write-Host "Failed merges: $failedMerges" -ForegroundColor Red
Write-Host "Empty/already merged branches: $($emptyBranches.Count)" -ForegroundColor Gray

if ($emptyBranches.Count -gt 0) {
    Write-Host "`nEmpty branches found:" -ForegroundColor Gray
    $emptyBranches | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
}

# Clean up any remaining .tgz and Chart.lock files in the working directory
Write-Host "`nCleaning up any remaining build artifacts..." -ForegroundColor Yellow
Get-ChildItem -Recurse -Name "*.tgz" | ForEach-Object { 
    Write-Host "Removing: $_" -ForegroundColor DarkRed
    Remove-Item $_ -Force 
}
Get-ChildItem -Recurse -Name "Chart.lock" | ForEach-Object { 
    Write-Host "Removing: $_" -ForegroundColor DarkRed
    Remove-Item $_ -Force 
}

Write-Host "`nBranch merge and cleanup completed!" -ForegroundColor Green