# Fix hang deployments: patch 7.7.7 stub images to 77.7.7 real images
# Uses kubectl set image (no --patch needed, safe on PS5.1)

$ns = "korenet"
$fixes = @(
    @{ deploy="benjii-dashboard";                               container="benjii-dashboard";        image="korenetsacr.azurecr.io/korenet/benjii-dashboard:77.7.7" },
    @{ deploy="configmap-governance";                           container="configmap-governance";    image="korenetsacr.azurecr.io/configmap-governance:77.7.7" },
    @{ deploy="frontend-server";                                container="frontend";                image="korenetsacr.azurecr.io/controlcenter-frontend:77.7.7" },
    @{ deploy="gbcc";                                           container="gbcc";                    image="korenetsacr.azurecr.io/korenet/gbcc:77.7.7" },
    @{ deploy="korenet-akskoreneet-benjii-frontend";            container="benjii-frontend";         image="korenetsacr.azurecr.io/korenet/benjii-frontend:77.7.7" },
    @{ deploy="korenet-akskoreneet-controlcenter-frontend";     container="controlcenter-frontend";  image="korenetsacr.azurecr.io/korenet/controlcenter-frontend:77.7.7" },
    @{ deploy="korenet-akskoreneet-customer-portal";            container="customer-portal";         image="korenetsacr.azurecr.io/korenet/customer-portal:77.7.7" },
    @{ deploy="korenet-akskoreneet-optimization-engine";        container="optimization-engine";     image="korenetsacr.azurecr.io/optimization-engine:77.7.7" },
    @{ deploy="korenet-akskoreneet-sa-payment-visibility";      container="sa-payment-visibility";   image="korenetsacr.azurecr.io/korenet/sa-payment-visibility:77.7.7" },
    @{ deploy="korenet-akskoreneet-sentinel-enforce";           container="sentinel-enforce";        image="korenetsacr.azurecr.io/sentinel-enforce:77.7.7" },
    @{ deploy="korenet-akskoreneet-sentinel-worker";            container="sentinel-worker";         image="korenetsacr.azurecr.io/korenet/sentinel-worker:77.7.7" },
    @{ deploy="korenet-akskoreneet-sovereign-core";             container="sovereign-core";          image="korenetsacr.azurecr.io/sovereign-core:77.7.7" },
    @{ deploy="korenet-akskoreneet-topology";                   container="topology";                image="korenetsacr.azurecr.io/korenet/topology:77.7.7" },
    @{ deploy="korenet-akskoreneet-transaction-gate";           container="transaction-gate";        image="korenetsacr.azurecr.io/korenet/transaction-gate:77.7.7" }
)

$fixed = 0
$failed = 0

foreach ($f in $fixes) {
    $result = kubectl set image deployment/$($f.deploy) -n $ns "$($f.container)=$($f.image)" 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "OK  $($f.deploy) -> $($f.image)"
        $fixed++
    } else {
        Write-Host "ERR $($f.deploy): $result"
        $failed++
    }
}

Write-Host ""
Write-Host "Done: Fixed=$fixed  Failed=$failed"
