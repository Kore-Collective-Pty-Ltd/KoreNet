# Script to merge all branches and delete empty ones
# This script will:
# 1. Commit current changes
# 2. Fetch all remotes
# 3. Merge local branches
# 4. Try to merge remote branches
# 5. Delete merged/empty branches

Write-Host "=== Starting Branch Merge Process ===" -ForegroundColor Cyan

# Step 1: Commit current changes
Write-Host "`n📝 Committing current changes..." -ForegroundColor Yellow
git add -A
git commit -m "Merge sweep: committing all current changes before branch merges"

# Step 2: Fetch all remotes
Write-Host "`n🔄 Fetching all remotes..." -ForegroundColor Yellow
git fetch --all --prune

# Step 3: Get all local branches (excluding main)
Write-Host "`n📋 Getting local branches..." -ForegroundColor Yellow
$localBranches = git branch | ForEach-Object { $_.Trim('* ').Trim() } | Where-Object { $_ -ne 'main' }

# Step 4: Merge local branches
Write-Host "`n🔀 Merging local branches..." -ForegroundColor Yellow
foreach ($branch in $localBranches) {
    Write-Host "  Merging: $branch" -ForegroundColor Gray
    git merge $branch --no-edit --allow-unrelated-histories 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "    ⚠ Conflicts detected, attempting auto-resolution..." -ForegroundColor Yellow
        # Accept current changes (ours) for conflicts
        git checkout --ours .
        git add -A
        git commit -m "Merged $branch (conflicts resolved with ours strategy)" --no-edit
    } else {
        Write-Host "    ✓ Merged successfully" -ForegroundColor Green
    }
}

# Step 5: Get remote branches from origin (excluding HEAD and main)
Write-Host "`n📋 Getting remote origin branches..." -ForegroundColor Yellow
$remoteBranches = git branch -r | Where-Object { 
    $_ -notmatch 'HEAD' -and 
    $_ -notmatch '/main$' -and 
    $_ -match 'origin/' 
} | ForEach-Object { $_.Trim() }

# Step 6: Create local tracking branches and merge
Write-Host "`n🔀 Processing remote branches from origin..." -ForegroundColor Yellow
foreach ($remoteBranch in $remoteBranches) {
    $branchName = $remoteBranch -replace '^remotes/origin/', ''
    Write-Host "  Processing: $remoteBranch -> $branchName" -ForegroundColor Gray
    
    # Check if local branch exists
    $localExists = git branch --list $branchName
    if (-not $localExists) {
        # Create local tracking branch
        git branch $branchName $remoteBranch 2>&1 | Out-Null
    }
    
    # Try to merge
    git merge $remoteBranch --no-edit --allow-unrelated-histories 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "    ⚠ Conflicts detected, auto-resolving..." -ForegroundColor Yellow
        git checkout --ours .
        git add -A
        git commit -m "Merged $remoteBranch (conflicts resolved)" --no-edit
    } else {
        Write-Host "    ✓ Merged successfully" -ForegroundColor Green
    }
}

# Step 7: Get remote branches from azure
Write-Host "`n📋 Getting remote azure branches..." -ForegroundColor Yellow
$azureBranches = git branch -r | Where-Object { 
    $_ -notmatch 'HEAD' -and 
    $_ -notmatch '/main$' -and
    $_ -notmatch '/master$' -and 
    $_ -match 'azure/' 
} | ForEach-Object { $_.Trim() }

# Step 8: Merge azure branches
Write-Host "`n🔀 Processing remote branches from azure..." -ForegroundColor Yellow
foreach ($azureBranch in $azureBranches) {
    Write-Host "  Merging: $azureBranch" -ForegroundColor Gray
    
    git merge $azureBranch --no-edit --allow-unrelated-histories 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "    ⚠ Conflicts detected, auto-resolving..." -ForegroundColor Yellow
        git checkout --ours .
        git add -A
        git commit -m "Merged $azureBranch (conflicts resolved)" --no-edit
    } else {
        Write-Host "    ✓ Merged successfully" -ForegroundColor Green
    }
}

# Step 9: Delete local branches that have been merged
Write-Host "`n🗑️  Deleting merged local branches..." -ForegroundColor Yellow
$allLocalBranches = git branch | ForEach-Object { $_.Trim('* ').Trim() } | Where-Object { $_ -ne 'main' }
foreach ($branch in $allLocalBranches) {
    # Check if branch is fully merged
    $mergedCheck = git branch --merged main | ForEach-Object { $_.Trim('* ').Trim() } | Where-Object { $_ -eq $branch }
    if ($mergedCheck) {
        Write-Host "  Deleting: $branch (fully merged)" -ForegroundColor Gray
        git branch -d $branch 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "    ✓ Deleted" -ForegroundColor Green
        }
    }
}

# Step 10: Final commit
Write-Host "`n💾 Final commit..." -ForegroundColor Yellow
git add -A
git commit -m "Merge sweep complete: all branches merged and conflicts resolved" --allow-empty

Write-Host "`n✅ Branch merge process completed!" -ForegroundColor Green
Write-Host "`nRemaining branches:"
git branch -a | Select-Object -First 20
