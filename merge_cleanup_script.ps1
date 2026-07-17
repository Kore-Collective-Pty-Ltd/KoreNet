# Automated branch merge script with .tgz cleanup
# This script merges remote branches and automatically resolves conflicts by:
# 1. Removing .tgz files (Helm build artifacts)
# 2. Removing Chart.lock files 
# 3. Preserving user edits in values.yaml files
# 4. Identifying and removing empty branches

function Merge-BranchWithCleanup {
    param(
        [string]$BranchName
    )
    
    Write-Host "Processing branch: $BranchName" -ForegroundColor Cyan
    
    # Attempt merge
    $mergeResult = git merge $BranchName 2>&1
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Clean merge completed for $BranchName" -ForegroundColor Green
        return "clean"
    }
    
    # Handle conflicts
    Write-Host "Resolving conflicts for $BranchName..." -ForegroundColor Yellow
    
    # Get list of .tgz files to remove
    $tgzFiles = git status --porcelain | Where-Object { $_ -match "\.tgz$" } | ForEach-Object { $_.Substring(3) }
    
    # Remove .tgz files
    if ($tgzFiles) {
        Write-Host "Removing .tgz artifacts: $($tgzFiles.Count) files"
        foreach ($file in $tgzFiles) {
            if (Test-Path $file) {
                git rm $file 2>$null
            } else {
                git rm --cached $file 2>$null
            }
        }
    }
    
    # Remove Chart.lock if it exists in conflicts
    $chartLockFiles = git status --porcelain | Where-Object { $_ -match "Chart\.lock" } | ForEach-Object { $_.Substring(3) }
    if ($chartLockFiles) {
        Write-Host "Removing Chart.lock files"
        foreach ($file in $chartLockFiles) {
            git rm $file 2>$null
        }
    }
    
    # Resolve values.yaml conflicts by keeping our version
    $valuesFiles = git status --porcelain | Where-Object { $_ -match "values\.yaml" -and $_ -match "UU" } | ForEach-Object { $_.Substring(3) }
    if ($valuesFiles) {
        Write-Host "Resolving values.yaml conflicts (keeping our version)"
        foreach ($file in $valuesFiles) {
            git checkout --ours $file
            git add $file
        }
    }
    
    # Resolve other code conflicts by keeping our version
    $otherConflicts = git status --porcelain | Where-Object { $_ -match "UU" -and $_ -notmatch "values\.yaml" } | ForEach-Object { $_.Substring(3) }
    if ($otherConflicts) {
        Write-Host "Resolving code conflicts (keeping our version)"
        foreach ($file in $otherConflicts) {
            git checkout --ours $file
            git add $file
        }
    }
    
    # Check if merge is ready to commit
    $status = git status --porcelain
    $hasConflicts = $status | Where-Object { $_ -match "^(UU|AA|DD)" }
    
    if (-not $hasConflicts) {
        # Commit the merge
        $commitMessage = "Merge branch '$BranchName' - automated conflict resolution: removed .tgz artifacts and Chart.lock, preserved user edits"
        git commit -m $commitMessage
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✓ Merge committed successfully for $BranchName" -ForegroundColor Green
            return "resolved"
        } else {
            Write-Host "✗ Failed to commit merge for $BranchName" -ForegroundColor Red
            return "failed"
        }
    } else {
        Write-Host "✗ Still have unresolved conflicts in $BranchName" -ForegroundColor Red
        return "conflicts"
    }
}

function Get-EmptyBranches {
    Write-Host "Checking for empty branches..." -ForegroundColor Cyan
    
    $emptyBranches = @()
    $remoteBranches = git branch -r --no-merged | ForEach-Object { $_.Trim() }
    
    foreach ($branch in $remoteBranches) {
        if ($branch -match "^origin/(.+)$") {
            $branchName = $matches[1]
            
            # Skip special branches
            if ($branchName -match "^(HEAD|main|master|develop|release/)") {
                continue
            }
            
            # Check if branch has any unique commits
            $commits = git rev-list --count "main..$branch" 2>$null
            
            if ($commits -eq "0" -or [string]::IsNullOrEmpty($commits)) {
                $emptyBranches += $branch
                Write-Host "Found empty branch: $branch" -ForegroundColor Yellow
            }
        }
    }
    
    return $emptyBranches
}

# Main execution
Write-Host "=== Automated Branch Merge with Cleanup ===" -ForegroundColor Magenta

# Get list of branches to merge
$branches = git branch -r --no-merged | ForEach-Object { $_.Trim() } | Where-Object { $_ -notmatch "HEAD" }

Write-Host "Found $($branches.Count) branches to process" -ForegroundColor Cyan

$results = @{
    Clean = @()
    Resolved = @()
    Failed = @()
    Conflicts = @()
}

# Process branches in batches
$batchSize = 10
for ($i = 0; $i -lt $branches.Count; $i += $batchSize) {
    $batch = $branches[$i..([Math]::Min($i + $batchSize - 1, $branches.Count - 1))]
    
    Write-Host "`n--- Processing batch $([Math]::Floor($i / $batchSize) + 1) ---" -ForegroundColor Magenta
    
    foreach ($branch in $batch) {
        $result = Merge-BranchWithCleanup -BranchName $branch
        $results[$result] += $branch
        
        # Small delay to avoid overwhelming git
        Start-Sleep -Milliseconds 500
    }
    
    Write-Host "Batch completed. Current status:" -ForegroundColor Green
    Write-Host "  Clean merges: $($results.Clean.Count)"
    Write-Host "  Resolved merges: $($results.Resolved.Count)" 
    Write-Host "  Failed merges: $($results.Failed.Count)"
    Write-Host "  Conflicted merges: $($results.Conflicts.Count)"
}

# Check for empty branches
Write-Host "`n=== Checking for Empty Branches ===" -ForegroundColor Magenta
$emptyBranches = Get-EmptyBranches

if ($emptyBranches.Count -gt 0) {
    Write-Host "Found $($emptyBranches.Count) empty branches:" -ForegroundColor Yellow
    $emptyBranches | ForEach-Object { Write-Host "  $_" }
    
    $response = Read-Host "Delete these empty branches? (y/N)"
    if ($response -eq "y" -or $response -eq "Y") {
        foreach ($branch in $emptyBranches) {
            if ($branch -match "^origin/(.+)$") {
                $branchName = $matches[1]
                Write-Host "Deleting remote branch: $branchName"
                git push origin --delete $branchName
            }
        }
    }
} else {
    Write-Host "No empty branches found." -ForegroundColor Green
}

# Final summary
Write-Host "`n=== Final Summary ===" -ForegroundColor Magenta
Write-Host "Clean merges: $($results.Clean.Count)" -ForegroundColor Green
Write-Host "Resolved merges: $($results.Resolved.Count)" -ForegroundColor Green
Write-Host "Failed merges: $($results.Failed.Count)" -ForegroundColor Red
Write-Host "Conflicted merges: $($results.Conflicts.Count)" -ForegroundColor Yellow

if ($results.Failed.Count -gt 0) {
    Write-Host "`nFailed branches:" -ForegroundColor Red
    $results.Failed | ForEach-Object { Write-Host "  $_" }
}

if ($results.Conflicts.Count -gt 0) {
    Write-Host "`nBranches with unresolved conflicts:" -ForegroundColor Yellow
    $results.Conflicts | ForEach-Object { Write-Host "  $_" }
}

Write-Host "`nScript completed!" -ForegroundColor Green