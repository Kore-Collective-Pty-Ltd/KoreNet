$ErrorActionPreference = 'Stop'
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:USERPROFILE\.azure-kubectl;" + $env:PATH
$out = "$env:TEMP\_aff_result.txt"
Remove-Item $out -ErrorAction SilentlyContinue

kubectl get ingress -A -o json 2>&1 | Out-File -Encoding utf8 "$env:TEMP\_all_ing.json"
$j = Get-Content "$env:TEMP\_all_ing.json" -Raw | ConvertFrom-Json
$all = $j.items
$http = $all | Where-Object {
    -not ($_.metadata.name -match '-grpc$' -or
          $_.metadata.annotations.'nginx.ingress.kubernetes.io/backend-protocol' -eq 'GRPC')
}

$patch = '{"metadata":{"annotations":{"nginx.ingress.kubernetes.io/affinity":"cookie","nginx.ingress.kubernetes.io/affinity-mode":"persistent","nginx.ingress.kubernetes.io/session-cookie-name":"KORENET_AFFINITY","nginx.ingress.kubernetes.io/session-cookie-max-age":"28800","nginx.ingress.kubernetes.io/session-cookie-expires":"28800","nginx.ingress.kubernetes.io/session-cookie-samesite":"Lax","nginx.ingress.kubernetes.io/session-cookie-path":"/"}}}'

$ok = 0; $fail = 0; $fails = @()
foreach ($ing in $http) {
    $ns = $ing.metadata.namespace; $nm = $ing.metadata.name
    $r = kubectl patch ingress $nm -n $ns --type merge -p $patch 2>&1
    if ($LASTEXITCODE -eq 0) { $ok++ } else { $fail++; $fails += "$ns/$nm : $r" }
}

# re-read for verification
kubectl get ingress -A -o json 2>&1 | Out-File -Encoding utf8 "$env:TEMP\_all_ing2.json"
$v = (Get-Content "$env:TEMP\_all_ing2.json" -Raw | ConvertFrom-Json).items
$cookie      = ($v | Where-Object { $_.metadata.annotations.'nginx.ingress.kubernetes.io/affinity' -eq 'cookie' }).Count
$persistent  = ($v | Where-Object { $_.metadata.annotations.'nginx.ingress.kubernetes.io/affinity-mode' -eq 'persistent' }).Count
$samesite    = ($v | Where-Object { $_.metadata.annotations.'nginx.ingress.kubernetes.io/session-cookie-samesite' -eq 'Lax' }).Count

$lines = @()
$lines += "PATCHED ok=$ok fail=$fail (of $($http.Count) http targets)"
$lines += "VERIFY cookie=$cookie persistent=$persistent samesiteLax=$samesite"
foreach ($nm in 'ncd-portal','crm-portal') {
    $ing = $v | Where-Object { $_.metadata.name -eq $nm } | Select-Object -First 1
    if ($ing) {
        $a = $ing.metadata.annotations
        $lines += "PORTAL $nm ns=$($ing.metadata.namespace) affinity=$($a.'nginx.ingress.kubernetes.io/affinity') mode=$($a.'nginx.ingress.kubernetes.io/affinity-mode') samesite=$($a.'nginx.ingress.kubernetes.io/session-cookie-samesite') cookie=$($a.'nginx.ingress.kubernetes.io/session-cookie-name')"
    }
}
if ($fail -gt 0) { $lines += "FAILURES:"; $lines += ($fails | Select-Object -First 40) }
$lines | Out-File -Encoding utf8 $out
$lines | ForEach-Object { Write-Host $_ }
