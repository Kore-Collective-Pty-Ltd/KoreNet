$targets = @(
    @{loc="australiacentral"; cluster="akskoreneet-australiacentral"; pool="nodepool1"; cur=3; vpu=2},
    @{loc="brazilsouth";      cluster="akskoreneet-brazilsouth";      pool="nodepool1"; cur=2; vpu=4},
    @{loc="francecentral";    cluster="akskoreneet-francecentral";    pool="nodepool1"; cur=2; vpu=4},
    @{loc="indonesiacentral"; cluster="akskoreneet-indonesiacentral"; pool="nodepool1"; cur=3; vpu=2},
    @{loc="israelcentral";    cluster="akskoreneet-israelcentral";    pool="nodepool1"; cur=3; vpu=2},
    @{loc="italynorth";       cluster="akskoreneet-italynorth";       pool="nodepool1"; cur=3; vpu=2},
    @{loc="japanwest";        cluster="akskoreneet-japanwest";        pool="nodepool1"; cur=2; vpu=4},
    @{loc="malaysiawest";     cluster="akskoreneet-malaysiawest";     pool="nodepool1"; cur=3; vpu=2},
    @{loc="mexicocentral";    cluster="akskoreneet-mexicocentral";    pool="nodepool1"; cur=3; vpu=2},
    @{loc="newzealandnorth";  cluster="akskoreneet-newzealandnorth";  pool="nodepool1"; cur=3; vpu=2},
    @{loc="northcentralus";   cluster="akskoreneet-northcentralus";   pool="nodepool1"; cur=2; vpu=4},
    @{loc="northeurope";      cluster="akskoreneet-northeurope";      pool="nodepool1"; cur=2; vpu=4},
    @{loc="norwayeast";       cluster="akskoreneet-norwayeast";       pool="nodepool1"; cur=3; vpu=2},
    @{loc="polandcentral";    cluster="akskoreneet-polandcentral";    pool="nodepool1"; cur=3; vpu=2},
    @{loc="southcentralus";   cluster="akskoreneet-southcentralus";   pool="nodepool1"; cur=2; vpu=4},
    @{loc="southindia";       cluster="akskoreneet-southindia";       pool="nodepool1"; cur=3; vpu=4}
)

$plan = [System.Collections.Generic.List[hashtable]]::new()

foreach ($t in $targets) {
    "[CHECK] $($t.loc)" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
    $raw = az vm list-usage --location $t.loc --output json
    if ($LASTEXITCODE -ne 0) {
        "  ERROR: az exited $LASTEXITCODE" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
        continue
    }
    $quota = $raw | ConvertFrom-Json
    $dsv3 = $quota | Where-Object { $_.name.value -eq "standardDSv3Family" }
    if (-not $dsv3) {
        "  No standardDSv3Family quota entry" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
        continue
    }
    $avail    = [int]$dsv3.limit - [int]$dsv3.currentValue
    $addNodes = [math]::Floor($avail / $t.vpu)
    $target   = $t.cur + $addNodes
    "  DSv3 used=$($dsv3.currentValue) limit=$($dsv3.limit) avail=$avail vpu=$($t.vpu) addNodes=$addNodes -> target=$target" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
    if ($addNodes -gt 0) {
        $plan.Add(@{cluster=$t.cluster; pool=$t.pool; curNodes=$t.cur; targetNodes=$target; loc=$t.loc})
    }
}

"`n=== SCALE PLAN ===" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
foreach ($p in $plan) {
    "  SCALE $($p.cluster) $($p.pool): $($p.curNodes) -> $($p.targetNodes)" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
}

if ($plan.Count -eq 0) {
    "  No clusters to scale." | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
} else {
    "`nFiring scale commands..." | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
    foreach ($p in $plan) {
        "  Scaling $($p.cluster) $($p.pool) to $($p.targetNodes)..." | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
        az aks nodepool scale -g korenetprod --cluster-name $p.cluster --name $p.pool --node-count $p.targetNodes --no-wait
        "  Exit code: $LASTEXITCODE" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
    }
}
"DONE" | Tee-Object -Append -FilePath C:\Code\KoreNetFinal\KoreNet\scale-results.txt
