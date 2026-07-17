#requires -Version 5.1
<#
  Session-affinity rollout for all HTTP nginx ingresses.
  - Skips gRPC ingresses (name -grpc$ or backend-protocol=GRPC): cookie affinity is meaningless for gRPC.
  - Applies cookie affinity in PERSISTENT mode with SameSite=Lax so OAuth callback GETs keep the pod.
  - Writes a clean summary to $env:TEMP\_aff_result.txt (no per-item spam).
#>

$ErrorActionPreference = 'Stop'
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:USERPROFILE\.azure-kubectl;" + $env:PATH

$out = "$env:TEMP\_aff_result.txt"
"===== INGRESS AFFINITY ROLLOUT =====" | Set-Content -Encoding utf8 $out

$raw = kubectl get ingress -A -o json 2>&1 | Out-String
$j = $raw | ConvertFrom-Json
$all = $j.items

$patch = '{"metadata":{"annotations":{"nginx.ingress.kubernetes.io/affinity":"cookie","nginx.ingress.kubernetes.io/affinity-mode":"persistent","nginx.ingress.kubernetes.io/session-cookie-name":"KORENET_AFFINITY","nginx.ingress.kubernetes.io/session-cookie-max-age":"28800","nginx.ingress.kubernetes.io/session-cookie-expires":"28800","nginx.ingress.kubernetes.io/session-cookie-samesite":"Lax","nginx.ingress.kubernetes.io/session-cookie-path":"/"}}}'

$ok = 0; $fail = 0; $skip = 0; $fails = @()
foreach ($ing in $all) {
  $ns = $ing.metadata.namespace
  $nm = $ing.metadata.name
  $bp = $ing.metadata.annotations.'nginx.ingress.kubernetes.io/backend-protocol'
  if ($nm -match '-grpc$' -or $bp -eq 'GRPC') { $skip++; continue }
  $r = kubectl patch ingress $nm -n $ns --type merge -p $patch 2>&1
  if ($LASTEXITCODE -eq 0) { $ok++ } else { $fail++; $fails += "$ns/$nm : $r" }
}

"patched-ok=$ok  failed=$fail  grpc-skipped=$skip  total=$($all.Count)" | Add-Content -Encoding utf8 $out
if ($fails.Count -gt 0) {
  "----- FAILURES -----" | Add-Content -Encoding utf8 $out
  $fails | Add-Content -Encoding utf8 $out
}

# Verify by re-reading cluster
$raw2 = kubectl get ingress -A -o json 2>&1 | Out-String
$j2 = ($raw2 | ConvertFrom-Json).items
$cookie = ($j2 | Where-Object { $_.metadata.annotations.'nginx.ingress.kubernetes.io/affinity' -eq 'cookie' }).Count
$persist = ($j2 | Where-Object { $_.metadata.annotations.'nginx.ingress.kubernetes.io/affinity-mode' -eq 'persistent' }).Count
$lax = ($j2 | Where-Object { $_.metadata.annotations.'nginx.ingress.kubernetes.io/session-cookie-samesite' -eq 'Lax' }).Count
"VERIFY cookie=$cookie persistent=$persist samesiteLax=$lax" | Add-Content -Encoding utf8 $out

# Portal-specific confirmation
foreach ($p in @(@('default','ncd-portal'), @('default','crm-portal'))) {
  $ing = $j2 | Where-Object { $_.metadata.namespace -eq $p[0] -and $_.metadata.name -eq $p[1] } | Select-Object -First 1
  if ($ing) {
    $a = $ing.metadata.annotations.'nginx.ingress.kubernetes.io/affinity'
    $m = $ing.metadata.annotations.'nginx.ingress.kubernetes.io/affinity-mode'
    $s = $ing.metadata.annotations.'nginx.ingress.kubernetes.io/session-cookie-samesite'
    "PORTAL $($p[0])/$($p[1]): affinity=$a mode=$m samesite=$s" | Add-Content -Encoding utf8 $out
  } else {
    "PORTAL $($p[0])/$($p[1]): NOT FOUND" | Add-Content -Encoding utf8 $out
  }
}
"===== DONE =====" | Add-Content -Encoding utf8 $out
Get-Content -Encoding utf8 $out
