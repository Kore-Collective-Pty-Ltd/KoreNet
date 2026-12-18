$base = "https://fastapi.korenet.cloud"
$tests = @(
    @{m="GET";  u="/api/ops-dashboard/health"},
    @{m="GET";  u="/api/ops-dashboard/status"},
    @{m="GET";  u="/api/ops-dashboard/overview"},
    @{m="GET";  u="/api/ops-dashboard/metrics"},
    @{m="GET";  u="/api/ops-dashboard/fleet/status"},
    @{m="GET";  u="/api/ops-dashboard/transactions/live"},
    @{m="GET";  u="/api/ops-dashboard/alerts"},
    @{m="GET";  u="/api/ops-dashboard/sla/overview"},
    @{m="GET";  u="/api/ops-dashboard/corridors"},
    @{m="GET";  u="/api/ops-dashboard/banks"},
    @{m="GET";  u="/api/ops-dashboard/incidents"},
    @{m="POST"; u="/api/ops-dashboard/incident/create"},
    @{m="POST"; u="/api/ops-dashboard/lick/authenticate"},
    @{m="POST"; u="/api/ops-dashboard/gfo/execute"},
    @{m="GET";  u="/api/treasury/health"},
    @{m="GET";  u="/api/treasury/status"},
    @{m="GET";  u="/api/treasury/overview"},
    @{m="GET";  u="/api/treasury/positions"},
    @{m="GET";  u="/api/treasury/nostro/accounts"},
    @{m="GET";  u="/api/treasury/fx/rates"},
    @{m="GET";  u="/api/treasury/liquidity"},
    @{m="GET";  u="/api/treasury/cash-flow"},
    @{m="GET";  u="/api/treasury/transfers"},
    @{m="GET";  u="/api/treasury/vault/master/balance"},
    @{m="GET";  u="/api/treasury/reporting/summary"},
    @{m="POST"; u="/api/treasury/transfer/initiate"},
    @{m="POST"; u="/api/treasury/rebalance"},
    @{m="POST"; u="/api/treasury/lick/authenticate"},
    @{m="GET";  u="/api/admin/health"},
    @{m="GET";  u="/api/admin/status"},
    @{m="GET";  u="/api/admin/users"},
    @{m="GET";  u="/api/admin/roles"},
    @{m="GET";  u="/api/admin/banks"},
    @{m="GET";  u="/api/admin/audit/logs"},
    @{m="GET";  u="/api/admin/system/config"},
    @{m="POST"; u="/api/admin/users/create"},
    @{m="POST"; u="/api/admin/banks/onboard"},
    @{m="POST"; u="/api/admin/lick/authenticate"},
    @{m="GET";  u="/api/superadmin/health"},
    @{m="GET";  u="/api/superadmin/status"},
    @{m="GET";  u="/api/superadmin/overview"},
    @{m="GET";  u="/api/superadmin/global/metrics"},
    @{m="GET";  u="/api/superadmin/global/corridors"},
    @{m="GET";  u="/api/superadmin/tenants"},
    @{m="GET";  u="/api/superadmin/security/keys"},
    @{m="GET";  u="/api/superadmin/compliance/overview"},
    @{m="POST"; u="/api/superadmin/platform/resume"},
    @{m="POST"; u="/api/superadmin/tier/override"},
    @{m="POST"; u="/api/superadmin/lick/authenticate"},
    @{m="GET";  u="/api/unified/health"},
    @{m="GET";  u="/api/unified/status"},
    @{m="GET";  u="/api/unified/dashboard"},
    @{m="GET";  u="/api/unified/overview"},
    @{m="GET";  u="/api/unified/metrics"},
    @{m="GET";  u="/api/unified/settlement/summary"},
    @{m="GET";  u="/api/unified/payments/summary"},
    @{m="GET";  u="/api/unified/corridors/summary"},
    @{m="GET";  u="/api/unified/fleet/summary"},
    @{m="GET";  u="/api/unified/reporting/consolidated"},
    @{m="GET";  u="/api/unified/health/all-services"},
    @{m="POST"; u="/api/unified/cross-module/sync"},
    @{m="POST"; u="/api/unified/broadcast"},
    @{m="POST"; u="/api/unified/lick/authenticate"}
)
$pass = 0; $fail = 0
foreach ($t in $tests) {
    try {
        if ($t.m -eq "GET") {
            $r = Invoke-WebRequest -Uri "$base$($t.u)" -Method GET -UseBasicParsing -ErrorAction Stop
        } else {
            $r = Invoke-WebRequest -Uri "$base$($t.u)" -Method $t.m -Body '{}' -ContentType "application/json" -UseBasicParsing -ErrorAction Stop
        }
        if ($r.StatusCode -eq 200) { $pass++; Write-Host "OK  $($t.m) $($t.u)" }
        else { $fail++; Write-Host "WARN $($t.m) $($t.u) -> $($r.StatusCode)" }
    } catch {
        $fail++
        Write-Host "FAIL $($t.m) $($t.u) -> $($_.Exception.Message.Split([char]10)[0])"
    }
}
Write-Host ""
Write-Host "RESULT: $pass passed / $fail failed"
