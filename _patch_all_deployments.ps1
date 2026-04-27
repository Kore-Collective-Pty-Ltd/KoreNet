param()

Set-StrictMode -Off
$ErrorActionPreference = 'Continue'

Write-Host "[PATCH] Getting all korenet deployments..."
$deployments = kubectl -n korenet get deployments -o json | ConvertFrom-Json
$updates = [System.Collections.Generic.List[PSObject]]::new()

foreach ($d in $deployments.items) {
    foreach ($c in $d.spec.template.spec.containers) {
        if ($c.image -match ':7\.7\.7$') {
            $newImage = $c.image -replace ':7\.7\.7$', ':77.7.7'
            $updates.Add([PSCustomObject]@{
                Deployment = $d.metadata.name
                Container  = $c.name
                OldImage   = $c.image
                NewImage   = $newImage
            })
        }
    }
}

Write-Host "[PATCH] Found $($updates.Count) containers to update"

$count = 0
$errors = 0
foreach ($u in $updates) {
    $result = kubectl -n korenet set image "deployment/$($u.Deployment)" "$($u.Container)=$($u.NewImage)" 2>&1
    if ($LASTEXITCODE -eq 0) {
        $count++
    } else {
        $errors++
        Write-Host "[FAIL] $($u.Deployment) / $($u.Container): $result"
    }
    if (($count + $errors) % 50 -eq 0) {
        Write-Host "[PROGRESS] $($count + $errors)/$($updates.Count) processed..."
    }
}

Write-Host "[DONE] Patched: $count | Errors: $errors | Total: $($updates.Count)"
