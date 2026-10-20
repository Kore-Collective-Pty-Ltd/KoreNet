param(
  [Parameter(Mandatory=$false)][string]$QueryFile,
  [Parameter(Mandatory=$false)][string]$Query
)
$ErrorActionPreference = 'Stop'
$t = (az account get-access-token --resource https://database.windows.net --query accessToken -o tsv)
$c = New-Object System.Data.SqlClient.SqlConnection('Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Encrypt=True;TrustServerCertificate=False;Connection Timeout=30')
$c.AccessToken = $t
$c.Open()
$cmd = $c.CreateCommand()
if ($QueryFile) { $cmd.CommandText = [IO.File]::ReadAllText($QueryFile) } else { $cmd.CommandText = $Query }
$cmd.CommandTimeout = 300
$r = $cmd.ExecuteReader()
do {
  if ($r.HasRows) {
    $cols = @()
    for ($i=0; $i -lt $r.FieldCount; $i++) { $cols += $r.GetName($i) }
    Write-Output ("=== " + ($cols -join '|'))
    while ($r.Read()) {
      $row = @()
      for ($i=0; $i -lt $r.FieldCount; $i++) { $v = $r.GetValue($i); $row += [string]$v }
      Write-Output ($row -join '|')
    }
  }
} while ($r.NextResult())
$c.Close()
