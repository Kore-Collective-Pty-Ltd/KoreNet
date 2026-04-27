# Patch korenet-secrets: fill empty keys and fix wrong-password key
$conn = 'Host=korenetprog.postgres.database.azure.com;Port=5432;Database=postgres;Username=bryanadmin;Password=S!exy!@#12345;SslMode=Require;TrustServerCertificate=true'
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($conn))

$patches = @(
    '{"op":"replace","path":"/data/ConnectionStrings__FabricDb","value":"' + $b64 + '"}',
    '{"op":"replace","path":"/data/ConnectionStrings__PostgresConnection","value":"' + $b64 + '"}',
    '{"op":"replace","path":"/data/KORENET_PG_CONNECTION_STRING","value":"' + $b64 + '"}',
    '{"op":"replace","path":"/data/POSTGRES_CONNECTION_STRING","value":"' + $b64 + '"}',
    '{"op":"replace","path":"/data/DATABASE_CONNECTION_STRING","value":"' + $b64 + '"}',
    '{"op":"replace","path":"/data/database-connection-string","value":"' + $b64 + '"}',
    '{"op":"replace","path":"/data/ledger-finality-db-connection","value":"' + $b64 + '"}'
)
$patchJson = "[" + ($patches -join ",") + "]"

$patchFile = ".tmp\secrets-patch.json"
$patchJson | Set-Content $patchFile -Encoding UTF8
Write-Host "Patch file written. Applying..."
kubectl patch secret korenet-secrets -n korenet --type=json --patch-file=$patchFile 2>&1
Write-Host "Done"
