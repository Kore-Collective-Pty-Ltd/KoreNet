$mounts = @(
  @{ mountPath = "/config/krpt"; name = "krpt-config"; readOnly = $true },
  @{ mountPath = "/config/sentinel"; name = "sentinel-config"; readOnly = $true }
)
$deploys = @('module-registry','network-token-service','sre-monitoring','rail-maturity-scoring')
foreach ($d in $deploys) {
  $cname = kubectl get deploy $d -n default -o jsonpath='{.spec.template.spec.containers[0].name}' 2>&1
  $patchObj = @{ spec = @{ template = @{ spec = @{ containers = @( @{ name = $cname; volumeMounts = $mounts } ) } } } }
  $json = $patchObj | ConvertTo-Json -Depth 10 -Compress
  Write-Output "Patching $d (container=$cname)..."
  kubectl patch deploy $d -n default --type=strategic -p $json 2>&1 | Select-String "patched|error|Error"
}
