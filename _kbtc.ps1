$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\korenetnew'
$out = 'C:\Code\korenetnew\_kbtc.txt'
$l = @()

$l += '=== every bitcoin-family node in the cluster ==='
kubectl --context akskoreneet get statefulset,deploy -A --no-headers 2>$null |
    Where-Object { $_ -match 'bitcoin|btc' } |
    ForEach-Object { $l += "  " + ($_ -replace '\s+', ' ') }

$l += ''
$l += '=== ask each node what chain it IS (bitcoin-cli getblockchaininfo) ==='
$cands = @(
    @{ ns = 'bitcoin-core'; pod = 'bitcoin-core-0' },
    @{ ns = 'bitcoin-supersonic'; pod = 'bitcoin-supersonic-0' }
)
# include any pod matching bitcoin-node, which the prior session repaired
$extra = kubectl --context akskoreneet get pods -A --no-headers 2>$null |
    Where-Object { $_ -match 'bitcoin-node' } |
    ForEach-Object { $p = ($_ -replace '\s+', ' ').Split(' '); @{ ns = $p[0]; pod = $p[1] } }
foreach ($e in $extra) { $cands += $e }

foreach ($c in $cands) {
    $l += "  --- $($c.ns)/$($c.pod) ---"
    $exists = kubectl --context akskoreneet -n $c.ns get pod $c.pod --no-headers 2>$null
    if (-not $exists) { $l += '      pod not found'; continue }

    foreach ($cmd in @('bitcoin-cli getblockchaininfo', 'bitcoin-cli -getinfo')) {
        $r = kubectl --context akskoreneet -n $c.ns exec $c.pod -- sh -c "$cmd 2>&1 | head -20" 2>$null
        if ($r) {
            ($r | Select-Object -First 14) | ForEach-Object { $l += "      $_" }
            break
        }
    }
}

$l += ''
$l += '=== KoreBTC / kBTC referenced in the repo (what was it called?) ==='
$g = git grep -lin -E 'korebtc|kBTC|k-btc' origin/main 2>$null | Select-Object -First 15
if ($g) { $g | ForEach-Object { $l += "  " + ($_ -replace '^origin/main:', '') } } else { $l += '  no references' }

$l | Set-Content $out -Encoding utf8
Get-Content $out
