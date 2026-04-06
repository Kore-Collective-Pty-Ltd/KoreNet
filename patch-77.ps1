param(
    [string]$Namespace = "korenet-prod"
)

$skipPatterns = "prometheus|razorpay|atomic-settlement|tls-secret-mount"
$deployments = kubectl get deployments -n $Namespace --context akskoreneet-admin -o json | ConvertFrom-Json
$patched = 0
$skipped = 0

foreach ($deploy in $deployments.items) {
    $name = $deploy.metadata.name
    if ($name -match $skipPatterns) { $skipped++; continue }
    $containers = $deploy.spec.template.spec.containers
    for ($i = 0; $i -lt $containers.Count; $i++) {
        $img = $containers[$i].image
        if ($img -match ':(77\.7\.11|7\.7\.7)$') {
            $newImg = $img -replace ':(77\.7\.11|7\.7\.7)$', ':77.7.7'
            $patch = "[{`"op`":`"replace`",`"path`":`"/spec/template/spec/containers/$i/image`",`"value`":`"$newImg`"}]"
            $result = kubectl patch deployment $name -n $Namespace --context akskoreneet-admin --type=json -p $patch 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "PATCHED: $name  $img -> $newImg"
                $patched++
            } else {
                Write-Host "FAILED:  $name  $result"
            }
        }
    }
}

Write-Host ""
Write-Host "=== DONE: $Namespace === patched=$patched  skipped=$skipped"
