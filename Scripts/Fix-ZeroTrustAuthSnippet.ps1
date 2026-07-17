$snippet = @'
proxy_set_header X-Zero-Trust-Probe "sovereign-gate";
proxy_set_header X-Original-URI $request_uri;
'@
$ings = kubectl get ingress -A -o json | ConvertFrom-Json
$count = 0
foreach ($ing in $ings.items) {
    $auth = $ing.metadata.annotations.'nginx.ingress.kubernetes.io/auth-url'
    if (-not $auth) { continue }
    $name = $ing.metadata.name
    $ns = $ing.metadata.namespace
    kubectl annotate ingress $name -n $ns --overwrite "nginx.ingress.kubernetes.io/auth-snippet=$snippet" | Out-Null
    $count++
}
Write-Host "Updated auth-snippet on $count ingresses"
