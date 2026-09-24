$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "default"

# Check which images are actual .NET services vs controlcenter stubs
# For escrow - image is korenet-escrow:77.7.7 - need to remove the nc stub command override
Write-Host "=== Getting escrow deployment details ==="
$raw = & $kubectl get deployment korenet-escrow -n $ns -o json 2>&1 | Out-String
$dep = $raw | ConvertFrom-Json
$c = $dep.spec.template.spec.containers[0]
Write-Host "Image: $($c.image)"
Write-Host "Command: $($c.command -join ' ')"
Write-Host "Args: $($c.args -join ' ')"

Write-Host ""
Write-Host "=== Getting credit-settlement pod details ==="
& $kubectl describe pod korenet-credit-settlement-29639730-j2tw4 -n $ns 2>&1 | Select-String -Pattern "image|command|args|state|reason|exit" -SimpleMatch

Write-Host ""
Write-Host "=== Scan ALL deployments for nc-in-image-without-nc pattern ==="
# Find deployments where args have nc stub but image is NOT controlcenter
$raw2 = & $kubectl get deployments -n $ns -o json 2>&1 | Out-String
$deps = $raw2 | ConvertFrom-Json
foreach ($d in $deps.items) {
    foreach ($c2 in $d.spec.template.spec.containers) {
        $argStr = $c2.args -join " "
        if ($argStr -match "nc -lk") {
            $img = $c2.image
            if ($img -notmatch "controlcenter") {
                Write-Host "Non-controlcenter with nc stub: $($d.metadata.name) => $img"
            }
        }
    }
}
