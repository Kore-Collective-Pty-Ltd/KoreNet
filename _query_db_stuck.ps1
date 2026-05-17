# Query PostgreSQL directly for stuck RAIL_DISPATCH or non-terminal payments
$connStr = "Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;Port=5432;Username=bryanadmin;Password=S!exy!@#12345;SSL Mode=Require;"

# Try to load Npgsql
$npgsqlPath = Get-ChildItem -Path "C:\Users\BryanMaiden\.nuget\packages\npgsql" -Recurse -Filter "Npgsql.dll" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $npgsqlPath) {
    Write-Host "Npgsql not found locally. Trying dotnet query..."
    
    $script = @'
using var conn = new Npgsql.NpgsqlConnection("Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;Port=5432;Username=bryanadmin;Password=S!exy!@#12345;SSL Mode=Require;");
conn.Open();
using var cmd = conn.CreateCommand();
cmd.CommandText = "SELECT payment_id, uetr, status, amount, currency, bank_swift, retry_count, last_error, created_at FROM settlement_transactions WHERE status NOT IN ('Settled','SETTLED','SETTLED_CONFIRMED','FINAL_SETTLED','Failed','Reversed','Cancelled','Rejected','Returned','Refunded','Completed') ORDER BY amount DESC LIMIT 20";
using var reader = cmd.ExecuteReader();
while (reader.Read()) {
    Console.WriteLine($"{reader["payment_id"]} | {reader["status"]} | {reader["amount"]} {reader["currency"]} | UETR: {reader["uetr"]} | Bank: {reader["bank_swift"]}");
}
'@
    Write-Host "Cannot run without Npgsql. Will try via GFO endpoint."
    exit 1
}

[System.Reflection.Assembly]::LoadFrom($npgsqlPath.FullName) | Out-Null

$conn = New-Object Npgsql.NpgsqlConnection($connStr)
$conn.Open()
$cmd = $conn.CreateCommand()
$cmd.CommandText = "SELECT payment_id, uetr, status, amount, currency, bank_swift, retry_count, last_error FROM settlement_transactions WHERE status NOT IN ('Settled','SETTLED','SETTLED_CONFIRMED','FINAL_SETTLED','Failed','FAILED','Reversed','Cancelled','Rejected','Returned','Refunded','Completed') ORDER BY amount DESC LIMIT 30"
$reader = $cmd.ExecuteReader()
$count = 0
while ($reader.Read()) {
    $count++
    Write-Host "$($reader['payment_id']) | $($reader['status']) | $($reader['amount']) $($reader['currency']) | UETR: $($reader['uetr']) | Bank: $($reader['bank_swift'])"
}
Write-Host "Total: $count"
$reader.Close()
$conn.Close()
