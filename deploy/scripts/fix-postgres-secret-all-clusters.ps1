param(
    [string]$PostgresUrl = "",
    [string]$Namespace = "korenet"
)

# Retrieve from KV if not supplied
if (-not $PostgresUrl) {
    Write-Host "Fetching KORENET-POSTGRES-URL from Key Vault koreconfigsa..."
    $PostgresUrl = az keyvault secret show --vault-name koreconfigsa --name KORENET-POSTGRES-URL --query value -o tsv
    if (-not $PostgresUrl) { Write-Error "Failed to retrieve PostgreSQL URL from KV"; exit 1 }
    Write-Host "Retrieved PG URL (length $($PostgresUrl.Length))"
}

# Base64-encode (no newlines)
$pgB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($PostgresUrl))

# Build patch JSON — update DATABASE_CONNECTION_STRING (fix SQL Server mistake) + add POSTGRES_CONNECTION_STRING
$patchJson = @{
    data = @{
        DATABASE_CONNECTION_STRING    = $pgB64
        POSTGRES_CONNECTION_STRING    = $pgB64
    }
} | ConvertTo-Json -Compress

# Collect all non-admin akskoreneet contexts using clean -o name output
$contexts = kubectl config get-contexts --no-headers -o name 2>&1 |
    Where-Object { $_ -match "akskoreneet" -and $_ -notmatch "\-admin$" } |
    ForEach-Object { $_.Trim() } |
    Sort-Object -Unique
Write-Host "Patching $($contexts.Count) clusters..."

$success = 0; $failed = 0

foreach ($ctx in $contexts) {
    Write-Host -NoNewline "  [$ctx] patching database-connection ... "
    $result = kubectl patch secret database-connection -n $Namespace --context $ctx `
        --type merge -p $patchJson 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "OK ($result)"
        $success++
    } else {
        Write-Host "FAIL: $result"
        $failed++
    }
}

Write-Host ""
Write-Host "Done. Success: $success / Failed: $failed"
