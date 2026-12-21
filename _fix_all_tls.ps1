# Fix all TLS secrets in default and korenet namespaces to use korenet-api-wildcard-tls
# korenet-api-wildcard-tls: CN=*.korenet.cloud, valid until 2028-01-20, covers *.korenet.cloud, *.korenet.com, *.korenet.vip
# PARALLEL version - processes $BatchSize ingresses at a time

$wrongSecrets = @(
  "korenet-wildcard-cloud-tls",
  "wildcardcloudcert",
  "wildcardcloudcert-fullchain",
  "korenetcloud",
  "korenetcloud-tls",
  "wildcardvipcert",
  "korenet-superadmin-cert"
)
$targetSecret = "korenet-api-wildcard-tls"
$BatchSize = 25

function Patch-Namespace-Parallel {
  param([string]$ns)

  # Ensure the wildcard secret exists in this namespace
  $exists = kubectl get secret $targetSecret -n $ns -o name 2>$null
  if (-not $exists) {
    Write-Host "[$ns] Copying $targetSecret from default..." -ForegroundColor Yellow
    $secretObj = kubectl get secret $targetSecret -n default -o json | ConvertFrom-Json
    $secretObj.metadata.namespace = $ns
    $secretObj.metadata.PSObject.Properties.Remove('resourceVersion')
    $secretObj.metadata.PSObject.Properties.Remove('uid')
    $secretObj.metadata.PSObject.Properties.Remove('creationTimestamp')
    $secretObj.metadata.PSObject.Properties.Remove('annotations')
    $tmpFile = "$env:TEMP\kn-secret-copy.json"
    $secretObj | ConvertTo-Json -Depth 20 | Set-Content $tmpFile -Encoding UTF8
    kubectl apply -n $ns -f $tmpFile 2>&1 | Out-Null
    Remove-Item $tmpFile -Force
    Write-Host "[$ns] Secret copied." -ForegroundColor Green
  }

  Write-Host "[$ns] Fetching all ingresses..." -ForegroundColor Gray
  $ingresses = kubectl get ingress -n $ns -o json | ConvertFrom-Json | Select-Object -ExpandProperty items
  $patchQueue = [System.Collections.Generic.List[pscustomobject]]::new()
  $skipped = 0

  foreach ($ing in $ingresses) {
    $name = $ing.metadata.name
    if (-not $ing.spec.tls) { $skipped++; continue }

    $ops = [System.Collections.Generic.List[string]]::new()
    for ($i = 0; $i -lt $ing.spec.tls.Count; $i++) {
      if ($ing.spec.tls[$i].secretName -in $wrongSecrets) {
        $ops.Add("{`"op`":`"replace`",`"path`":`"/spec/tls/$i/secretName`",`"value`":`"$targetSecret`"}")
      }
    }
    if ($ops.Count -eq 0) { $skipped++; continue }

    $patchContent = '[' + ($ops -join ',') + ']'
    $patchFile = "$env:TEMP\kn-$ns-$name.json"
    [System.IO.File]::WriteAllText($patchFile, $patchContent, [System.Text.Encoding]::UTF8)
    $patchQueue.Add([pscustomobject]@{ Name = $name; PatchFile = $patchFile; NS = $ns })
  }

  Write-Host "[$ns] $($patchQueue.Count) to patch, $skipped already correct or no-TLS" -ForegroundColor Gray

  $patched = 0; $errors = 0; $errorList = @()

  for ($b = 0; $b -lt $patchQueue.Count; $b += $BatchSize) {
    $end = [Math]::Min($b + $BatchSize - 1, $patchQueue.Count - 1)
    $batch = $patchQueue[$b..$end]

    $jobs = foreach ($item in $batch) {
      $n = $item.Name; $pf = $item.PatchFile; $nns = $item.NS
      Start-Job -ScriptBlock {
        param($n, $pf, $nns)
        $result = kubectl patch ingress $n -n $nns --type=json --patch-file=$pf 2>&1
        $ec = $LASTEXITCODE
        Remove-Item $pf -Force -ErrorAction SilentlyContinue
        [pscustomobject]@{ Name = $n; Result = ($result -join ' '); EC = $ec }
      } -ArgumentList $n, $pf, $nns
    }

    $results = $jobs | Wait-Job | Receive-Job
    $jobs | Remove-Job -Force

    foreach ($r in $results) {
      if ($r.EC -eq 0) { $patched++ }
      else { $errors++; $errorList += "$($r.Name): $($r.Result)" }
    }

    $done = [Math]::Min($b + $BatchSize, $patchQueue.Count)
    Write-Host "[$ns] Progress: $done / $($patchQueue.Count)  (patched=$patched, errors=$errors)" -ForegroundColor Gray
  }

  Write-Host "[$ns] DONE - Patched: $patched | Already correct/no-TLS: $skipped | Errors: $errors" -ForegroundColor Cyan
  foreach ($e in $errorList) { Write-Host "  ERROR: $e" -ForegroundColor Red }
}

Patch-Namespace-Parallel "default"
Patch-Namespace-Parallel "korenet"

Write-Host "`nVerifying - ingresses still using wrong secrets:" -ForegroundColor Green
$stillWrong = kubectl get ingress -n default -o json | ConvertFrom-Json | Select-Object -ExpandProperty items |
  Where-Object { $_.spec.tls } |
  ForEach-Object { $n=$_.metadata.name; foreach($t in $_.spec.tls){ if($t.secretName -ne $targetSecret){"  default/$n -> $($t.secretName)"} } }
$stillWrong2 = kubectl get ingress -n korenet -o json | ConvertFrom-Json | Select-Object -ExpandProperty items |
  Where-Object { $_.spec.tls } |
  ForEach-Object { $n=$_.metadata.name; foreach($t in $_.spec.tls){ if($t.secretName -ne $targetSecret){"  korenet/$n -> $($t.secretName)"} } }
if ($stillWrong -or $stillWrong2) {
  Write-Host "REMAINING WRONG:" -ForegroundColor Red
  $stillWrong; $stillWrong2
} else {
  Write-Host "All TLS ingresses in default and korenet are using $targetSecret - OK" -ForegroundColor Green
}
