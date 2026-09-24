$mounts = @(
  @{ mountPath = "/config/krpt"; name = "krpt-config"; readOnly = $true },
  @{ mountPath = "/config/sentinel"; name = "sentinel-config"; readOnly = $true }
)
$envFrom = @(
  @{ secretRef = @{ name = "korenet-secrets" } },
  @{ configMapRef = @{ name = "korevault-integration-config"; optional = $true } }
)
$deploys = @('kores2siban','satellite-feed','tenant-provisioning')
foreach ($d in $deploys) {
  $cname = kubectl get deploy $d -n default -o jsonpath='{.spec.template.spec.containers[0].name}' 2>&1
  $patchObj = @{ spec = @{ template = @{ spec = @{ containers = @( @{ name = $cname; volumeMounts = $mounts; envFrom = $envFrom } ) } } } }
  $json = $patchObj | ConvertTo-Json -Depth 10 -Compress
  Write-Output "Patching $d (container=$cname)..."
  kubectl patch deploy $d -n default --type=strategic -p $json 2>&1 | Select-String "patched|error|Error"
}
