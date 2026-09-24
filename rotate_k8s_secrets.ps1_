param([string]$Context)
if ($Context) { kubectl config use-context $Context | Out-Null }
$ctx = kubectl config current-context
Write-Host "=== Rotating secrets in cluster: $ctx ==="

$old = "S!exy!@#12345"
$new = (az keyvault secret show --vault-name koreconfigsa --name "postgresql-password" --query "value" -o tsv).Trim()
if (-not $new) { Write-Error "Failed to get new password from KV"; exit 1 }
Write-Host "New password length: $($new.Length)"

$namespaces = @("korenet", "korenet-prod", "korenet-umbrella", "default")
$totalPatched = 0

foreach ($ns in $namespaces) {
    $secretNames = kubectl get secrets -n $ns --no-headers -o custom-columns="NAME:.metadata.name" 2>&1
    if ($LASTEXITCODE -ne 0) { continue }
    foreach ($sname in ($secretNames -split "`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -ne "" })) {
        try {
            $raw = kubectl get secret $sname -n $ns -o json 2>&1
            if ($LASTEXITCODE -ne 0) { continue }
            $d = $raw | ConvertFrom-Json
            if (-not $d.data) { continue }
            $patch = @{data=@{}}; $changed=$false
            foreach ($p in $d.data.PSObject.Properties) {
                try {
                    $v = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p.Value))
                    if ($v.Contains($old)) {
                        $nv = $v.Replace($old, $new)
                        $patch.data[$p.Name] = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($nv))
                        $changed = $true
                        Write-Host "  [$ns/$sname] key=$($p.Name) -> updated"
                    }
                } catch {}
            }
            if ($changed) {
                $r = kubectl patch secret $sname -n $ns --type merge -p ($patch | ConvertTo-Json -Compress) 2>&1
                Write-Host "  [$ns/$sname] patch: $r"
                $totalPatched++
            }
        } catch {}
    }
}
Write-Host "=== Done. Total secrets patched: $totalPatched ==="
