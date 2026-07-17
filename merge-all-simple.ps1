# Simple merge all branches script
Write-Host "=== AUTOMATED MERGE ALL BRANCHES ===" -ForegroundColor Green

# Get all remote branches to merge
$branches = git branch -r --no-merged | Where-Object { $_ -notmatch "HEAD" } | ForEach-Object { $_.Trim() }
Write-Host "Found $($branches.Count) branches to merge" -ForegroundColor Cyan

$successCount = 0
$conflictCount = 0

foreach ($branch in $branches) {
    Write-Host "`n--- Merging: $branch ---" -ForegroundColor Yellow
    
    # Attempt merge
    git merge $branch
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ $branch merged cleanly" -ForegroundColor Green
        $successCount++
        continue
    }
    
    # Handle conflicts
    Write-Host "⚠ Conflicts detected - applying automated resolution..." -ForegroundColor Red
    $conflictCount++
    
    # Remove ALL .tgz files from entire repository
    Write-Host "Removing all .tgz files..." -ForegroundColor Magenta
    git ls-files -u | Where-Object { $_ -match "\.tgz" } | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git rm "$file" 2>$null
    }
    
    # Remove ALL Chart.lock files
    Write-Host "Removing all Chart.lock files..." -ForegroundColor Magenta
    git ls-files -u | Where-Object { $_ -match "Chart\.lock" } | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git rm "$file" 2>$null
    }
    
    # Keep our version of all values.yaml files
    Write-Host "Resolving values.yaml conflicts (keeping our version)..." -ForegroundColor Magenta
    git ls-files -u | Where-Object { $_ -match "values\.yaml" } | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git checkout --ours "$file"
        git add "$file"
    }
    
    # Keep our version of all code files (.cs, .py, .json)
    Write-Host "Resolving code conflicts (keeping our version)..." -ForegroundColor Magenta
    git ls-files -u | Where-Object { $_ -match "\.(cs|py|json)$" } | ForEach-Object { 
        $file = ($_ -split '\s+')[3]
        git checkout --ours "$file"
        git add "$file"
    }
    
    # Commit the merge
    git commit --no-edit -m "Automated merge: $branch - removed .tgz/Chart.lock, preserved user configs"
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ $branch merge committed successfully" -ForegroundColor Green
    } else {
        Write-Host "✗ Failed to commit merge for $branch" -ForegroundColor Red
    }
}

Write-Host "`n=== MERGE SUMMARY ===" -ForegroundColor Green
Write-Host "Clean merges: $successCount" -ForegroundColor Green
Write-Host "Conflict merges: $conflictCount" -ForegroundColor Yellow
Write-Host "Total processed: $($branches.Count)" -ForegroundColor Cyan

# Check final status
$remaining = git branch -r --no-merged | Where-Object { $_ -notmatch "HEAD" }
if ($remaining) {
    Write-Host "`nRemaining unmerged branches: $($remaining.Count)" -ForegroundColor Red
} else {
    Write-Host "`n🎉 ALL BRANCHES MERGED SUCCESSFULLY!" -ForegroundColor Green
}