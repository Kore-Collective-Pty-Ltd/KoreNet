$deploys = @("korenet-akskoreneet-approvals","korenet-akskoreneet-compliance-sa")
$patch = '[{"op":"remove","path":"/spec/template/spec/containers/0/startupProbe"}]'
$pf = "C:\Code\KoreNet\KoreNet\.tmp\remove-startup-probe.json"
Set-Content -Path $pf -Value $patch -Encoding UTF8

foreach ($d in $deploys) {
    $r = kubectl patch deploy $d -n korenet --type=json --patch-file $pf 2>&1
    if ($r -match "patched") {
        Write-Host "OK: $d"
    } else {
        Write-Host "FAIL: $d -> $r"
    }
}
Write-Host "Done."
