# Simple Merge All Recent Branches
Write-Host "=== MERGING ALL RECENT BRANCHES ===" -ForegroundColor Green

# Get branches from last 3 weeks  
$cutoffDate = (Get-Date).AddDays(-21).ToString("yyyy-MM-dd")
$branches = git for-each-ref --format='%(refname:short) %(committerdate:short)' refs/remotes/origin | Where-Object { ($_ -split ' ')[1] -ge $cutoffDate -and ($_ -split ' ')[0] -notmatch 'HEAD' -and ($_ -split ' ')[0] -ne 'origin/main' -and ($_ -split ' ')[0] -ne 'origin' } | ForEach-Object { ($_ -split ' ')[0] }

Write-Host "Found $($branches.Count) recent branches" -ForegroundColor Cyan

$success = 0
$conflicts = 0

foreach ($branch in $branches) {
    Write-Host "`n--- Merging: $branch ---" -ForegroundColor Yellow
    
    git merge $branch --no-edit
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Clean merge" -ForegroundColor Green
        $success++
        continue
    }
    
    Write-Host "⚠ Conflicts - resolving..." -ForegroundColor Red
    $conflicts++
    
    # Remove .tgz files
    git ls-files -u | Where-Object { $_ -match "\.tgz" } | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git rm "$file" 2>$null
    }
    
    # Remove Chart.lock
    git ls-files -u | Where-Object { $_ -match "Chart\.lock" } | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git rm "$file" 2>$null
    }
    
    # Keep our version of all conflicted files
    git ls-files -u | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git checkout --ours "$file"
        git add "$file"
    }
    
    # Commit
    git commit --no-edit -m "Auto-merge: $branch"
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Conflicts resolved" -ForegroundColor Green
    } else {
        Write-Host "✗ Failed - aborting" -ForegroundColor Red
        git merge --abort 2>$null
    }
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor Green
Write-Host "Clean: $success, Conflicts: $conflicts" -ForegroundColor Cyan