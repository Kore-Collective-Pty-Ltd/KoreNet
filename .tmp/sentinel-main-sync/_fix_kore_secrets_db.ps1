$env:PATH = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;C:\Users\BryanMaiden\.azure-kubelogin;' + $env:PATH
$kubectl = 'C:\Users\BryanMaiden\.kube\kubectl.exe'

$correctDbUrl = 'Server=korenetprog.postgres.database.azure.com;Database=korenet_fabric;Port=5432;User Id=bryanadmin;Password=S!exy!@#12345;Ssl Mode=Require;'
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($correctDbUrl))

$patch = '{"data":{"KA_DB_URL":"' + $b64 + '","KG_DB_URL":"' + $b64 + '","KQ_DB_URL":"' + $b64 + '","ORCH_DB_URL":"' + $b64 + '"}}'

Write-Host "Applying kore-secrets with correct DB URL (korenet_fabric)..."
$secretExists = (& $kubectl get secret kore-secrets -n default --ignore-not-found 2>&1)
if ($secretExists) {
    $patchFile = [System.IO.Path]::GetTempFileName()
    [System.IO.File]::WriteAllText($patchFile, $patch)
    & $kubectl patch secret kore-secrets -n default --type=merge --patch-file $patchFile
    Remove-Item $patchFile -Force
} else {
    Write-Host "Secret kore-secrets not found - creating..."
    $fromLiterals = @(
        "--from-literal=KA_DB_URL=$correctDbUrl",
        "--from-literal=KG_DB_URL=$correctDbUrl",
        "--from-literal=KQ_DB_URL=$correctDbUrl",
        "--from-literal=ORCH_DB_URL=$correctDbUrl"
    )
    & $kubectl create secret generic kore-secrets -n default @fromLiterals
}

Write-Host "Verifying..."
$verifyB64 = & $kubectl get secret kore-secrets -n default -o jsonpath='{.data.ORCH_DB_URL}'
$verify = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($verifyB64))
Write-Host "ORCH_DB_URL is now: $verify"
