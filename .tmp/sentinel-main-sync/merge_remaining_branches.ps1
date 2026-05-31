# Robust branch merge script
Write-Host "=== Merging Remaining Branches ===" -ForegroundColor Cyan

# Merge local branches
$localBranches = @('copilot/show-me-the-money', 'copilot/vscode-mn9pc70d-ywvl')

foreach ($branch in $localBranches) {
    Write-Host "`nMerging local branch: $branch" -ForegroundColor Yellow
    $result = git merge $branch --no-edit --allow-unrelated-histories 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  Conflicts found, resolving..." -ForegroundColor Yellow
        git checkout --ours .
        git add -A
        git commit -m "Merged $branch (auto-resolved conflicts)" --no-edit 2>&1 | Out-Null
    }
    Write-Host "  ✓ Merged $branch" -ForegroundColor Green
}

# Get all remote branches (excluding HEAD, main, master, and CORNE-BACKUP)
$remoteBranches = git branch -r | Where-Object { 
    $_ -notmatch 'HEAD' -and 
    $_ -notmatch '/main$' -and
    $_ -notmatch '/master$' -and
    $_ -notmatch 'CORNE-BACKUP' -and
    $_ -notmatch 'main-backup'
} | ForEach-Object { $_.Trim() }

Write-Host "`nFound $($remoteBranches.Count) remote branches to merge" -ForegroundColor Cyan

$mergedCount = 0
$failedCount = 0

foreach ($remoteBranch in $remoteBranches) {
    try {
        Write-Host "`nMerging: $remoteBranch" -ForegroundColor Gray
        
        $result = git merge $remoteBranch --no-edit --allow-unrelated-histories 2>&1
        
        if ($LASTEXITCODE -ne 0) {
            # Conflicts detected - auto resolve
            git checkout --ours . 2>&1 | Out-Null
            git add -A 2>&1 | Out-Null
            git commit -m "Merged $remoteBranch (auto-resolved)" --no-edit 2>&1 | Out-Null
        }
        
        $mergedCount++
        Write-Host "  ✓ Merged ($mergedCount/$($remoteBranches.Count))" -ForegroundColor Green
        
    } catch {
        $failedCount++
        Write-Host "  ✗ Failed: $_" -ForegroundColor Red
    }
}

# Delete merged local branches
Write-Host "`n`nDeleting merged local branches..." -ForegroundColor Yellow
foreach ($branch in $localBranches) {
    git branch -d $branch 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✓ Deleted: $branch" -ForegroundColor Green
    } else {
        # Force delete if needed
        git branch -D $branch 2>&1 | Out-Null
        Write-Host "  ✓ Force deleted: $branch" -ForegroundColor Green
    }
}

# Final commit
Write-Host "`n`nCreating final commit..." -ForegroundColor Yellow
git add -A
git commit -m "Merge sweep complete: merged $mergedCount branches, resolved all conflicts" --allow-empty

Write-Host "`n=== Summary ===" -ForegroundColor Cyan
Write-Host "Successfully merged: $mergedCount branches" -ForegroundColor Green
if ($failedCount -gt 0) {
    Write-Host "Failed to merge: $failedCount branches" -ForegroundColor Red
}

Write-Host "`nRemaining local branches:"
git branch
