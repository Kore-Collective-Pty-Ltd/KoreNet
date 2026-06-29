$ErrorActionPreference = 'Stop'

$issues = Get-Content .\_ingress_503_candidates_scoped.json -Raw | ConvertFrom-Json
$noEp = @($issues | Where-Object { $_.status -eq 'NO_ENDPOINT_ADDRESSES' })

$svcCache = @{}
$epCache = @{}
foreach ($ns in @('default','korenet','korenetprod')) {
  $svcCache[$ns] = @{}
  $epCache[$ns] = @{}

  $svcs = kubectl --kubeconfig ./kubeconfig -n $ns get svc -o json | ConvertFrom-Json
  foreach ($s in $svcs.items) { $svcCache[$ns][$s.metadata.name] = $s }

  $eps = kubectl --kubeconfig ./kubeconfig -n $ns get endpoints -o json | ConvertFrom-Json
  foreach ($e in $eps.items) {
    $count = 0
    foreach ($subset in @($e.subsets)) {
      if ($subset.addresses) { $count += @($subset.addresses).Count }
    }
    $epCache[$ns][$e.metadata.name] = $count
  }
}

function Get-AddrCount([string]$ns, [string]$name) {
  if ($epCache.ContainsKey($ns) -and $epCache[$ns].ContainsKey($name)) { return [int]$epCache[$ns][$name] }
  return 0
}

$results = @()
foreach ($item in $noEp) {
  $srcNs = $item.namespace
  $svcName = $item.service

  $srcCount = Get-AddrCount $srcNs $svcName
  $korenetCount = Get-AddrCount 'korenet' $svcName
  $korenetprodCount = Get-AddrCount 'korenetprod' $svcName

  $targetNs = $null
  $targetCount = 0
  if ($srcNs -eq 'default') {
    if ($korenetCount -gt 0) { $targetNs = 'korenet'; $targetCount = $korenetCount }
    elseif ($korenetprodCount -gt 0) { $targetNs = 'korenetprod'; $targetCount = $korenetprodCount }
  }

  $results += [pscustomobject]@{
    namespace = $srcNs
    ingress = $item.ingress
    host = $item.host
    service = $svcName
    srcEndpointAddresses = $srcCount
    candidateTargetNamespace = $targetNs
    candidateTargetAddresses = $targetCount
    hasCrossNamespaceHealthyTwin = [bool]($targetNs -ne $null)
  }
}

$results |
  Sort-Object @{Expression = 'hasCrossNamespaceHealthyTwin'; Descending = $true},
              @{Expression = 'candidateTargetAddresses'; Descending = $true},
              namespace,
              service |
  ConvertTo-Json -Depth 6 |
  Set-Content .\_no_endpoint_mapped_candidates.json -Encoding utf8

$results | Group-Object hasCrossNamespaceHealthyTwin | ForEach-Object { Write-Output ("CROSS_NS_TWIN=" + $_.Name + " COUNT=" + $_.Count) }
$results | Where-Object { $_.hasCrossNamespaceHealthyTwin } |
  Group-Object service, candidateTargetNamespace |
  Sort-Object Count -Descending |
  Select-Object -First 30 | Format-Table Count, Name -AutoSize
