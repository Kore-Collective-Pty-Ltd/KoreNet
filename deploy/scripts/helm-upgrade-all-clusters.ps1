param(
    [string]$Namespace = "korenet",
    [string]$Chart = "charts/korenet-umbrella",
    [string]$Release = "korenet-umbrella",
    [string]$ValuesMain = "charts/korenet-umbrella/values.hydrated.yaml",
    [string]$ValuesClass = "deploy/korenet-prod/values/classes/m.yaml"
)

Set-Location $PSScriptRoot\..\..

$contexts = kubectl config get-contexts --no-headers -o name |
    Where-Object { $_ -match "akskoreneet" -and $_ -notmatch "-admin$" }

Write-Host "Helm upgrading $($contexts.Count) clusters..."

$success = 0
$failed = 0
$failedList = @()

foreach ($ctx in $contexts) {
    Write-Host "`n==> $ctx ..."
    $result = helm upgrade --install $Release $Chart `
        --namespace $Namespace --create-namespace `
        --values $ValuesMain `
        --values $ValuesClass `
        --kube-context $ctx `
        --wait=false 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  [OK] $ctx"
        $success++
    } else {
        Write-Host "  [FAIL] $ctx : $result"
        $failed++
        $failedList += $ctx
    }
}

Write-Host "`n=========================================="
Write-Host "DONE: $success succeeded / $failed failed"
if ($failedList.Count -gt 0) {
    Write-Host "Failed clusters:"
    $failedList | ForEach-Object { Write-Host "  - $_" }
}
