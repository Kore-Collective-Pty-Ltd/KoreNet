<#
Usage:
  # From the repository root in a PowerShell terminal (ensure you're not in the Python REPL)
  .\scripts\push_feature_branch.ps1

This script will create or switch to `feature/enhanced-reports`, stage all changes,
commit (if there are staged changes), and push the branch to `origin`.
#>

param(
    [string]$BranchName = 'feature/enhanced-reports',
    [string]$CommitMessage = 'chore(reports): add CI badge, README cleanup, Dockerfile, PDF bookmarks, tests, and CI'
)

Write-Host "Repository root: $(Get-Location)"

# Show status
git status --porcelain

# Show current branch
$current = git rev-parse --abbrev-ref HEAD 2>$null
Write-Host "Current branch: $current"

if (-not (git rev-parse --verify $BranchName 2>$null)) {
    Write-Host "Creating and switching to branch '$BranchName'..."
    git switch -c $BranchName
} else {
    Write-Host "Switching to existing branch '$BranchName'..."
    git switch $BranchName
}

Write-Host 'Staging all changes...'
git add -A

Write-Host 'Committing...'
$commitOutput = git commit -m "$CommitMessage" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host 'No changes to commit, or commit failed.' -ForegroundColor Yellow
} else {
    Write-Host 'Committed changes.' -ForegroundColor Green
}

Write-Host "Pushing branch '$BranchName' to origin..."
git push -u origin $BranchName

Write-Host 'Done.'
