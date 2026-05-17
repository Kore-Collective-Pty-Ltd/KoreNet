# Step 2: Remove the stale nginx ingress controller with IP 52.226.139.55
# Find the controller namespace/service first:

# Find the LoadBalancer service with IP 52.226.139.55
$svc = kubectl get svc -A -o json | ConvertFrom-Json | Select-Object -ExpandProperty items | Where-Object { $_.status.loadBalancer.ingress.ip -eq "52.226.139.55" }
if ($svc) {
    $ns   = $svc.metadata.namespace
    $name = $svc.metadata.name
    Write-Host "Found controller service: $ns/$name"

    # Delete the Helm release if managed by Helm
    $release = $svc.metadata.labels."meta.helm.sh/release-name"
    if ($release) {
        Write-Host "Helm release: $release in $ns"
        helm uninstall $release -n $ns
    } else {
        # Manual delete
        kubectl delete svc $name -n $ns
        kubectl delete deployment -n $ns -l "app.kubernetes.io/component=controller" --selector "app.kubernetes.io/instance=$name"
    }
} else {
    Write-Host "Could not find service with IP 52.226.139.55 — run manually:"
    Write-Host "  kubectl get svc -A | findstr 52.226.139.55"
}

# After removal, the 205 ingresses previously on 52 will re-register on 172.191.98.135
# Verify with:
# kubectl get ingress -A | findstr <hostname>