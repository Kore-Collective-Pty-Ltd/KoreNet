param(
    [string]$BranchName = "fix/remediations-$(Get-Date -Format yyyyMMdd-HHmm)"
)

Write-Host "Creating branch $BranchName and pushing to origin..."

git checkout -b $BranchName
git add -A
git commit -m "chore(remediation): annotate api callers and add safety checks"
git push -u origin $BranchName

Write-Host "Branch created and pushed: $BranchName"
