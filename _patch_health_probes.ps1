# Patch all deployments in korenet namespace:
# - Fix liveness probe from /healthz -> /health
# - Fix readiness probe from /readyz -> /health/ready

$ns = "korenet"
$deployments = kubectl -n $ns get deployments --no-headers -o custom-columns="NAME:.metadata.name" 2>&1

$skipped = @(
    "korenet-akskoreneet-ledger-core",
    "korenet-akskoreneet-credential-lifecycle"
)

$patched = 0
$errors = 0

foreach ($dep in $deployments) {
    $dep = $dep.Trim()
    if (-not $dep) { continue }
    if ($skipped -contains $dep) {
        Write-Host "SKIP: $dep (protected)" -ForegroundColor Yellow
        continue
    }

    # Get current liveness probe path
    $livePath = kubectl -n $ns get deployment $dep -o jsonpath="{.spec.template.spec.containers[0].livenessProbe.httpGet.path}" 2>&1
    $readPath = kubectl -n $ns get deployment $dep -o jsonpath="{.spec.template.spec.containers[0].readinessProbe.httpGet.path}" 2>&1

    $needsPatch = $false
    if ($livePath -eq "/healthz" -or $livePath -eq "/ready") { $needsPatch = $true }
    if ($readPath -eq "/readyz" -or $readPath -eq "/ready") { $needsPatch = $true }

    if (-not $needsPatch) {
        # Also check if probes exist at all with wrong paths
        if ($livePath -and $livePath -ne "/health" -and $livePath -ne "/health/live") { $needsPatch = $true }
        if ($readPath -and $readPath -ne "/health/ready" -and $readPath -ne "/health/live" -and $readPath -ne "/health") { $needsPatch = $true }
    }

    if ($needsPatch) {
        Write-Host "PATCH: $dep (live=$livePath, ready=$readPath)" -ForegroundColor Cyan

        # Patch liveness
        if ($livePath -and $livePath -ne "/health" -and $livePath -ne "/health/live") {
            kubectl -n $ns patch deployment $dep --type='json' -p='[{"op":"replace","path":"/spec/template/spec/containers/0/livenessProbe/httpGet/path","value":"/health"}]' 2>&1 | Out-Null
        }

        # Patch readiness
        if ($readPath -and $readPath -ne "/health/ready" -and $readPath -ne "/health") {
            kubectl -n $ns patch deployment $dep --type='json' -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/health/ready"}]' 2>&1 | Out-Null
        }

        $patched++
    }
}

Write-Host ""
Write-Host "Done. Patched: $patched, Errors: $errors" -ForegroundColor Green
