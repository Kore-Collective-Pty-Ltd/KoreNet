$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\korenetnew'
$out = 'C:\Code\korenetnew\_chains.txt'
$l = @()

$l += '=== declared chain allow-list in config (the agreed set, if recorded) ==='
$cfg = git grep -lE 'chains?:|supportedChains|allowedChains|chainId' origin/main -- 'config/**/*.yaml' 'config/**/*.json' 2>$null
foreach ($f in ($cfg | Select-Object -First 12)) {
    $l += "  $($f -replace '^origin/main:','')"
}

$l += ''
$l += '=== chain identifiers referenced in the validator services ==='
foreach ($v in @('Ethereum','Polygon','Bsc','Arbitrum','Avalanche')) {
    $src = git show "origin/main:KoreChain.Validators/Services/${v}ValidatorService.cs" 2>$null
    if ($src) {
        $cid = ($src | Select-String -Pattern 'ChainId\s*=\s*(\d+)|chainId["'':\s]+(\d+)' | Select-Object -First 1)
        $l += "  {0,-12} {1}" -f $v, $(if ($cid) { $cid.Line.Trim().Substring(0, [Math]::Min(70, $cid.Line.Trim().Length)) } else { '(no chainId literal)' })
    }
}

$l += ''
$l += '=== SwiftBlockchainBridge entries the orchestrator declares ==='
$orch = git show 'origin/main:Common.Fabric/Services/SwiftUniversalSettlementOrchestrator.cs' 2>$null
$orch | Select-String -Pattern 'new SwiftBlockchainBridge' | ForEach-Object {
    $l += "  " + ($_.Line.Trim() -replace '\s+', ' ').Substring(0, [Math]::Min(112, ($_.Line.Trim() -replace '\s+', ' ').Length))
}

$l += ''
$l += '=== live bridge deployments, grouped (duplicates are the concern) ==='
$deps = kubectl --context akskoreneet get deploy -A --no-headers 2>$null
$bridges = $deps | Where-Object { $_ -match 'bridge' } | ForEach-Object { ($_ -replace '\s+', ' ') }
foreach ($b in $bridges) { $l += "  $b" }
$l += "  total bridge deployments: $(($bridges | Measure-Object).Count)"

$l += ''
$l += '=== korechain workloads appearing in MORE THAN ONE namespace (duplicate anchors) ==='
$kc = $deps | Where-Object { $_ -match 'korechain' } | ForEach-Object {
    $p = ($_ -replace '\s+', ' ').Split(' '); [pscustomobject]@{ ns = $p[0]; name = $p[1] }
}
$kc | Group-Object name | Where-Object { $_.Count -gt 1 } | ForEach-Object {
    $l += "  {0} -> {1} namespaces: {2}" -f $_.Name, $_.Count, (($_.Group | ForEach-Object { $_.ns }) -join ', ')
}

$l | Set-Content $out -Encoding utf8
Get-Content $out
