$pf = "C:\Code\KoreNet\KoreNet\.tmp\varlog-patch.json"

# korenet-akskoreneet-korenet-msteams
# volumeMounts: [0]=sentinel-config, [1]=tmp, [2]=var-log, [3]=krpt-config
# volumes:      [0]=sentinel-config, [1]=krpt-config, [2]=tmp, [3]=var-log
# Remove higher indices first to preserve ordering
$patch = '[{"op":"remove","path":"/spec/template/spec/containers/0/volumeMounts/2"},{"op":"remove","path":"/spec/template/spec/volumes/3"}]'
Set-Content -Path $pf -Value $patch -Encoding utf8
Write-Host "Patching korenet-akskoreneet-korenet-msteams..."
kubectl patch deployment korenet-akskoreneet-korenet-msteams -n korenet --type=json --patch-file $pf 2>&1

# Get umbrella volume info
Write-Host ""
Write-Host "=== umbrella volumeMounts ==="
kubectl get deployment korenet-umbrella-korenet-msteams -n korenet -o jsonpath="{.spec.template.spec.containers[0].volumeMounts}" 2>&1
Write-Host ""
Write-Host "=== umbrella volumes ==="
kubectl get deployment korenet-umbrella-korenet-msteams -n korenet -o jsonpath="{.spec.template.spec.volumes}" 2>&1
