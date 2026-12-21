$deploys = @('cryptohost-cryptohost-service','kores2siban','koreswiftnet','satellite-feed','tenant-provisioning')
foreach ($d in $deploys) {
  $img = kubectl get deploy $d -n default -o jsonpath='{.spec.template.spec.containers[0].image}' 2>&1
  $envfrom = kubectl get deploy $d -n default -o jsonpath='{.spec.template.spec.containers[0].envFrom}' 2>&1
  $hasEf = if ($envfrom -match 'korenet-secrets') { 'HAS-envFrom' } else { 'NO-envFrom' }
  Write-Output "$d | $img | $hasEf"
}
