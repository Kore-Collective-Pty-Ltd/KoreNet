$connStr = "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=korenet_fabric;Username=bryanadmin;Password=eeff8dc33d52419de3042ea74f39a6d390a5acfe427ffa8f6946b0b376f80df6;SSL Mode=Require;Trust Server Certificate=true"
$deployments = kubectl get deployments -n korenet-umbrella --context akskoreneet-admin --no-headers 2>&1 | ForEach-Object { ($_ -split '\s+')[0] }
$errors = 0
foreach ($d in $deployments) {
    $result = kubectl set env deployment/$d "ConnectionStrings__FabricDb=$connStr" -n korenet-umbrella --context akskoreneet-admin 2>&1
    if ($LASTEXITCODE -ne 0) { $errors++; Write-Host "ERROR: $d - $result" }
}
Write-Host "Done. Patched $($deployments.Count) deployments. Errors: $errors"
