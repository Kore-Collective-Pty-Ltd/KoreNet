$pods = @(
    "korenet-akskoreneet-sentinel-enforce-9d9749755-xgt6m",
    "korenet-akskoreneet-quest-6969579787-wc69w",
    "korenet-akskoreneet-topology-986f97568-dk9dh",
    "korenet-akskoreneet-transaction-gate-96f76d5bf-7dcxj",
    "korenet-akskoreneet-integrations-7f6c864bcb-j6bvn",
    "frontend-server-5c48798975-sqw78",
    "itt-dashboard-895cf57bd-jvx52",
    "korenet-akskoreneet-korechain-listener-6d8ff88d5d-shkt4",
    "korenet-akskoreneet-emirates-islamic-bank-module-846f64dc4r8j82",
    "korenet-akskoreneet-ledger-layers-579f6d9d89-7dfqq",
    "korenet-akskoreneet-monitoring-5f896f9647-dzkhd",
    "korenet-akskoreneet-omnifinal-mx-74cf77fb8b-dqkct",
    "korenet-akskoreneet-sentinel-84b9f9759d-64p2f",
    "korenet-akskoreneet-treasury-assert-8ccb4d996-jwdgq",
    "globalmesh-dashboard-6664c74f94-g6q2q"
)

$outFile = ".tmp\diag-crashers-out.txt"
"" | Out-File $outFile -Encoding utf8

foreach ($p in $pods) {
    "=== $p ===" | Out-File $outFile -Append -Encoding utf8
    $logs = kubectl logs $p -n korenet --tail=5 2>&1
    $logs | Out-File $outFile -Append -Encoding utf8
    $prevLogs = kubectl logs $p -n korenet --previous --tail=5 2>&1
    if ($prevLogs -notlike "*container*not found*" -and $prevLogs -notlike "*Error*") {
        "[previous]" | Out-File $outFile -Append -Encoding utf8
        $prevLogs | Out-File $outFile -Append -Encoding utf8
    }
    "" | Out-File $outFile -Append -Encoding utf8
}

Write-Host "Done. Results in $outFile"
