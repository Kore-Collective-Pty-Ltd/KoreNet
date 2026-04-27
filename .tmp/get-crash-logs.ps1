$out = "C:\Code\KoreNet\KoreNet\.tmp\crash-logs.txt"
Remove-Item $out -ErrorAction SilentlyContinue

# Get ONE crashing pod per deployment and fetch logs
$pods = @(
    "korenet-akskoreneet-admin-portal-ff8bbdb6f-2gcmh",
    "korenet-akskoreneet-flashmint-75966fd79f-qp7ft",
    "korenet-akskoreneet-koreoracle-694794c87d-x4knr",
    "korenet-akskoreneet-koreorchestrator-5597dcc9bf-l8hwf",
    "korenet-akskoreneet-globalmesh-dashboard-5669466598-xm8nn",
    "globalmesh-dashboard-7984dbdbb9-bnhbb",
    "korenet-akskoreneet-lick-6c5f858978-vjv8m",
    "korenet-akskoreneet-monitoring-5f896f9647-dzkhd",
    "korenet-akskoreneet-omnifinal-mx-74cf77fb8b-dqkct",
    "korenet-akskoreneet-reconciliation-cron-79c9dbb8c-bjbln",
    "korenet-akskoreneet-security-d5bb698b4-xjcws",
    "korenet-akskoreneet-smartcontract-5cb6b666f4-wr4tq",
    "korenet-akskoreneet-ucc-ddf5cc5f4-zljd7",
    "korenet-akskoreneet-watchdog-5bd65945b5-mh25f",
    "korenet-akskoreneet-ledger-truth-57d64b5586-6kl7p",
    "korenet-akskoreneet-sentinel-inbound-worker-78dffc65d6-8jk6p",
    "korenet-akskoreneet-sentinel-worker-569966cfbf-p6fbz",
    "korenet-akskoreneet-sovereign-core-6d89bdcf8b-p229b",
    "korenet-akskoreneet-korerouter-d4474896b-6clvf",
    "korenet-akskoreneet-topology-5f69f6c4f6-mbwx7",
    "korenet-akskoreneet-transaction-gate-5b7c47664f-rmmxs",
    "korenet-flashmint-dddf97d56-vdsjf",
    "korenet-akskoreneet-korevault-credit-reconciliation-55f8c5d8mfm",
    "korenet-akskoreneet-emirates-islamic-bank-module-64777fd964jds6",
    "itt-dashboard-895cf57bd-jvx52"
)

foreach ($pod in $pods) {
    "=== $pod ===" | Out-File $out -Append
    kubectl logs $pod -n korenet --tail=8 2>&1 | Out-File $out -Append
    "" | Out-File $out -Append
}

Write-Host "Done. Output in $out"
Get-Content $out
