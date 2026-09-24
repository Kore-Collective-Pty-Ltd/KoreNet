[CmdletBinding()]
param(
    [string]$Context = 'akskoreneet',
    [string[]]$Hosts = @(
        'api.korenet.cloud',
        'vector-api.korenet.cloud',
        'prologis.bank.korenet.cloud',
        'fnb.korenet.cloud',
        'fnb.edge.korenet.cloud',
        'standardbank.edge.korenet.cloud'
    )
)

$ErrorActionPreference = 'Stop'
$ingressJson = kubectl --context $Context get ingress -A -o json --request-timeout=120s 2>$null
if (-not $ingressJson) {
    throw "Could not list ingresses from context '$Context'."
}

$ingresses = ($ingressJson | ConvertFrom-Json).items
$backends = [System.Collections.Generic.List[object]]::new()

foreach ($hostName in $Hosts) {
    Write-Output "=== host: $hostName ==="
    $matches = 0

    foreach ($ingress in $ingresses) {
        foreach ($rule in @($ingress.spec.rules)) {
            if ($rule.host -ne $hostName) {
                continue
            }

            foreach ($path in @($rule.http.paths)) {
                $matches++
                $backend = [pscustomobject]@{
                    Namespace = $ingress.metadata.namespace
                    Ingress = $ingress.metadata.name
                    Class = $ingress.spec.ingressClassName
                    Host = $hostName
                    Path = $path.path
                    Service = $path.backend.service.name
                    Port = $path.backend.service.port.number
                }
                $backends.Add($backend)
                Write-Output ('  {0}/{1} class={2} path={3} -> {4}:{5}' -f `
                    $backend.Namespace, $backend.Ingress, $backend.Class, $backend.Path,
                    $backend.Service, $backend.Port)
            }
        }
    }

    if ($matches -eq 0) {
        Write-Output '  NOT ROUTED'
    }
    Write-Output ''
}

Write-Output '=== unique backend endpoint images ==='
foreach ($backend in @($backends | Sort-Object Namespace, Service -Unique)) {
    $serviceJson = kubectl --context $Context get service $backend.Service `
        -n $backend.Namespace -o json --request-timeout=30s 2>$null
    if (-not $serviceJson) {
        Write-Output "  $($backend.Namespace)/$($backend.Service): SERVICE MISSING"
        continue
    }

    $endpointJson = kubectl --context $Context get endpoints $backend.Service `
        -n $backend.Namespace -o json --request-timeout=30s 2>$null
    $endpointObject = if ($endpointJson) { $endpointJson | ConvertFrom-Json } else { $null }
    $podNames = @($endpointObject.subsets.addresses.targetRef.name | Where-Object { $_ } | Sort-Object -Unique)
    if ($podNames.Count -eq 0) {
        Write-Output "  $($backend.Namespace)/$($backend.Service): NO ENDPOINTS"
        continue
    }

    foreach ($podName in $podNames) {
        $image = kubectl --context $Context get pod $podName -n $backend.Namespace `
            -o jsonpath='{.spec.containers[0].image}' --request-timeout=30s 2>$null
        Write-Output "  $($backend.Namespace)/$($backend.Service) -> $podName -> $image"
    }
}