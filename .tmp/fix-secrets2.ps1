$conn = 'Host=korenetprog.postgres.database.azure.com;Port=5432;Database=postgres;Username=bryanadmin;Password=S!exy!@#12345;SslMode=Require;TrustServerCertificate=true'
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($conn))

$keys = @(
    "ConnectionStrings__FabricDb",
    "ConnectionStrings__PostgresConnection",
    "KORENET_PG_CONNECTION_STRING",
    "POSTGRES_CONNECTION_STRING",
    "DATABASE_CONNECTION_STRING",
    "database-connection-string",
    "ledger-finality-db-connection"
)

foreach ($key in $keys) {
    Write-Host "Patching $key ..."
    $patchFile = ".tmp\single-key-patch.json"
    Set-Content $patchFile -Value ('[{"op":"replace","path":"/data/' + $key + '","value":"' + $b64 + '"}]') -Encoding UTF8
    kubectl patch secret korenet-secrets -n korenet --type=json --patch-file=$patchFile 2>&1 | Write-Host
}

Write-Host "Done patching korenet-secrets"
