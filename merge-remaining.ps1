#!/usr/bin/env pwsh

Write-Host "=== Starting remaining branch merges ===" -ForegroundColor Cyan

# Get remaining unmerged branches
$remainingBranches = git branch -r --no-merged | Where-Object { $_ -notmatch 'HEAD' } | ForEach-Object { $_.Trim() }

Write-Host "Found $($remainingBranches.Count) remaining branches to merge" -ForegroundColor Yellow

foreach ($branch in $remainingBranches) {
    Write-Host "`n--- Merging: $branch ---" -ForegroundColor Cyan
    
    # Attempt merge
    git merge $branch --no-edit 2>&1 | Tee-Object -Variable mergeOutput | Out-Host
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Clean merge" -ForegroundColor Green
        continue
    }

    Write-Host "⚠️ Conflicts - resolving..." -ForegroundColor Red

    # Remove .tgz files
    git ls-files -u | Where-Object { $_ -match '\.tgz$' } | ForEach-Object {
        $file = ($_ -split '\s+')[3]
        git rm "$file" 2>$null
    }

    # Remove Chart.lock files
    git ls-files -u | Where-Object { $_ -match 'Chart\.lock$' } | ForEach-Object {
        $file = ($_ -split '\s+')[3]
        git rm "$file" 2>$null
    }

    # Keep our version of all conflicted files
    git ls-files -u | ForEach-Object {
        $file = ($_ -split '\s+')[3]
        git checkout --ours "$file"
        git add "$file"
    }

    # Commit merge
    git commit --no-edit -m "Auto-merge: $branch"
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Conflicts resolved" -ForegroundColor Green
    } else {
        Write-Host "❌ Failed to resolve conflicts" -ForegroundColor Red
        git merge --abort
        Write-Host "❌ Failed - aborting" -ForegroundColor Red
    }
}

Write-Host "`n=== Merge Summary ===" -ForegroundColor Cyan
$mergedCount = (git branch -r --merged | Where-Object { $_ -notmatch 'HEAD' } | Measure-Object).Count
$totalCount = (git branch -r | Where-Object { $_ -notmatch 'HEAD' } | Measure-Object).Count
Write-Host "Merged: $mergedCount/$totalCount branches" -ForegroundColor Green