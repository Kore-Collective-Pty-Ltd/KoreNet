$toCheck = @(
    "korenet-akskoreneet-monitoring",
    "korenet-akskoreneet-omnifinal-mx",
    "korenet-akskoreneet-reconciliation-cron",
    "korenet-akskoreneet-integrations",
    "korenet-akskoreneet-sovereign-core",
    "korenet-akskoreneet-sentinel",
    "korenet-akskoreneet-quest",
    "korenet-akskoreneet-frontend-server",
    "korenet-akskoreneet-kore-orch"
)
foreach ($d in $toCheck) {
    $envs = kubectl get deployment $d -n korenet -o jsonpath="{.spec.template.spec.containers[0].env}" 2>&1
    if ($envs -and $envs -ne "null" -and $envs.Length -gt 5) {
        Write-Host "HAS_DIRECT_ENV: $d"
        $parsed = $envs | ConvertFrom-Json
        $connEnvs = $parsed | Where-Object { $_.name -like "*Connection*" -or $_.name -like "*POSTGRES*" -or $_.name -like "*DB_*" -or $_.name -like "*database*" }
        foreach ($e in $connEnvs) {
            if ($e.value) {
                Write-Host "  $($e.name) = $($e.value)"
            } elseif ($e.valueFrom) {
                Write-Host "  $($e.name) = [secretKeyRef: $($e.valueFrom.secretKeyRef.name)/$($e.valueFrom.secretKeyRef.key)]"
            }
        }
    } else {
        Write-Host "NO_DIRECT_ENV: $d"
    }
}
