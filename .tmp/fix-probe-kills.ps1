$patchFile = "C:\Code\KoreNet\KoreNet\.tmp\remove-probe.json"
'[{"op":"remove","path":"/spec/template/spec/containers/0/livenessProbe"}]' | Set-Content -Path $patchFile -Encoding UTF8

$deployments = @(
    "korenet-akskoreneet-approvals",
    "korenet-akskoreneet-cases",
    "korenet-akskoreneet-channel-sa",
    "korenet-akskoreneet-clearing-sa",
    "korenet-akskoreneet-compliance-sa",
    "korenet-akskoreneet-escrow",
    "korenet-akskoreneet-kore-orch",
    "korenet-akskoreneet-koreaudit",
    "korenet-akskoreneet-koreoracle",
    "korenet-akskoreneet-korerouter",
    "korenet-akskoreneet-smartcontracts",
    "korenet-akskoreneet-ual",
    "korenet-akskoreneet-korequantum",
    "korenet-akskoreneet-korechain-listener",
    "korenet-akskoreneet-korechain-blockscout-backend",
    "korenet-akskoreneet-reconciliation-cron",
    "korenet-akskoreneet-globalmesh-dashboard",
    "korenet-akskoreneet-ucc",
    "cqo"
)

$ok = 0; $fail = 0; $noProbe = 0
foreach ($deploy in $deployments) {
    $hasProbe = kubectl get deploy $deploy -n korenet -o jsonpath="{.spec.template.spec.containers[0].livenessProbe}" 2>&1
    if ([string]::IsNullOrWhiteSpace($hasProbe) -or $hasProbe -eq "{}") {
        Write-Host "SKIP (no probe): $deploy"
        $noProbe++
        continue
    }
    $result = kubectl patch deploy $deploy -n korenet --type=json --patch-file $patchFile 2>&1
    if ($result -match "patched") {
        Write-Host "OK: $deploy"
        $ok++
    } else {
        Write-Host "FAIL: $deploy -> $result"
        $fail++
    }
}
Write-Host ""
Write-Host "Done. OK=$ok | NoProbe=$noProbe | Fail=$fail"
