$requested = 'prod-values-akskoreneet.yaml'
$values = if (Test-Path $requested) { $requested } elseif (Test-Path 'values-prod.yaml') { 'values-prod.yaml' } else { throw 'No requested or fallback prod values file found.' }
$text = helm template korenet . -f $values | Out-String -Width 500
$docs = [regex]::Split($text, '(?m)^---\s*$')
$targetDocs = @{}
foreach ($doc in $docs) {
  if ($doc -notmatch '(?m)^kind:\s*Deployment\s*$') { continue }
  $lines = $doc -split "`r?`n"
  $name = $null
  $inMeta = $false
  $metaIndent = 0
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($line -match '^(\s*)metadata:\s*$') { $inMeta = $true; $metaIndent = $matches[1].Length; continue }
    if ($inMeta) {
      if ($line -match '^\s*$') { continue }
      $indent = ([regex]::Match($line, '^(\s*)')).Groups[1].Value.Length
      if ($indent -le $metaIndent) { $inMeta = $false; continue }
      if ($line -match '^\s*name:\s*(.+?)\s*$') { $name = $matches[1].Trim('"'); break }
    }
  }
  if (-not $name) { continue }
  if ($name -notmatch 'credential-lifecycle' -and $name -notmatch 'korenation') { continue }
  $entries = @()
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match '^(\s*)env:\s*$') {
      $envIndent = $matches[1].Length
      $j = $i + 1
      $currentName = $null
      $block = @()
      while ($j -lt $lines.Count) {
        $ln = $lines[$j]
        if ($ln -match '^\s*$') { if ($currentName) { $block += $ln }; $j++; continue }
        $indent = ([regex]::Match($ln, '^(\s*)')).Groups[1].Value.Length
        if ($indent -le $envIndent) { break }
        if ($ln -match '^(\s*)-\s+name:\s*(.+?)\s*$') {
          if ($currentName) { $entries += [pscustomobject]@{ Name = $currentName; Block = ($block -join "`n") } }
          $currentName = $matches[2].Trim('"')
          $block = @($ln)
        } elseif ($currentName) {
          $block += $ln
        }
        $j++
      }
      if ($currentName) { $entries += [pscustomobject]@{ Name = $currentName; Block = ($block -join "`n") } }
      $i = $j - 1
    }
  }
  $targetDocs[$name] = $entries
}
$names = @('SERVICEBUS_CONNECTION_STRING','AZURE_SERVICEBUS_CONNECTION_STRING','AzureServiceBus__ConnectionString','AZURE_TENANT_ID','AZURE_CLIENT_ID','AZURE_CLIENT_SECRET','ConnectionStrings__ServiceBus')
Write-Output ("Values file used: {0}" -f $values)
if (-not $targetDocs.Keys.Count) { Write-Output 'No matching deployments found.'; exit 0 }
foreach ($dep in ($targetDocs.Keys | Sort-Object)) {
  $entries = $targetDocs[$dep]
  $relevant = @($entries | Where-Object { $names -contains $_.Name })
  $dupParts = @()
  foreach ($n in $names) {
    $count = @($entries | Where-Object Name -eq $n).Count
    if ($count -gt 1) { $dupParts += ("{0}x{1}" -f $n, $count) }
  }
  $both = @($entries | Where-Object { $_.Block -match '(?m)^\s+value:' -and $_.Block -match '(?m)^\s+valueFrom:' } | Select-Object -ExpandProperty Name -Unique)
  Write-Output ("Deployment: {0}" -f $dep)
  if ($relevant.Count) {
    Write-Output 'Relevant env entries:'
    foreach ($e in $relevant) {
      $modes = @(); if ($e.Block -match '(?m)^\s+value:') { $modes += 'value' }; if ($e.Block -match '(?m)^\s+valueFrom:') { $modes += 'valueFrom' }
      Write-Output ("- {0} [{1}]" -f $e.Name, ($modes -join '+'))
    }
  } else {
    Write-Output 'Relevant env entries: none'
  }
  Write-Output ("Duplicates among requested names: {0}" -f ($(if ($dupParts.Count) { $dupParts -join ', ' } else { 'none' })))
  Write-Output ("Any env entry with both value and valueFrom: {0}" -f ($(if ($both.Count) { 'yes: ' + ($both -join ', ') } else { 'no' })))
}
